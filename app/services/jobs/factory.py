"""
Job Service Factory for ABBA Support Portal

Provides singleton job service based on configuration.
Allows easy switching between providers via JOB_PROVIDER setting.

Available Providers:
- qstash: Upstash QStash (production)
- sync: Synchronous execution (development)
- inngest: Inngest (future, for complex workflows)
"""
from typing import Optional
import logging

from app.config import settings
from app.services.jobs.base import BackgroundJobBase

logger = logging.getLogger(__name__)

# Singleton instance
_job_service: Optional[BackgroundJobBase] = None


def get_job_service() -> BackgroundJobBase:
    """
    Factory function to get the configured job service.

    Set JOB_PROVIDER in settings:
    - "qstash" (default): Upstash QStash
    - "sync": Synchronous execution (development/testing)
    - "inngest": Inngest (not yet implemented)

    Returns:
        Configured job service instance

    Raises:
        ValueError: If unknown provider specified
        ImportError: If required package not installed
    """
    provider = (settings.JOB_PROVIDER or "qstash").lower()

    logger.info(f"Initializing job service: {provider}")

    if provider == "qstash":
        from app.services.jobs.qstash import QStashJobService
        return QStashJobService()

    elif provider == "sync":
        from app.services.jobs.sync_jobs import SyncJobService
        return SyncJobService()

    elif provider == "inngest":
        raise NotImplementedError(
            "Inngest provider not yet implemented. "
            "Use qstash or sync for now."
        )

    else:
        raise ValueError(
            f"Unknown job provider: {provider}. "
            f"Valid options: qstash, sync, inngest"
        )


def get_background_jobs() -> BackgroundJobBase:
    """
    Get singleton job service instance.

    Creates the service on first call, returns cached instance thereafter.
    Falls back to sync service if configured provider fails.

    Returns:
        Job service instance
    """
    global _job_service

    if _job_service is not None:
        return _job_service

    try:
        _job_service = get_job_service()
        return _job_service

    except Exception as e:
        logger.error(f"Failed to initialize job service: {e}")

        # Fall back to sync execution
        logger.warning("Falling back to sync job service")
        from app.services.jobs.sync_jobs import SyncJobService
        _job_service = SyncJobService()
        return _job_service


def reset_job_service():
    """
    Reset the job service singleton.

    Useful for testing or reconfiguration.
    """
    global _job_service
    _job_service = None
    logger.info("Job service singleton reset")


async def job_service_health_check() -> dict:
    """
    Check job service health.

    Returns:
        Dict with provider and status
    """
    try:
        service = get_background_jobs()

        return {
            "provider": settings.JOB_PROVIDER or "qstash",
            "status": "healthy",
            "type": type(service).__name__
        }

    except Exception as e:
        return {
            "provider": settings.JOB_PROVIDER or "qstash",
            "status": "unhealthy",
            "error": str(e)
        }
