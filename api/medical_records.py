from io import BytesIO

from fastapi import APIRouter, Depends, File, Path, Query, UploadFile, status
from fastapi.responses import StreamingResponse

from core.depends import get_current_user, require_roles
from models.users import User, UserRole
from schemas.common import MessageResponse, PaginatedResponse
from schemas.medical_records import (
    MedicalRecordCreate,
    MedicalRecordOut,
    MedicalRecordUpdate,
)
from services.medical_records import MedicalRecordService

router = APIRouter(prefix="/api/v1/medical-records", tags=["medical-records"])


@router.get(
    "",
    response_model=PaginatedResponse[MedicalRecordOut],
    status_code=status.HTTP_200_OK,
)
async def list_medical_records(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    patient_id: int | None = Query(default=None, ge=1),
    doctor_id: int | None = Query(default=None, ge=1),
    diagnosis: str | None = None,
    current_user: User = Depends(get_current_user),
    service: MedicalRecordService = Depends(),
) -> PaginatedResponse[MedicalRecordOut]:
    return await service.list_records(
        page=page,
        size=size,
        current_user=current_user,
        patient_id=patient_id,
        doctor_id=doctor_id,
        diagnosis=diagnosis,
    )


@router.get(
    "/{record_id}",
    response_model=MedicalRecordOut,
    status_code=status.HTTP_200_OK,
)
async def get_medical_record(
    record_id: int = Path(..., ge=1),
    current_user: User = Depends(get_current_user),
    service: MedicalRecordService = Depends(),
) -> MedicalRecordOut:
    return await service.get_record(record_id, current_user)


@router.post(
    "",
    response_model=MedicalRecordOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_medical_record(
    payload: MedicalRecordCreate,
    current_user: User = Depends(require_roles(UserRole.ADMIN.value, UserRole.DOCTOR.value)),
    service: MedicalRecordService = Depends(),
) -> MedicalRecordOut:
    return await service.create_record(payload, current_user)


@router.put(
    "/{record_id}",
    response_model=MedicalRecordOut,
    status_code=status.HTTP_200_OK,
)
async def update_medical_record(
    payload: MedicalRecordUpdate,
    record_id: int = Path(..., ge=1),
    current_user: User = Depends(require_roles(UserRole.ADMIN.value, UserRole.DOCTOR.value)),
    service: MedicalRecordService = Depends(),
) -> MedicalRecordOut:
    return await service.update_record(record_id, payload, current_user)


@router.delete(
    "/{record_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
)
async def delete_medical_record(
    record_id: int = Path(..., ge=1),
    _admin: User = Depends(require_roles(UserRole.ADMIN.value)),
    service: MedicalRecordService = Depends(),
) -> MessageResponse:
    await service.delete_record(record_id)
    return MessageResponse(message="Медицинская запись успешно удалена")


@router.post(
    "/{record_id}/lab-result",
    response_model=MedicalRecordOut,
    status_code=status.HTTP_200_OK,
)
async def upload_lab_result(
    record_id: int = Path(..., ge=1),
    file: UploadFile = File(...),
    _current_user: User = Depends(require_roles(UserRole.ADMIN.value, UserRole.DOCTOR.value)),
    service: MedicalRecordService = Depends(),
) -> MedicalRecordOut:
    return await service.upload_lab_result(record_id, file)


@router.get("/{record_id}/lab-result", status_code=status.HTTP_200_OK)
async def download_lab_result(
    record_id: int = Path(..., ge=1),
    current_user: User = Depends(get_current_user),
    service: MedicalRecordService = Depends(),
) -> StreamingResponse:
    data, filename = await service.download_lab_result(record_id, current_user)
    safe_name = filename.replace('"', "")
    return StreamingResponse(
        BytesIO(data),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
    )
