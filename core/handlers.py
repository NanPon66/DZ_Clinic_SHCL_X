import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from core.exceptions import AppException
from core.middleware import request_id_ctx
from schemas.common import ErrorDetail, ErrorResponse

logger = logging.getLogger("clinic_api.errors")


def _get_request_id(request: Request) -> str | None:
    return request_id_ctx.get() or getattr(request.state, "request_id", None)


def _error_json_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: Any = None,
    extra_headers: dict[str, str] | None = None,
) -> JSONResponse:
    request_id = _get_request_id(request)
    payload = ErrorResponse(
        success=False,
        error=ErrorDetail(
            code=code,
            message=message,
            details=details,
            request_id=request_id,
        ),
    )
    headers: dict[str, str] = dict(extra_headers) if extra_headers else {}
    if request_id:
        headers["X-Request-ID"] = request_id
    return JSONResponse(
        status_code=status_code,
        content=jsonable_encoder(payload.model_dump()),
        headers=headers or None,
    )


async def _app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    return _error_json_response(
        request=request,
        status_code=exc.status_code,
        code=exc.error_code,
        message=exc.message,
        details=exc.details,
    )


async def _http_exception_handler(
    request: Request,
    exc: HTTPException | StarletteHTTPException,
) -> JSONResponse:
    detail = exc.detail
    message = detail if isinstance(detail, str) else "Ошибка HTTP"
    details = None if isinstance(detail, str) else jsonable_encoder(detail)
    return _error_json_response(
        request=request,
        status_code=exc.status_code,
        code=f"HTTP_{exc.status_code}",
        message=message,
        details=details,
        extra_headers=getattr(exc, "headers", None),
    )


async def _validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    return _error_json_response(
        request=request,
        status_code=422,
        code="VALIDATION_ERROR",
        message="Ошибка валидации запроса",
        details=jsonable_encoder(exc.errors()),
    )


async def _integrity_error_handler(request: Request, exc: IntegrityError) -> JSONResponse:
    logger.warning(
        "integrity_error request_id=%s path=%s",
        _get_request_id(request),
        request.url.path,
    )
    return _error_json_response(
        request=request,
        status_code=409,
        code="DUPLICATE_ENTITY",
        message="Запись уже существует",
        details=None,
    )


async def _unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = _get_request_id(request)
    logger.exception(
        "unhandled_exception request_id=%s path=%s",
        request_id,
        request.url.path,
    )
    return _error_json_response(
        request=request,
        status_code=500,
        code="INTERNAL_SERVER_ERROR",
        message="Внутренняя ошибка сервера",
        details=None,
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppException, _app_exception_handler)
    app.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    app.add_exception_handler(HTTPException, _http_exception_handler)
    app.add_exception_handler(RequestValidationError, _validation_exception_handler)
    app.add_exception_handler(IntegrityError, _integrity_error_handler)
    app.add_exception_handler(Exception, _unhandled_exception_handler)
