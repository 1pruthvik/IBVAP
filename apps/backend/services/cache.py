"""Redis Async Caching, Pub/Sub, and Graceful Fallback."""
import json
import time
import asyncio
from typing import Optional, Any, Dict
from redis import asyncio as aioredis
from apps.backend.core.config import settings
from apps.backend.services.metrics import metrics_collector
from apps.backend.core.logging import get_logger

logger = get_logger(__name__)


class CacheService:
    """Async Redis cache with transparent in-memory and no-op fallback."""

    def __init__(self):
        self._redis: Optional[aioredis.Redis] = None
        self._is_connected = False
        self._logged_failure = False
        self._last_connect_attempt = 0.0
        self._reconnect_cooldown = 60.0  # seconds between reconnect attempts when down
        self._local_cache: Dict[str, Any] = {}
        self._redis_checked = False

    def _is_redis_port_open(self) -> bool:
        """Fast 20ms raw TCP socket pre-check to prevent blocking event loop."""
        try:
            import socket
            from urllib.parse import urlparse
            clean_url = settings.REDIS_URL.replace("redis://", "http://")
            p = urlparse(clean_url)
            host = p.hostname or "127.0.0.1"
            port = p.port or 6379
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(0.02)
            res = sock.connect_ex((host, port))
            sock.close()
            return res == 0
        except Exception:
            return False

    async def get_client(self) -> Optional[aioredis.Redis]:
        if self._redis is not None:
            return self._redis

        now = time.time()
        if now - self._last_connect_attempt < self._reconnect_cooldown:
            return None

        self._last_connect_attempt = now
        # Instant socket check before initializing aioredis
        if not self._is_redis_port_open():
            self._is_connected = False
            if not self._logged_failure:
                logger.info("redis_offline_using_inmemory_cache", url=settings.REDIS_URL)
                self._logged_failure = True
            return None

        try:
            client = aioredis.from_url(
                settings.REDIS_URL,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=0.1,
                socket_timeout=0.1,
            )
            await client.ping()
            self._redis = client
            self._is_connected = True
            self._logged_failure = False
            logger.info("redis_connected_successfully", url=settings.REDIS_URL)
            return self._redis
        except Exception as e:
            self._is_connected = False
            metrics_collector.redis_failures += 1
            if not self._logged_failure:
                logger.warning("redis_unavailable_using_fallback", error=str(e))
                self._logged_failure = True
            self._redis = None
            return None

    async def get(self, key: str) -> Optional[str]:
        try:
            client = await self.get_client()
            if client:
                return await client.get(key)
        except Exception as e:
            metrics_collector.redis_failures += 1
            if not self._logged_failure:
                logger.warning("redis_get_failed", error=str(e), key=key)
                self._logged_failure = True
        return self._local_cache.get(key)

    async def set(self, key: str, value: str, expire_seconds: Optional[int] = None) -> bool:
        ttl = expire_seconds or settings.REDIS_CACHE_TTL_SECONDS
        self._local_cache[key] = value
        try:
            client = await self.get_client()
            if client:
                await client.set(key, value, ex=ttl)
                return True
        except Exception as e:
            metrics_collector.redis_failures += 1
            if not self._logged_failure:
                logger.warning("redis_set_failed", error=str(e), key=key)
                self._logged_failure = True
        return True

    async def publish(self, channel: str, message: str) -> int:
        try:
            client = await self.get_client()
            if client:
                return await client.publish(channel, message)
        except Exception as e:
            metrics_collector.redis_failures += 1
            if not self._logged_failure:
                logger.warning("redis_publish_failed_using_inprocess", error=str(e), channel=channel)
                self._logged_failure = True
        return 0

    async def set_hot_camera_health(self, camera_id: str, health_data: dict) -> None:
        key = f"ibvap:camera_health:{camera_id}"
        await self.set(key, json.dumps(health_data), expire_seconds=300)

    async def get_hot_camera_health(self, camera_id: str) -> Optional[dict]:
        key = f"ibvap:camera_health:{camera_id}"
        val = await self.get(key)
        if val:
            try:
                return json.loads(val)
            except Exception:
                return None
        return None

    async def check_health(self) -> str:
        try:
            client = await self.get_client()
            if client:
                await client.ping()
                return "ok"
            return "degraded"
        except Exception:
            return "down"

    async def close(self):
        if self._redis:
            await self._redis.close()
            self._redis = None


cache_service = CacheService()
