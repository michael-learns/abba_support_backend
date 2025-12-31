"""
Rate Limiting Middleware for ABBA Support Portal

Implements token bucket rate limiting using Redis.
Gracefully degrades (allows requests) when Redis unavailable.

Features:
- Per-user rate limiting
- Per-endpoint rate limiting
- Rate limit headers in responses
- Fail-open behavior for reliability
"""
from fastapi import HTTPException, Request
from typing import Tuple, Dict, Optional
import logging
import time

from app.utils.redis import get_redis_wrapper
from app.config import settings

logger = logging.getLogger(__name__)


class RateLimiter:
    """
    Token bucket rate limiter using Redis.

    Implements sliding window rate limiting with:
    - Per-user tracking
    - Per-endpoint tracking
    - Configurable limits
    """

    def __init__(
        self,
        requests_per_minute: int = None,
        prefix: str = "ratelimit"
    ):
        """
        Initialize rate limiter.

        Args:
            requests_per_minute: Max requests per minute (default from settings)
            prefix: Redis key prefix
        """
        self.rpm = requests_per_minute or settings.RATE_LIMIT_REQUESTS_PER_MINUTE
        self.prefix = prefix
        self.redis = get_redis_wrapper()
        self.enabled = self.redis.enabled

        if not self.enabled:
            logger.warning("Rate limiting disabled - Redis not available")

    async def check(
        self,
        identifier: str,
        endpoint: str = "default"
    ) -> Tuple[bool, Dict[str, str]]:
        """
        Check if request is allowed under rate limit.

        Args:
            identifier: Unique identifier (user_id, IP, API key)
            endpoint: Endpoint name for per-endpoint limits

        Returns:
            Tuple of (allowed: bool, headers: dict)
        """
        if not self.enabled:
            return True, {}

        try:
            # Build key: ratelimit:{identifier}:{endpoint}
            key = f"{self.prefix}:{identifier}:{endpoint}"
            current_minute = int(time.time() // 60)

            # Increment counter
            count = await self.redis.incr(key)

            # Set expiry on first request in window
            if count == 1:
                await self.redis.expire(key, 60)

            # Calculate headers
            remaining = max(0, self.rpm - count)
            reset_time = (current_minute + 1) * 60

            headers = {
                "X-RateLimit-Limit": str(self.rpm),
                "X-RateLimit-Remaining": str(remaining),
                "X-RateLimit-Reset": str(reset_time)
            }

            if count > self.rpm:
                logger.warning(
                    f"Rate limit exceeded: {identifier} on {endpoint} "
                    f"({count}/{self.rpm} requests)"
                )
                return False, headers

            return True, headers

        except Exception as e:
            logger.error(f"Rate limit check error: {e}")
            # Fail open - allow request if Redis fails
            return True, {}

    async def check_or_raise(
        self,
        identifier: str,
        endpoint: str = "default"
    ) -> Dict[str, str]:
        """
        Check rate limit and raise HTTPException if exceeded.

        Args:
            identifier: Unique identifier
            endpoint: Endpoint name

        Returns:
            Rate limit headers to include in response

        Raises:
            HTTPException: 429 if rate limit exceeded
        """
        allowed, headers = await self.check(identifier, endpoint)

        if not allowed:
            raise HTTPException(
                status_code=429,
                detail={
                    "error": "rate_limit_exceeded",
                    "message": "Too many requests. Please wait before trying again.",
                    "retry_after_seconds": 60
                },
                headers=headers
            )

        return headers

    async def get_usage(
        self,
        identifier: str,
        endpoint: str = "default"
    ) -> Dict[str, int]:
        """
        Get current usage for an identifier.

        Returns:
            Dict with current count and limit
        """
        if not self.enabled:
            return {"count": 0, "limit": self.rpm, "remaining": self.rpm}

        try:
            key = f"{self.prefix}:{identifier}:{endpoint}"
            count_str = await self.redis.get(key)
            count = int(count_str) if count_str else 0

            return {
                "count": count,
                "limit": self.rpm,
                "remaining": max(0, self.rpm - count)
            }
        except Exception as e:
            logger.error(f"Get usage error: {e}")
            return {"count": 0, "limit": self.rpm, "remaining": self.rpm}

    async def reset(self, identifier: str, endpoint: str = "default") -> bool:
        """
        Reset rate limit for an identifier.

        Returns:
            True if reset successful
        """
        if not self.enabled:
            return True

        try:
            key = f"{self.prefix}:{identifier}:{endpoint}"
            await self.redis.delete(key)
            logger.info(f"Rate limit reset for {identifier}:{endpoint}")
            return True
        except Exception as e:
            logger.error(f"Reset rate limit error: {e}")
            return False


def get_identifier_from_request(request: Request) -> str:
    """
    Extract unique identifier from request.

    Priority:
    1. Authenticated user ID
    2. API key
    3. Client IP
    """
    # Check for authenticated user
    if hasattr(request.state, "user") and request.state.user:
        return f"user:{request.state.user.get('id', 'unknown')}"

    # Check for API key in header
    api_key = request.headers.get("X-API-Key")
    if api_key:
        return f"apikey:{api_key[:8]}"  # Use prefix of key

    # Fall back to IP address
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        # Get first IP in chain (original client)
        ip = forwarded.split(",")[0].strip()
    else:
        ip = request.client.host if request.client else "unknown"

    return f"ip:{ip}"


async def rate_limit_dependency(
    request: Request,
    rate_limiter: Optional[RateLimiter] = None
) -> Dict[str, str]:
    """
    FastAPI dependency for rate limiting.

    Usage:
        @app.get("/endpoint")
        async def endpoint(headers: dict = Depends(rate_limit_dependency)):
            # headers contains rate limit info
            pass
    """
    if rate_limiter is None:
        rate_limiter = ai_rate_limiter

    identifier = get_identifier_from_request(request)
    endpoint = request.url.path

    return await rate_limiter.check_or_raise(identifier, endpoint)


# Create default rate limiter instance for AI endpoints
ai_rate_limiter = RateLimiter(
    requests_per_minute=settings.RATE_LIMIT_REQUESTS_PER_MINUTE,
    prefix="ratelimit:ai"
)

# Stricter rate limiter for expensive operations
expensive_rate_limiter = RateLimiter(
    requests_per_minute=10,  # 10 per minute for expensive operations
    prefix="ratelimit:expensive"
)
