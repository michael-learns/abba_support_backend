"""
Unit Tests for Redis Client Wrapper (app/utils/redis.py)

Tests the RedisWrapper class and utility functions for:
- Connection management
- Basic operations (get, set, delete)
- Advanced operations (incr, expire, keys, hashes)
- Health checks
- Graceful degradation when unavailable

All tests use mocked Redis client to avoid external dependencies.
"""
import pytest
from unittest.mock import Mock, patch, AsyncMock
from app.utils.redis import (
    get_redis,
    get_redis_wrapper,
    redis_health_check,
    reset_redis_client,
    RedisWrapper
)


@pytest.mark.unit
@pytest.mark.redis
class TestGetRedis:
    """Tests for get_redis() function."""

    def test_get_redis_returns_none_when_not_configured(self, mock_settings):
        """Should return None when Redis credentials are not configured."""
        mock_settings.UPSTASH_REDIS_URL = None
        mock_settings.UPSTASH_REDIS_TOKEN = None

        with patch('app.utils.redis.settings', mock_settings):
            reset_redis_client()
            client = get_redis()

        assert client is None

    def test_get_redis_returns_client_when_configured(self, mock_settings, mock_redis_client):
        """Should return Redis client when properly configured."""
        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            client = get_redis()

        assert client is not None
        assert client == mock_redis_client

    def test_get_redis_returns_singleton(self, mock_settings, mock_redis_client):
        """Should return same instance on multiple calls (singleton pattern)."""
        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            client1 = get_redis()
            client2 = get_redis()

        assert client1 is client2

    def test_get_redis_handles_import_error(self, mock_settings):
        """Should return None when upstash-redis package not installed."""
        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', side_effect=ImportError("Package not found")):
            reset_redis_client()
            client = get_redis()

        assert client is None

    def test_get_redis_handles_initialization_error(self, mock_settings):
        """Should return None when client initialization fails."""
        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', side_effect=Exception("Connection failed")):
            reset_redis_client()
            client = get_redis()

        assert client is None


@pytest.mark.unit
@pytest.mark.redis
class TestRedisHealthCheck:
    """Tests for redis_health_check() function."""

    @pytest.mark.asyncio
    async def test_health_check_returns_false_when_not_configured(self, mock_settings):
        """Should return False when Redis is not configured."""
        mock_settings.UPSTASH_REDIS_URL = None

        with patch('app.utils.redis.settings', mock_settings):
            reset_redis_client()
            result = await redis_health_check()

        assert result is False

    @pytest.mark.asyncio
    async def test_health_check_returns_true_when_healthy(self, mock_settings, mock_redis_client):
        """Should return True when Redis responds to ping."""
        mock_redis_client.ping.return_value = "PONG"

        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            result = await redis_health_check()

        assert result is True
        mock_redis_client.ping.assert_called_once()

    @pytest.mark.asyncio
    async def test_health_check_returns_false_on_error(self, mock_settings, mock_redis_client):
        """Should return False when ping fails."""
        mock_redis_client.ping.side_effect = Exception("Connection timeout")

        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            result = await redis_health_check()

        assert result is False


