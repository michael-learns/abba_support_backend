"""
Comprehensive unit tests for Phase 2 scalability components:
1. Redis client utility (app/utils/redis.py)
2. AI Response Cache service (app/services/cache.py)
3. Rate limiting middleware (app/middleware/rate_limit.py)

Tests cover:
- Success and failure scenarios
- Graceful degradation when Redis is unavailable
- Mock Redis client to avoid actual Redis calls
- Both sync and async operations

Run with:
    pytest scripts/tests/test_cache_and_ratelimit.py -v
    pytest scripts/tests/test_cache_and_ratelimit.py -v -s  # with output
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from fastapi import HTTPException, Request
import json
import time
import sys
from datetime import datetime


# ============================================================================
# REDIS CLIENT UTILITY TESTS (app/utils/redis.py)
# ============================================================================


class TestRedisClient:
    """Test suite for Redis client utility functions and RedisWrapper class."""

    def test_get_redis_returns_none_when_not_configured(self):
        """Test that get_redis returns None when credentials are missing."""
        from app.utils.redis import get_redis, reset_redis_client

        # Reset to ensure clean state
        reset_redis_client()

        with patch("app.utils.redis.settings") as mock_settings:
            mock_settings.UPSTASH_REDIS_URL = None
            mock_settings.UPSTASH_REDIS_TOKEN = None

            result = get_redis()

            assert result is None

    def test_get_redis_returns_client_when_configured(self):
        """Test that get_redis returns client when properly configured."""
        from app.utils.redis import get_redis, reset_redis_client

        reset_redis_client()

        with patch("app.utils.redis.settings") as mock_settings:
            mock_settings.UPSTASH_REDIS_URL = "https://test-redis.upstash.io"
            mock_settings.UPSTASH_REDIS_TOKEN = "test-token"

            # Create a mock Redis module and class
            mock_redis_module = Mock()
            mock_redis_class = Mock()
            mock_client = Mock()
            mock_redis_class.return_value = mock_client
            mock_redis_module.Redis = mock_redis_class

            # Patch the import to return our mock module
            with patch.dict("sys.modules", {"upstash_redis": mock_redis_module}):
                result = get_redis()

                assert result is not None
                assert result == mock_client
                mock_redis_class.assert_called_once_with(
                    url="https://test-redis.upstash.io",
                    token="test-token"
                )

    def test_get_redis_returns_none_on_import_error(self):
        """Test graceful degradation when upstash-redis package not installed."""
        from app.utils.redis import get_redis, reset_redis_client

        reset_redis_client()

        with patch("app.utils.redis.settings") as mock_settings:
            mock_settings.UPSTASH_REDIS_URL = "https://test-redis.upstash.io"
            mock_settings.UPSTASH_REDIS_TOKEN = "test-token"

            # Simulate ImportError
            with patch("builtins.__import__", side_effect=ImportError("Module not found")):
                result = get_redis()
                assert result is None

    def test_get_redis_singleton_pattern(self):
        """Test that get_redis returns the same instance on subsequent calls."""
        from app.utils.redis import get_redis, reset_redis_client

        reset_redis_client()

        with patch("app.utils.redis.settings") as mock_settings:
            mock_settings.UPSTASH_REDIS_URL = "https://test-redis.upstash.io"
            mock_settings.UPSTASH_REDIS_TOKEN = "test-token"

            # Create a mock Redis module and class
            mock_redis_module = Mock()
            mock_redis_class = Mock()
            mock_client = Mock()
            mock_redis_class.return_value = mock_client
            mock_redis_module.Redis = mock_redis_class

            with patch.dict("sys.modules", {"upstash_redis": mock_redis_module}):
                first_call = get_redis()
                second_call = get_redis()

                assert first_call is second_call
                # Should only initialize once
                mock_redis_class.assert_called_once()

    @pytest.mark.asyncio
    async def test_redis_health_check_success(self):
        """Test redis_health_check returns True when Redis is healthy."""
        from app.utils.redis import redis_health_check, reset_redis_client

        reset_redis_client()

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_client = Mock()
            mock_client.ping.return_value = "PONG"
            mock_get_redis.return_value = mock_client

            result = await redis_health_check()

            assert result is True
            mock_client.ping.assert_called_once()

    @pytest.mark.asyncio
    async def test_redis_health_check_failure_when_not_configured(self):
        """Test redis_health_check returns False when Redis not configured."""
        from app.utils.redis import redis_health_check, reset_redis_client

        reset_redis_client()

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_get_redis.return_value = None

            result = await redis_health_check()

            assert result is False

    @pytest.mark.asyncio
    async def test_redis_health_check_failure_on_exception(self):
        """Test redis_health_check returns False when ping raises exception."""
        from app.utils.redis import redis_health_check, reset_redis_client

        reset_redis_client()

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_client = Mock()
            mock_client.ping.side_effect = Exception("Connection error")
            mock_get_redis.return_value = mock_client

            result = await redis_health_check()

            assert result is False

    def test_reset_redis_client(self):
        """Test that reset_redis_client properly resets the singleton."""
        from app.utils.redis import get_redis, reset_redis_client

        reset_redis_client()

        with patch("app.utils.redis.settings") as mock_settings:
            mock_settings.UPSTASH_REDIS_URL = "https://test-redis.upstash.io"
            mock_settings.UPSTASH_REDIS_TOKEN = "test-token"

            # Create a mock Redis module and class
            mock_redis_module = Mock()
            mock_redis_class = Mock()
            mock_redis_class.return_value = Mock()
            mock_redis_module.Redis = mock_redis_class

            with patch.dict("sys.modules", {"upstash_redis": mock_redis_module}):
                # Get client
                first_client = get_redis()

                # Reset
                reset_redis_client()

                # Get again - should create new instance
                second_client = get_redis()

                # Should have been called twice
                assert mock_redis_class.call_count == 2


class TestRedisWrapper:
    """Test suite for RedisWrapper async interface."""

    @pytest.mark.asyncio
    async def test_wrapper_enabled_property(self):
        """Test that enabled property reflects Redis availability."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            # Case 1: Redis available
            mock_get_redis.return_value = Mock()
            wrapper = RedisWrapper()
            assert wrapper.enabled is True

            # Case 2: Redis not available
            mock_get_redis.return_value = None
            wrapper = RedisWrapper()
            assert wrapper.enabled is False

    @pytest.mark.asyncio
    async def test_get_success(self):
        """Test RedisWrapper.get() retrieves value successfully."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_client = Mock()
            mock_client.get.return_value = "test_value"
            mock_get_redis.return_value = mock_client

            wrapper = RedisWrapper()
            result = await wrapper.get("test_key")

            assert result == "test_value"
            mock_client.get.assert_called_once_with("test_key")

    @pytest.mark.asyncio
    async def test_get_returns_none_when_disabled(self):
        """Test RedisWrapper.get() returns None when Redis disabled."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_get_redis.return_value = None

            wrapper = RedisWrapper()
            result = await wrapper.get("test_key")

            assert result is None

    @pytest.mark.asyncio
    async def test_get_returns_none_on_exception(self):
        """Test RedisWrapper.get() returns None on error (graceful degradation)."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_client = Mock()
            mock_client.get.side_effect = Exception("Redis error")
            mock_get_redis.return_value = mock_client

            wrapper = RedisWrapper()
            result = await wrapper.get("test_key")

            assert result is None

    @pytest.mark.asyncio
    async def test_set_with_expiry(self):
        """Test RedisWrapper.set() with expiry parameter."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_client = Mock()
            mock_get_redis.return_value = mock_client

            wrapper = RedisWrapper()
            result = await wrapper.set("test_key", "test_value", ex=3600)

            assert result is True
            mock_client.setex.assert_called_once_with("test_key", 3600, "test_value")

    @pytest.mark.asyncio
    async def test_set_without_expiry(self):
        """Test RedisWrapper.set() without expiry parameter."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_client = Mock()
            mock_get_redis.return_value = mock_client

            wrapper = RedisWrapper()
            result = await wrapper.set("test_key", "test_value")

            assert result is True
            mock_client.set.assert_called_once_with("test_key", "test_value")

    @pytest.mark.asyncio
    async def test_set_returns_false_when_disabled(self):
        """Test RedisWrapper.set() returns False when Redis disabled."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_get_redis.return_value = None

            wrapper = RedisWrapper()
            result = await wrapper.set("test_key", "test_value")

            assert result is False

    @pytest.mark.asyncio
    async def test_setex_calls_set_with_expiry(self):
        """Test RedisWrapper.setex() is alias for set() with ex parameter."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_client = Mock()
            mock_get_redis.return_value = mock_client

            wrapper = RedisWrapper()
            result = await wrapper.setex("test_key", 1800, "test_value")

            assert result is True
            mock_client.setex.assert_called_once_with("test_key", 1800, "test_value")

    @pytest.mark.asyncio
    async def test_delete_single_key(self):
        """Test RedisWrapper.delete() removes a single key."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_client = Mock()
            mock_client.delete.return_value = 1
            mock_get_redis.return_value = mock_client

            wrapper = RedisWrapper()
            result = await wrapper.delete("test_key")

            assert result == 1
            mock_client.delete.assert_called_once_with("test_key")

    @pytest.mark.asyncio
    async def test_delete_multiple_keys(self):
        """Test RedisWrapper.delete() removes multiple keys."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_client = Mock()
            mock_client.delete.return_value = 3
            mock_get_redis.return_value = mock_client

            wrapper = RedisWrapper()
            result = await wrapper.delete("key1", "key2", "key3")

            assert result == 3
            mock_client.delete.assert_called_once_with("key1", "key2", "key3")

    @pytest.mark.asyncio
    async def test_incr_success(self):
        """Test RedisWrapper.incr() increments counter."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_client = Mock()
            mock_client.incr.return_value = 5
            mock_get_redis.return_value = mock_client

            wrapper = RedisWrapper()
            result = await wrapper.incr("counter_key")

            assert result == 5
            mock_client.incr.assert_called_once_with("counter_key")

    @pytest.mark.asyncio
    async def test_expire_success(self):
        """Test RedisWrapper.expire() sets TTL on key."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_client = Mock()
            mock_client.expire.return_value = True
            mock_get_redis.return_value = mock_client

            wrapper = RedisWrapper()
            result = await wrapper.expire("test_key", 3600)

            assert result is True
            mock_client.expire.assert_called_once_with("test_key", 3600)

    @pytest.mark.asyncio
    async def test_keys_pattern_match(self):
        """Test RedisWrapper.keys() returns matching keys."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_client = Mock()
            mock_client.keys.return_value = ["key1", "key2", "key3"]
            mock_get_redis.return_value = mock_client

            wrapper = RedisWrapper()
            result = await wrapper.keys("key*")

            assert result == ["key1", "key2", "key3"]
            mock_client.keys.assert_called_once_with("key*")

    @pytest.mark.asyncio
    async def test_hgetall_success(self):
        """Test RedisWrapper.hgetall() retrieves hash fields."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_client = Mock()
            mock_client.hgetall.return_value = {"field1": "value1", "field2": "value2"}
            mock_get_redis.return_value = mock_client

            wrapper = RedisWrapper()
            result = await wrapper.hgetall("hash_key")

            assert result == {"field1": "value1", "field2": "value2"}
            mock_client.hgetall.assert_called_once_with("hash_key")

    @pytest.mark.asyncio
    async def test_hgetall_returns_empty_dict_when_none(self):
        """Test RedisWrapper.hgetall() returns {} when Redis returns None."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_client = Mock()
            mock_client.hgetall.return_value = None
            mock_get_redis.return_value = mock_client

            wrapper = RedisWrapper()
            result = await wrapper.hgetall("hash_key")

            assert result == {}

    @pytest.mark.asyncio
    async def test_hincrby_success(self):
        """Test RedisWrapper.hincrby() increments hash field."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_client = Mock()
            mock_client.hincrby.return_value = 10
            mock_get_redis.return_value = mock_client

            wrapper = RedisWrapper()
            result = await wrapper.hincrby("hash_key", "counter_field", 5)

            assert result == 10
            mock_client.hincrby.assert_called_once_with("hash_key", "counter_field", 5)

    @pytest.mark.asyncio
    async def test_ping_success(self):
        """Test RedisWrapper.ping() returns True when healthy."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_client = Mock()
            mock_client.ping.return_value = "PONG"
            mock_get_redis.return_value = mock_client

            wrapper = RedisWrapper()
            result = await wrapper.ping()

            assert result is True

    @pytest.mark.asyncio
    async def test_ping_returns_false_when_disabled(self):
        """Test RedisWrapper.ping() returns False when Redis disabled."""
        from app.utils.redis import RedisWrapper

        with patch("app.utils.redis.get_redis") as mock_get_redis:
            mock_get_redis.return_value = None

            wrapper = RedisWrapper()
            result = await wrapper.ping()

            assert result is False


