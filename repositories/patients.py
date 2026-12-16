from typing import Any

from fastapi import Depends
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from models.patients import Patient


class PatientRepository:
    def __init__(self, db: AsyncSession = Depends(get_db)) -> None:
        self.db = db

    async def get_by_id(self, patient_id: int) -> Patient | None:
        result = await self.db.execute(select(Patient).where(Patient.id == patient_id))
        return result.scalar_one_or_none()

    async def get_by_user_id(self, user_id: int) -> Patient | None:
        result = await self.db.execute(select(Patient).where(Patient.user_id == user_id))
        return result.scalar_one_or_none()

    async def get_by_insurance_policy(self, insurance_policy: str) -> Patient | None:
        result = await self.db.execute(
            select(Patient).where(Patient.insurance_policy == insurance_policy)
        )
        return result.scalar_one_or_none()

    async def list_paginated(
        self,
        page: int,
        size: int,
        search: str | None = None,
    ) -> tuple[list[Patient], int]:
        conditions = []
        if search and search.strip():
            term = f"%{search.strip()}%"
            conditions.append(
                or_(
                    Patient.full_name.ilike(term),
                    Patient.phone.ilike(term),
                    Patient.insurance_policy.ilike(term),
                )
            )

        count_stmt = select(func.count()).select_from(Patient).where(*conditions)
        total = int((await self.db.execute(count_stmt)).scalar_one())

        offset = (page - 1) * size
        items_stmt = (
            select(Patient)
            .where(*conditions)
            .order_by(Patient.id.asc())
            .offset(offset)
            .limit(size)
        )
        items = list((await self.db.execute(items_stmt)).scalars().all())
        return items, total

    async def create(self, data: dict[str, Any]) -> Patient:
        patient = Patient(**data)
        self.db.add(patient)
        await self.db.flush()
        await self.db.refresh(patient)
        return patient

    async def update(self, patient: Patient, data: dict[str, Any]) -> Patient:
        for key, value in data.items():
            setattr(patient, key, value)
        await self.db.flush()
        await self.db.refresh(patient)
        return patient

    async def delete(self, patient: Patient) -> None:
        await self.db.delete(patient)
        await self.db.flush()
