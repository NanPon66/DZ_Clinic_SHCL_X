from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from models.appointments import AppointmentStatus
from schemas.common import strip_string_value


def _normalize_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class AppointmentCreate(BaseModel):
    doctor_id: int = Field(..., ge=1)
    patient_id: int | None = Field(default=None, ge=1)
    start_time: datetime
    end_time: datetime | None = None
    reason: str | None = Field(default=None, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def strip_reason(cls, value: Any) -> Any:
        return strip_string_value(value)

    @field_validator("start_time", "end_time", mode="after")
    @classmethod
    def normalize_datetimes(cls, value: datetime | None) -> datetime | None:
        return _normalize_utc(value)

    @model_validator(mode="after")
    def validate_end_after_start(self) -> "AppointmentCreate":
        if self.end_time is not None and self.end_time <= self.start_time:
            raise ValueError("Время окончания приёма должно быть позже времени начала")
        return self


class AppointmentUpdate(BaseModel):
    doctor_id: int | None = Field(default=None, ge=1)
    start_time: datetime | None = None
    end_time: datetime | None = None
    status: AppointmentStatus | None = None
    reason: str | None = Field(default=None, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def strip_reason(cls, value: Any) -> Any:
        return strip_string_value(value)

    @field_validator("start_time", "end_time", mode="after")
    @classmethod
    def normalize_datetimes(cls, value: datetime | None) -> datetime | None:
        return _normalize_utc(value)


class AppointmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    doctor_id: int
    patient_id: int
    start_time: datetime
    end_time: datetime
    status: AppointmentStatus
    reason: str | None
    created_at: datetime


class TimeSlotOut(BaseModel):
    start_time: datetime
    end_time: datetime
    is_available: bool
