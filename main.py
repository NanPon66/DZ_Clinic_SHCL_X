import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from fastapi import FastAPI

import models  # noqa: F401
from api.appointments import router as appointments_router
from api.auth import router as auth_router
from api.doctors import router as doctors_router
from api.drugs import router as drugs_router
from api.medical_records import router as medical_records_router
from api.patients import router as patients_router
from api.users import router as users_router
from core.config import settings
from core.database import async_session_factory, init_models
from core.depends import get_file_storage
from core.handlers import register_exception_handlers
from core.middleware import RequestLoggingMiddleware, configure_cors, configure_logging
from services.auth import seed_initial_admin

storage_logger = logging.getLogger("clinic_api.storage")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    await init_models()
    await seed_initial_admin(async_session_factory)
    try:
        await get_file_storage().ensure_bucket()
    except Exception as exc:
        storage_logger.warning("storage_bucket_init_failed error=%s", exc)
    redis_client = aioredis.Redis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
        socket_connect_timeout=1.0,
        socket_timeout=1.0,
    )
    app.state.redis = redis_client
    try:
        yield
    finally:
        await redis_client.aclose()


configure_logging()

app = FastAPI(title="Clinic REST API", version="1.0.0", lifespan=lifespan)

register_exception_handlers(app)
app.add_middleware(RequestLoggingMiddleware)
configure_cors(app)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(doctors_router)
app.include_router(patients_router)
app.include_router(appointments_router)
app.include_router(drugs_router)
app.include_router(medical_records_router)


@app.get("/")
async def root() -> dict[str, str]:
    return {"message": "Clinic API is running"}


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
