from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from fastapi import FastAPI

from core.config import settings
from core.database import init_models
from core.handlers import register_exception_handlers
from core.middleware import RequestLoggingMiddleware, configure_cors


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    await init_models()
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


app = FastAPI(title="Clinic REST API", version="1.0.0", lifespan=lifespan)

register_exception_handlers(app)
app.add_middleware(RequestLoggingMiddleware)
configure_cors(app)


@app.get("/")
async def root() -> dict[str, str]:
    return {"message": "Clinic API is running"}


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
