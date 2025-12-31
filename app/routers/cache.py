"""
Cache Management Router for ABBA Support Portal

Provides endpoints for managing and monitoring the Redis cache.

Features:
- Cache statistics and metrics
- Manual cache invalidation
- Health checks
- Cache warming (optional)
"""
from fastapi import APIRouter, HTTPException, Depends
from typing import Dict, Any, Optional
from datetime import datetime
import logging

from app.services.cache import get_cache
from app.utils.redis import get_redis_wrapper, redis_health_check
from app.utils.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/cache", tags=["cache"])


# ==============================================================================
# Public Endpoints (require auth)
# ==============================================================================

@router.get("/health")
async def cache_health():
    """
    Check if Redis cache is available and healthy.

    Public endpoint - no auth required for health checks.
    """
    try:
        healthy = await redis_health_check()

        return {
            "healthy": healthy,
            "service": "redis",
            "provider": "upstash",
            "timestamp": datetime.utcnow().isoformat()
        }

    except Exception as e:
        logger.error(f"Health check error: {e}")
        return {
            "healthy": False,
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }


@router.get("/stats", dependencies=[Depends(get_current_user)])
async def get_cache_stats(date: Optional[str] = None):
    """
    Get cache statistics for a specific date.

    Args:
        date: Date string (YYYY-MM-DD), defaults to today

    Returns:
        Cache hit/miss statistics and hit rate
    """
    try:
        cache = get_cache()

        if not cache.enabled:
            return {
                "enabled": False,
                "message": "Cache is not enabled"
            }

        metrics = await cache.get_metrics(date)

        return {
            "enabled": True,
            **metrics,
            "timestamp": datetime.utcnow().isoformat()
        }

    except Exception as e:
        logger.error(f"Failed to get cache stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/info", dependencies=[Depends(get_current_user)])
async def get_cache_info():
    """
    Get general cache information and configuration.

    Returns:
        Cache provider, TTL settings, etc.
    """
    try:
        cache = get_cache()
        redis = get_redis_wrapper()

        if not cache.enabled:
            return {
                "enabled": False,
                "provider": "none"
            }

        # Get Redis info
        info = None
        if redis.enabled:
            try:
                # Upstash Redis doesn't have INFO command, just return basic config
                info = {
                    "provider": "upstash",
                    "connection": "healthy"
                }
            except Exception:
                pass

        return {
            "enabled": True,
            "provider": "upstash-redis",
            "ttl_settings": {
                "simple": cache.TTL_SIMPLE,
                "complex": cache.TTL_COMPLEX,
                "faq": cache.TTL_FAQ,
                "product_info": cache.TTL_PRODUCT_INFO
            },
            "redis_info": info,
            "timestamp": datetime.utcnow().isoformat()
        }

    except Exception as e:
        logger.error(f"Failed to get cache info: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==============================================================================
# Admin Endpoints (cache management)
# ==============================================================================

@router.post("/invalidate", dependencies=[Depends(get_current_user)])
async def invalidate_cache(pattern: str = "*"):
    """
    Invalidate cache entries matching a pattern.

    Args:
        pattern: Pattern to match (e.g., "*" for all, "ai:resp:*" for AI responses)

    Returns:
        Number of keys deleted

    WARNING: This affects all users. Use with caution.
    """
    try:
        cache = get_cache()

        if not cache.enabled:
            return {
                "invalidated": 0,
                "message": "Cache is not enabled"
            }

        count = await cache.invalidate(pattern)

        logger.info(f"Invalidated {count} cache entries with pattern: {pattern}")

        return {
            "invalidated": count,
            "pattern": pattern,
            "timestamp": datetime.utcnow().isoformat()
        }

    except Exception as e:
        logger.error(f"Cache invalidation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/invalidate/client/{client_id}", dependencies=[Depends(get_current_user)])
async def invalidate_client_cache(client_id: str):
    """
    Invalidate all cache entries for a specific client.

    Useful when client data changes and cached responses become stale.
    """
    try:
        cache = get_cache()

        if not cache.enabled:
            return {
                "invalidated": 0,
                "message": "Cache is not enabled"
            }

        context = {"client_id": client_id}
        count = await cache.invalidate_for_context(context)

        logger.info(f"Invalidated cache for client {client_id}")

        return {
            "invalidated": count,
            "client_id": client_id,
            "timestamp": datetime.utcnow().isoformat()
        }

    except Exception as e:
        logger.error(f"Client cache invalidation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/test/set", dependencies=[Depends(get_current_user)])
async def test_cache_set(key: str = "test", value: str = "Hello, Cache!", ttl: int = 60):
    """
    Test endpoint: Set a cache value.

    Useful for testing Redis connectivity.
    """
    try:
        redis = get_redis_wrapper()

        if not redis.enabled:
            return {
                "success": False,
                "message": "Redis is not enabled"
            }

        success = await redis.setex(key, ttl, value)

        return {
            "success": success,
            "key": key,
            "value": value,
            "ttl": ttl,
            "timestamp": datetime.utcnow().isoformat()
        }

    except Exception as e:
        logger.error(f"Cache set error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/test/get", dependencies=[Depends(get_current_user)])
async def test_cache_get(key: str = "test"):
    """
    Test endpoint: Get a cache value.

    Useful for testing Redis connectivity.
    """
    try:
        redis = get_redis_wrapper()

        if not redis.enabled:
            return {
                "success": False,
                "message": "Redis is not enabled"
            }

        value = await redis.get(key)

        return {
            "success": value is not None,
            "key": key,
            "value": value,
            "timestamp": datetime.utcnow().isoformat()
        }

    except Exception as e:
        logger.error(f"Cache get error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/test/delete", dependencies=[Depends(get_current_user)])
async def test_cache_delete(key: str = "test"):
    """
    Test endpoint: Delete a cache value.
    """
    try:
        redis = get_redis_wrapper()

        if not redis.enabled:
            return {
                "success": False,
                "message": "Redis is not enabled"
            }

        count = await redis.delete(key)

        return {
            "success": count > 0,
            "key": key,
            "deleted_count": count,
            "timestamp": datetime.utcnow().isoformat()
        }

    except Exception as e:
        logger.error(f"Cache delete error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==============================================================================
# Cache Analytics
# ==============================================================================

@router.get("/analytics/summary", dependencies=[Depends(get_current_user)])
async def get_cache_analytics_summary():
    """
    Get a summary of cache performance over the last 7 days.

    Returns aggregated metrics for cache hit rate, total requests, etc.
    """
    try:
        cache = get_cache()

        if not cache.enabled:
            return {
                "enabled": False,
                "message": "Cache is not enabled"
            }

        # Get metrics for last 7 days
        from datetime import timedelta

        today = datetime.utcnow().date()
        daily_metrics = []
        total_hits = 0
        total_misses = 0

        for i in range(7):
            date = (today - timedelta(days=i)).strftime("%Y-%m-%d")
            metrics = await cache.get_metrics(date)

            daily_metrics.append({
                "date": date,
                **metrics
            })

            total_hits += metrics.get("hits", 0)
            total_misses += metrics.get("misses", 0)

        total_requests = total_hits + total_misses
        overall_hit_rate = round(total_hits / max(total_requests, 1) * 100, 2)

        return {
            "enabled": True,
            "period": "last_7_days",
            "summary": {
                "total_requests": total_requests,
                "total_hits": total_hits,
                "total_misses": total_misses,
                "overall_hit_rate": overall_hit_rate
            },
            "daily_metrics": daily_metrics,
            "timestamp": datetime.utcnow().isoformat()
        }

    except Exception as e:
        logger.error(f"Cache analytics error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
