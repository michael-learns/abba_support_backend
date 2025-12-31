"""
Redis Client Utility for ABBA Support Portal

Uses Upstash Redis for serverless Redis with:
- Response caching
- Rate limiting
- Session management

Designed to gracefully degrade when Redis is unavailable.
"""
from typing import Optional
import logging

from app.config import settings

logger = logging.getLogger(__name__)

# Singleton instance
_redis_client = None


def get_redis():
    """
    Get or create Upstash Redis client singleton.

    Returns None if Redis is not configured, allowing
    the application to run without caching.
    """
    global _redis_client

    if _redis_client is not None:
        return _redis_client

    # Check if Redis is configured
    if not settings.UPSTASH_REDIS_URL or not settings.UPSTASH_REDIS_TOKEN:
        logger.warning("Redis not configured - caching and rate limiting disabled")
        return None

    try:
        from upstash_redis import Redis

        _redis_client = Redis(
            url=settings.UPSTASH_REDIS_URL,
            token=settings.UPSTASH_REDIS_TOKEN
        )
        logger.info("Upstash Redis client initialized successfully")
        return _redis_client

    except ImportError:
        logger.error("upstash-redis package not installed. Run: pip install upstash-redis")
        return None
    except Exception as e:
        logger.error(f"Failed to initialize Redis client: {e}")
        return None


async def redis_health_check() -> bool:
    """
    Check if Redis is available and responding.

    Returns:
        True if Redis is healthy, False otherwise
    """
    try:
        client = get_redis()
        if client is None:
            return False

        # Upstash Redis client's ping is synchronous
        result = client.ping()
        return result == "PONG"

    except Exception as e:
        logger.error(f"Redis health check failed: {e}")
        return False


def reset_redis_client():
    """
    Reset the Redis client singleton.
    Useful for testing or reconnection.
    """
    global _redis_client
    _redis_client = None
    logger.info("Redis client reset")


class RedisWrapper:
    """
    Wrapper class providing async-compatible interface for Upstash Redis.

    Upstash Redis operations are actually synchronous HTTP calls,
    but this wrapper provides an async interface for consistency
    with the rest of the async codebase.
    """

    def __init__(self):
        self._client = get_redis()

    @property
    def enabled(self) -> bool:
        """Check if Redis is available."""
        return self._client is not None

    async def get(self, key: str) -> Optional[str]:
        """Get a value from Redis."""
        if not self.enabled:
            return None
        try:
            return self._client.get(key)
        except Exception as e:
            logger.error(f"Redis GET error for key {key}: {e}")
            return None

    async def set(self, key: str, value: str, ex: int = None) -> bool:
        """Set a value in Redis with optional expiry (seconds)."""
        if not self.enabled:
            return False
        try:
            if ex:
                self._client.setex(key, ex, value)
            else:
                self._client.set(key, value)
            return True
        except Exception as e:
            logger.error(f"Redis SET error for key {key}: {e}")
            return False

    async def setex(self, key: str, seconds: int, value: str) -> bool:
        """Set a value with expiry."""
        return await self.set(key, value, ex=seconds)

    async def delete(self, *keys: str) -> int:
        """Delete one or more keys."""
        if not self.enabled:
            return 0
        try:
            return self._client.delete(*keys)
        except Exception as e:
            logger.error(f"Redis DELETE error: {e}")
            return 0

    async def incr(self, key: str) -> int:
        """Increment a key and return new value."""
        if not self.enabled:
            return 0
        try:
            return self._client.incr(key)
        except Exception as e:
            logger.error(f"Redis INCR error for key {key}: {e}")
            return 0

    async def expire(self, key: str, seconds: int) -> bool:
        """Set expiry on a key."""
        if not self.enabled:
            return False
        try:
            return self._client.expire(key, seconds)
        except Exception as e:
            logger.error(f"Redis EXPIRE error for key {key}: {e}")
            return False

    async def keys(self, pattern: str) -> list:
        """Get keys matching pattern."""
        if not self.enabled:
            return []
        try:
            return self._client.keys(pattern)
        except Exception as e:
            logger.error(f"Redis KEYS error for pattern {pattern}: {e}")
            return []

    async def hgetall(self, key: str) -> dict:
        """Get all fields in a hash."""
        if not self.enabled:
            return {}
        try:
            return self._client.hgetall(key) or {}
        except Exception as e:
            logger.error(f"Redis HGETALL error for key {key}: {e}")
            return {}

    async def hincrby(self, key: str, field: str, amount: int = 1) -> int:
        """Increment a hash field."""
        if not self.enabled:
            return 0
        try:
            return self._client.hincrby(key, field, amount)
        except Exception as e:
            logger.error(f"Redis HINCRBY error for key {key}.{field}: {e}")
            return 0

    async def ping(self) -> bool:
        """Ping the Redis server."""
        if not self.enabled:
            return False
        try:
            return self._client.ping() == "PONG"
        except Exception as e:
            logger.error(f"Redis PING error: {e}")
            return False


# Create a singleton wrapper instance
_redis_wrapper: Optional[RedisWrapper] = None


def get_redis_wrapper() -> RedisWrapper:
    """Get the Redis wrapper singleton."""
    global _redis_wrapper
    if _redis_wrapper is None:
        _redis_wrapper = RedisWrapper()
    return _redis_wrapper
