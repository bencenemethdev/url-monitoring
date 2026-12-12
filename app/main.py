import hmac
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.checker import run_due_checks, run_monitor_check, validate_monitor_url
from app.config import Settings
from app.db import build_engine, build_session_factory, get_session
from app.logging_config import configure_logging
from app.metrics import API_REQUESTS, AVAILABILITY
from app.models import Check, Monitor
from app.schemas import (
    CheckRead,
    DueChecksRead,
    MonitorCreate,
    MonitorRead,
    MonitorUpdate,
    SloRead,
)

logger = logging.getLogger(__name__)
TARGET_AVAILABILITY_PERCENT = 99.0


def create_app(
    database_url: str | None = None,
    api_key: str | None = None,
    request_timeout_seconds: float | None = None,
) -> FastAPI:
    settings = Settings.from_env()
    if database_url is not None:
        settings = Settings(
            database_url=database_url,
            api_key=settings.api_key if api_key is None else api_key,
            environment=settings.environment,
            check_interval_seconds=settings.check_interval_seconds,
            minimum_monitor_interval_seconds=(
                settings.minimum_monitor_interval_seconds
            ),
            request_timeout_seconds=(
                settings.request_timeout_seconds
                if request_timeout_seconds is None
                else request_timeout_seconds
            ),
            metrics_port=settings.metrics_port,
        )
    elif api_key is not None or request_timeout_seconds is not None:
        settings = Settings(
            database_url=settings.database_url,
            api_key=settings.api_key if api_key is None else api_key,
            environment=settings.environment,
            check_interval_seconds=settings.check_interval_seconds,
            minimum_monitor_interval_seconds=(
                settings.minimum_monitor_interval_seconds
            ),
            request_timeout_seconds=(
                settings.request_timeout_seconds
                if request_timeout_seconds is None
                else request_timeout_seconds
            ),
            metrics_port=settings.metrics_port,
        )
    engine = build_engine(settings.database_url)
    session_factory = build_session_factory(engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging()
        settings.validate()
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")
        yield
        engine.dispose()

    app = FastAPI(
        title="Uptime Watch",
        description="URL monitoring with durable checks and availability SLI.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    bearer_scheme = HTTPBearer(auto_error=False)

    async def require_api_key(
        request: Request,
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    ) -> None:
        expected = request.app.state.settings.api_key
        supplied = credentials.credentials if credentials is not None else ""
        if credentials is None or not hmac.compare_digest(
            supplied.encode("utf-8"), expected.encode("utf-8")
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="A valid bearer API key is required.",
                headers={"WWW-Authenticate": "Bearer"},
            )

    @app.middleware("http")
    async def count_requests(request: Request, call_next):
        response = await call_next(request)
        route = request.scope.get("route")
        route_name = getattr(route, "path", "unmatched")
        API_REQUESTS.labels(
            method=request.method,
            route=route_name,
            status=str(response.status_code),
        ).inc()
        return response

    @app.get("/health", tags=["operations"])
    def health():
        return {"status": "ok"}

    @app.get("/ready", tags=["operations"])
    def ready(request: Request):
        with request.app.state.engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")
        return {"status": "ready"}

    @app.get("/metrics", tags=["operations"], include_in_schema=False)
    def metrics(request: Request):
        since = datetime.now(timezone.utc) - timedelta(days=7)
        with request.app.state.session_factory() as session:
            results = session.execute(
                select(
                    Check.monitor_id,
                    func.count(Check.id),
                    func.sum(case((Check.success.is_(True), 1), else_=0)),
                )
                .where(Check.checked_at >= since)
                .group_by(Check.monitor_id)
            ).all()
        AVAILABILITY.clear()
        for monitor_id, count, successful in results:
            AVAILABILITY.labels(monitor_id=str(monitor_id)).set(successful / count)
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.post(
        "/monitors",
        response_model=MonitorRead,
        status_code=status.HTTP_201_CREATED,
        dependencies=[Depends(require_api_key)],
        tags=["monitors"],
    )
    def create_monitor(
        payload: MonitorCreate,
        request: Request,
        session: Session = Depends(get_session),
    ):
        minimum_interval = request.app.state.settings.minimum_monitor_interval_seconds
        if payload.interval_seconds < minimum_interval:
            raise HTTPException(
                status_code=422,
                detail=f"interval_seconds must be at least {minimum_interval}.",
            )
        try:
            url = validate_monitor_url(payload.url)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        monitor = Monitor(
            name=payload.name,
            url=url,
            interval_seconds=payload.interval_seconds,
            enabled=True,
            created_at=datetime.now(timezone.utc),
        )
        session.add(monitor)
        session.commit()
        session.refresh(monitor)
        return monitor

    @app.get(
        "/monitors",
        response_model=list[MonitorRead],
        dependencies=[Depends(require_api_key)],
        tags=["monitors"],
    )
    def list_monitors(session: Session = Depends(get_session)):
        return session.scalars(select(Monitor).order_by(Monitor.id)).all()

    @app.get(
        "/monitors/{monitor_id}",
        response_model=MonitorRead,
        dependencies=[Depends(require_api_key)],
        tags=["monitors"],
    )
    def get_monitor(monitor_id: int, session: Session = Depends(get_session)):
        monitor = session.get(Monitor, monitor_id)
        if monitor is None:
            raise HTTPException(status_code=404, detail="Monitor not found.")
        return monitor

    @app.patch(
        "/monitors/{monitor_id}",
        response_model=MonitorRead,
        dependencies=[Depends(require_api_key)],
        tags=["monitors"],
    )
    def update_monitor(
        monitor_id: int,
        payload: MonitorUpdate,
        request: Request,
        session: Session = Depends(get_session),
    ):
        monitor = session.get(Monitor, monitor_id)
        if monitor is None:
            raise HTTPException(status_code=404, detail="Monitor not found.")
        updates = payload.model_dump(exclude_unset=True)
        if any(value is None for value in updates.values()):
            raise HTTPException(
                status_code=422, detail="Monitor fields must not be null."
            )
        minimum_interval = request.app.state.settings.minimum_monitor_interval_seconds
        if (
            "interval_seconds" in updates
            and updates["interval_seconds"] < minimum_interval
        ):
            raise HTTPException(
                status_code=422,
                detail=f"interval_seconds must be at least {minimum_interval}.",
            )
        if "url" in updates:
            try:
                updates["url"] = validate_monitor_url(updates["url"])
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
        for key, value in updates.items():
            setattr(monitor, key, value)
        session.commit()
        session.refresh(monitor)
        return monitor

    @app.delete(
        "/monitors/{monitor_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        dependencies=[Depends(require_api_key)],
        tags=["monitors"],
    )
    def delete_monitor(monitor_id: int, session: Session = Depends(get_session)):
        monitor = session.get(Monitor, monitor_id)
        if monitor is None:
            raise HTTPException(status_code=404, detail="Monitor not found.")
        session.delete(monitor)
        session.commit()
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.get(
        "/monitors/{monitor_id}/checks",
        response_model=list[CheckRead],
        dependencies=[Depends(require_api_key)],
        tags=["checks"],
    )
    def list_checks(
        monitor_id: int,
        limit: int = 100,
        session: Session = Depends(get_session),
    ):
        if session.get(Monitor, monitor_id) is None:
            raise HTTPException(status_code=404, detail="Monitor not found.")
        if not 1 <= limit <= 500:
            raise HTTPException(status_code=422, detail="limit must be from 1 to 500.")
        return session.scalars(
            select(Check)
            .where(Check.monitor_id == monitor_id)
            .order_by(Check.checked_at.desc(), Check.id.desc())
            .limit(limit)
        ).all()

    @app.get(
        "/monitors/{monitor_id}/slo",
        response_model=SloRead,
        dependencies=[Depends(require_api_key)],
        tags=["slo"],
    )
    def get_slo(
        monitor_id: int,
        window_hours: int = 24,
        session: Session = Depends(get_session),
    ):
        if session.get(Monitor, monitor_id) is None:
            raise HTTPException(status_code=404, detail="Monitor not found.")
        if not 1 <= window_hours <= 720:
            raise HTTPException(
                status_code=422, detail="window_hours must be from 1 to 720."
            )
        since = datetime.now(timezone.utc) - timedelta(hours=window_hours)
        total, successful = session.execute(
            select(
                func.count(Check.id),
                func.sum(case((Check.success.is_(True), 1), else_=0)),
            ).where(Check.monitor_id == monitor_id, Check.checked_at >= since)
        ).one()
        successful = successful or 0
        availability = successful / total * 100 if total else None
        return SloRead(
            monitor_id=monitor_id,
            window_hours=window_hours,
            target_percent=TARGET_AVAILABILITY_PERCENT,
            check_count=total,
            successful_checks=successful,
            availability_percent=availability,
            within_target=(
                availability >= TARGET_AVAILABILITY_PERCENT
                if availability is not None
                else None
            ),
        )

    @app.post(
        "/monitors/{monitor_id}/checks",
        response_model=CheckRead,
        status_code=status.HTTP_201_CREATED,
        dependencies=[Depends(require_api_key)],
        tags=["checks"],
    )
    def check_now(
        monitor_id: int,
        request: Request,
        session: Session = Depends(get_session),
    ):
        monitor = session.get(Monitor, monitor_id)
        if monitor is None:
            raise HTTPException(status_code=404, detail="Monitor not found.")
        return run_monitor_check(
            session,
            monitor,
            request.app.state.settings.request_timeout_seconds,
        )

    @app.post(
        "/internal/checks/run-due",
        response_model=DueChecksRead,
        dependencies=[Depends(require_api_key)],
        tags=["operations"],
        include_in_schema=False,
    )
    def check_due(request: Request):
        executed = run_due_checks(
            request.app.state.session_factory,
            request.app.state.settings.request_timeout_seconds,
        )
        return DueChecksRead(executed=executed)

    return app


app = create_app()
