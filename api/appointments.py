from datetime import datetime

from fastapi import APIRouter, Depends, Path, Query, status

from core.depends import get_current_user
from models.appointments import AppointmentStatus
from models.users import User
from schemas.appointments import AppointmentCreate, AppointmentOut, AppointmentUpdate
from schemas.common import MessageResponse, PaginatedResponse
from services.appointments import AppointmentService

router = APIRouter(prefix="/api/v1/appointments", tags=["appointments"])


@router.get("", response_model=PaginatedResponse[AppointmentOut], status_code=status.HTTP_200_OK)
async def list_appointments(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    doctor_id: int | None = Query(default=None, ge=1),
    patient_id: int | None = Query(default=None, ge=1),
    status_filter: AppointmentStatus | None = Query(default=None, alias="status"),
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    current_user: User = Depends(get_current_user),
    service: AppointmentService = Depends(),
) -> PaginatedResponse[AppointmentOut]:
    return await service.list_appointments(
        page=page,
        size=size,
        current_user=current_user,
        doctor_id=doctor_id,
        patient_id=patient_id,
        status=status_filter,
        date_from=date_from,
        date_to=date_to,
    )


@router.get(
    "/{appointment_id}",
    response_model=AppointmentOut,
    status_code=status.HTTP_200_OK,
)
async def get_appointment(
    appointment_id: int = Path(..., ge=1),
    current_user: User = Depends(get_current_user),
    service: AppointmentService = Depends(),
) -> AppointmentOut:
    return await service.get_appointment(appointment_id, current_user)


@router.post("", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
async def create_appointment(
    payload: AppointmentCreate,
    current_user: User = Depends(get_current_user),
    service: AppointmentService = Depends(),
) -> AppointmentOut:
    return await service.create_appointment(payload, current_user)


@router.put(
    "/{appointment_id}",
    response_model=AppointmentOut,
    status_code=status.HTTP_200_OK,
)
async def update_appointment(
    payload: AppointmentUpdate,
    appointment_id: int = Path(..., ge=1),
    current_user: User = Depends(get_current_user),
    service: AppointmentService = Depends(),
) -> AppointmentOut:
    return await service.update_appointment(appointment_id, payload, current_user)


@router.delete(
    "/{appointment_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
)
async def delete_appointment(
    appointment_id: int = Path(..., ge=1),
    current_user: User = Depends(get_current_user),
    service: AppointmentService = Depends(),
) -> MessageResponse:
    await service.delete_appointment(appointment_id, current_user)
    return MessageResponse(message="Запись на приём успешно удалена")
