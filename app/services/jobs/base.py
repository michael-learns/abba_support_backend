"""
Background Job Base Classes for ABBA Support Portal

Provides abstract interface for background job implementations.
Allows easy switching between providers (QStash, Inngest, etc.)

Migration Path:
1. Implement new provider class extending BackgroundJobBase
2. Add to factory.py
3. Change JOB_PROVIDER environment variable
"""
from abc import ABC, abstractmethod
from typing import Any, Optional
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class JobStatus(str, Enum):
    """Job status values."""
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class JobResult:
    """
    Standardized job result across all providers.

    Attributes:
        job_id: Unique identifier for the job
        status: Current job status
        result: Job execution result (if completed)
        error: Error message (if failed)
        attempts: Number of execution attempts
        metadata: Additional provider-specific data
    """
    job_id: str
    status: JobStatus
    result: Optional[Any] = None
    error: Optional[str] = None
    attempts: int = 0
    metadata: Optional[dict] = None


class BackgroundJobBase(ABC):
    """
    Abstract base class for background job implementations.

    All job providers must implement this interface to ensure
    consistent behavior and easy migration between providers.

    Providers:
    - QStash: Upstash's serverless queue (default)
    - Inngest: Event-driven workflows
    - Sync: Immediate execution (development/testing)
    """

    @abstractmethod
    async def enqueue(
        self,
        handler_url: str,
        payload: dict,
        delay_seconds: int = 0,
        retries: int = 3,
        timeout_seconds: int = 120
    ) -> str:
        """
        Enqueue a job for background processing.

        Args:
            handler_url: Endpoint path that will handle this job
                         (e.g., "/api/jobs/ai-chat")
            payload: JSON-serializable data for the job
            delay_seconds: Delay before processing (default: immediate)
            retries: Number of retry attempts on failure
            timeout_seconds: Maximum execution time

        Returns:
            Job ID string for tracking

        Example:
            job_id = await jobs.enqueue(
                handler_url="/api/jobs/ai-chat",
                payload={"message": "Hello", "user_id": "123"},
                retries=3
            )
        """
        pass

    @abstractmethod
    async def schedule(
        self,
        handler_url: str,
        payload: dict,
        cron: str,
        schedule_id: Optional[str] = None
    ) -> str:
        """
        Schedule a recurring job with cron expression.

        Args:
            handler_url: Endpoint path for the scheduled job
            payload: Data to send each execution
            cron: Cron expression (e.g., "0 * * * *" for hourly)
            schedule_id: Optional ID to update existing schedule

        Returns:
            Schedule ID string

        Example:
            schedule_id = await jobs.schedule(
                handler_url="/api/jobs/summarize",
                payload={"scope": "all"},
                cron="0 2 * * *"  # Daily at 2 AM
            )
        """
        pass

    @abstractmethod
    async def get_status(self, job_id: str) -> JobResult:
        """
        Get the status of a job by ID.

        Args:
            job_id: Job identifier

        Returns:
            JobResult with current status
        """
        pass

    @abstractmethod
    async def cancel(self, job_id: str) -> bool:
        """
        Cancel a pending job.

        Args:
            job_id: Job identifier

        Returns:
            True if cancelled successfully
        """
        pass

    async def enqueue_batch(
        self,
        jobs: list[dict]
    ) -> list[str]:
        """
        Enqueue multiple jobs at once.

        Default implementation calls enqueue() for each job.
        Override for providers with native batch support.

        Args:
            jobs: List of dicts with handler_url, payload, etc.

        Returns:
            List of job IDs
        """
        job_ids = []
        for job in jobs:
            job_id = await self.enqueue(
                handler_url=job["handler_url"],
                payload=job["payload"],
                delay_seconds=job.get("delay_seconds", 0),
                retries=job.get("retries", 3)
            )
            job_ids.append(job_id)
        return job_ids

    def verify_request(
        self,
        body: bytes,
        signature: str,
        url: str
    ) -> bool:
        """
        Verify that an incoming request is from the job provider.

        Default implementation returns True (no verification).
        Override for providers with signature verification.

        Args:
            body: Raw request body
            signature: Signature from request header
            url: Full request URL

        Returns:
            True if request is verified
        """
        logger.warning("Request verification not implemented for this provider")
        return True
