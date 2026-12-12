import pytest

from app.config import Settings


def test_production_requires_postgresql():
    settings = Settings(
        database_url="sqlite+pysqlite:///:memory:",
        api_key="t" * 32,
        environment="production",
        check_interval_seconds=60,
        minimum_monitor_interval_seconds=30,
        request_timeout_seconds=5,
        metrics_port=8001,
    )

    with pytest.raises(RuntimeError, match="PostgreSQL"):
        settings.validate()
