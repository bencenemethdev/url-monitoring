import logging
import time

from prometheus_client import start_http_server
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.checker import run_due_checks
from app.config import Settings
from app.db import build_engine, build_session_factory
from app.logging_config import configure_logging

logger = logging.getLogger(__name__)


def run() -> None:
    configure_logging()
    settings = Settings.from_env()
    settings.validate()
    engine = build_engine(settings.database_url)
    session_factory = build_session_factory(engine)
    start_http_server(settings.metrics_port, addr="0.0.0.0")
    logger.info("worker_started")

    while True:
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            executed = run_due_checks(session_factory, settings.request_timeout_seconds)
            logger.info("check_cycle_completed", extra={"executed": executed})
        except SQLAlchemyError:
            logger.exception("check_cycle_failed")
        time.sleep(settings.check_interval_seconds)


if __name__ == "__main__":
    run()
