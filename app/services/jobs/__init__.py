"""
Background Jobs Package for ABBA Support Portal

Provides abstraction layer for background job processing:
- QStash (default): Upstash's serverless queue
- Inngest (optional): For complex workflows
- Sync (development): Immediate execution

Usage:
    from app.services.jobs import get_background_jobs

    jobs = get_background_jobs()
    job_id = await jobs.enqueue("/api/jobs/ai-chat", payload)
"""
from app.services.jobs.factory import get_background_jobs, get_job_service, job_service_health_check
from app.services.jobs.base import BackgroundJobBase, JobResult, JobStatus

__all__ = [
    "get_background_jobs",
    "get_job_service",
    "job_service_health_check",
    "BackgroundJobBase",
    "JobResult",
    "JobStatus"
]
