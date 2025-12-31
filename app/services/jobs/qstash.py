"""
Upstash QStash Implementation for ABBA Support Portal

QStash is Upstash's serverless message queue with:
- HTTP-based job delivery
- Automatic retries with exponential backoff
- Request signing for security
- Schedule support (cron jobs)
- Dead letter queue for failed jobs

Features:
- Serverless: No infrastructure to manage
- Pay-per-use: Only pay for messages sent
- Reliable: Built-in retries and DLQ
"""
from typing import Optional
import logging

from app.config import settings
from app.services.jobs.base import BackgroundJobBase, JobResult, JobStatus

logger = logging.getLogger(__name__)


class QStashJobService(BackgroundJobBase):
    """
    Upstash QStash implementation for background jobs.

    QStash delivers jobs via HTTP POST to your endpoints,
    with automatic retries and signature verification.
    """

    def __init__(self):
        """Initialize QStash client."""
        if not settings.QSTASH_TOKEN:
            raise ValueError("QSTASH_TOKEN not configured")

        try:
            from upstash_qstash import Client
            from upstash_qstash.receiver import Receiver

            self.client = Client(token=settings.QSTASH_TOKEN)
            self.base_url = settings.BACKEND_URL.rstrip("/")

            # Initialize receiver for signature verification
            if settings.QSTASH_CURRENT_SIGNING_KEY:
                self.receiver = Receiver(
                    current_signing_key=settings.QSTASH_CURRENT_SIGNING_KEY,
                    next_signing_key=settings.QSTASH_NEXT_SIGNING_KEY or ""
                )
            else:
                self.receiver = None
                logger.warning("QStash signature verification not configured")

            logger.info(f"QStash job service initialized (base: {self.base_url})")

        except ImportError:
            raise ImportError("upstash-qstash package not installed. Run: pip install upstash-qstash")

    async def enqueue(
        self,
        handler_url: str,
        payload: dict,
        delay_seconds: int = 0,
        retries: int = 3,
        timeout_seconds: int = 120
    ) -> str:
        """Enqueue a job to QStash."""
        # Ensure handler_url starts with /
        if not handler_url.startswith("/"):
            handler_url = f"/{handler_url}"

        full_url = f"{self.base_url}{handler_url}"

        try:
            # Build publish parameters
            publish_kwargs = {
                "url": full_url,
                "body": payload,
                "retries": retries,
                "content_type": "application/json"
            }

            # Add delay if specified
            if delay_seconds > 0:
                publish_kwargs["delay"] = f"{delay_seconds}s"

            # Add timeout header
            publish_kwargs["headers"] = {
                "Upstash-Timeout": str(timeout_seconds)
            }

            response = self.client.publish_json(**publish_kwargs)

            logger.info(
                f"Job enqueued: {response.message_id} -> {handler_url}"
            )
            return response.message_id

        except Exception as e:
            logger.error(f"Failed to enqueue job to {handler_url}: {e}")
            raise

    async def schedule(
        self,
        handler_url: str,
        payload: dict,
        cron: str,
        schedule_id: Optional[str] = None
    ) -> str:
        """Create or update a scheduled job."""
        if not handler_url.startswith("/"):
            handler_url = f"/{handler_url}"

        full_url = f"{self.base_url}{handler_url}"

        try:
            # Delete existing schedule if updating
            if schedule_id:
                try:
                    self.client.schedules.delete(schedule_id)
                    logger.info(f"Deleted existing schedule: {schedule_id}")
                except Exception:
                    pass  # Schedule may not exist

            # Create new schedule
            schedule = self.client.schedules.create(
                destination=full_url,
                cron=cron,
                body=payload,
                content_type="application/json"
            )

            logger.info(
                f"Schedule created: {schedule.schedule_id} ({cron}) -> {handler_url}"
            )
            return schedule.schedule_id

        except Exception as e:
            logger.error(f"Failed to create schedule: {e}")
            raise

    async def get_status(self, job_id: str) -> JobResult:
        """
        Get job status.

        Note: QStash doesn't provide direct status lookup for messages.
        Status is typically determined via delivery callbacks.
        For pending messages, we can check the message queue.
        """
        try:
            # Try to get message info
            # This only works for messages still in the queue
            message = self.client.messages.get(job_id)

            if message:
                return JobResult(
                    job_id=job_id,
                    status=JobStatus.QUEUED,
                    attempts=0,
                    metadata={"message": vars(message)}
                )

        except Exception:
            # Message not found in queue - assume delivered or failed
            pass

        return JobResult(
            job_id=job_id,
            status=JobStatus.PROCESSING,  # Unknown - assume processing
            result=None,
            error=None
        )

    async def cancel(self, job_id: str) -> bool:
        """Cancel a pending job (message)."""
        try:
            self.client.messages.delete(job_id)
            logger.info(f"Job cancelled: {job_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to cancel job {job_id}: {e}")
            return False

    def verify_request(
        self,
        body: bytes,
        signature: str,
        url: str
    ) -> bool:
        """
        Verify that a request came from QStash.

        QStash signs all requests with HMAC-SHA256.
        Always verify in production!

        Args:
            body: Raw request body
            signature: Upstash-Signature header value
            url: Full request URL

        Returns:
            True if request is valid
        """
        if not self.receiver:
            logger.warning("Signature verification skipped - not configured")
            return True

        try:
            self.receiver.verify(
                body=body,
                signature=signature,
                url=url
            )
            return True

        except Exception as e:
            logger.error(f"QStash signature verification failed: {e}")
            return False

    async def list_schedules(self) -> list[dict]:
        """List all active schedules."""
        try:
            schedules = self.client.schedules.list()
            return [
                {
                    "schedule_id": s.schedule_id,
                    "cron": s.cron,
                    "destination": s.destination,
                    "created_at": getattr(s, "created_at", None)
                }
                for s in schedules
            ]
        except Exception as e:
            logger.error(f"Failed to list schedules: {e}")
            return []

    async def delete_schedule(self, schedule_id: str) -> bool:
        """Delete a schedule."""
        try:
            self.client.schedules.delete(schedule_id)
            logger.info(f"Schedule deleted: {schedule_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete schedule {schedule_id}: {e}")
            return False
