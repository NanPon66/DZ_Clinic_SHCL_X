from collections.abc import Callable

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer

from adapters.drug_api.base import BaseDrugAdapter
from adapters.drug_api.openfda import OpenFDADrugAdapter
from adapters.file_storage import FileStorageAdapter, S3StorageAdapter
from core.cache import CacheService
from core.exceptions import ForbiddenException, UnauthorizedException
from core.security import decode_token
from models.users import User
from repositories.users import UserRepository

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_cache_service(request: Request) -> CacheService:
    redis_client = getattr(request.app.state, "redis", None)
    return CacheService(redis_client)


def get_drug_adapter() -> BaseDrugAdapter:
    return OpenFDADrugAdapter()


def get_file_storage() -> FileStorageAdapter:
    return S3StorageAdapter()


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    user_repo: UserRepository = Depends(),
) -> User:
    payload = decode_token(token, expected_type="access")
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise UnauthorizedException("Некорректный субъект токена") from exc

    user = await user_repo.get_by_id(user_id)
    if user is None or not user.is_active:
        raise UnauthorizedException("Пользователь не найден или неактивен")
    return user


def require_roles(*roles: str) -> Callable:
    async def _role_guard(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise ForbiddenException("Недостаточно прав для выполнения операции")
        return current_user

    return _role_guard
