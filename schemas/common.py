from typing import Any, Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    size: int
    pages: int


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Any = None
    request_id: str | None = None


class ErrorResponse(BaseModel):
    success: bool = False
    error: ErrorDetail


class MessageResponse(BaseModel):
    success: bool = True
    message: str


def strip_string_value(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip()
    return value


def validate_password_byte_length(value: str) -> str:
    if len(value.encode("utf-8")) > 72:
        raise ValueError("Пароль не должен превышать 72 байта")
    return value
