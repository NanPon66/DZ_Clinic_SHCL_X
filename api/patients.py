from fastapi import APIRouter, Depends, Path, Query, status

from core.depends import get_current_user, require_roles
from models.users import User, UserRole
from schemas.common import MessageResponse, PaginatedResponse
from schemas.medical_records import MedicalRecordOut
from schemas.patients import PatientCreate, PatientOut, PatientUpdate
from services.medical_records import MedicalRecordService
from services.patients import PatientService

router = APIRouter(prefix="/api/v1/patients", tags=["patients"])


@router.get("", response_model=PaginatedResponse[PatientOut], status_code=status.HTTP_200_OK)
async def list_patients(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    search: str | None = None,
    _current_user: User = Depends(require_roles(UserRole.ADMIN.value, UserRole.DOCTOR.value)),
    service: PatientService = Depends(),
) -> PaginatedResponse[PatientOut]:
    return await service.list_patients(page=page, size=size, search=search)


@router.get("/{patient_id}", response_model=PatientOut, status_code=status.HTTP_200_OK)
async def get_patient(
    patient_id: int = Path(..., ge=1),
    current_user: User = Depends(get_current_user),
    service: PatientService = Depends(),
) -> PatientOut:
    return await service.get_patient(patient_id, current_user)


@router.post("", response_model=PatientOut, status_code=status.HTTP_201_CREATED)
async def create_patient(
    payload: PatientCreate,
    current_user: User = Depends(require_roles(UserRole.ADMIN.value, UserRole.PATIENT.value)),
    service: PatientService = Depends(),
) -> PatientOut:
    return await service.create_patient(payload, current_user)


@router.put("/{patient_id}", response_model=PatientOut, status_code=status.HTTP_200_OK)
async def update_patient(
    payload: PatientUpdate,
    patient_id: int = Path(..., ge=1),
    current_user: User = Depends(require_roles(UserRole.ADMIN.value, UserRole.PATIENT.value)),
    service: PatientService = Depends(),
) -> PatientOut:
    return await service.update_patient(patient_id, payload, current_user)


@router.delete("/{patient_id}", response_model=MessageResponse, status_code=status.HTTP_200_OK)
async def delete_patient(
    patient_id: int = Path(..., ge=1),
    _admin: User = Depends(require_roles(UserRole.ADMIN.value)),
    service: PatientService = Depends(),
) -> MessageResponse:
    await service.delete_patient(patient_id)
    return MessageResponse(message="Пациент успешно удалён")


@router.get(
    "/{patient_id}/medical-records",
    response_model=PaginatedResponse[MedicalRecordOut],
    status_code=status.HTTP_200_OK,
)
async def get_patient_medical_history(
    patient_id: int = Path(..., ge=1),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    service: MedicalRecordService = Depends(),
) -> PaginatedResponse[MedicalRecordOut]:
    return await service.get_patient_history(
        patient_id=patient_id,
        page=page,
        size=size,
        current_user=current_user,
    )
