from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from core.depends import get_current_user
from models.users import User
from schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPairOut,
    UserMeOut,
)
from schemas.common import MessageResponse
from services.auth import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/register", response_model=UserMeOut, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    service: AuthService = Depends(),
) -> UserMeOut:
    user = await service.register(payload)
    return UserMeOut.model_validate(user)


@router.post("/login", response_model=TokenPairOut, status_code=status.HTTP_200_OK)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    service: AuthService = Depends(),
) -> TokenPairOut:
    payload = LoginRequest(username=form_data.username, password=form_data.password)
    return await service.login(payload)


@router.post("/refresh", response_model=TokenPairOut, status_code=status.HTTP_200_OK)
async def refresh(
    payload: RefreshRequest,
    service: AuthService = Depends(),
) -> TokenPairOut:
    return await service.refresh(payload)


@router.post("/logout", response_model=MessageResponse, status_code=status.HTTP_200_OK)
async def logout(
    payload: RefreshRequest,
    current_user: User = Depends(get_current_user),
    service: AuthService = Depends(),
) -> MessageResponse:
    await service.logout(payload, current_user)
    return MessageResponse(message="Выход выполнен успешно")


@router.get("/me", response_model=UserMeOut, status_code=status.HTTP_200_OK)
async def me(current_user: User = Depends(get_current_user)) -> UserMeOut:
    return UserMeOut.model_validate(current_user)
