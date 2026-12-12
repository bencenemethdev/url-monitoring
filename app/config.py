import os
from dataclasses import dataclass

from dotenv import load_dotenv

# Neon CLI writes the linked branch environment to .env.local. Explicit
# process environment variables remain authoritative for containers and hosts.
load_dotenv(".env.local", override=False)
load_dotenv(".env", override=False)


def clean_database_url(value: str) -> str:
    """Normalize a copied connection string without changing its credentials."""
    cleaned = value.strip()
    assignment_name, separator, assignment_value = cleaned.partition("=")
    if separator and assignment_name.strip().upper() in {
        "DATABASE_URL",
        "DATABASE_URL_UNPOOLED",
    }:
        cleaned = assignment_value.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ('"', "'"):
        cleaned = cleaned[1:-1].strip()
    return cleaned


@dataclass(frozen=True)
class Settings:
    database_url: str
    api_key: str
    environment: str
    check_interval_seconds: int
    minimum_monitor_interval_seconds: int
    request_timeout_seconds: float
    metrics_port: int

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            database_url=clean_database_url(
                os.environ.get("DATABASE_URL", "sqlite+pysqlite:///./uptime.db")
            ),
            api_key=os.environ.get("API_KEY", ""),
            environment=os.environ.get("APP_ENV", "development"),
            check_interval_seconds=int(os.environ.get("CHECK_INTERVAL_SECONDS", "60")),
            minimum_monitor_interval_seconds=int(
                os.environ.get("MIN_MONITOR_INTERVAL_SECONDS", "30")
            ),
            request_timeout_seconds=float(
                os.environ.get("REQUEST_TIMEOUT_SECONDS", "5")
            ),
            metrics_port=int(os.environ.get("WORKER_METRICS_PORT", "8001")),
        )

    def validate(self) -> None:
        if len(self.api_key) < 24:
            raise RuntimeError("API_KEY must contain at least 24 characters.")
        if self.environment == "production" and self.database_url.startswith("sqlite"):
            raise RuntimeError("Production deployments require PostgreSQL.")
        if self.check_interval_seconds < 10:
            raise RuntimeError("CHECK_INTERVAL_SECONDS must be at least 10.")
        if not 30 <= self.minimum_monitor_interval_seconds <= 86400:
            raise RuntimeError("MIN_MONITOR_INTERVAL_SECONDS must be from 30 to 86400.")
        if self.request_timeout_seconds <= 0:
            raise RuntimeError("REQUEST_TIMEOUT_SECONDS must be positive.")
