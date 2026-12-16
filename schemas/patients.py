from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from schemas.common import strip_string_value


class PatientCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    birth_date: date
    phone: str = Field(min_length=5, max_length=32)
    insurance_policy: str = Field(min_length=3, max_length=64)
    user_id: int | None = Field(default=None, ge=1)

    @field_validator("full_name", "phone", "insurance_policy", mode="before")
    @classmethod
    def strip_text_fields(cls, value: Any) -> Any:
        return strip_string_value(value)

    @field_validator("birth_date")
    @classmethod
    def validate_birth_date(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("Дата рождения не может быть в будущем")
        return value


class PatientUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    birth_date: date | None = None
    phone: str | None = Field(default=None, min_length=5, max_length=32)
    insurance_policy: str | None = Field(default=None, min_length=3, max_length=64)
    user_id: int | None = Field(default=None, ge=1)

    @field_validator("full_name", "phone", "insurance_policy", mode="before")
    @classmethod
    def strip_text_fields(cls, value: Any) -> Any:
        return strip_string_value(value)

    @field_validator("birth_date")
    @classmethod
    def validate_birth_date(cls, value: date | None) -> date | None:
        if value is not None and value > date.today():
            raise ValueError("Дата рождения не может быть в будущем")
        return value


class PatientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    full_name: str
    birth_date: date
    phone: str
    insurance_policy: str
    created_at: datetime
