from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from schemas.common import strip_string_value


class MedicalRecordCreate(BaseModel):
    patient_id: int = Field(..., ge=1)
    doctor_id: int | None = Field(default=None, ge=1)
    appointment_id: int | None = Field(default=None, ge=1)
    diagnosis: str = Field(..., min_length=2, max_length=255)
    treatment_plan: str = Field(..., min_length=2, max_length=4000)
    prescribed_drug_name: str | None = Field(default=None, min_length=2, max_length=255)
    fetch_drug_info: bool = False

    @field_validator("diagnosis", "treatment_plan", "prescribed_drug_name", mode="before")
    @classmethod
    def strip_text_fields(cls, value: Any) -> Any:
        return strip_string_value(value)


class MedicalRecordUpdate(BaseModel):
    doctor_id: int | None = Field(default=None, ge=1)
    appointment_id: int | None = Field(default=None, ge=1)
    diagnosis: str | None = Field(default=None, min_length=2, max_length=255)
    treatment_plan: str | None = Field(default=None, min_length=2, max_length=4000)
    prescribed_drug_name: str | None = Field(default=None, min_length=2, max_length=255)
    fetch_drug_info: bool = False

    @field_validator("diagnosis", "treatment_plan", "prescribed_drug_name", mode="before")
    @classmethod
    def strip_text_fields(cls, value: Any) -> Any:
        return strip_string_value(value)


class MedicalRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: int
    doctor_id: int | None
    appointment_id: int | None
    diagnosis: str
    treatment_plan: str
    prescribed_drug_name: str | None
    drug_info: dict[str, Any] | None
    lab_result_file_key: str | None
    lab_result_filename: str | None
    created_at: datetime
    updated_at: datetime
