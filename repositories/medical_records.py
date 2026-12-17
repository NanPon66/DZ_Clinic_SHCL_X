from typing import Any

from fastapi import Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from models.medical_records import MedicalRecord


class MedicalRecordRepository:
    def __init__(self, db: AsyncSession = Depends(get_db)) -> None:
        self.db = db

    async def get_by_id(self, record_id: int) -> MedicalRecord | None:
        result = await self.db.execute(
            select(MedicalRecord).where(MedicalRecord.id == record_id)
        )
        return result.scalar_one_or_none()

    async def list_paginated(
        self,
        page: int,
        size: int,
        patient_id: int | None = None,
        doctor_id: int | None = None,
        diagnosis: str | None = None,
    ) -> tuple[list[MedicalRecord], int]:
        conditions = []
        if patient_id is not None:
            conditions.append(MedicalRecord.patient_id == patient_id)
        if doctor_id is not None:
            conditions.append(MedicalRecord.doctor_id == doctor_id)
        if diagnosis and diagnosis.strip():
            conditions.append(MedicalRecord.diagnosis.ilike(f"%{diagnosis.strip()}%"))

        count_stmt = select(func.count()).select_from(MedicalRecord).where(*conditions)
        total = int((await self.db.execute(count_stmt)).scalar_one())

        offset = (page - 1) * size
        items_stmt = (
            select(MedicalRecord)
            .where(*conditions)
            .order_by(MedicalRecord.created_at.desc(), MedicalRecord.id.desc())
            .offset(offset)
            .limit(size)
        )
        items = list((await self.db.execute(items_stmt)).scalars().all())
        return items, total

    async def create(self, data: dict[str, Any]) -> MedicalRecord:
        record = MedicalRecord(**data)
        self.db.add(record)
        await self.db.flush()
        await self.db.refresh(record)
        return record

    async def update(self, record: MedicalRecord, data: dict[str, Any]) -> MedicalRecord:
        for key, value in data.items():
            setattr(record, key, value)
        await self.db.flush()
        await self.db.refresh(record)
        return record

    async def delete(self, record: MedicalRecord) -> None:
        await self.db.delete(record)
        await self.db.flush()
