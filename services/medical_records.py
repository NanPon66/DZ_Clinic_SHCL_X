from pathlib import PurePosixPath
from typing import Any
from uuid import uuid4

from fastapi import Depends, UploadFile

from adapters.drug_api.base import BaseDrugAdapter
from adapters.file_storage.base import FileStorageAdapter
from core.depends import get_drug_adapter, get_file_storage
from core.exceptions import (
    AppointmentNotFoundException,
    ErrorCode,
    DoctorNotFoundException,
    ForbiddenException,
    InvalidFileException,
    MedicalRecordNotFoundException,
    NotFoundException,
    PatientNotFoundException,
    ValidationException,
)
from models.medical_records import MedicalRecord
from models.patients import Patient
from models.users import User, UserRole
from repositories.appointments import AppointmentRepository
from repositories.doctors import DoctorRepository
from repositories.medical_records import MedicalRecordRepository
from repositories.patients import PatientRepository
from schemas.common import PaginatedResponse
from schemas.medical_records import (
    MedicalRecordCreate,
    MedicalRecordOut,
    MedicalRecordUpdate,
)

MAX_PDF_BYTES = 10 * 1024 * 1024
PDF_CHUNK_BYTES = 64 * 1024


class MedicalRecordService:
    def __init__(
        self,
        record_repo: MedicalRecordRepository = Depends(),
        patient_repo: PatientRepository = Depends(),
        doctor_repo: DoctorRepository = Depends(),
        appointment_repo: AppointmentRepository = Depends(),
        drug_adapter: BaseDrugAdapter = Depends(get_drug_adapter),
        file_storage: FileStorageAdapter = Depends(get_file_storage),
    ) -> None:
        self.record_repo = record_repo
        self.patient_repo = patient_repo
        self.doctor_repo = doctor_repo
        self.appointment_repo = appointment_repo
        self.drug_adapter = drug_adapter
        self.file_storage = file_storage

    async def list_records(
        self,
        page: int,
        size: int,
        current_user: User,
        patient_id: int | None = None,
        doctor_id: int | None = None,
        diagnosis: str | None = None,
    ) -> PaginatedResponse[MedicalRecordOut]:
        effective_patient_id = patient_id
        if current_user.role == UserRole.PATIENT.value:
            own_patient = await self.patient_repo.get_by_user_id(current_user.id)
            if own_patient is None:
                return PaginatedResponse[MedicalRecordOut](
                    items=[],
                    total=0,
                    page=page,
                    size=size,
                    pages=0,
                )
            effective_patient_id = own_patient.id

        return await self._build_paginated_response(
            page=page,
            size=size,
            patient_id=effective_patient_id,
            doctor_id=doctor_id,
            diagnosis=diagnosis,
        )

    async def get_patient_history(
        self,
        patient_id: int,
        page: int,
        size: int,
        current_user: User,
    ) -> PaginatedResponse[MedicalRecordOut]:
        patient = await self.patient_repo.get_by_id(patient_id)
        if patient is None:
            raise PatientNotFoundException(f"Пациент {patient_id} не найден")

        if (
            current_user.role == UserRole.PATIENT.value
            and patient.user_id != current_user.id
        ):
            raise ForbiddenException("Нельзя просматривать историю болезней другого пациента")

        return await self._build_paginated_response(
            page=page,
            size=size,
            patient_id=patient.id,
        )

    async def get_record(
        self,
        record_id: int,
        current_user: User,
    ) -> MedicalRecordOut:
        record = await self._get_record_or_404(record_id)
        await self._enforce_patient_record_access(record, current_user)
        return MedicalRecordOut.model_validate(record)

    async def create_record(
        self,
        data: MedicalRecordCreate,
        current_user: User,
    ) -> MedicalRecordOut:
        patient = await self.patient_repo.get_by_id(data.patient_id)
        if patient is None:
            raise PatientNotFoundException(f"Пациент {data.patient_id} не найден")

        doctor_id = await self._resolve_doctor_id(data.doctor_id, current_user)
        await self._validate_appointment_link(data.appointment_id, data.patient_id)

        drug_info: dict[str, Any] | None = None
        if data.fetch_drug_info and data.prescribed_drug_name:
            drug_info = await self._fetch_first_drug_info(data.prescribed_drug_name)

        record = await self.record_repo.create(
            {
                "patient_id": data.patient_id,
                "doctor_id": doctor_id,
                "appointment_id": data.appointment_id,
                "diagnosis": data.diagnosis,
                "treatment_plan": data.treatment_plan,
                "prescribed_drug_name": data.prescribed_drug_name,
                "drug_info": drug_info,
            }
        )
        return MedicalRecordOut.model_validate(record)

    async def update_record(
        self,
        record_id: int,
        data: MedicalRecordUpdate,
        current_user: User,
    ) -> MedicalRecordOut:
        record = await self._get_record_or_404(record_id)
        raw_payload = data.model_dump(exclude_unset=True)
        fetch_drug_info = bool(raw_payload.pop("fetch_drug_info", False))
        nullable_fields = {"doctor_id", "appointment_id", "prescribed_drug_name"}
        payload = {
            k: v
            for k, v in raw_payload.items()
            if v is not None or k in nullable_fields
        }

        if "doctor_id" in payload and payload["doctor_id"] is not None:
            doctor = await self.doctor_repo.get_by_id(payload["doctor_id"])
            if doctor is None:
                raise DoctorNotFoundException(f"Врач {payload['doctor_id']} не найден")

        if "appointment_id" in payload and payload["appointment_id"] is not None:
            await self._validate_appointment_link(
                payload["appointment_id"], record.patient_id
            )

        target_drug_name = (
            payload["prescribed_drug_name"]
            if "prescribed_drug_name" in payload
            else record.prescribed_drug_name
        )
        if fetch_drug_info and target_drug_name:
            payload["drug_info"] = await self._fetch_first_drug_info(target_drug_name)
        elif "prescribed_drug_name" in payload and payload["prescribed_drug_name"] is None:
            payload["drug_info"] = None

        if payload:
            record = await self.record_repo.update(record, payload)

        return MedicalRecordOut.model_validate(record)

    async def delete_record(self, record_id: int) -> None:
        record = await self._get_record_or_404(record_id)
        if record.lab_result_file_key:
            await self.file_storage.delete_file(record.lab_result_file_key)
        await self.record_repo.delete(record)

    async def upload_lab_result(
        self,
        record_id: int,
        file: UploadFile,
    ) -> MedicalRecordOut:
        record = await self._get_record_or_404(record_id)

        raw_filename = (file.filename or "").strip()
        if not raw_filename.lower().endswith(".pdf") or file.content_type != "application/pdf":
            raise InvalidFileException("Результат анализа должен быть в формате PDF (application/pdf)")

        buffer = bytearray()
        while len(buffer) <= MAX_PDF_BYTES:
            chunk = await file.read(PDF_CHUNK_BYTES)
            if not chunk:
                break
            buffer.extend(chunk)

        if len(buffer) == 0 or len(buffer) > MAX_PDF_BYTES:
            raise InvalidFileException(
                "PDF-файл анализа не должен быть пустым и не должен превышать 10 МБ"
            )

        data = bytes(buffer)
        if not data.startswith(b"%PDF-"):
            raise InvalidFileException("Загруженный файл не имеет корректной PDF-сигнатуры")

        key = f"medical-records/{record_id}/{uuid4().hex}.pdf"
        await self.file_storage.upload_file(
            key=key,
            data=data,
            content_type="application/pdf",
        )

        old_key = record.lab_result_file_key
        safe_filename = PurePosixPath(raw_filename.replace("\\", "/")).name or "lab_result.pdf"
        record = await self.record_repo.update(
            record,
            {
                "lab_result_file_key": key,
                "lab_result_filename": safe_filename,
            },
        )
        if old_key:
            await self.file_storage.delete_file(old_key)

        return MedicalRecordOut.model_validate(record)

    async def download_lab_result(
        self,
        record_id: int,
        current_user: User,
    ) -> tuple[bytes, str]:
        record = await self._get_record_or_404(record_id)
        await self._enforce_patient_record_access(record, current_user)

        if not record.lab_result_file_key:
            raise NotFoundException(
                "PDF-файл анализа для данной медкарты не найден",
                error_code=ErrorCode.LAB_RESULT_NOT_FOUND,
            )

        data = await self.file_storage.download_file(record.lab_result_file_key)
        return data, record.lab_result_filename or "lab_result.pdf"

    async def _build_paginated_response(
        self,
        page: int,
        size: int,
        patient_id: int | None = None,
        doctor_id: int | None = None,
        diagnosis: str | None = None,
    ) -> PaginatedResponse[MedicalRecordOut]:
        items, total = await self.record_repo.list_paginated(
            page=page,
            size=size,
            patient_id=patient_id,
            doctor_id=doctor_id,
            diagnosis=diagnosis,
        )
        pages = (total + size - 1) // size if total > 0 else 0
        return PaginatedResponse[MedicalRecordOut](
            items=[MedicalRecordOut.model_validate(item) for item in items],
            total=total,
            page=page,
            size=size,
            pages=pages,
        )

    async def _get_record_or_404(self, record_id: int) -> MedicalRecord:
        record = await self.record_repo.get_by_id(record_id)
        if record is None:
            raise MedicalRecordNotFoundException(f"Медицинская запись {record_id} не найдена")
        return record

    async def _get_own_patient_or_403(self, user_id: int) -> Patient:
        patient = await self.patient_repo.get_by_user_id(user_id)
        if patient is None:
            raise ForbiddenException("К текущему пользователю не привязан профиль пациента")
        return patient

    async def _enforce_patient_record_access(
        self,
        record: MedicalRecord,
        current_user: User,
    ) -> None:
        if current_user.role == UserRole.PATIENT.value:
            own_patient = await self._get_own_patient_or_403(current_user.id)
            if record.patient_id != own_patient.id:
                raise ForbiddenException("Нельзя просматривать медицинскую запись другого пациента")

    async def _resolve_doctor_id(
        self,
        doctor_id: int | None,
        current_user: User,
    ) -> int | None:
        if doctor_id is not None:
            doctor = await self.doctor_repo.get_by_id(doctor_id)
            if doctor is None:
                raise DoctorNotFoundException(f"Врач {doctor_id} не найден")
            return doctor.id

        if current_user.role == UserRole.DOCTOR.value:
            own_doctor = await self.doctor_repo.get_by_user_id(current_user.id)
            if own_doctor is not None:
                return own_doctor.id

        return None

    async def _validate_appointment_link(
        self,
        appointment_id: int | None,
        patient_id: int,
    ) -> None:
        if appointment_id is None:
            return
        appointment = await self.appointment_repo.get_by_id(appointment_id)
        if appointment is None:
            raise AppointmentNotFoundException(f"Запись на приём {appointment_id} не найдена")
        if appointment.patient_id != patient_id:
            raise ValidationException(
                "Запись на приём не принадлежит указанному пациенту"
            )

    async def _fetch_first_drug_info(self, drug_name: str) -> dict[str, Any] | None:
        results = await self.drug_adapter.search_drug(drug_name, limit=1)
        if not results:
            return None
        return results[0].model_dump(mode="json")