# ============================================================================
# AI RESPONSE CACHE TESTS (app/services/cache.py)
# ============================================================================


class TestAIResponseCache:
    """Test suite for AI Response Cache service."""

    def test_normalize_message(self):
        """Test message normalization for consistent cache keys."""
        from app.services.cache import AIResponseCache

        with patch("app.services.cache.get_redis_wrapper"):
            cache = AIResponseCache()

            # Test lowercase conversion
            assert cache._normalize_message("HELLO WORLD") == "hello world"

            # Test whitespace stripping
            assert cache._normalize_message("  hello  world  ") == "hello world"

            # Test multiple space collapsing
            assert cache._normalize_message("hello    world") == "hello world"

            # Test truncation to 500 chars
            long_message = "a" * 600
            assert len(cache._normalize_message(long_message)) == 500

    def test_hash_context(self):
        """Test context hashing for personalized cache keys."""
        from app.services.cache import AIResponseCache

        with patch("app.services.cache.get_redis_wrapper"):
            cache = AIResponseCache()

            context1 = {"client_id": "123", "organization_id": "456"}
            context2 = {"client_id": "123", "organization_id": "456"}
            context3 = {"client_id": "789", "organization_id": "456"}

            # Same context should produce same hash
            assert cache._hash_context(context1) == cache._hash_context(context2)

            # Different context should produce different hash
            assert cache._hash_context(context1) != cache._hash_context(context3)

            # Hash should be consistent
            hash1 = cache._hash_context(context1)
            assert len(hash1) == 8  # MD5 truncated to 8 chars

    def test_make_key_format(self):
        """Test cache key generation format."""
        from app.services.cache import AIResponseCache

        with patch("app.services.cache.get_redis_wrapper"):
            cache = AIResponseCache()

            key = cache._make_key("test message", "abcd1234")

            # Key should start with prefix
            assert key.startswith("ai:resp:")

            # Key should have consistent length (prefix + 24-char hash)
            assert len(key) == len("ai:resp:") + 24

    @pytest.mark.asyncio
    async def test_get_cache_hit(self):
        """Test cache.get() returns cached response on hit."""
        from app.services.cache import AIResponseCache

        mock_redis = Mock()
        mock_redis.enabled = True

        cached_data = {"response": "Hello!", "_cached_at": "2025-01-01T00:00:00"}
        mock_redis.get = AsyncMock(return_value=json.dumps(cached_data))
        mock_redis.hincrby = AsyncMock(return_value=1)

        with patch("app.services.cache.get_redis_wrapper", return_value=mock_redis):
            with patch("app.services.cache.settings") as mock_settings:
                mock_settings.CACHE_ENABLED = True

                cache = AIResponseCache()
                result = await cache.get("test message", {"client_id": "123"})

                assert result == cached_data
                assert result["response"] == "Hello!"

    @pytest.mark.asyncio
    async def test_get_cache_miss(self):
        """Test cache.get() returns None on miss."""
        from app.services.cache import AIResponseCache

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.get = AsyncMock(return_value=None)
        mock_redis.hincrby = AsyncMock(return_value=1)

        with patch("app.services.cache.get_redis_wrapper", return_value=mock_redis):
            with patch("app.services.cache.settings") as mock_settings:
                mock_settings.CACHE_ENABLED = True

                cache = AIResponseCache()
                result = await cache.get("test message", {"client_id": "123"})

                assert result is None

    @pytest.mark.asyncio
    async def test_get_returns_none_when_disabled(self):
        """Test cache.get() returns None when caching disabled."""
        from app.services.cache import AIResponseCache

        mock_redis = Mock()
        mock_redis.enabled = False

        with patch("app.services.cache.get_redis_wrapper", return_value=mock_redis):
            with patch("app.services.cache.settings") as mock_settings:
                mock_settings.CACHE_ENABLED = False

                cache = AIResponseCache()
                result = await cache.get("test message")

                assert result is None

    @pytest.mark.asyncio
    async def test_set_caches_response_with_metadata(self):
        """Test cache.set() stores response with cache metadata."""
        from app.services.cache import AIResponseCache

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.setex = AsyncMock(return_value=True)

        with patch("app.services.cache.get_redis_wrapper", return_value=mock_redis):
            with patch("app.services.cache.settings") as mock_settings:
                mock_settings.CACHE_ENABLED = True

                cache = AIResponseCache()
                response = {"response": "Hello!", "intent": "greeting"}

                result = await cache.set(
                    "test message",
                    response,
                    context={"client_id": "123"},
                    response_type="simple"
                )

                assert result is True
                mock_redis.setex.assert_called_once()

                # Verify cached data includes metadata
                call_args = mock_redis.setex.call_args
                cached_json = call_args[0][2]
                cached_data = json.loads(cached_json)

                assert cached_data["response"] == "Hello!"
                assert cached_data["intent"] == "greeting"
                assert "_cached_at" in cached_data
                assert "_ttl" in cached_data

    @pytest.mark.asyncio
    async def test_set_ttl_by_response_type(self):
        """Test cache.set() uses correct TTL for different response types."""
        from app.services.cache import AIResponseCache

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.setex = AsyncMock(return_value=True)

        with patch("app.services.cache.get_redis_wrapper", return_value=mock_redis):
            with patch("app.services.cache.settings") as mock_settings:
                mock_settings.CACHE_ENABLED = True

                cache = AIResponseCache()

                # Test FAQ response (24 hours)
                await cache.set("faq question", {"response": "FAQ answer"}, response_type="faq")
                call_args = mock_redis.setex.call_args
                assert call_args[0][1] == 86400  # TTL_FAQ

                # Test product info (2 hours)
                await cache.set("product question", {"response": "Product info"}, response_type="product_info")
                call_args = mock_redis.setex.call_args
                assert call_args[0][1] == 7200  # TTL_PRODUCT_INFO

                # Test simple (1 hour)
                await cache.set("simple question", {"response": "Simple answer"}, response_type="simple")
                call_args = mock_redis.setex.call_args
                assert call_args[0][1] == 3600  # TTL_SIMPLE

                # Test complex (30 minutes)
                await cache.set("complex question", {"response": "Complex answer"}, response_type="complex")
                call_args = mock_redis.setex.call_args
                assert call_args[0][1] == 1800  # TTL_COMPLEX

    @pytest.mark.asyncio
    async def test_set_custom_ttl(self):
        """Test cache.set() accepts custom TTL."""
        from app.services.cache import AIResponseCache

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.setex = AsyncMock(return_value=True)

        with patch("app.services.cache.get_redis_wrapper", return_value=mock_redis):
            with patch("app.services.cache.settings") as mock_settings:
                mock_settings.CACHE_ENABLED = True

                cache = AIResponseCache()
                await cache.set("test", {"response": "test"}, ttl=9999)

                call_args = mock_redis.setex.call_args
                assert call_args[0][1] == 9999

    @pytest.mark.asyncio
    async def test_invalidate_pattern(self):
        """Test cache.invalidate() deletes matching keys."""
        from app.services.cache import AIResponseCache

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.keys = AsyncMock(return_value=["ai:resp:key1", "ai:resp:key2", "ai:resp:key3"])
        mock_redis.delete = AsyncMock(return_value=3)

        with patch("app.services.cache.get_redis_wrapper", return_value=mock_redis):
            with patch("app.services.cache.settings") as mock_settings:
                mock_settings.CACHE_ENABLED = True

                cache = AIResponseCache()
                result = await cache.invalidate("*")

                assert result == 3
                mock_redis.keys.assert_called_once_with("ai:resp:*")
                mock_redis.delete.assert_called_once_with("ai:resp:key1", "ai:resp:key2", "ai:resp:key3")

    @pytest.mark.asyncio
    async def test_invalidate_no_matching_keys(self):
        """Test cache.invalidate() returns 0 when no keys match."""
        from app.services.cache import AIResponseCache

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.keys = AsyncMock(return_value=[])

        with patch("app.services.cache.get_redis_wrapper", return_value=mock_redis):
            with patch("app.services.cache.settings") as mock_settings:
                mock_settings.CACHE_ENABLED = True

                cache = AIResponseCache()
                result = await cache.invalidate("nonexistent*")

                assert result == 0

    @pytest.mark.asyncio
    async def test_get_metrics_success(self):
        """Test cache.get_metrics() returns hit/miss statistics."""
        from app.services.cache import AIResponseCache

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.hgetall = AsyncMock(return_value={"hit": "75", "miss": "25"})

        with patch("app.services.cache.get_redis_wrapper", return_value=mock_redis):
            with patch("app.services.cache.settings") as mock_settings:
                mock_settings.CACHE_ENABLED = True

                cache = AIResponseCache()
                metrics = await cache.get_metrics("2025-01-01")

                assert metrics["date"] == "2025-01-01"
                assert metrics["hits"] == 75
                assert metrics["misses"] == 25
                assert metrics["total"] == 100
                assert metrics["hit_rate"] == 75.0
                assert metrics["enabled"] is True

    @pytest.mark.asyncio
    async def test_get_metrics_when_disabled(self):
        """Test cache.get_metrics() returns zeros when disabled."""
        from app.services.cache import AIResponseCache

        mock_redis = Mock()
        mock_redis.enabled = False

        with patch("app.services.cache.get_redis_wrapper", return_value=mock_redis):
            with patch("app.services.cache.settings") as mock_settings:
                mock_settings.CACHE_ENABLED = False

                cache = AIResponseCache()
                metrics = await cache.get_metrics()

                assert metrics["hits"] == 0
                assert metrics["misses"] == 0
                assert metrics["hit_rate"] == 0.0
                assert metrics["enabled"] is False


