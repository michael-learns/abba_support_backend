"""
Synchronous Job Service for ABBA Support Portal

Executes jobs immediately in-process.
Used for development and testing when QStash is not configured.

Warning: This bypasses all async benefits. Only use in development!
"""
from typing import Optional
import logging
import uuid
import httpx
from datetime import datetime

from app.config import settings
from app.services.jobs.base import BackgroundJobBase, JobResult, JobStatus

logger = logging.getLogger(__name__)


class SyncJobService(BackgroundJobBase):
    """
    Synchronous job execution for development.

    Executes jobs immediately by making HTTP requests to handlers.
    Does not support delays or scheduling.
    """

    def __init__(self):
        """Initialize sync job service."""
        self.base_url = settings.BACKEND_URL.rstrip("/")
        self._jobs: dict[str, JobResult] = {}
        self._schedules: dict[str, dict] = {}

        logger.warning(
            "Using SyncJobService - jobs execute immediately in-process. "
            "Set JOB_PROVIDER=qstash for production."
        )

    async def enqueue(
        self,
        handler_url: str,
        payload: dict,
        delay_seconds: int = 0,
        retries: int = 3,
        timeout_seconds: int = 120
    ) -> str:
        """Execute job immediately (ignores delay)."""
        if not handler_url.startswith("/"):
            handler_url = f"/{handler_url}"

        full_url = f"{self.base_url}{handler_url}"
        job_id = str(uuid.uuid4())

        logger.info(f"Sync executing job: {job_id} -> {handler_url}")

        # Store initial status
        self._jobs[job_id] = JobResult(
            job_id=job_id,
            status=JobStatus.PROCESSING,
            attempts=0
        )

        # Execute immediately
        for attempt in range(retries + 1):
            try:
                async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                    response = await client.post(
                        full_url,
                        json=payload,
                        headers={"X-Job-Id": job_id}
                    )

                    if response.status_code < 400:
                        self._jobs[job_id] = JobResult(
                            job_id=job_id,
                            status=JobStatus.COMPLETED,
                            result=response.json() if response.content else None,
                            attempts=attempt + 1
                        )
                        logger.info(f"Job completed: {job_id}")
                        return job_id
                    else:
                        logger.warning(
                            f"Job attempt {attempt + 1} failed: "
                            f"{response.status_code} - {response.text[:100]}"
                        )

            except Exception as e:
                logger.error(f"Job attempt {attempt + 1} error: {e}")

            self._jobs[job_id].attempts = attempt + 1

        # All retries failed
        self._jobs[job_id] = JobResult(
            job_id=job_id,
            status=JobStatus.FAILED,
            error=f"Failed after {retries + 1} attempts",
            attempts=retries + 1
        )

        logger.error(f"Job failed after all retries: {job_id}")
        return job_id

    async def schedule(
        self,
        handler_url: str,
        payload: dict,
        cron: str,
        schedule_id: Optional[str] = None
    ) -> str:
        """
        Register a schedule (not executed - just stored).

        In sync mode, schedules are stored but not executed.
        You must manually trigger them or use actual cron.
        """
        schedule_id = schedule_id or str(uuid.uuid4())

        self._schedules[schedule_id] = {
            "schedule_id": schedule_id,
            "handler_url": handler_url,
            "payload": payload,
            "cron": cron,
            "created_at": datetime.utcnow().isoformat()
        }

        logger.warning(
            f"Schedule registered but NOT active in sync mode: "
            f"{schedule_id} ({cron})"
        )

        return schedule_id

    async def get_status(self, job_id: str) -> JobResult:
        """Get job status from memory."""
        if job_id in self._jobs:
            return self._jobs[job_id]

        return JobResult(
            job_id=job_id,
            status=JobStatus.COMPLETED,  # Assume completed if not tracked
            result=None,
            error=None
        )

    async def cancel(self, job_id: str) -> bool:
        """
        Cancel a job.

        In sync mode, jobs execute immediately so cancellation
        doesn't make sense. Just remove from tracking.
        """
        if job_id in self._jobs:
            del self._jobs[job_id]
            return True
        return False

    def verify_request(
        self,
        body: bytes,
        signature: str,
        url: str
    ) -> bool:
        """No verification in sync mode."""
        return True

    async def trigger_schedule(self, schedule_id: str) -> Optional[str]:
        """
        Manually trigger a registered schedule.

        Use this for testing scheduled jobs in sync mode.
        """
        if schedule_id not in self._schedules:
            logger.error(f"Schedule not found: {schedule_id}")
            return None

        schedule = self._schedules[schedule_id]
        return await self.enqueue(
            handler_url=schedule["handler_url"],
            payload=schedule["payload"]
        )
