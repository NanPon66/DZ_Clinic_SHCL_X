import json
import logging
from typing import Any

import redis.asyncio as redis
from redis.exceptions import RedisError

logger = logging.getLogger("clinic_api.cache")


class CacheService:
    def __init__(self, redis_client: redis.Redis | None) -> None:
        self._redis = redis_client

    async def get_json(self, key: str) -> Any | None:
        if self._redis is None:
            return None
        try:
            raw = await self._redis.get(key)
            if raw is None:
                return None
            return json.loads(raw)
        except (RedisError, OSError, ValueError, TypeError) as exc:
            logger.warning("Redis get_json failed for key=%s: %s", key, exc)
            return None

    async def set_json(self, key: str, value: Any, ttl_seconds: int = 60) -> bool:
        if self._redis is None:
            return False
        try:
            await self._redis.set(key, json.dumps(value, default=str), ex=ttl_seconds)
            return True
        except (RedisError, OSError, ValueError, TypeError) as exc:
            logger.warning("Redis set_json failed for key=%s: %s", key, exc)
            return False

    async def get_version(self, namespace: str) -> int:
        if self._redis is None:
            return 1
        key = f"cache_ver:{namespace}"
        try:
            raw = await self._redis.get(key)
            return int(raw) if raw is not None else 1
        except (RedisError, OSError, ValueError, TypeError) as exc:
            logger.warning("Redis get_version failed for namespace=%s: %s", namespace, exc)
            return 1

    async def bump_version(self, namespace: str) -> int:
        if self._redis is None:
            return 1
        key = f"cache_ver:{namespace}"
        try:
            # Seed initial version=1 before incrementing so first bump moves 1 -> 2.
            await self._redis.set(key, 1, nx=True)
            return int(await self._redis.incr(key))
        except (RedisError, OSError, ValueError, TypeError) as exc:
            logger.warning("Redis bump_version failed for namespace=%s: %s", namespace, exc)
            return 1

    async def revoke_jti(self, jti: str, ttl_seconds: int) -> bool:
        if self._redis is None:
            return False
        if ttl_seconds <= 0:
            return True
        key = f"revoked_jti:{jti}"
        try:
            await self._redis.set(key, "1", ex=ttl_seconds)
            return True
        except (RedisError, OSError) as exc:
            logger.warning("Redis revoke_jti failed for jti=%s: %s", jti, exc)
            return False

    async def is_revoked(self, jti: str) -> bool:
        if self._redis is None:
            return False
        key = f"revoked_jti:{jti}"
        try:
            return bool(await self._redis.exists(key))
        except (RedisError, OSError) as exc:
            logger.warning("Redis is_revoked failed for jti=%s: %s", jti, exc)
            return False
