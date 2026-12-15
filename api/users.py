from fastapi import APIRouter, Depends, Path, Query, status

from core.depends import require_roles
from models.users import UserRole
from schemas.common import MessageResponse, PaginatedResponse
from schemas.users import UserCreate, UserOut, UserUpdate
from services.users import UserService

router = APIRouter(
    prefix="/api/v1/users",
    tags=["users"],
    dependencies=[Depends(require_roles(UserRole.ADMIN.value))],
)


@router.get("", response_model=PaginatedResponse[UserOut], status_code=status.HTTP_200_OK)
async def list_users(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    service: UserService = Depends(),
) -> PaginatedResponse[UserOut]:
    return await service.list_users(page=page, size=size)


@router.get("/{user_id}", response_model=UserOut, status_code=status.HTTP_200_OK)
async def get_user(
    user_id: int = Path(..., ge=1),
    service: UserService = Depends(),
) -> UserOut:
    return await service.get_user(user_id)


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreate,
    service: UserService = Depends(),
) -> UserOut:
    return await service.create_user(payload)


@router.put("/{user_id}", response_model=UserOut, status_code=status.HTTP_200_OK)
async def update_user(
    payload: UserUpdate,
    user_id: int = Path(..., ge=1),
    service: UserService = Depends(),
) -> UserOut:
    return await service.update_user(user_id, payload)


@router.delete("/{user_id}", response_model=MessageResponse, status_code=status.HTTP_200_OK)
async def delete_user(
    user_id: int = Path(..., ge=1),
    service: UserService = Depends(),
) -> MessageResponse:
    await service.delete_user(user_id)
    return MessageResponse(message="Пользователь успешно удалён")
