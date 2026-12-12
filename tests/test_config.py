import pytest

from app.config import Settings, clean_database_url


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


def test_database_url_strips_copied_outer_quotes():
    assert clean_database_url('  "postgresql://db.example/neondb"  ') == (
        "postgresql://db.example/neondb"
    )


def test_database_url_strips_copied_env_assignment():
    assert clean_database_url(
        'DATABASE_URL_UNPOOLED="postgresql://db.example/neondb"'
    ) == "postgresql://db.example/neondb"
