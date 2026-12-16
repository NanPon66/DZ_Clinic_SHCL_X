from typing import Any

from fastapi import Depends

from core.exceptions import (
    DuplicateEntityException,
    ForbiddenException,
    PatientNotFoundException,
    UserNotFoundException,
)
from models.patients import Patient
from models.users import User, UserRole
from repositories.patients import PatientRepository
from repositories.users import UserRepository
from schemas.common import PaginatedResponse
from schemas.patients import PatientCreate, PatientOut, PatientUpdate


class PatientService:
    def __init__(
        self,
        patient_repo: PatientRepository = Depends(),
        user_repo: UserRepository = Depends(),
    ) -> None:
        self.patient_repo = patient_repo
        self.user_repo = user_repo

    async def list_patients(
        self,
        page: int,
        size: int,
        search: str | None = None,
    ) -> PaginatedResponse[PatientOut]:
        items, total = await self.patient_repo.list_paginated(
            page=page,
            size=size,
            search=search,
        )
        pages = (total + size - 1) // size if total > 0 else 0
        return PaginatedResponse[PatientOut](
            items=[PatientOut.model_validate(patient) for patient in items],
            total=total,
            page=page,
            size=size,
            pages=pages,
        )

    async def get_patient(self, patient_id: int, current_user: User) -> PatientOut:
        patient = await self._get_patient_or_404(patient_id)
        if current_user.role == UserRole.PATIENT.value and patient.user_id != current_user.id:
            raise ForbiddenException("Пациент может просматривать только свой профиль")
        return PatientOut.model_validate(patient)

    async def create_patient(self, data: PatientCreate, current_user: User) -> PatientOut:
        if current_user.role == UserRole.DOCTOR.value:
            raise ForbiddenException("Врачи не могут создавать профили пациентов")

        payload = data.model_dump()
        if current_user.role == UserRole.PATIENT.value:
            if await self.patient_repo.get_by_user_id(current_user.id) is not None:
                raise DuplicateEntityException("Профиль пациента для этого пользователя уже существует")
            payload["user_id"] = current_user.id
        elif current_user.role == UserRole.ADMIN.value:
            if data.user_id is not None:
                await self._ensure_user_linkable(data.user_id)
        else:
            raise ForbiddenException("Недостаточно прав для выполнения операции")

        await self._ensure_insurance_available(data.insurance_policy)
        patient = await self.patient_repo.create(payload)
        return PatientOut.model_validate(patient)

    async def update_patient(
        self,
        patient_id: int,
        data: PatientUpdate,
        current_user: User,
    ) -> PatientOut:
        if current_user.role == UserRole.DOCTOR.value:
            raise ForbiddenException("Врачи не могут изменять профили пациентов")

        patient = await self._get_patient_or_404(patient_id)
        payload = data.model_dump(exclude_unset=True)

        if current_user.role == UserRole.PATIENT.value:
            if patient.user_id != current_user.id:
                raise ForbiddenException("Пациент может изменять только свой профиль")
            if "user_id" in payload and payload["user_id"] != current_user.id:
                raise ForbiddenException("Пациент не может менять привязку user_id")
        elif current_user.role != UserRole.ADMIN.value:
            raise ForbiddenException("Недостаточно прав для выполнения операции")

        update_data: dict[str, Any] = {}
        for field in ("full_name", "birth_date", "phone", "insurance_policy"):
            if field in payload and payload[field] is not None:
                update_data[field] = payload[field]

        if current_user.role == UserRole.ADMIN.value and "user_id" in payload:
            update_data["user_id"] = payload["user_id"]

        new_policy = update_data.get("insurance_policy")
        if new_policy is not None and new_policy != patient.insurance_policy:
            await self._ensure_insurance_available(new_policy)

        if "user_id" in update_data:
            new_user_id = update_data["user_id"]
            if new_user_id is not None and new_user_id != patient.user_id:
                await self._ensure_user_linkable(new_user_id)

        if update_data:
            patient = await self.patient_repo.update(patient, update_data)

        return PatientOut.model_validate(patient)

    async def delete_patient(self, patient_id: int) -> None:
        patient = await self._get_patient_or_404(patient_id)
        await self.patient_repo.delete(patient)

    async def _get_patient_or_404(self, patient_id: int) -> Patient:
        patient = await self.patient_repo.get_by_id(patient_id)
        if patient is None:
            raise PatientNotFoundException(f"Пациент {patient_id} не найден")
        return patient

    async def _ensure_insurance_available(self, insurance_policy: str) -> None:
        if await self.patient_repo.get_by_insurance_policy(insurance_policy) is not None:
            raise DuplicateEntityException("Страховой полис уже зарегистрирован")

    async def _ensure_user_linkable(self, user_id: int) -> None:
        if await self.user_repo.get_by_id(user_id) is None:
            raise UserNotFoundException(f"Пользователь {user_id} не найден")
        if await self.patient_repo.get_by_user_id(user_id) is not None:
            raise DuplicateEntityException("Пользователь уже привязан к другому пациенту")
