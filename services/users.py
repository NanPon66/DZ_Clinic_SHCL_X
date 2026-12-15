from typing import Any

from fastapi import Depends

from core.exceptions import DuplicateEntityException, UserNotFoundException
from core.security import hash_password
from models.users import User
from repositories.users import UserRepository
from schemas.common import PaginatedResponse
from schemas.users import UserCreate, UserOut, UserUpdate


class UserService:
    def __init__(self, user_repo: UserRepository = Depends()) -> None:
        self.user_repo = user_repo

    async def list_users(self, page: int, size: int) -> PaginatedResponse[UserOut]:
        items, total = await self.user_repo.list_paginated(page, size)
        pages = (total + size - 1) // size if total > 0 else 0
        return PaginatedResponse[UserOut](
            items=[UserOut.model_validate(user) for user in items],
            total=total,
            page=page,
            size=size,
            pages=pages,
        )

    async def get_user(self, user_id: int) -> UserOut:
        user = await self._get_user_or_404(user_id)
        return UserOut.model_validate(user)

    async def create_user(self, data: UserCreate) -> UserOut:
        await self._ensure_unique_fields(username=data.username, email=data.email)
        user = await self.user_repo.create(
            username=data.username,
            email=data.email,
            hashed_password=await hash_password(data.password),
            role=data.role.value,
        )
        return UserOut.model_validate(user)

    async def update_user(self, user_id: int, data: UserUpdate) -> UserOut:
        user = await self._get_user_or_404(user_id)
        update_data: dict[str, Any] = {}

        new_username = data.username if data.username is not None and data.username != user.username else None
        new_email = data.email if data.email is not None and data.email != user.email else None
        await self._ensure_unique_fields(username=new_username, email=new_email)

        if new_username is not None:
            update_data["username"] = new_username
        if new_email is not None:
            update_data["email"] = new_email
        if data.password is not None:
            update_data["hashed_password"] = await hash_password(data.password)
        if data.role is not None:
            update_data["role"] = data.role.value
        if data.is_active is not None:
            update_data["is_active"] = data.is_active

        if update_data:
            user = await self.user_repo.update(user, update_data)

        return UserOut.model_validate(user)

    async def delete_user(self, user_id: int) -> None:
        user = await self._get_user_or_404(user_id)
        await self.user_repo.delete(user)

    async def _get_user_or_404(self, user_id: int) -> User:
        user = await self.user_repo.get_by_id(user_id)
        if user is None:
            raise UserNotFoundException(f"Пользователь {user_id} не найден")
        return user

    async def _ensure_unique_fields(
        self,
        username: str | None = None,
        email: str | None = None,
    ) -> None:
        if username is not None and await self.user_repo.get_by_username(username) is not None:
            raise DuplicateEntityException("Пользователь с таким логином уже зарегистрирован")
        if email is not None and await self.user_repo.get_by_email(email) is not None:
            raise DuplicateEntityException("Пользователь с таким email уже зарегистрирован")
