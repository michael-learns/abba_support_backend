"""
Unit Tests for AI Response Cache Service (app/services/cache.py)

Tests the AIResponseCache class for:
- Message normalization and key generation
- Context hashing for personalization
- Getting and setting cached responses
- TTL management by response type
- Cache invalidation
- Metrics tracking
- Graceful degradation

All tests use mocked Redis to avoid external dependencies.
"""
import pytest
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime
import json

from app.services.cache import AIResponseCache, get_cache


@pytest.mark.unit
@pytest.mark.cache
class TestAIResponseCacheInitialization:
    """Tests for AIResponseCache initialization."""

    def test_cache_disabled_when_redis_unavailable(self, mock_settings):
        """Should be disabled when Redis is not available."""
        mock_settings.CACHE_ENABLED = True
        mock_redis_wrapper = Mock()
        mock_redis_wrapper.enabled = False

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()

        assert cache.enabled is False

    def test_cache_disabled_when_settings_disabled(self, mock_settings):
        """Should be disabled when CACHE_ENABLED is False."""
        mock_settings.CACHE_ENABLED = False
        mock_redis_wrapper = Mock()
        mock_redis_wrapper.enabled = True

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()

        assert cache.enabled is False

    def test_cache_enabled_when_configured(self, mock_settings):
        """Should be enabled when Redis is available and settings allow."""
        mock_settings.CACHE_ENABLED = True
        mock_redis_wrapper = Mock()
        mock_redis_wrapper.enabled = True

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()

        assert cache.enabled is True


@pytest.mark.unit
@pytest.mark.cache
class TestMessageNormalization:
    """Tests for _normalize_message() method."""

    def test_normalize_lowercases_message(self, mock_settings, mock_redis_wrapper):
        """Should convert message to lowercase."""
        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            result = cache._normalize_message("HELLO WORLD")

        assert result == "hello world"

    def test_normalize_strips_whitespace(self, mock_settings, mock_redis_wrapper):
        """Should strip leading/trailing whitespace."""
        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            result = cache._normalize_message("  hello world  ")

        assert result == "hello world"

    def test_normalize_collapses_multiple_spaces(self, mock_settings, mock_redis_wrapper):
        """Should collapse multiple spaces to single space."""
        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            result = cache._normalize_message("hello    world")

        assert result == "hello world"

    def test_normalize_truncates_long_messages(self, mock_settings, mock_redis_wrapper):
        """Should truncate messages longer than 500 characters."""
        long_message = "a" * 600

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            result = cache._normalize_message(long_message)

        assert len(result) == 500


@pytest.mark.unit
@pytest.mark.cache
class TestContextHashing:
    """Tests for _hash_context() method."""

    def test_hash_includes_client_id(self, mock_settings, mock_redis_wrapper):
        """Should include client_id in hash."""
        context1 = {"client_id": "123"}
        context2 = {"client_id": "456"}

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            hash1 = cache._hash_context(context1)
            hash2 = cache._hash_context(context2)

        assert hash1 != hash2

    def test_hash_includes_organization_id(self, mock_settings, mock_redis_wrapper):
        """Should include organization_id in hash."""
        context1 = {"organization_id": "org1"}
        context2 = {"organization_id": "org2"}

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            hash1 = cache._hash_context(context1)
            hash2 = cache._hash_context(context2)

        assert hash1 != hash2

    def test_hash_ignores_other_fields(self, mock_settings, mock_redis_wrapper):
        """Should only hash relevant fields (client_id, organization_id)."""
        context1 = {"client_id": "123", "organization_id": "org1", "extra": "field"}
        context2 = {"client_id": "123", "organization_id": "org1", "different": "value"}

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            hash1 = cache._hash_context(context1)
            hash2 = cache._hash_context(context2)

        assert hash1 == hash2

    def test_hash_handles_empty_context(self, mock_settings, mock_redis_wrapper):
        """Should handle empty context gracefully."""
        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            result = cache._hash_context({})

        assert isinstance(result, str)
        assert len(result) == 8


