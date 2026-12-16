from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import Depends

from core.cache import CacheService
from core.depends import get_cache_service
from core.exceptions import (
    AppointmentNotFoundException,
    DoctorInactiveException,
    DoctorNotFoundException,
    ForbiddenException,
    InvalidAppointmentStateException,
    PatientNotFoundException,
    PatientScheduleConflictException,
    ScheduleConflictException,
    ScheduleOutOfHoursException,
    ValidationException,
)
from models.appointments import Appointment, AppointmentStatus
from models.doctors import Doctor
from models.patients import Patient
from models.users import User, UserRole
from repositories.appointments import AppointmentRepository
from repositories.doctors import DoctorRepository
from repositories.patients import PatientRepository
from schemas.appointments import (
    AppointmentCreate,
    AppointmentOut,
    AppointmentUpdate,
    TimeSlotOut,
    _normalize_utc,
)
from schemas.common import PaginatedResponse

APPOINTMENTS_CACHE_NAMESPACE = "appointments"
DOCTORS_CACHE_NAMESPACE = "doctors"
SLOTS_CACHE_TTL_SECONDS = 60


class AppointmentService:
    def __init__(
        self,
        appointment_repo: AppointmentRepository = Depends(),
        doctor_repo: DoctorRepository = Depends(),
        patient_repo: PatientRepository = Depends(),
        cache: CacheService = Depends(get_cache_service),
    ) -> None:
        self.appointment_repo = appointment_repo
        self.doctor_repo = doctor_repo
        self.patient_repo = patient_repo
        self.cache = cache

    async def list_appointments(
        self,
        page: int,
        size: int,
        current_user: User,
        doctor_id: int | None = None,
        patient_id: int | None = None,
        status: AppointmentStatus | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> PaginatedResponse[AppointmentOut]:
        effective_patient_id = patient_id
        if current_user.role == UserRole.PATIENT.value:
            own_patient = await self.patient_repo.get_by_user_id(current_user.id)
            if own_patient is None:
                return PaginatedResponse[AppointmentOut](
                    items=[],
                    total=0,
                    page=page,
                    size=size,
                    pages=0,
                )
            effective_patient_id = own_patient.id

        items, total = await self.appointment_repo.list_paginated(
            page=page,
            size=size,
            doctor_id=doctor_id,
            patient_id=effective_patient_id,
            status=status.value if status is not None else None,
            date_from=_normalize_utc(date_from),
            date_to=_normalize_utc(date_to),
        )
        pages = (total + size - 1) // size if total > 0 else 0
        return PaginatedResponse[AppointmentOut](
            items=[AppointmentOut.model_validate(item) for item in items],
            total=total,
            page=page,
            size=size,
            pages=pages,
        )

    async def get_appointment(
        self,
        appointment_id: int,
        current_user: User,
    ) -> AppointmentOut:
        appointment = await self._get_appointment_or_404(appointment_id)
        if current_user.role == UserRole.PATIENT.value:
            own_patient = await self._get_own_patient_or_403(current_user.id)
            if appointment.patient_id != own_patient.id:
                raise ForbiddenException("Нельзя просматривать запись другого пациента")
        return AppointmentOut.model_validate(appointment)

    async def create_appointment(
        self,
        data: AppointmentCreate,
        current_user: User,
    ) -> AppointmentOut:
        patient_id = await self._resolve_create_patient_id(data, current_user)
        doctor = await self._get_active_doctor(data.doctor_id)

        patient = await self.patient_repo.get_by_id(patient_id)
        if patient is None:
            raise PatientNotFoundException(f"Пациент {patient_id} не найден")

        start_time = data.start_time
        end_time = data.end_time or (
            start_time + timedelta(minutes=doctor.slot_duration_minutes)
        )

        if start_time <= datetime.now(timezone.utc):
            raise ValidationException("Время начала приёма должно быть в будущем")

        self._validate_working_hours(doctor, start_time, end_time)
        await self._validate_no_overlaps(doctor.id, patient.id, start_time, end_time)

        appointment = await self.appointment_repo.create(
            {
                "doctor_id": doctor.id,
                "patient_id": patient.id,
                "start_time": start_time,
                "end_time": end_time,
                "status": AppointmentStatus.SCHEDULED.value,
                "reason": data.reason,
            }
        )
        await self.cache.bump_version(APPOINTMENTS_CACHE_NAMESPACE)
        return AppointmentOut.model_validate(appointment)

    async def update_appointment(
        self,
        appointment_id: int,
        data: AppointmentUpdate,
        current_user: User,
    ) -> AppointmentOut:
        appointment = await self._get_appointment_or_404(appointment_id)
        payload = data.model_dump(exclude_unset=True)

        self._enforce_update_permissions(appointment, payload, current_user)
        if current_user.role == UserRole.PATIENT.value:
            own_patient = await self._get_own_patient_or_403(current_user.id)
            if appointment.patient_id != own_patient.id:
                raise ForbiddenException("Нельзя изменять запись другого пациента")

        if appointment.status == AppointmentStatus.COMPLETED.value:
            raise InvalidAppointmentStateException(
                "Нельзя изменять завершённую запись на приём"
            )

        target_doctor_id = (
            payload["doctor_id"]
            if payload.get("doctor_id") is not None
            else appointment.doctor_id
        )
        start_provided = payload.get("start_time") is not None
        end_provided = payload.get("end_time") is not None
        target_start = payload["start_time"] if start_provided else appointment.start_time

        update_data: dict[str, Any] = {}
        if payload.get("doctor_id") is not None:
            update_data["doctor_id"] = target_doctor_id
        if start_provided:
            update_data["start_time"] = target_start

        if start_provided and not end_provided:
            target_doctor = await self._get_active_doctor(target_doctor_id)
            target_end = target_start + timedelta(minutes=target_doctor.slot_duration_minutes)
            update_data["end_time"] = target_end
        elif end_provided:
            target_end = payload["end_time"]
            update_data["end_time"] = target_end
        else:
            target_end = appointment.end_time

        if target_end <= target_start:
            raise ValidationException("Время окончания приёма должно быть позже времени начала")

        if payload.get("status") is not None:
            raw_status = payload["status"]
            target_status = (
                raw_status.value if isinstance(raw_status, AppointmentStatus) else raw_status
            )
            update_data["status"] = target_status
        else:
            target_status = appointment.status

        if "reason" in payload:
            update_data["reason"] = payload["reason"]

        reactivating = (
            appointment.status == AppointmentStatus.CANCELLED.value
            and target_status == AppointmentStatus.SCHEDULED.value
        )
        schedule_changed = (
            target_doctor_id != appointment.doctor_id
            or start_provided
            or end_provided
            or reactivating
        )
        if schedule_changed and target_status != AppointmentStatus.CANCELLED.value:
            if (start_provided or reactivating) and target_start <= datetime.now(timezone.utc):
                raise ValidationException("Время начала приёма должно быть в будущем")
            target_doctor = await self._get_active_doctor(target_doctor_id)
            self._validate_working_hours(target_doctor, target_start, target_end)
            await self._validate_no_overlaps(
                doctor_id=target_doctor_id,
                patient_id=appointment.patient_id,
                start_time=target_start,
                end_time=target_end,
                exclude_id=appointment.id,
            )

        if update_data:
            appointment = await self.appointment_repo.update(appointment, update_data)
            await self.cache.bump_version(APPOINTMENTS_CACHE_NAMESPACE)

        return AppointmentOut.model_validate(appointment)

    async def delete_appointment(self, appointment_id: int, current_user: User) -> None:
        if current_user.role == UserRole.DOCTOR.value:
            raise ForbiddenException("Врачи не могут удалять записи на приём")

        appointment = await self._get_appointment_or_404(appointment_id)
        if current_user.role == UserRole.PATIENT.value:
            own_patient = await self._get_own_patient_or_403(current_user.id)
            if appointment.patient_id != own_patient.id:
                raise ForbiddenException("Нельзя удалять запись другого пациента")
            if appointment.status == AppointmentStatus.COMPLETED.value:
                raise InvalidAppointmentStateException("Нельзя удалять завершённую запись на приём")

        await self.appointment_repo.delete(appointment)
        await self.cache.bump_version(APPOINTMENTS_CACHE_NAMESPACE)

    async def get_available_slots(
        self,
        doctor_id: int,
        target_date: date,
    ) -> list[TimeSlotOut]:
        doc_ver = await self.cache.get_version(DOCTORS_CACHE_NAMESPACE)
        app_ver = await self.cache.get_version(APPOINTMENTS_CACHE_NAMESPACE)
        cache_key = f"slots:dv{doc_ver}:av{app_ver}:doctor:{doctor_id}:{target_date.isoformat()}"

        cached = await self.cache.get_json(cache_key)
        if cached is not None:
            return [TimeSlotOut.model_validate(item) for item in cached]

        doctor = await self.doctor_repo.get_by_id(doctor_id)
        if doctor is None:
            raise DoctorNotFoundException(f"Врач {doctor_id} не найден")

        if not doctor.is_active:
            await self.cache.set_json(cache_key, [], ttl_seconds=SLOTS_CACHE_TTL_SECONDS)
            return []

        work_start_dt = datetime.combine(
            target_date, doctor.work_start_time, tzinfo=timezone.utc
        )
        work_end_dt = datetime.combine(
            target_date, doctor.work_end_time, tzinfo=timezone.utc
        )
        active_appts = await self.appointment_repo.get_doctor_appointments_for_date(
            doctor_id=doctor_id,
            day_start=work_start_dt,
            day_end=work_end_dt,
        )

        step = timedelta(minutes=doctor.slot_duration_minutes)
        slots: list[TimeSlotOut] = []
        cursor = work_start_dt
        while cursor + step <= work_end_dt:
            slot_end = cursor + step
            is_available = not any(
                appt.start_time < slot_end and appt.end_time > cursor
                for appt in active_appts
            )
            slots.append(
                TimeSlotOut(
                    start_time=cursor,
                    end_time=slot_end,
                    is_available=is_available,
                )
            )
            cursor = slot_end

        await self.cache.set_json(
            cache_key,
            [slot.model_dump(mode="json") for slot in slots],
            ttl_seconds=SLOTS_CACHE_TTL_SECONDS,
        )
        return slots

    async def _get_appointment_or_404(self, appointment_id: int) -> Appointment:
        appointment = await self.appointment_repo.get_by_id(appointment_id)
        if appointment is None:
            raise AppointmentNotFoundException(f"Запись на приём {appointment_id} не найдена")
        return appointment

    async def _get_own_patient_or_403(self, user_id: int) -> Patient:
        patient = await self.patient_repo.get_by_user_id(user_id)
        if patient is None:
            raise ForbiddenException("К текущему пользователю не привязан профиль пациента")
        return patient

    async def _get_active_doctor(self, doctor_id: int) -> Doctor:
        doctor = await self.doctor_repo.get_by_id(doctor_id)
        if doctor is None:
            raise DoctorNotFoundException(f"Врач {doctor_id} не найден")
        if not doctor.is_active:
            raise DoctorInactiveException(f"Врач {doctor_id} неактивен")
        return doctor

    async def _resolve_create_patient_id(
        self,
        data: AppointmentCreate,
        current_user: User,
    ) -> int:
        if current_user.role == UserRole.PATIENT.value:
            own_patient = await self.patient_repo.get_by_user_id(current_user.id)
            if own_patient is None:
                raise PatientNotFoundException("Профиль пациента для текущего пользователя не найден")
            if data.patient_id is not None and data.patient_id != own_patient.id:
                raise ForbiddenException("Нельзя создать запись для другого пациента")
            return own_patient.id

        if data.patient_id is None:
            raise ValidationException("Необходимо указать patient_id")
        return data.patient_id

    @staticmethod
    def _enforce_update_permissions(
        appointment: Appointment,
        payload: dict[str, Any],
        current_user: User,
    ) -> None:
        if current_user.role != UserRole.PATIENT.value:
            return
        if any(
            payload.get(field) is not None
            for field in ("doctor_id", "start_time", "end_time")
        ):
            raise ForbiddenException("Пациенты не могут переносить записи на приём")
        if payload.get("status") is not None:
            raw_status = payload["status"]
            status_val = (
                raw_status.value if isinstance(raw_status, AppointmentStatus) else raw_status
            )
            if status_val != AppointmentStatus.CANCELLED.value:
                raise ForbiddenException("Пациенты могут только отменять записи на приём")

    @staticmethod
    def _validate_working_hours(
        doctor: Doctor,
        start_time: datetime,
        end_time: datetime,
    ) -> None:
        if start_time.date() != end_time.date():
            raise ScheduleOutOfHoursException(
                "Приём не может выходить за пределы одного дня"
            )
        start_tod = start_time.time().replace(tzinfo=None)
        end_tod = end_time.time().replace(tzinfo=None)
        if start_tod < doctor.work_start_time or end_tod > doctor.work_end_time:
            raise ScheduleOutOfHoursException(
                "Время приёма выходит за пределы рабочего графика врача"
            )

    async def _validate_no_overlaps(
        self,
        doctor_id: int,
        patient_id: int,
        start_time: datetime,
        end_time: datetime,
        exclude_id: int | None = None,
    ) -> None:
        doc_overlap = await self.appointment_repo.find_doctor_overlap(
            doctor_id=doctor_id,
            start_time=start_time,
            end_time=end_time,
            exclude_id=exclude_id,
        )
        if doc_overlap is not None:
            raise ScheduleConflictException("У врача уже есть запись на это время")

        pat_overlap = await self.appointment_repo.find_patient_overlap(
            patient_id=patient_id,
            start_time=start_time,
            end_time=end_time,
            exclude_id=exclude_id,
        )
        if pat_overlap is not None:
            raise PatientScheduleConflictException(
                "У пациента уже есть запись на это время"
            )
