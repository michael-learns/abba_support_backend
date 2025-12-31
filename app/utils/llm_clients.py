"""
OpenRouter LLM Client for ABBA Support Portal

Provides unified access to all LLM providers through OpenRouter:
- OpenAI (GPT-4o Mini)
- Anthropic (Claude Sonnet)
- Google (Gemini Flash-Lite, Gemini 2.5 Flash)

Benefits:
- Single API key for all providers
- Unified billing
- OpenAI-compatible SDK
- Built-in fallbacks and retries
"""
from typing import Optional
import logging

from app.config import settings

logger = logging.getLogger(__name__)

# OpenRouter client singleton
_openrouter_client = None


class OpenRouterClient:
    """
    Singleton OpenRouter client - unified access to all LLM providers.

    Uses the OpenAI SDK with OpenRouter's base URL for compatibility.
    """

    _instance = None

    @classmethod
    def get_client(cls):
        """Get or create the OpenRouter client."""
        if cls._instance is None:
            if not settings.OPENROUTER_API_KEY:
                logger.warning("OPENROUTER_API_KEY not configured - OpenRouter disabled")
                return None

            try:
                from openai import AsyncOpenAI

                cls._instance = AsyncOpenAI(
                    base_url="https://openrouter.ai/api/v1",
                    api_key=settings.OPENROUTER_API_KEY,
                    default_headers={
                        "HTTP-Referer": settings.FRONTEND_URL,
                        "X-Title": settings.PROJECT_NAME
                    }
                )
                logger.info("OpenRouter client initialized successfully")

            except ImportError:
                logger.error("openai package not installed. Run: pip install openai")
                return None
            except Exception as e:
                logger.error(f"Failed to initialize OpenRouter client: {e}")
                return None

        return cls._instance

    @classmethod
    async def health_check(cls) -> bool:
        """
        Verify OpenRouter connectivity.

        Returns:
            True if API is accessible, False otherwise
        """
        try:
            client = cls.get_client()
            if client is None:
                return False

            # Simple models list call to verify API key
            await client.models.list()
            return True

        except Exception as e:
            logger.error(f"OpenRouter health check failed: {e}")
            return False

    @classmethod
    def reset(cls):
        """Reset the client singleton."""
        cls._instance = None
        logger.info("OpenRouter client reset")


def get_llm_client():
    """
    Get the OpenRouter client instance.

    Returns:
        AsyncOpenAI client configured for OpenRouter, or None if not configured
    """
    return OpenRouterClient.get_client()


def is_openrouter_enabled() -> bool:
    """Check if OpenRouter is enabled and configured."""
    return (
        settings.USE_OPENROUTER
        and settings.OPENROUTER_API_KEY is not None
        and len(settings.OPENROUTER_API_KEY) > 0
    )
