from typing import Any

from fastapi import Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from models.doctors import Doctor


class DoctorRepository:
    def __init__(self, db: AsyncSession = Depends(get_db)) -> None:
        self.db = db

    async def get_by_id(self, doctor_id: int) -> Doctor | None:
        result = await self.db.execute(select(Doctor).where(Doctor.id == doctor_id))
        return result.scalar_one_or_none()

    async def get_by_license_number(self, license_number: str) -> Doctor | None:
        result = await self.db.execute(
            select(Doctor).where(Doctor.license_number == license_number)
        )
        return result.scalar_one_or_none()

    async def get_by_user_id(self, user_id: int) -> Doctor | None:
        result = await self.db.execute(select(Doctor).where(Doctor.user_id == user_id))
        return result.scalar_one_or_none()

    async def list_paginated(
        self,
        page: int,
        size: int,
        specialization: str | None = None,
        is_active: bool | None = None,
        search: str | None = None,
    ) -> tuple[list[Doctor], int]:
        conditions = []
        if specialization and specialization.strip():
            conditions.append(Doctor.specialization.ilike(f"%{specialization.strip()}%"))
        if is_active is not None:
            conditions.append(Doctor.is_active.is_(is_active))
        if search and search.strip():
            conditions.append(Doctor.full_name.ilike(f"%{search.strip()}%"))

        count_stmt = select(func.count()).select_from(Doctor).where(*conditions)
        total = int((await self.db.execute(count_stmt)).scalar_one())

        offset = (page - 1) * size
        items_stmt = (
            select(Doctor)
            .where(*conditions)
            .order_by(Doctor.id.asc())
            .offset(offset)
            .limit(size)
        )
        items = list((await self.db.execute(items_stmt)).scalars().all())
        return items, total

    async def create(self, data: dict[str, Any]) -> Doctor:
        doctor = Doctor(**data)
        self.db.add(doctor)
        await self.db.flush()
        await self.db.refresh(doctor)
        return doctor

    async def update(self, doctor: Doctor, data: dict[str, Any]) -> Doctor:
        for key, value in data.items():
            setattr(doctor, key, value)
        await self.db.flush()
        await self.db.refresh(doctor)
        return doctor

    async def delete(self, doctor: Doctor) -> None:
        await self.db.delete(doctor)
        await self.db.flush()
