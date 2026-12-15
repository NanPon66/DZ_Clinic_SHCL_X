from typing import Any

from fastapi import Depends

from core.cache import CacheService
from core.depends import get_cache_service
from core.exceptions import (
    DoctorNotFoundException,
    DuplicateEntityException,
    UserNotFoundException,
    ValidationException,
)
from models.doctors import Doctor
from repositories.doctors import DoctorRepository
from repositories.users import UserRepository
from schemas.common import PaginatedResponse
from schemas.doctors import DoctorCreate, DoctorOut, DoctorUpdate

DOCTORS_CACHE_NAMESPACE = "doctors"
DOCTORS_CACHE_TTL_SECONDS = 60


class DoctorService:
    def __init__(
        self,
        doctor_repo: DoctorRepository = Depends(),
        user_repo: UserRepository = Depends(),
        cache: CacheService = Depends(get_cache_service),
    ) -> None:
        self.doctor_repo = doctor_repo
        self.user_repo = user_repo
        self.cache = cache

    async def list_doctors(
        self,
        page: int,
        size: int,
        specialization: str | None = None,
        is_active: bool | None = None,
        search: str | None = None,
    ) -> PaginatedResponse[DoctorOut]:
        ver = await self.cache.get_version(DOCTORS_CACHE_NAMESPACE)
        cache_key = (
            f"doctors:v{ver}:list:{page}:{size}:"
            f"{specialization or ''}:{is_active}:{search or ''}"
        )
        cached = await self.cache.get_json(cache_key)
        if cached is not None:
            return PaginatedResponse[DoctorOut].model_validate(cached)

        items, total = await self.doctor_repo.list_paginated(
            page=page,
            size=size,
            specialization=specialization,
            is_active=is_active,
            search=search,
        )
        pages = (total + size - 1) // size if total > 0 else 0
        response = PaginatedResponse[DoctorOut](
            items=[DoctorOut.model_validate(doc) for doc in items],
            total=total,
            page=page,
            size=size,
            pages=pages,
        )
        await self.cache.set_json(
            cache_key,
            response.model_dump(mode="json"),
            ttl_seconds=DOCTORS_CACHE_TTL_SECONDS,
        )
        return response

    async def get_doctor(self, doctor_id: int) -> DoctorOut:
        ver = await self.cache.get_version(DOCTORS_CACHE_NAMESPACE)
        cache_key = f"doctors:v{ver}:item:{doctor_id}"
        cached = await self.cache.get_json(cache_key)
        if cached is not None:
            return DoctorOut.model_validate(cached)

        doctor = await self._get_doctor_or_404(doctor_id)
        out = DoctorOut.model_validate(doctor)
        await self.cache.set_json(
            cache_key,
            out.model_dump(mode="json"),
            ttl_seconds=DOCTORS_CACHE_TTL_SECONDS,
        )
        return out

    async def create_doctor(self, data: DoctorCreate) -> DoctorOut:
        await self._ensure_license_available(data.license_number)
        if data.user_id is not None:
            await self._ensure_user_linkable(data.user_id)

        doctor = await self.doctor_repo.create(data.model_dump())
        await self.cache.bump_version(DOCTORS_CACHE_NAMESPACE)
        return DoctorOut.model_validate(doctor)

    async def update_doctor(self, doctor_id: int, data: DoctorUpdate) -> DoctorOut:
        doctor = await self._get_doctor_or_404(doctor_id)
        payload = data.model_dump(exclude_unset=True)

        update_data: dict[str, Any] = {}
        for field in (
            "full_name",
            "specialization",
            "license_number",
            "work_start_time",
            "work_end_time",
            "slot_duration_minutes",
            "is_active",
        ):
            if field in payload and payload[field] is not None:
                update_data[field] = payload[field]

        if "user_id" in payload:
            update_data["user_id"] = payload["user_id"]

        effective_start = update_data.get("work_start_time", doctor.work_start_time)
        effective_end = update_data.get("work_end_time", doctor.work_end_time)
        if effective_end <= effective_start:
            raise ValidationException("Время окончания работы должно быть позже времени начала")

        new_license = update_data.get("license_number")
        if new_license is not None and new_license != doctor.license_number:
            await self._ensure_license_available(new_license)

        if "user_id" in update_data:
            new_user_id = update_data["user_id"]
            if new_user_id is not None and new_user_id != doctor.user_id:
                await self._ensure_user_linkable(new_user_id)

        if update_data:
            doctor = await self.doctor_repo.update(doctor, update_data)
            await self.cache.bump_version(DOCTORS_CACHE_NAMESPACE)

        return DoctorOut.model_validate(doctor)

    async def delete_doctor(self, doctor_id: int) -> None:
        doctor = await self._get_doctor_or_404(doctor_id)
        await self.doctor_repo.delete(doctor)
        await self.cache.bump_version(DOCTORS_CACHE_NAMESPACE)

    async def _get_doctor_or_404(self, doctor_id: int) -> Doctor:
        doctor = await self.doctor_repo.get_by_id(doctor_id)
        if doctor is None:
            raise DoctorNotFoundException(f"Врач {doctor_id} не найден")
        return doctor

    async def _ensure_license_available(self, license_number: str) -> None:
        if await self.doctor_repo.get_by_license_number(license_number) is not None:
            raise DuplicateEntityException("Номер лицензии уже зарегистрирован")

    async def _ensure_user_linkable(self, user_id: int) -> None:
        if await self.user_repo.get_by_id(user_id) is None:
            raise UserNotFoundException(f"Пользователь {user_id} не найден")
        if await self.doctor_repo.get_by_user_id(user_id) is not None:
            raise DuplicateEntityException("Пользователь уже привязан к другому врачу")
