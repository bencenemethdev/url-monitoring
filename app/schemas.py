from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class MonitorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    url: str = Field(min_length=8, max_length=2048)
    interval_seconds: int = Field(default=300, ge=30, le=86400)


class MonitorUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    url: str | None = Field(default=None, min_length=8, max_length=2048)
    interval_seconds: int | None = Field(default=None, ge=30, le=86400)
    enabled: bool | None = None


class MonitorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    url: str
    interval_seconds: int
    enabled: bool
    created_at: datetime
    last_checked_at: datetime | None


class CheckRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    monitor_id: int
    checked_at: datetime
    success: bool
    status_code: int | None
    latency_ms: float | None
    error: str | None


class SloRead(BaseModel):
    monitor_id: int
    window_hours: int
    target_percent: float
    check_count: int
    successful_checks: int
    availability_percent: float | None
    within_target: bool | None


class DueChecksRead(BaseModel):
    executed: int