# ============================================================================
# RATE LIMITER TESTS (app/middleware/rate_limit.py)
# ============================================================================


class TestRateLimiter:
    """Test suite for RateLimiter class."""

    @pytest.mark.asyncio
    async def test_check_allows_request_within_limit(self):
        """Test rate limiter allows requests within limit."""
        from app.middleware.rate_limit import RateLimiter

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.incr = AsyncMock(return_value=5)  # 5 requests so far
        mock_redis.expire = AsyncMock()

        with patch("app.middleware.rate_limit.get_redis_wrapper", return_value=mock_redis):
            with patch("app.middleware.rate_limit.settings") as mock_settings:
                mock_settings.RATE_LIMIT_REQUESTS_PER_MINUTE = 30

                limiter = RateLimiter()
                allowed, headers = await limiter.check("user:123", "api/chat")

                assert allowed is True
                assert headers["X-RateLimit-Limit"] == "30"
                assert headers["X-RateLimit-Remaining"] == "25"
                assert "X-RateLimit-Reset" in headers

    @pytest.mark.asyncio
    async def test_check_blocks_request_over_limit(self):
        """Test rate limiter blocks requests exceeding limit."""
        from app.middleware.rate_limit import RateLimiter

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.incr = AsyncMock(return_value=35)  # Exceeds limit of 30
        mock_redis.expire = AsyncMock()

        with patch("app.middleware.rate_limit.get_redis_wrapper", return_value=mock_redis):
            with patch("app.middleware.rate_limit.settings") as mock_settings:
                mock_settings.RATE_LIMIT_REQUESTS_PER_MINUTE = 30

                limiter = RateLimiter()
                allowed, headers = await limiter.check("user:123", "api/chat")

                assert allowed is False
                assert headers["X-RateLimit-Limit"] == "30"
                assert headers["X-RateLimit-Remaining"] == "0"

    @pytest.mark.asyncio
    async def test_check_sets_expiry_on_first_request(self):
        """Test rate limiter sets TTL on first request in window."""
        from app.middleware.rate_limit import RateLimiter

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.incr = AsyncMock(return_value=1)  # First request
        mock_redis.expire = AsyncMock()

        with patch("app.middleware.rate_limit.get_redis_wrapper", return_value=mock_redis):
            limiter = RateLimiter()
            await limiter.check("user:123", "api/chat")

            # Should set 60-second expiry on first request
            mock_redis.expire.assert_called_once()
            call_args = mock_redis.expire.call_args
            assert call_args[0][1] == 60

    @pytest.mark.asyncio
    async def test_check_returns_true_when_disabled(self):
        """Test rate limiter allows all requests when Redis disabled."""
        from app.middleware.rate_limit import RateLimiter

        mock_redis = Mock()
        mock_redis.enabled = False

        with patch("app.middleware.rate_limit.get_redis_wrapper", return_value=mock_redis):
            limiter = RateLimiter()
            allowed, headers = await limiter.check("user:123", "api/chat")

            assert allowed is True
            assert headers == {}

    @pytest.mark.asyncio
    async def test_check_fails_open_on_exception(self):
        """Test rate limiter allows request if Redis fails (fail-open behavior)."""
        from app.middleware.rate_limit import RateLimiter

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.incr = AsyncMock(side_effect=Exception("Redis error"))

        with patch("app.middleware.rate_limit.get_redis_wrapper", return_value=mock_redis):
            limiter = RateLimiter()
            allowed, headers = await limiter.check("user:123", "api/chat")

            # Should fail open (allow request)
            assert allowed is True
            assert headers == {}

    @pytest.mark.asyncio
    async def test_check_or_raise_allows_request(self):
        """Test check_or_raise returns headers when within limit."""
        from app.middleware.rate_limit import RateLimiter

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.incr = AsyncMock(return_value=10)
        mock_redis.expire = AsyncMock()

        with patch("app.middleware.rate_limit.get_redis_wrapper", return_value=mock_redis):
            with patch("app.middleware.rate_limit.settings") as mock_settings:
                mock_settings.RATE_LIMIT_REQUESTS_PER_MINUTE = 30

                limiter = RateLimiter()
                headers = await limiter.check_or_raise("user:123", "api/chat")

                assert "X-RateLimit-Limit" in headers
                assert headers["X-RateLimit-Remaining"] == "20"

    @pytest.mark.asyncio
    async def test_check_or_raise_raises_exception_when_exceeded(self):
        """Test check_or_raise raises HTTPException when limit exceeded."""
        from app.middleware.rate_limit import RateLimiter

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.incr = AsyncMock(return_value=35)  # Over limit
        mock_redis.expire = AsyncMock()

        with patch("app.middleware.rate_limit.get_redis_wrapper", return_value=mock_redis):
            with patch("app.middleware.rate_limit.settings") as mock_settings:
                mock_settings.RATE_LIMIT_REQUESTS_PER_MINUTE = 30

                limiter = RateLimiter()

                with pytest.raises(HTTPException) as exc_info:
                    await limiter.check_or_raise("user:123", "api/chat")

                assert exc_info.value.status_code == 429
                assert "rate_limit_exceeded" in str(exc_info.value.detail)

    @pytest.mark.asyncio
    async def test_get_usage_returns_current_count(self):
        """Test get_usage returns current usage statistics."""
        from app.middleware.rate_limit import RateLimiter

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.get = AsyncMock(return_value="15")

        with patch("app.middleware.rate_limit.get_redis_wrapper", return_value=mock_redis):
            with patch("app.middleware.rate_limit.settings") as mock_settings:
                mock_settings.RATE_LIMIT_REQUESTS_PER_MINUTE = 30

                limiter = RateLimiter()
                usage = await limiter.get_usage("user:123", "api/chat")

                assert usage["count"] == 15
                assert usage["limit"] == 30
                assert usage["remaining"] == 15

    @pytest.mark.asyncio
    async def test_get_usage_when_no_requests_yet(self):
        """Test get_usage returns zero when no requests made."""
        from app.middleware.rate_limit import RateLimiter

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.get = AsyncMock(return_value=None)

        with patch("app.middleware.rate_limit.get_redis_wrapper", return_value=mock_redis):
            with patch("app.middleware.rate_limit.settings") as mock_settings:
                mock_settings.RATE_LIMIT_REQUESTS_PER_MINUTE = 30

                limiter = RateLimiter()
                usage = await limiter.get_usage("user:123", "api/chat")

                assert usage["count"] == 0
                assert usage["limit"] == 30
                assert usage["remaining"] == 30

    @pytest.mark.asyncio
    async def test_reset_clears_rate_limit(self):
        """Test reset removes rate limit key."""
        from app.middleware.rate_limit import RateLimiter

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.delete = AsyncMock(return_value=1)

        with patch("app.middleware.rate_limit.get_redis_wrapper", return_value=mock_redis):
            limiter = RateLimiter()
            result = await limiter.reset("user:123", "api/chat")

            assert result is True
            mock_redis.delete.assert_called_once()

    @pytest.mark.asyncio
    async def test_custom_requests_per_minute(self):
        """Test RateLimiter accepts custom rate limit."""
        from app.middleware.rate_limit import RateLimiter

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.incr = AsyncMock(return_value=8)
        mock_redis.expire = AsyncMock()

        with patch("app.middleware.rate_limit.get_redis_wrapper", return_value=mock_redis):
            # Custom limit of 10 requests per minute
            limiter = RateLimiter(requests_per_minute=10)
            allowed, headers = await limiter.check("user:123", "expensive_operation")

            assert allowed is True
            assert headers["X-RateLimit-Limit"] == "10"
            assert headers["X-RateLimit-Remaining"] == "2"

    @pytest.mark.asyncio
    async def test_rate_limit_key_format(self):
        """Test rate limit keys are formatted correctly."""
        from app.middleware.rate_limit import RateLimiter

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.incr = AsyncMock(return_value=1)
        mock_redis.expire = AsyncMock()

        with patch("app.middleware.rate_limit.get_redis_wrapper", return_value=mock_redis):
            limiter = RateLimiter(prefix="custom_prefix")
            await limiter.check("user:123", "api/chat")

            # Verify key format
            call_args = mock_redis.incr.call_args
            key = call_args[0][0]
            assert key == "custom_prefix:user:123:api/chat"


