import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from core.cache import CacheService
from core.config import settings
from core.depends import get_cache_service
from core.exceptions import DuplicateEntityException, UnauthorizedException
from core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from models.users import User, UserRole
from repositories.users import UserRepository
from schemas.auth import LoginRequest, RefreshRequest, RegisterRequest, TokenPairOut

logger = logging.getLogger("clinic_api.auth")


def _issue_token_pair(user: User) -> TokenPairOut:
    return TokenPairOut(
        access_token=create_access_token(user.id, user.username, user.role),
        refresh_token=create_refresh_token(user.id, user.username, user.role),
    )


def _remaining_ttl_seconds(payload: dict[str, Any]) -> int:
    exp = payload.get("exp")
    if isinstance(exp, (int, float)):
        return max(1, int(exp - datetime.now(timezone.utc).timestamp()))
    return settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400


class AuthService:
    def __init__(
        self,
        user_repo: UserRepository = Depends(),
        cache: CacheService = Depends(get_cache_service),
    ) -> None:
        self.user_repo = user_repo
        self.cache = cache

    async def register(self, data: RegisterRequest) -> User:
        if await self.user_repo.get_by_username(data.username) is not None:
            raise DuplicateEntityException("Пользователь с таким логином уже зарегистрирован")
        if await self.user_repo.get_by_email(data.email) is not None:
            raise DuplicateEntityException("Пользователь с таким email уже зарегистрирован")

        return await self.user_repo.create(
            username=data.username,
            email=data.email,
            hashed_password=await hash_password(data.password),
            role=UserRole.PATIENT.value,
        )

    async def login(self, data: LoginRequest) -> TokenPairOut:
        user = await self.user_repo.get_by_username(data.username)
        if user is None or not await verify_password(data.password, user.hashed_password):
            raise UnauthorizedException("Неверный логин или пароль")
        if not user.is_active:
            raise UnauthorizedException("Учётная запись пользователя неактивна")

        return _issue_token_pair(user)

    async def refresh(self, data: RefreshRequest) -> TokenPairOut:
        payload = decode_token(data.refresh_token, expected_type="refresh")
        jti = str(payload["jti"])
        if await self.cache.is_revoked(jti):
            raise UnauthorizedException("Refresh-токен был отозван")

        try:
            user_id = int(payload["sub"])
        except (TypeError, ValueError) as exc:
            raise UnauthorizedException("Некорректный субъект токена") from exc

        user = await self.user_repo.get_by_id(user_id)
        if user is None or not user.is_active:
            raise UnauthorizedException("Пользователь не найден или неактивен")

        await self.cache.revoke_jti(jti, _remaining_ttl_seconds(payload))
        return _issue_token_pair(user)

    async def logout(self, data: RefreshRequest, current_user: User) -> None:
        payload = decode_token(data.refresh_token, expected_type="refresh")
        if payload.get("sub") != str(current_user.id):
            raise UnauthorizedException("Refresh-токен не принадлежит текущему пользователю")
        jti = str(payload["jti"])
        await self.cache.revoke_jti(jti, _remaining_ttl_seconds(payload))


async def seed_initial_admin(session_factory: async_sessionmaker[AsyncSession]) -> None:
    username = settings.INITIAL_ADMIN_USERNAME
    email = settings.INITIAL_ADMIN_EMAIL
    password = settings.INITIAL_ADMIN_PASSWORD
    if not (username and email and password):
        return

    async with session_factory() as session:
        repo = UserRepository(session)
        if await repo.get_by_username(username) is not None:
            return
        if await repo.get_by_email(email) is not None:
            return

        await repo.create(
            username=username,
            email=email,
            hashed_password=await hash_password(password),
            role=UserRole.ADMIN.value,
        )
        await session.commit()
        logger.info("Seeded initial admin user username=%s", username)
