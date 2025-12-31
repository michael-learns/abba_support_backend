"""
Metrics and Monitoring Router for ABBA Support Portal

Provides endpoints for:
- Cache metrics (hit rate, requests)
- AI model usage statistics
- Rate limit statistics
- System health summary

Designed for integration with monitoring tools (Prometheus, Datadog, etc.)
"""
from fastapi import APIRouter, Depends, HTTPException
from typing import Dict, Any
from datetime import datetime, timedelta
import logging

from app.config import settings
from app.utils.auth import get_current_user
from app.services.cache import get_cache
from app.services.jobs import get_background_jobs, job_service_health_check
from app.utils.redis import get_redis_wrapper, redis_health_check

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/metrics", tags=["Metrics"])


async def require_admin_or_internal(user: dict = Depends(get_current_user)):
    """Dependency to restrict metrics to admins."""
    if user.get("role") not in ["admin", "agent"]:
        raise HTTPException(
            status_code=403,
            detail="Metrics access requires admin or agent role"
        )
    return user


@router.get("")
async def get_metrics_summary(
    _user: dict = Depends(require_admin_or_internal)
) -> Dict[str, Any]:
    """
    Get summary of all metrics.

    Returns aggregated metrics for monitoring dashboards.
    """
    cache_metrics = await get_cache_metrics()
    rate_limit_metrics = await get_rate_limit_metrics()
    system_metrics = await get_system_metrics()

    return {
        "timestamp": datetime.utcnow().isoformat(),
        "environment": settings.ENVIRONMENT,
        "cache": cache_metrics,
        "rate_limits": rate_limit_metrics,
        "system": system_metrics
    }


@router.get("/cache")
async def get_cache_metrics(
    date: str = None,
    _user: dict = Depends(require_admin_or_internal)
) -> Dict[str, Any]:
    """
    Get cache metrics for a specific date.

    Args:
        date: Date string (YYYY-MM-DD), defaults to today
    """
    cache = get_cache()
    metrics = await cache.get_metrics(date)

    return {
        "type": "cache",
        "timestamp": datetime.utcnow().isoformat(),
        **metrics
    }


@router.get("/cache/history")
async def get_cache_history(
    days: int = 7,
    _user: dict = Depends(require_admin_or_internal)
) -> Dict[str, Any]:
    """
    Get cache metrics history for the past N days.
    """
    cache = get_cache()
    history = []

    for i in range(days):
        date = (datetime.utcnow() - timedelta(days=i)).strftime("%Y-%m-%d")
        metrics = await cache.get_metrics(date)
        history.append({
            "date": date,
            **metrics
        })

    return {
        "type": "cache_history",
        "days": days,
        "history": history
    }


@router.get("/rate-limits")
async def get_rate_limit_metrics(
    _user: dict = Depends(require_admin_or_internal)
) -> Dict[str, Any]:
    """
    Get rate limiting statistics.
    """
    redis = get_redis_wrapper()

    if not redis.enabled:
        return {
            "type": "rate_limits",
            "enabled": False,
            "message": "Redis not configured"
        }

    try:
        # Get rate limit keys count
        ai_keys = await redis.keys("ratelimit:ai:*")
        expensive_keys = await redis.keys("ratelimit:expensive:*")

        return {
            "type": "rate_limits",
            "enabled": True,
            "timestamp": datetime.utcnow().isoformat(),
            "active_limits": {
                "ai_endpoints": len(ai_keys),
                "expensive_operations": len(expensive_keys)
            },
            "config": {
                "requests_per_minute": settings.RATE_LIMIT_REQUESTS_PER_MINUTE
            }
        }

    except Exception as e:
        logger.error(f"Error getting rate limit metrics: {e}")
        return {
            "type": "rate_limits",
            "enabled": True,
            "error": str(e)
        }