class TestRateLimitHelpers:
    """Test suite for rate limiting helper functions."""

    def test_get_identifier_from_authenticated_user(self):
        """Test identifier extraction from authenticated user."""
        from app.middleware.rate_limit import get_identifier_from_request

        # Mock request with authenticated user
        mock_request = Mock(spec=Request)
        mock_request.state = Mock()
        mock_request.state.user = {"id": "user-uuid-123"}

        identifier = get_identifier_from_request(mock_request)

        assert identifier == "user:user-uuid-123"

    def test_get_identifier_from_api_key(self):
        """Test identifier extraction from API key."""
        from app.middleware.rate_limit import get_identifier_from_request

        # Mock request with API key
        mock_request = Mock(spec=Request)
        mock_request.state = Mock()
        mock_request.state.user = None
        mock_request.headers = {"X-API-Key": "sk_test_1234567890abcdef"}

        identifier = get_identifier_from_request(mock_request)

        # Uses first 8 characters of API key
        assert identifier == "apikey:sk_test_"

    def test_get_identifier_from_ip_forwarded(self):
        """Test identifier extraction from forwarded IP."""
        from app.middleware.rate_limit import get_identifier_from_request

        # Mock request with X-Forwarded-For header
        mock_request = Mock(spec=Request)
        mock_request.state = Mock()
        mock_request.state.user = None
        mock_request.headers = {"X-Forwarded-For": "192.168.1.100, 10.0.0.1"}

        identifier = get_identifier_from_request(mock_request)

        assert identifier == "ip:192.168.1.100"

    def test_get_identifier_from_direct_ip(self):
        """Test identifier extraction from direct client IP."""
        from app.middleware.rate_limit import get_identifier_from_request

        # Mock request with direct IP
        mock_request = Mock(spec=Request)
        mock_request.state = Mock()
        mock_request.state.user = None
        mock_request.headers = {}
        mock_request.client = Mock()
        mock_request.client.host = "192.168.1.50"

        identifier = get_identifier_from_request(mock_request)

        assert identifier == "ip:192.168.1.50"

    @pytest.mark.asyncio
    async def test_rate_limit_dependency(self):
        """Test rate_limit_dependency function for FastAPI."""
        from app.middleware.rate_limit import rate_limit_dependency, RateLimiter

        # Mock request
        mock_request = Mock(spec=Request)
        mock_request.state = Mock()
        mock_request.state.user = {"id": "user-123"}
        mock_request.url = Mock()
        mock_request.url.path = "/api/chat"

        # Mock rate limiter
        mock_limiter = Mock(spec=RateLimiter)
        mock_limiter.check_or_raise = AsyncMock(
            return_value={"X-RateLimit-Limit": "30", "X-RateLimit-Remaining": "25"}
        )

        headers = await rate_limit_dependency(mock_request, mock_limiter)

        assert "X-RateLimit-Limit" in headers
        assert headers["X-RateLimit-Remaining"] == "25"
        mock_limiter.check_or_raise.assert_called_once_with("user:user-123", "/api/chat")


