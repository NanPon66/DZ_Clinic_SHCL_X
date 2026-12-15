from datetime import datetime, time
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from schemas.common import strip_string_value


class DoctorCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    specialization: str = Field(min_length=2, max_length=120)
    license_number: str = Field(min_length=2, max_length=64)
    work_start_time: time = time(9, 0)
    work_end_time: time = time(18, 0)
    slot_duration_minutes: int = Field(default=30, ge=15, le=120)
    is_active: bool = True
    user_id: int | None = Field(default=None, ge=1)

    @field_validator("full_name", "specialization", "license_number", mode="before")
    @classmethod
    def strip_text_fields(cls, value: Any) -> Any:
        return strip_string_value(value)

    @model_validator(mode="after")
    def validate_working_hours(self) -> "DoctorCreate":
        if self.work_end_time <= self.work_start_time:
            raise ValueError("Время окончания работы должно быть позже времени начала")
        return self


class DoctorUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    specialization: str | None = Field(default=None, min_length=2, max_length=120)
    license_number: str | None = Field(default=None, min_length=2, max_length=64)
    work_start_time: time | None = None
    work_end_time: time | None = None
    slot_duration_minutes: int | None = Field(default=None, ge=15, le=120)
    is_active: bool | None = None
    user_id: int | None = Field(default=None, ge=1)

    @field_validator("full_name", "specialization", "license_number", mode="before")
    @classmethod
    def strip_text_fields(cls, value: Any) -> Any:
        return strip_string_value(value)

    @model_validator(mode="after")
    def validate_working_hours(self) -> "DoctorUpdate":
        if (
            self.work_start_time is not None
            and self.work_end_time is not None
            and self.work_end_time <= self.work_start_time
        ):
            raise ValueError("Время окончания работы должно быть позже времени начала")
        return self


class DoctorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    full_name: str
    specialization: str
    license_number: str
    work_start_time: time
    work_end_time: time
    slot_duration_minutes: int
    is_active: bool
    created_at: datetime
