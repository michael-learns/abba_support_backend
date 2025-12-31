"""
Health Check Router for ABBA Support Portal API

Provides endpoints for:
- Basic health check (for load balancers)
- Detailed readiness check (validates dependencies)
- Liveness check (verifies process is responsive)
"""
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from datetime import datetime
import logging
from typing import Dict, Any

router = APIRouter(tags=["Health"])
logger = logging.getLogger(__name__)

# Version info - update with releases
VERSION = "1.1.0"
SERVICE_NAME = "abba-support-api"


@router.get("/health")
async def health_check() -> Dict[str, Any]:
    """
    Basic health check - returns immediately.

    Used by load balancers and container orchestrators (Docker, Railway)
    to verify the service is running.
    """
    return {
        "status": "healthy",
        "service": SERVICE_NAME,
        "version": VERSION,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/health/ready")
async def readiness_check() -> Dict[str, Any]:
    """
    Detailed readiness check - validates all dependencies.

    Used to verify the service is ready to accept traffic.
    Returns 503 if any critical dependency is unavailable.
    """
    checks = {
        "supabase": {"status": "unknown", "latency_ms": None},
        "redis": {"status": "unknown", "latency_ms": None},
        "vector": {"status": "unknown", "latency_ms": None},
        "qstash": {"status": "unknown", "latency_ms": None},
        "embedding_model": {"status": "unknown", "latency_ms": None}
    }

    start_total = datetime.utcnow()

    # Check Supabase connection
    try:
        start = datetime.utcnow()
        from app.utils.supabase import get_supabase_client
        client = get_supabase_client()
        # Simple query to verify connection
        client.table("users").select("id").limit(1).execute()
        latency = (datetime.utcnow() - start).total_seconds() * 1000
        checks["supabase"] = {"status": "healthy", "latency_ms": round(latency, 2)}
    except Exception as e:
        logger.error(f"Supabase health check failed: {e}")
        checks["supabase"] = {"status": "unhealthy", "error": str(e)[:100]}

    # Check Redis connection (Phase 2 - optional)
    try:
        start = datetime.utcnow()
        from app.utils.redis import get_redis, redis_health_check
        redis = get_redis()
        if redis is None:
            checks["redis"] = {"status": "not_configured"}
        else:
            is_healthy = await redis_health_check()
            latency = (datetime.utcnow() - start).total_seconds() * 1000
            if is_healthy:
                checks["redis"] = {"status": "healthy", "latency_ms": round(latency, 2)}
            else:
                checks["redis"] = {"status": "unhealthy"}
    except ImportError:
        checks["redis"] = {"status": "not_configured"}
    except Exception as e:
        logger.error(f"Redis health check failed: {e}")
        checks["redis"] = {"status": "unhealthy", "error": str(e)[:100]}

    # Check Upstash Vector connection (optional)
    try:
        start = datetime.utcnow()
        from app.utils.vector import get_vector_client, vector_health_check
        vector = get_vector_client()
        if vector is None:
            checks["vector"] = {"status": "not_configured"}
        else:
            is_healthy = await vector_health_check()
            latency = (datetime.utcnow() - start).total_seconds() * 1000
            if is_healthy:
                checks["vector"] = {"status": "healthy", "latency_ms": round(latency, 2)}
            else:
                checks["vector"] = {"status": "unhealthy"}
    except ImportError:
        checks["vector"] = {"status": "not_configured"}
    except Exception as e:
        logger.error(f"Vector health check failed: {e}")
        checks["vector"] = {"status": "unhealthy", "error": str(e)[:100]}

    # Check QStash connection (optional)
    try:
        from app.services.jobs import get_background_jobs
        from app.config import settings
        jobs = get_background_jobs()
        if not settings.QSTASH_TOKEN:
            checks["qstash"] = {"status": "not_configured"}
        else:
            # QStash doesn't have a ping endpoint, check if client initializes
            if jobs:
                checks["qstash"] = {"status": "configured"}
            else:
                checks["qstash"] = {"status": "unhealthy"}
    except ImportError:
        checks["qstash"] = {"status": "not_configured"}
    except Exception as e:
        logger.error(f"QStash health check failed: {e}")
        checks["qstash"] = {"status": "unhealthy", "error": str(e)[:100]}

    # Check embedding model is loaded
    try:
        start = datetime.utcnow()
        from app.utils.embeddings import EmbeddingService
        embedding_service = EmbeddingService()
        # Quick test embedding
        test_result = embedding_service.generate("health check")
        if test_result and len(test_result) == 384:  # Expected dimension
            latency = (datetime.utcnow() - start).total_seconds() * 1000
            checks["embedding_model"] = {"status": "healthy", "latency_ms": round(latency, 2)}
        else:
            checks["embedding_model"] = {"status": "unhealthy", "error": "Invalid embedding dimension"}
    except Exception as e:
        logger.error(f"Embedding model health check failed: {e}")
        checks["embedding_model"] = {"status": "unhealthy", "error": str(e)[:100]}

    # Determine overall status
    critical_services = ["supabase", "embedding_model"]  # Redis is optional
    all_critical_healthy = all(
        checks[svc]["status"] == "healthy"
        for svc in critical_services
    )

    total_latency = (datetime.utcnow() - start_total).total_seconds() * 1000

    response = {
        "status": "ready" if all_critical_healthy else "not_ready",
        "service": SERVICE_NAME,
        "version": VERSION,
        "timestamp": datetime.utcnow().isoformat(),
        "checks": checks,
        "total_check_time_ms": round(total_latency, 2)
    }

    if not all_critical_healthy:
        raise HTTPException(status_code=503, detail=response)

    return response


@router.get("/health/live")
async def liveness_check() -> Dict[str, Any]:
    """
    Liveness check - verifies the process is responsive.

    Used by container orchestrators to determine if the container
    needs to be restarted. Should return quickly without checking
    external dependencies.
    """
    return {
        "status": "alive",
        "service": SERVICE_NAME,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/health/version")
async def version_info() -> Dict[str, Any]:
    """
    Return version and build information.
    """
    import sys
    from app.config import settings

    return {
        "service": SERVICE_NAME,
        "version": VERSION,
        "environment": settings.ENVIRONMENT,
        "python_version": sys.version.split()[0],
        "timestamp": datetime.utcnow().isoformat()
    }
