"""
Structured Logging Configuration for ABBA Support Portal

Provides:
- JSON-formatted logs for production (machine-parseable)
- Pretty console output for development
- Request context tracking (request_id, user_id)
- Performance timing

Usage:
    from app.utils.logging import get_logger, configure_logging

    # Configure once at startup
    configure_logging()

    # Get a logger
    logger = get_logger(__name__)
    logger.info("Processing request", user_id="123", action="chat")
"""
import logging
import sys
from typing import Optional, Any
from datetime import datetime
from contextvars import ContextVar
import uuid

from app.config import settings

# Context variable for request-scoped data
request_context: ContextVar[dict] = ContextVar("request_context", default={})


def configure_logging():
    """
    Configure structured logging for the application.

    In production: JSON output for log aggregation
    In development: Pretty console output
    """
    try:
        import structlog

        # Determine if we should use JSON or console rendering
        is_production = settings.ENVIRONMENT == "production"

        # Configure processors
        shared_processors = [
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            _add_request_context,
        ]

        if is_production:
            # JSON for production (structured logs)
            shared_processors.append(structlog.processors.JSONRenderer())
        else:
            # Pretty console for development
            shared_processors.append(structlog.dev.ConsoleRenderer(colors=True))

        structlog.configure(
            processors=shared_processors,
            context_class=dict,
            logger_factory=structlog.stdlib.LoggerFactory(),
            wrapper_class=structlog.stdlib.BoundLogger,
            cache_logger_on_first_use=True,
        )

        # Configure standard library logging
        log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

        logging.basicConfig(
            format="%(message)s",
            stream=sys.stdout,
            level=log_level,
        )

        # Set level for noisy libraries
        logging.getLogger("httpx").setLevel(logging.WARNING)
        logging.getLogger("httpcore").setLevel(logging.WARNING)
        logging.getLogger("urllib3").setLevel(logging.WARNING)

    except ImportError:
        # Fallback to basic logging if structlog not installed
        log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
        logging.basicConfig(
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            level=log_level,
        )


def _add_request_context(logger, method_name, event_dict):
    """Processor to add request context to log entries."""
    ctx = request_context.get()
    if ctx:
        event_dict.update(ctx)
    return event_dict


def get_logger(name: str = None):
    """
    Get a configured logger instance.

    Args:
        name: Logger name (usually __name__)

    Returns:
        Configured logger
    """
    try:
        import structlog
        return structlog.get_logger(name)
    except ImportError:
        return logging.getLogger(name)


def set_request_context(**kwargs):
    """
    Set request context for the current request.

    Call at the beginning of request handling to add
    context that will be included in all log entries.

    Example:
        set_request_context(
            request_id="abc123",
            user_id="user-456",
            organization_id="org-789"
        )
    """
    ctx = request_context.get()
    ctx.update(kwargs)
    request_context.set(ctx)


def clear_request_context():
    """Clear the request context."""
    request_context.set({})


def generate_request_id() -> str:
    """Generate a unique request ID."""
    return str(uuid.uuid4())[:8]


class LogContext:
    """
    Context manager for request-scoped logging.

    Usage:
        async with LogContext(request_id="abc123", user_id="456"):
            logger.info("Processing request")
            # All logs within this block will have request_id and user_id
    """

    def __init__(self, request_id: Optional[str] = None, **kwargs):
        self.request_id = request_id or generate_request_id()
        self.extra_context = kwargs
        self._saved_context = {}

    def __enter__(self):
        self._saved_context = request_context.get().copy()
        set_request_context(
            request_id=self.request_id,
            **self.extra_context
        )
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        request_context.set(self._saved_context)
        return False

    async def __aenter__(self):
        return self.__enter__()

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return self.__exit__(exc_type, exc_val, exc_tb)

    def bind(self, **kwargs):
        """Add additional context."""
        set_request_context(**kwargs)
        return self


class Timer:
    """
    Simple timer for measuring operation duration.

    Usage:
        with Timer() as t:
            do_something()
        logger.info("Operation complete", duration_ms=t.elapsed_ms)
    """

    def __init__(self):
        self.start_time = None
        self.end_time = None

    def __enter__(self):
        self.start_time = datetime.utcnow()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.end_time = datetime.utcnow()
        return False

    @property
    def elapsed_ms(self) -> float:
        """Get elapsed time in milliseconds."""
        if self.start_time is None:
            return 0

        end = self.end_time or datetime.utcnow()
        delta = end - self.start_time
        return delta.total_seconds() * 1000

    @property
    def elapsed_seconds(self) -> float:
        """Get elapsed time in seconds."""
        return self.elapsed_ms / 1000