@pytest.mark.unit
@pytest.mark.cache
class TestCacheGet:
    """Tests for get() method."""

    @pytest.mark.asyncio
    async def test_get_returns_none_when_disabled(self, mock_settings):
        """Should return None when cache is disabled."""
        mock_settings.CACHE_ENABLED = False
        mock_redis_wrapper = Mock()
        mock_redis_wrapper.enabled = False

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            result = await cache.get("test message")

        assert result is None

    @pytest.mark.asyncio
    async def test_get_returns_none_on_cache_miss(self, mock_settings, mock_redis_wrapper):
        """Should return None when key not in cache."""
        mock_redis_wrapper.get.return_value = None

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            result = await cache.get("test message")

        assert result is None

    @pytest.mark.asyncio
    async def test_get_returns_cached_response_on_hit(self, mock_settings, mock_redis_wrapper):
        """Should return parsed response on cache hit."""
        cached_data = {
            "content": "Test response",
            "model": "test-model"
        }
        mock_redis_wrapper.get.return_value = json.dumps(cached_data)

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            result = await cache.get("test message")

        assert result == cached_data

    @pytest.mark.asyncio
    async def test_get_uses_context_in_key(self, mock_settings, mock_redis_wrapper):
        """Should generate different keys for different contexts."""
        mock_redis_wrapper.get.return_value = None

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()

            await cache.get("message", {"client_id": "123"})
            key1 = mock_redis_wrapper.get.call_args[0][0]

            await cache.get("message", {"client_id": "456"})
            key2 = mock_redis_wrapper.get.call_args[0][0]

        assert key1 != key2

    @pytest.mark.asyncio
    async def test_get_tracks_hit_metric(self, mock_settings, mock_redis_wrapper):
        """Should track cache hit metric."""
        cached_data = {"content": "Test"}
        mock_redis_wrapper.get.return_value = json.dumps(cached_data)

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            await cache.get("test message")

        # Check that hincrby was called for hit tracking
        assert any(
            call[0][1] == "hit"
            for call in mock_redis_wrapper.hincrby.call_args_list
        )

    @pytest.mark.asyncio
    async def test_get_tracks_miss_metric(self, mock_settings, mock_redis_wrapper):
        """Should track cache miss metric."""
        mock_redis_wrapper.get.return_value = None

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            await cache.get("test message")

        # Check that hincrby was called for miss tracking
        assert any(
            call[0][1] == "miss"
            for call in mock_redis_wrapper.hincrby.call_args_list
        )

    @pytest.mark.asyncio
    async def test_get_handles_json_decode_error(self, mock_settings, mock_redis_wrapper):
        """Should return None on malformed JSON."""
        mock_redis_wrapper.get.return_value = "not valid json"

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            result = await cache.get("test message")

        assert result is None


@pytest.mark.unit
@pytest.mark.cache
class TestCacheSet:
    """Tests for set() method."""

    @pytest.mark.asyncio
    async def test_set_returns_false_when_disabled(self, mock_settings):
        """Should return False when cache is disabled."""
        mock_settings.CACHE_ENABLED = False
        mock_redis_wrapper = Mock()
        mock_redis_wrapper.enabled = False

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            result = await cache.set("message", {"content": "test"})

        assert result is False

    @pytest.mark.asyncio
    async def test_set_stores_response_with_metadata(self, mock_settings, mock_redis_wrapper):
        """Should store response with cache metadata."""
        response = {"content": "Test response", "model": "test"}

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            await cache.set("message", response, ttl=60)

        # Check that setex was called
        mock_redis_wrapper.setex.assert_called_once()
        call_args = mock_redis_wrapper.setex.call_args

        # Parse stored data
        stored_data = json.loads(call_args[0][2])
        assert "content" in stored_data
        assert "_cached_at" in stored_data
        assert "_ttl" in stored_data

    @pytest.mark.asyncio
    async def test_set_uses_custom_ttl(self, mock_settings, mock_redis_wrapper):
        """Should use custom TTL when provided."""
        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            await cache.set("message", {"content": "test"}, ttl=300)

        # Check TTL in call
        call_args = mock_redis_wrapper.setex.call_args
        assert call_args[0][1] == 300  # TTL parameter

    @pytest.mark.asyncio
    async def test_set_uses_type_based_ttl(self, mock_settings, mock_redis_wrapper):
        """Should use type-specific TTL when response_type provided."""
        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()

            # FAQ should use longer TTL
            await cache.set("message", {"content": "test"}, response_type="faq")

        call_args = mock_redis_wrapper.setex.call_args
        assert call_args[0][1] == cache.TTL_FAQ

    @pytest.mark.asyncio
    async def test_set_returns_true_on_success(self, mock_settings, mock_redis_wrapper):
        """Should return True when caching succeeds."""
        mock_redis_wrapper.setex.return_value = True

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            result = await cache.set("message", {"content": "test"})

        assert result is True

    @pytest.mark.asyncio
    async def test_set_handles_error_gracefully(self, mock_settings, mock_redis_wrapper):
        """Should return False on error."""
        mock_redis_wrapper.setex.side_effect = Exception("Connection error")

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            result = await cache.set("message", {"content": "test"})

        assert result is False


@pytest.mark.unit
@pytest.mark.cache
class TestTTLSelection:
    """Tests for _get_ttl_for_type() method."""

    def test_ttl_for_simple_type(self, mock_settings, mock_redis_wrapper):
        """Should return simple TTL for simple responses."""
        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            ttl = cache._get_ttl_for_type("simple")

        assert ttl == cache.TTL_SIMPLE

    def test_ttl_for_faq_type(self, mock_settings, mock_redis_wrapper):
        """Should return FAQ TTL for FAQ responses."""
        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            ttl = cache._get_ttl_for_type("faq")

        assert ttl == cache.TTL_FAQ

    def test_ttl_for_product_info_type(self, mock_settings, mock_redis_wrapper):
        """Should return product info TTL."""
        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            ttl = cache._get_ttl_for_type("product_info")

        assert ttl == cache.TTL_PRODUCT_INFO

    def test_ttl_for_complex_type(self, mock_settings, mock_redis_wrapper):
        """Should return complex TTL for complex responses."""
        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            ttl = cache._get_ttl_for_type("complex")

        assert ttl == cache.TTL_COMPLEX

    def test_ttl_default_for_unknown_type(self, mock_settings, mock_redis_wrapper):
        """Should return default TTL for unknown type."""
        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            ttl = cache._get_ttl_for_type("unknown")

        assert ttl == cache.TTL_SIMPLE


