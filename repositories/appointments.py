from datetime import datetime
from typing import Any

from fastapi import Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from models.appointments import Appointment, AppointmentStatus


class AppointmentRepository:
    def __init__(self, db: AsyncSession = Depends(get_db)) -> None:
        self.db = db

    async def get_by_id(self, appointment_id: int) -> Appointment | None:
        result = await self.db.execute(
            select(Appointment).where(Appointment.id == appointment_id)
        )
        return result.scalar_one_or_none()

    async def list_paginated(
        self,
        page: int,
        size: int,
        doctor_id: int | None = None,
        patient_id: int | None = None,
        status: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> tuple[list[Appointment], int]:
        conditions = []
        if doctor_id is not None:
            conditions.append(Appointment.doctor_id == doctor_id)
        if patient_id is not None:
            conditions.append(Appointment.patient_id == patient_id)
        if status is not None:
            conditions.append(Appointment.status == status)
        if date_from is not None:
            conditions.append(Appointment.start_time >= date_from)
        if date_to is not None:
            conditions.append(Appointment.start_time <= date_to)

        count_stmt = select(func.count()).select_from(Appointment).where(*conditions)
        total = int((await self.db.execute(count_stmt)).scalar_one())

        offset = (page - 1) * size
        items_stmt = (
            select(Appointment)
            .where(*conditions)
            .order_by(Appointment.start_time.asc(), Appointment.id.asc())
            .offset(offset)
            .limit(size)
        )
        items = list((await self.db.execute(items_stmt)).scalars().all())
        return items, total

    async def find_doctor_overlap(
        self,
        doctor_id: int,
        start_time: datetime,
        end_time: datetime,
        exclude_id: int | None = None,
    ) -> Appointment | None:
        return await self._find_overlap(
            Appointment.doctor_id, doctor_id, start_time, end_time, exclude_id
        )

    async def find_patient_overlap(
        self,
        patient_id: int,
        start_time: datetime,
        end_time: datetime,
        exclude_id: int | None = None,
    ) -> Appointment | None:
        return await self._find_overlap(
            Appointment.patient_id, patient_id, start_time, end_time, exclude_id
        )

    async def _find_overlap(
        self,
        entity_col: Any,
        entity_id: int,
        start_time: datetime,
        end_time: datetime,
        exclude_id: int | None = None,
    ) -> Appointment | None:
        conditions = [
            entity_col == entity_id,
            Appointment.status != AppointmentStatus.CANCELLED.value,
            Appointment.start_time < end_time,
            Appointment.end_time > start_time,
        ]
        if exclude_id is not None:
            conditions.append(Appointment.id != exclude_id)
        stmt = select(Appointment).where(*conditions).limit(1)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_doctor_appointments_for_date(
        self,
        doctor_id: int,
        day_start: datetime,
        day_end: datetime,
    ) -> list[Appointment]:
        stmt = (
            select(Appointment)
            .where(
                Appointment.doctor_id == doctor_id,
                Appointment.status != AppointmentStatus.CANCELLED.value,
                Appointment.start_time < day_end,
                Appointment.end_time > day_start,
            )
            .order_by(Appointment.start_time.asc())
        )
        return list((await self.db.execute(stmt)).scalars().all())

    async def create(self, data: dict[str, Any]) -> Appointment:
        appointment = Appointment(**data)
        self.db.add(appointment)
        await self.db.flush()
        await self.db.refresh(appointment)
        return appointment

    async def update(self, appointment: Appointment, data: dict[str, Any]) -> Appointment:
        for key, value in data.items():
            setattr(appointment, key, value)
        await self.db.flush()
        await self.db.refresh(appointment)
        return appointment

    async def delete(self, appointment: Appointment) -> None:
        await self.db.delete(appointment)
        await self.db.flush()
