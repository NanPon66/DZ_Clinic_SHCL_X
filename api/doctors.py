from datetime import date

from fastapi import APIRouter, Depends, Path, Query, status

from core.depends import get_current_user, require_roles
from models.users import User, UserRole
from schemas.appointments import TimeSlotOut
from schemas.common import MessageResponse, PaginatedResponse
from schemas.doctors import DoctorCreate, DoctorOut, DoctorUpdate
from services.appointments import AppointmentService
from services.doctors import DoctorService

router = APIRouter(prefix="/api/v1/doctors", tags=["doctors"])


@router.get("", response_model=PaginatedResponse[DoctorOut], status_code=status.HTTP_200_OK)
async def list_doctors(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    specialization: str | None = None,
    is_active: bool | None = None,
    search: str | None = None,
    _current_user: User = Depends(get_current_user),
    service: DoctorService = Depends(),
) -> PaginatedResponse[DoctorOut]:
    return await service.list_doctors(
        page=page,
        size=size,
        specialization=specialization,
        is_active=is_active,
        search=search,
    )


@router.get("/{doctor_id}", response_model=DoctorOut, status_code=status.HTTP_200_OK)
async def get_doctor(
    doctor_id: int = Path(..., ge=1),
    _current_user: User = Depends(get_current_user),
    service: DoctorService = Depends(),
) -> DoctorOut:
    return await service.get_doctor(doctor_id)


@router.get(
    "/{doctor_id}/slots",
    response_model=list[TimeSlotOut],
    status_code=status.HTTP_200_OK,
)
async def get_doctor_slots(
    doctor_id: int = Path(..., ge=1),
    target_date: date = Query(..., alias="date"),
    _current_user: User = Depends(get_current_user),
    service: AppointmentService = Depends(),
) -> list[TimeSlotOut]:
    return await service.get_available_slots(doctor_id, target_date)


@router.post("", response_model=DoctorOut, status_code=status.HTTP_201_CREATED)
async def create_doctor(
    payload: DoctorCreate,
    _admin: User = Depends(require_roles(UserRole.ADMIN.value)),
    service: DoctorService = Depends(),
) -> DoctorOut:
    return await service.create_doctor(payload)


@router.put("/{doctor_id}", response_model=DoctorOut, status_code=status.HTTP_200_OK)
async def update_doctor(
    payload: DoctorUpdate,
    doctor_id: int = Path(..., ge=1),
    _admin: User = Depends(require_roles(UserRole.ADMIN.value)),
    service: DoctorService = Depends(),
) -> DoctorOut:
    return await service.update_doctor(doctor_id, payload)


@router.delete("/{doctor_id}", response_model=MessageResponse, status_code=status.HTTP_200_OK)
async def delete_doctor(
    doctor_id: int = Path(..., ge=1),
    _admin: User = Depends(require_roles(UserRole.ADMIN.value)),
    service: DoctorService = Depends(),
) -> MessageResponse:
    await service.delete_doctor(doctor_id)
    return MessageResponse(message="Врач успешно удалён")