@pytest.mark.unit
@pytest.mark.cache
class TestCacheInvalidation:
    """Tests for invalidate() method."""

    @pytest.mark.asyncio
    async def test_invalidate_returns_zero_when_disabled(self, mock_settings):
        """Should return 0 when cache is disabled."""
        mock_settings.CACHE_ENABLED = False
        mock_redis_wrapper = Mock()
        mock_redis_wrapper.enabled = False

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            count = await cache.invalidate("*")

        assert count == 0

    @pytest.mark.asyncio
    async def test_invalidate_deletes_matching_keys(self, mock_settings, mock_redis_wrapper):
        """Should delete keys matching pattern."""
        mock_redis_wrapper.keys.return_value = ["ai:resp:key1", "ai:resp:key2"]
        mock_redis_wrapper.delete.return_value = 2

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            count = await cache.invalidate("*")

        assert count == 2
        mock_redis_wrapper.delete.assert_called_once_with("ai:resp:key1", "ai:resp:key2")

    @pytest.mark.asyncio
    async def test_invalidate_returns_zero_when_no_keys(self, mock_settings, mock_redis_wrapper):
        """Should return 0 when no keys match."""
        mock_redis_wrapper.keys.return_value = []

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            count = await cache.invalidate("pattern")

        assert count == 0

    @pytest.mark.asyncio
    async def test_invalidate_handles_error(self, mock_settings, mock_redis_wrapper):
        """Should return 0 on error."""
        mock_redis_wrapper.keys.side_effect = Exception("Connection error")

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            count = await cache.invalidate("*")

        assert count == 0


@pytest.mark.unit
@pytest.mark.cache
class TestCacheMetrics:
    """Tests for metrics tracking."""

    @pytest.mark.asyncio
    async def test_get_metrics_returns_disabled_when_cache_off(self, mock_settings):
        """Should indicate disabled status when cache is off."""
        mock_settings.CACHE_ENABLED = False
        mock_redis_wrapper = Mock()
        mock_redis_wrapper.enabled = False

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            metrics = await cache.get_metrics()

        assert metrics["enabled"] is False

    @pytest.mark.asyncio
    async def test_get_metrics_returns_stats(self, mock_settings, mock_redis_wrapper):
        """Should return hit/miss statistics."""
        mock_redis_wrapper.hgetall.return_value = {
            "hit": "10",
            "miss": "5"
        }

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            metrics = await cache.get_metrics()

        assert metrics["hits"] == 10
        assert metrics["misses"] == 5
        assert metrics["total"] == 15
        assert metrics["hit_rate"] == 66.67

    @pytest.mark.asyncio
    async def test_get_metrics_calculates_hit_rate(self, mock_settings, mock_redis_wrapper):
        """Should calculate hit rate percentage."""
        mock_redis_wrapper.hgetall.return_value = {
            "hit": "75",
            "miss": "25"
        }

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            metrics = await cache.get_metrics()

        assert metrics["hit_rate"] == 75.0

    @pytest.mark.asyncio
    async def test_get_metrics_handles_zero_requests(self, mock_settings, mock_redis_wrapper):
        """Should handle zero requests without division error."""
        mock_redis_wrapper.hgetall.return_value = {}

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            metrics = await cache.get_metrics()

        assert metrics["hit_rate"] == 0.0

    @pytest.mark.asyncio
    async def test_get_metrics_uses_custom_date(self, mock_settings, mock_redis_wrapper):
        """Should query metrics for custom date."""
        mock_redis_wrapper.hgetall.return_value = {}

        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            cache = AIResponseCache()
            await cache.get_metrics("2024-01-15")

        # Check that the correct key was queried
        call_args = mock_redis_wrapper.hgetall.call_args
        assert "2024-01-15" in call_args[0][0]


@pytest.mark.unit
@pytest.mark.cache
class TestGetCacheSingleton:
    """Tests for get_cache() singleton function."""

    def test_returns_singleton_instance(self, mock_settings, mock_redis_wrapper):
        """Should return same cache instance on multiple calls."""
        with patch('app.services.cache.settings', mock_settings), \
             patch('app.services.cache.get_redis_wrapper', return_value=mock_redis_wrapper):
            # Reset singleton
            import app.services.cache
            app.services.cache._cache_instance = None

            cache1 = get_cache()
            cache2 = get_cache()

        assert cache1 is cache2