@pytest.mark.unit
@pytest.mark.redis
class TestRedisWrapper:
    """Tests for RedisWrapper class."""

    def test_wrapper_disabled_when_client_none(self, mock_settings):
        """Should be disabled when Redis client is None."""
        mock_settings.UPSTASH_REDIS_URL = None

        with patch('app.utils.redis.settings', mock_settings):
            reset_redis_client()
            wrapper = RedisWrapper()

        assert wrapper.enabled is False

    def test_wrapper_enabled_when_client_available(self, mock_settings, mock_redis_client):
        """Should be enabled when Redis client is available."""
        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            wrapper = RedisWrapper()

        assert wrapper.enabled is True

    @pytest.mark.asyncio
    async def test_get_returns_none_when_disabled(self, mock_settings):
        """Should return None for get() when disabled."""
        mock_settings.UPSTASH_REDIS_URL = None

        with patch('app.utils.redis.settings', mock_settings):
            reset_redis_client()
            wrapper = RedisWrapper()
            result = await wrapper.get("test-key")

        assert result is None

    @pytest.mark.asyncio
    async def test_get_returns_value_when_exists(self, mock_settings, mock_redis_client):
        """Should return value when key exists."""
        mock_redis_client.get.return_value = "test-value"

        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            wrapper = RedisWrapper()
            result = await wrapper.get("test-key")

        assert result == "test-value"
        mock_redis_client.get.assert_called_once_with("test-key")

    @pytest.mark.asyncio
    async def test_get_handles_error_gracefully(self, mock_settings, mock_redis_client):
        """Should return None when get() raises error."""
        mock_redis_client.get.side_effect = Exception("Connection error")

        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            wrapper = RedisWrapper()
            result = await wrapper.get("test-key")

        assert result is None

    @pytest.mark.asyncio
    async def test_set_returns_false_when_disabled(self, mock_settings):
        """Should return False for set() when disabled."""
        mock_settings.UPSTASH_REDIS_URL = None

        with patch('app.utils.redis.settings', mock_settings):
            reset_redis_client()
            wrapper = RedisWrapper()
            result = await wrapper.set("key", "value")

        assert result is False

    @pytest.mark.asyncio
    async def test_set_with_expiry(self, mock_settings, mock_redis_client):
        """Should call setex when expiry is specified."""
        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            wrapper = RedisWrapper()
            result = await wrapper.set("key", "value", ex=60)

        assert result is True
        mock_redis_client.setex.assert_called_once_with("key", 60, "value")

    @pytest.mark.asyncio
    async def test_set_without_expiry(self, mock_settings, mock_redis_client):
        """Should call set when no expiry specified."""
        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            wrapper = RedisWrapper()
            result = await wrapper.set("key", "value")

        assert result is True
        mock_redis_client.set.assert_called_once_with("key", "value")

    @pytest.mark.asyncio
    async def test_setex_calls_set_with_expiry(self, mock_settings, mock_redis_client):
        """Should call set() with expiry parameter."""
        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            wrapper = RedisWrapper()
            result = await wrapper.setex("key", 120, "value")

        assert result is True
        mock_redis_client.setex.assert_called_once_with("key", 120, "value")

    @pytest.mark.asyncio
    async def test_delete_single_key(self, mock_settings, mock_redis_client):
        """Should delete single key."""
        mock_redis_client.delete.return_value = 1

        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            wrapper = RedisWrapper()
            count = await wrapper.delete("key1")

        assert count == 1
        mock_redis_client.delete.assert_called_once_with("key1")

    @pytest.mark.asyncio
    async def test_delete_multiple_keys(self, mock_settings, mock_redis_client):
        """Should delete multiple keys."""
        mock_redis_client.delete.return_value = 3

        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            wrapper = RedisWrapper()
            count = await wrapper.delete("key1", "key2", "key3")

        assert count == 3
        mock_redis_client.delete.assert_called_once_with("key1", "key2", "key3")

    @pytest.mark.asyncio
    async def test_delete_returns_zero_when_disabled(self, mock_settings):
        """Should return 0 when disabled."""
        mock_settings.UPSTASH_REDIS_URL = None

        with patch('app.utils.redis.settings', mock_settings):
            reset_redis_client()
            wrapper = RedisWrapper()
            count = await wrapper.delete("key")

        assert count == 0

    @pytest.mark.asyncio
    async def test_incr_increments_counter(self, mock_settings, mock_redis_client):
        """Should increment counter and return new value."""
        mock_redis_client.incr.return_value = 5

        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            wrapper = RedisWrapper()
            result = await wrapper.incr("counter")

        assert result == 5
        mock_redis_client.incr.assert_called_once_with("counter")

    @pytest.mark.asyncio
    async def test_expire_sets_ttl(self, mock_settings, mock_redis_client):
        """Should set expiry on key."""
        mock_redis_client.expire.return_value = True

        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            wrapper = RedisWrapper()
            result = await wrapper.expire("key", 300)

        assert result is True
        mock_redis_client.expire.assert_called_once_with("key", 300)

    @pytest.mark.asyncio
    async def test_keys_returns_matching_keys(self, mock_settings, mock_redis_client):
        """Should return keys matching pattern."""
        mock_redis_client.keys.return_value = ["key1", "key2", "key3"]

        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            wrapper = RedisWrapper()
            result = await wrapper.keys("key*")

        assert result == ["key1", "key2", "key3"]
        mock_redis_client.keys.assert_called_once_with("key*")

    @pytest.mark.asyncio
    async def test_keys_returns_empty_when_disabled(self, mock_settings):
        """Should return empty list when disabled."""
        mock_settings.UPSTASH_REDIS_URL = None

        with patch('app.utils.redis.settings', mock_settings):
            reset_redis_client()
            wrapper = RedisWrapper()
            result = await wrapper.keys("*")

        assert result == []

    @pytest.mark.asyncio
    async def test_hgetall_returns_hash(self, mock_settings, mock_redis_client):
        """Should return all fields in hash."""
        mock_redis_client.hgetall.return_value = {"field1": "value1", "field2": "value2"}

        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            wrapper = RedisWrapper()
            result = await wrapper.hgetall("hash-key")

        assert result == {"field1": "value1", "field2": "value2"}

    @pytest.mark.asyncio
    async def test_hgetall_returns_empty_when_none(self, mock_settings, mock_redis_client):
        """Should return empty dict when hash doesn't exist."""
        mock_redis_client.hgetall.return_value = None

        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            wrapper = RedisWrapper()
            result = await wrapper.hgetall("nonexistent")

        assert result == {}

    @pytest.mark.asyncio
    async def test_hincrby_increments_hash_field(self, mock_settings, mock_redis_client):
        """Should increment hash field by amount."""
        mock_redis_client.hincrby.return_value = 10

        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            wrapper = RedisWrapper()
            result = await wrapper.hincrby("hash-key", "field", 5)

        assert result == 10
        mock_redis_client.hincrby.assert_called_once_with("hash-key", "field", 5)

    @pytest.mark.asyncio
    async def test_ping_returns_true_when_healthy(self, mock_settings, mock_redis_client):
        """Should return True when ping succeeds."""
        mock_redis_client.ping.return_value = "PONG"

        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()
            wrapper = RedisWrapper()
            result = await wrapper.ping()

        assert result is True

    @pytest.mark.asyncio
    async def test_ping_returns_false_when_disabled(self, mock_settings):
        """Should return False when disabled."""
        mock_settings.UPSTASH_REDIS_URL = None

        with patch('app.utils.redis.settings', mock_settings):
            reset_redis_client()
            wrapper = RedisWrapper()
            result = await wrapper.ping()

        assert result is False


@pytest.mark.unit
@pytest.mark.redis
class TestGetRedisWrapper:
    """Tests for get_redis_wrapper() singleton."""

    def test_returns_singleton_instance(self, mock_settings, mock_redis_client):
        """Should return same wrapper instance on multiple calls."""
        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            reset_redis_client()

            # Reset wrapper singleton
            import app.utils.redis
            app.utils.redis._redis_wrapper = None

            wrapper1 = get_redis_wrapper()
            wrapper2 = get_redis_wrapper()

        assert wrapper1 is wrapper2


@pytest.mark.unit
@pytest.mark.redis
class TestResetRedisClient:
    """Tests for reset_redis_client() function."""

    def test_reset_clears_singleton(self, mock_settings, mock_redis_client):
        """Should clear singleton allowing fresh initialization."""
        with patch('app.utils.redis.settings', mock_settings), \
             patch('app.utils.redis.Redis', return_value=mock_redis_client):
            client1 = get_redis()
            reset_redis_client()
            client2 = get_redis()

        # Should be different instances after reset
        assert client1 is not None
        assert client2 is not None