# ============================================================================
# INTEGRATION TESTS
# ============================================================================


class TestCacheAndRateLimitIntegration:
    """Integration tests combining cache and rate limiting."""

    @pytest.mark.asyncio
    async def test_cache_and_rate_limit_both_disabled(self):
        """Test system works when both cache and rate limiting are disabled."""
        from app.services.cache import AIResponseCache
        from app.middleware.rate_limit import RateLimiter

        mock_redis = Mock()
        mock_redis.enabled = False

        with patch("app.services.cache.get_redis_wrapper", return_value=mock_redis):
            with patch("app.middleware.rate_limit.get_redis_wrapper", return_value=mock_redis):
                with patch("app.services.cache.settings") as cache_settings:
                    with patch("app.middleware.rate_limit.settings") as rl_settings:
                        cache_settings.CACHE_ENABLED = False
                        rl_settings.RATE_LIMIT_REQUESTS_PER_MINUTE = 30

                        # Cache should gracefully degrade
                        cache = AIResponseCache()
                        cached = await cache.get("test")
                        assert cached is None

                        set_result = await cache.set("test", {"response": "test"})
                        assert set_result is False

                        # Rate limiter should allow all requests
                        limiter = RateLimiter()
                        allowed, headers = await limiter.check("user:123", "api/test")
                        assert allowed is True

    @pytest.mark.asyncio
    async def test_redis_failure_doesnt_break_application(self):
        """Test that Redis failures don't break the application (fail-open)."""
        from app.services.cache import AIResponseCache
        from app.middleware.rate_limit import RateLimiter

        mock_redis = Mock()
        mock_redis.enabled = True
        mock_redis.get = AsyncMock(side_effect=Exception("Redis connection lost"))
        mock_redis.incr = AsyncMock(side_effect=Exception("Redis connection lost"))

        with patch("app.services.cache.get_redis_wrapper", return_value=mock_redis):
            with patch("app.middleware.rate_limit.get_redis_wrapper", return_value=mock_redis):
                with patch("app.services.cache.settings") as cache_settings:
                    cache_settings.CACHE_ENABLED = True

                    # Cache should return None on error
                    cache = AIResponseCache()
                    result = await cache.get("test")
                    assert result is None

                    # Rate limiter should allow request on error
                    limiter = RateLimiter()
                    allowed, headers = await limiter.check("user:123", "api/test")
                    assert allowed is True
                    assert headers == {}


if __name__ == "__main__":
    """
    Run tests directly with:
        python scripts/tests/test_cache_and_ratelimit.py
    """
    import sys
    sys.exit(pytest.main([__file__, "-v", "-s"]))
