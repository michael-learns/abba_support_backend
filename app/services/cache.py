"""
AI Response Cache Service for ABBA Support Portal

Caches AI responses to reduce API calls and improve response times.
Uses semantic-aware caching with context hashing for personalization.

Features:
- Normalized message key generation
- Context-aware caching (client_id, organization_id)
- Configurable TTL by response type
- Cache metrics tracking
- Graceful degradation when Redis unavailable
"""
import json
import hashlib
from typing import Optional, Dict, Any
from datetime import datetime
import logging

from app.utils.redis import get_redis_wrapper
from app.config import settings

logger = logging.getLogger(__name__)


class AIResponseCache:
    """
    Cache service for AI responses to reduce API calls.

    Implements a normalized caching strategy where similar queries
    map to the same cache key, improving hit rates.
    """

    # TTL by response type (seconds)
    TTL_SIMPLE = 3600       # 1 hour for simple queries (FAQs, greetings)
    TTL_COMPLEX = 1800      # 30 minutes for complex responses
    TTL_FAQ = 86400         # 24 hours for FAQ responses
    TTL_PRODUCT_INFO = 7200 # 2 hours for product information

    # Key prefixes
    PREFIX = "ai:resp:"
    METRICS_KEY = "ai:cache:metrics"

    def __init__(self):
        self.redis = get_redis_wrapper()
        self.enabled = self.redis.enabled and settings.CACHE_ENABLED

        if not self.enabled:
            logger.warning("AI Response Cache is disabled")

    def _normalize_message(self, message: str) -> str:
        """
        Normalize a message for cache key generation.

        - Lowercase
        - Strip whitespace
        - Truncate to 500 chars
        - Remove excessive spaces
        """
        normalized = message.lower().strip()
        # Collapse multiple spaces
        normalized = " ".join(normalized.split())
        return normalized[:500]

    def _hash_context(self, context: Dict[str, Any]) -> str:
        """
        Create hash of relevant context for cache key.

        Only includes fields that affect response personalization.
        """
        relevant = {
            "client_id": str(context.get("client_id", "")),
            "organization_id": str(context.get("organization_id", ""))
        }
        content = json.dumps(relevant, sort_keys=True)
        return hashlib.md5(content.encode()).hexdigest()[:8]

    def _make_key(self, message: str, context_hash: str = "") -> str:
        """
        Generate cache key from normalized message and context hash.

        Key format: ai:resp:{sha256_hash[:24]}
        """
        normalized = self._normalize_message(message)
        content = f"{normalized}:{context_hash}"
        key_hash = hashlib.sha256(content.encode()).hexdigest()[:24]
        return f"{self.PREFIX}{key_hash}"

    async def get(
        self,
        message: str,
        context: Dict[str, Any] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Get cached response if available.

        Args:
            message: The user's message
            context: Context dict with client_id, organization_id, etc.

        Returns:
            Cached response dict or None if not found
        """
        if not self.enabled:
            return None

        try:
            context_hash = self._hash_context(context or {})
            key = self._make_key(message, context_hash)

            cached = await self.redis.get(key)

            if cached:
                await self._track_metric("hit")
                logger.debug(f"Cache HIT for key: {key[:30]}...")
                return json.loads(cached)

            await self._track_metric("miss")
            logger.debug(f"Cache MISS for key: {key[:30]}...")
            return None

        except json.JSONDecodeError as e:
            logger.error(f"Cache JSON decode error: {e}")
            return None
        except Exception as e:
            logger.error(f"Cache get error: {e}")
            return None

    async def set(
        self,
        message: str,
        response: Dict[str, Any],
        context: Dict[str, Any] = None,
        ttl: int = None,
        response_type: str = None
    ) -> bool:
        """
        Cache an AI response.

        Args:
            message: The user's message
            response: The AI response to cache
            context: Context dict for personalization
            ttl: Optional custom TTL in seconds
            response_type: Type of response for default TTL selection
                          ("simple", "complex", "faq", "product_info")

        Returns:
            True if cached successfully, False otherwise
        """
        if not self.enabled:
            return False

        try:
            context_hash = self._hash_context(context or {})
            key = self._make_key(message, context_hash)

            # Determine TTL
            if ttl is None:
                ttl = self._get_ttl_for_type(response_type)

            # Add cache metadata to response
            cache_data = {
                **response,
                "_cached_at": datetime.utcnow().isoformat(),
                "_ttl": ttl
            }

            success = await self.redis.setex(key, ttl, json.dumps(cache_data))

            if success:
                logger.debug(f"Cached response for key: {key[:30]}... (TTL: {ttl}s)")

            return success

        except Exception as e:
            logger.error(f"Cache set error: {e}")
            return False

    def _get_ttl_for_type(self, response_type: str = None) -> int:
        """Get appropriate TTL based on response type."""
        if response_type == "simple":
            return self.TTL_SIMPLE
        elif response_type == "faq":
            return self.TTL_FAQ
        elif response_type == "product_info":
            return self.TTL_PRODUCT_INFO
        elif response_type == "complex":
            return self.TTL_COMPLEX
        else:
            return self.TTL_SIMPLE  # Default

    async def invalidate(self, pattern: str = "*") -> int:
        """
        Invalidate cache entries matching pattern.

        Args:
            pattern: Pattern to match (e.g., "*" for all)

        Returns:
            Number of keys deleted
        """
        if not self.enabled:
            return 0

        try:
            search_pattern = f"{self.PREFIX}{pattern}"
            keys = await self.redis.keys(search_pattern)

            if keys:
                count = await self.redis.delete(*keys)
                logger.info(f"Invalidated {count} cache entries matching: {pattern}")
                return count

            return 0

        except Exception as e:
            logger.error(f"Cache invalidate error: {e}")
            return 0

    async def invalidate_for_context(self, context: Dict[str, Any]) -> int:
        """
        Invalidate all cache entries for a specific context.

        Useful when client data changes and cached responses become stale.
        """
        # Note: This requires scanning all keys, which is expensive.
        # For production, consider using a secondary index or tags.
        logger.warning("Context-based invalidation not fully implemented - invalidating all")
        return await self.invalidate("*")

    async def _track_metric(self, metric_type: str):
        """
        Track cache metrics (hits, misses).

        Stored in Redis hash with daily granularity.
        """
        if not self.enabled:
            return

        try:
            today = datetime.utcnow().strftime("%Y-%m-%d")
            await self.redis.hincrby(f"{self.METRICS_KEY}:{today}", metric_type, 1)
        except Exception:
            pass  # Metrics are non-critical

    async def get_metrics(self, date: str = None) -> Dict[str, Any]:
        """
        Get cache metrics for a specific date.

        Args:
            date: Date string (YYYY-MM-DD), defaults to today

        Returns:
            Dict with hits, misses, and hit_rate
        """
        if not self.enabled:
            return {"hits": 0, "misses": 0, "hit_rate": 0.0, "enabled": False}

        try:
            date = date or datetime.utcnow().strftime("%Y-%m-%d")
            metrics = await self.redis.hgetall(f"{self.METRICS_KEY}:{date}")

            hits = int(metrics.get("hit", 0))
            misses = int(metrics.get("miss", 0))
            total = hits + misses

            return {
                "date": date,
                "hits": hits,
                "misses": misses,
                "total": total,
                "hit_rate": round(hits / max(total, 1) * 100, 2),
                "enabled": True
            }

        except Exception as e:
            logger.error(f"Get metrics error: {e}")
            return {"hits": 0, "misses": 0, "hit_rate": 0.0, "error": str(e)}


# Singleton instance
_cache_instance: Optional[AIResponseCache] = None


def get_cache() -> AIResponseCache:
    """Get the AI response cache singleton."""
    global _cache_instance
    if _cache_instance is None:
        _cache_instance = AIResponseCache()
    return _cache_instance
