import ipaddress
import logging
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.metrics import CHECK_LATENCY, CHECKS
from app.models import Check, Monitor

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CheckResult:
    success: bool
    status_code: int | None
    latency_ms: float | None
    error: str | None


def validate_monitor_url(value: str) -> str:
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise ValueError("URL is malformed.") from exc

    if parsed.scheme not in ("http", "https") or not hostname:
        raise ValueError("URL must use http or https and include a hostname.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("URLs containing credentials are not allowed.")
    host = hostname.rstrip(".").lower()
    if host in ("localhost",) or host.endswith((".localhost", ".local")):
        raise ValueError("Local hostnames are not allowed.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        if not address.is_global:
            raise ValueError("Non-public IP addresses are not allowed.")
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("URL port is outside the valid range.")
    return value


def _assert_public_destination(url: str) -> None:
    parsed = urlsplit(url)
    host = parsed.hostname
    if host is None:
        raise ValueError("URL has no hostname.")
    try:
        addresses = {ipaddress.ip_address(host)}
    except ValueError:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        resolved = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        addresses = {ipaddress.ip_address(result[4][0]) for result in resolved}
    if not addresses or any(not address.is_global for address in addresses):
        raise ValueError("Monitor target resolves to a non-public IP address.")


def perform_check(
    url: str,
    timeout_seconds: float,
    transport_factory: Callable[[], httpx.BaseTransport] | None = None,
) -> CheckResult:
    started = time.perf_counter()
    try:
        validate_monitor_url(url)
        _assert_public_destination(url)
        transport = transport_factory() if transport_factory else None
        with httpx.Client(
            timeout=timeout_seconds,
            follow_redirects=False,
            transport=transport,
        ) as client:
            response = client.get(url)
        elapsed = time.perf_counter() - started
        CHECK_LATENCY.observe(elapsed)
        return CheckResult(
            success=200 <= response.status_code < 400,
            status_code=response.status_code,
            latency_ms=elapsed * 1000,
            error=None
            if 200 <= response.status_code < 400
            else f"Unexpected HTTP status: {response.status_code}",
        )
    except (httpx.RequestError, OSError, ValueError) as exc:
        elapsed = time.perf_counter() - started
        CHECK_LATENCY.observe(elapsed)
        return CheckResult(
            success=False,
            status_code=None,
            latency_ms=elapsed * 1000,
            error=f"{type(exc).__name__}: {exc}"[:500],
        )


def run_monitor_check(
    session: Session,
    monitor: Monitor,
    timeout_seconds: float,
    transport_factory: Callable[[], httpx.BaseTransport] | None = None,
    checked_at: datetime | None = None,
) -> Check:
    timestamp = checked_at or datetime.now(timezone.utc)
    result = perform_check(monitor.url, timeout_seconds, transport_factory)
    check = Check(
        monitor_id=monitor.id,
        checked_at=timestamp,
        success=result.success,
        status_code=result.status_code,
        latency_ms=result.latency_ms,
        error=result.error,
    )
    monitor.last_checked_at = timestamp
    session.add(check)
    session.commit()
    session.refresh(check)
    CHECKS.labels(result="success" if result.success else "failure").inc()
    logger.info(
        "monitor_check_completed",
        extra={
            "monitor_id": monitor.id,
            "success": result.success,
            "status_code": result.status_code,
            "latency_ms": result.latency_ms,
        },
    )
    return check


def run_due_checks(
    session_factory,
    timeout_seconds: float,
    checked_at: datetime | None = None,
    transport_factory: Callable[[], httpx.BaseTransport] | None = None,
) -> int:
    now = checked_at or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    executed = 0
    with session_factory() as session:
        monitors = session.scalars(
            select(Monitor).where(Monitor.enabled.is_(True)).order_by(Monitor.id)
        ).all()
        for monitor in monitors:
            last_checked = monitor.last_checked_at
            if last_checked is not None and last_checked.tzinfo is None:
                last_checked = last_checked.replace(tzinfo=timezone.utc)
            if (
                last_checked is not None
                and last_checked + timedelta(seconds=monitor.interval_seconds) > now
            ):
                continue
            run_monitor_check(
                session,
                monitor,
                timeout_seconds,
                transport_factory=transport_factory,
                checked_at=now,
            )
            executed += 1
    return executed