@router.get("/system")
async def get_system_metrics(
    _user: dict = Depends(require_admin_or_internal)
) -> Dict[str, Any]:
    """
    Get system health and status metrics including performance monitoring.
    """
    # Check Redis
    redis_healthy = await redis_health_check()

    # Check job service
    job_status = await job_service_health_check()

    # Check if OpenRouter is configured
    openrouter_configured = (
        settings.USE_OPENROUTER
        and settings.OPENROUTER_API_KEY is not None
    )

    # Get performance metrics from monitoring middleware
    try:
        from app.middleware.monitoring import get_metrics
        performance_metrics = get_metrics()
    except Exception as e:
        logger.warning(f"Could not get performance metrics: {e}")
        performance_metrics = None

    response = {
        "type": "system",
        "timestamp": datetime.utcnow().isoformat(),
        "environment": settings.ENVIRONMENT,
        "services": {
            "redis": {
                "status": "healthy" if redis_healthy else "unavailable",
                "configured": settings.UPSTASH_REDIS_URL is not None
            },
            "jobs": job_status,
            "openrouter": {
                "configured": openrouter_configured,
                "use_enabled": settings.USE_OPENROUTER
            },
            "cache": {
                "enabled": settings.CACHE_ENABLED
            }
        },
        "config": {
            "log_level": settings.LOG_LEVEL,
            "job_provider": settings.JOB_PROVIDER,
            "vector_provider": settings.VECTOR_PROVIDER
        }
    }

    # Add performance metrics if available
    if performance_metrics:
        response["performance"] = performance_metrics

        # Add scaling recommendations
        scaling_alerts = []
        if performance_metrics.get("cpu_percent", 0) > 85:
            scaling_alerts.append("HIGH CPU - Consider adding replicas")
        if performance_metrics.get("memory_percent", 0) > 85:
            scaling_alerts.append("HIGH MEMORY - Consider adding replicas")
        if performance_metrics.get("p95_response_time_ms", 0) > 5000:
            scaling_alerts.append("SLOW RESPONSES - Consider scaling")
        if performance_metrics.get("active_requests", 0) > 50:
            scaling_alerts.append("HIGH CONCURRENT LOAD - Monitor for scaling")

        response["scaling_alerts"] = scaling_alerts

    return response


@router.get("/ai-models")
async def get_ai_model_metrics(
    _user: dict = Depends(require_admin_or_internal)
) -> Dict[str, Any]:
    """
    Get AI model usage and configuration.

    Note: Detailed usage metrics require integration with
    AI provider dashboards (OpenRouter, Anthropic, etc.)
    """
    from app.services.llm_service import LLMService

    return {
        "type": "ai_models",
        "timestamp": datetime.utcnow().isoformat(),
        "openrouter_enabled": settings.USE_OPENROUTER,
        "configured_models": {
            "tier_1_simple": settings.MODEL_SIMPLE,
            "tier_2_classifier": settings.MODEL_CLASSIFIER,
            "tier_3_reasoning": settings.MODEL_REASONING,
            "tier_4_tools": settings.MODEL_TOOLS
        },
        "fallback_models": {
            "anthropic": settings.ANTHROPIC_MODEL,
            "gemini": settings.GEMINI_MODEL
        }
    }


@router.post("/cache/invalidate")
async def invalidate_cache(
    pattern: str = "*",
    _user: dict = Depends(require_admin_or_internal)
) -> Dict[str, Any]:
    """
    Invalidate cache entries matching a pattern.

    Args:
        pattern: Pattern to match (default: * for all)

    Warning: This can significantly increase AI API costs
    as cached responses will need to be regenerated.
    """
    cache = get_cache()
    count = await cache.invalidate(pattern)

    logger.warning(
        f"Cache invalidated by {_user.get('id')}: "
        f"pattern='{pattern}', count={count}"
    )

    return {
        "action": "cache_invalidate",
        "pattern": pattern,
        "invalidated_count": count,
        "timestamp": datetime.utcnow().isoformat()
    }
