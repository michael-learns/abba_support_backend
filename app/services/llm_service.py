"""
LLM Service for ABBA Support Portal

Provides tiered LLM access with cost optimization:
- Tier 1 (Simple): Gemini Flash-Lite (~$0.08/$0.32 per 1M tokens)
- Tier 2 (Classification/Tools): GPT-4o Mini (~$0.15/$0.60 per 1M tokens)
- Tier 3 (Complex Reasoning): Gemini 2.5 Flash (~$0.15/$0.60 per 1M tokens)
- Tier 4 (Complex with Tools): Claude Sonnet (~$3.00/$15.00 per 1M tokens)

Expected cost savings: 80-85% compared to all-Claude approach
"""
from typing import Dict, Any, List, Optional
import json
import logging

from app.utils.llm_clients import get_llm_client, is_openrouter_enabled
from app.config import settings

logger = logging.getLogger(__name__)


class LLMService:
    """
    Unified LLM service with tiered model selection via OpenRouter.

    Automatically routes queries to the most cost-effective model
    while maintaining quality thresholds.
    """

    # Model identifiers (OpenRouter format)
    # Can be overridden via environment variables
    MODEL_SIMPLE = settings.MODEL_SIMPLE  # Tier 1
    MODEL_CLASSIFIER = settings.MODEL_CLASSIFIER  # Tier 2
    MODEL_REASONING = settings.MODEL_REASONING  # Tier 3
    MODEL_TOOLS = settings.MODEL_TOOLS  # Tier 4

    def __init__(self):
        """Initialize the LLM service."""
        self.client = get_llm_client()
        self.enabled = self.client is not None and is_openrouter_enabled()

        if not self.enabled:
            logger.warning(
                "LLM Service using fallback mode - OpenRouter not configured. "
                "Set USE_OPENROUTER=true and OPENROUTER_API_KEY to enable."
            )

    async def simple_response(
        self,
        message: str,
        system_prompt: str,
        max_tokens: int = 1000,
        temperature: float = 0.7
    ) -> str:
        """
        Tier 1: Simple queries using Gemini Flash-Lite.

        Cost: ~$0.08/$0.32 per 1M tokens
        Use for: FAQs, greetings, simple product questions

        Args:
            message: User's message
            system_prompt: System prompt for context
            max_tokens: Maximum tokens in response
            temperature: Sampling temperature (0-1)

        Returns:
            Response text from the model
        """
        if not self.enabled:
            return await self._fallback_simple(message, system_prompt)

        try:
            response = await self.client.chat.completions.create(
                model=self.MODEL_SIMPLE,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": message}
                ],
                max_tokens=max_tokens,
                temperature=temperature
            )

            return response.choices[0].message.content

        except Exception as e:
            logger.error(f"Tier 1 model error: {e}")
            # Fallback to direct API or raise
            return await self._fallback_simple(message, system_prompt)

    async def classify_intent(
        self,
        message: str,
        classification_prompt: str = None
    ) -> Dict[str, Any]:
        """
        Tier 2: Intent classification using GPT-4o Mini.

        Cost: ~$0.15/$0.60 per 1M tokens
        Best-in-class JSON output and reliable structured responses.

        Args:
            message: User's message to classify
            classification_prompt: Custom classification prompt

        Returns:
            Dict with intent, needs_tools, confidence, etc.
        """
        if not self.enabled:
            return await self._fallback_classify(message)

        if classification_prompt is None:
            classification_prompt = self._get_default_classification_prompt()

        try:
            response = await self.client.chat.completions.create(
                model=self.MODEL_CLASSIFIER,
                messages=[
                    {"role": "system", "content": classification_prompt},
                    {"role": "user", "content": message}
                ],
                max_tokens=200,
                temperature=0.1,
                response_format={"type": "json_object"}
            )

            result = json.loads(response.choices[0].message.content)
            logger.debug(f"Intent classification: {result}")
            return result

        except json.JSONDecodeError as e:
            logger.error(f"Classification JSON parse error: {e}")
            return {
                "intent": "UNKNOWN",
                "confidence": 0.0,
                "needs_tools": True,
                "error": "parse_error"
            }
        except Exception as e:
            logger.error(f"Tier 2 classification error: {e}")
            return await self._fallback_classify(message)

    async def reasoning_response(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str,
        max_tokens: int = 4096,
        temperature: float = 0.7
    ) -> str:
        """
        Tier 3: Complex reasoning without tools using Gemini 2.5 Flash.

        Cost: ~$0.15/$0.60 per 1M tokens
        Best for: Analysis, explanations, long-form responses

        Args:
            messages: Conversation history
            system_prompt: System context
            max_tokens: Maximum response length
            temperature: Sampling temperature

        Returns:
            Response text from the model
        """
        if not self.enabled:
            return await self._fallback_complex(messages, system_prompt)

        try:
            response = await self.client.chat.completions.create(
                model=self.MODEL_REASONING,
                messages=[{"role": "system", "content": system_prompt}] + messages,
                max_tokens=max_tokens,
                temperature=temperature
            )

            return response.choices[0].message.content

        except Exception as e:
            logger.error(f"Tier 3 reasoning error: {e}")
            return await self._fallback_complex(messages, system_prompt)

    async def tool_response(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str,
        tools: List[Dict],
        max_tokens: int = 4096,
        temperature: float = 0.7
    ):
        """
        Tier 4: Complex queries with tool calling using Claude Sonnet.

        Cost: ~$3.00/$15.00 per 1M tokens
        Best for: Database queries, multi-step actions, tool use

        Args:
            messages: Conversation history
            system_prompt: System context
            tools: List of tool definitions (Anthropic format)
            max_tokens: Maximum response length
            temperature: Sampling temperature

        Returns:
            OpenAI ChatCompletion response object
        """
        if not self.enabled:
            return await self._fallback_tool_call(messages, system_prompt, tools)

        try:
            # Convert Anthropic tool format to OpenAI format
            openai_tools = self._convert_tools(tools)

            response = await self.client.chat.completions.create(
                model=self.MODEL_TOOLS,
                messages=[{"role": "system", "content": system_prompt}] + messages,
                max_tokens=max_tokens,
                temperature=temperature,
                tools=openai_tools
            )

            return response

        except Exception as e:
            logger.error(f"Tier 4 tool calling error: {e}")
            # No fallback for tool calling - re-raise
            raise

    async def complex_response(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str,
        tools: Optional[List[Dict]] = None,
        max_tokens: int = 4096,
        temperature: float = 0.7
    ):
        """
        Unified complex response - chooses model based on tool requirement.

        With tools: Uses Claude Sonnet (Tier 4)
        Without tools: Uses Gemini 2.5 Flash (Tier 3)

        Args:
            messages: Conversation history
            system_prompt: System context
            tools: Optional tool definitions
            max_tokens: Maximum response length
            temperature: Sampling temperature

        Returns:
            For tool calls: OpenAI ChatCompletion response
            Without tools: Response text string
        """
        if tools:
            return await self.tool_response(
                messages, system_prompt, tools, max_tokens, temperature
            )
        else:
            return await self.reasoning_response(
                messages, system_prompt, max_tokens, temperature
            )

    def _convert_tools(self, anthropic_tools: List[Dict]) -> List[Dict]:
        """
        Convert Anthropic tool format to OpenAI/OpenRouter format.

        Anthropic format:
        {
            "name": "tool_name",
            "description": "...",
            "input_schema": {...}
        }

        OpenAI format:
        {
            "type": "function",
            "function": {
                "name": "tool_name",
                "description": "...",
                "parameters": {...}
            }
        }
        """
        return [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t.get("description", ""),
                    "parameters": t.get("input_schema", t.get("parameters", {}))
                }
            }
            for t in anthropic_tools
        ]

    def _get_default_classification_prompt(self) -> str:
        """Get the default intent classification prompt."""
        return """You are an intent classifier for a customer support system.

Classify the user's message into one of these intents:
- PRODUCT_DOCS: Questions about product features, how-to, documentation
- USER_DATA: Requests for user-specific data (issues, account info)
- ANALYSIS: Requests for analysis, patterns, or trends
- SIMPLE: Greetings, thanks, simple questions
- UNKNOWN: Cannot determine intent

Respond with JSON:
{
    "intent": "INTENT_TYPE",
    "confidence": 0.0-1.0,
    "needs_tools": true/false,
    "reasoning": "brief explanation"
}"""

    async def _fallback_simple(
        self,
        message: str,
        system_prompt: str
    ) -> str:
        """Fallback for simple queries using direct Anthropic API."""
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

            response = client.messages.create(
                model="claude-3-5-haiku-20241022",
                max_tokens=1000,
                system=system_prompt,
                messages=[{"role": "user", "content": message}]
            )

            return response.content[0].text

        except Exception as e:
            logger.error(f"Fallback simple response error: {e}")
            return "I'm sorry, I encountered an error processing your request."

    async def _fallback_classify(self, message: str) -> Dict[str, Any]:
        """Fallback classification using simple rules."""
        message_lower = message.lower()

        # Simple pattern matching
        if any(word in message_lower for word in ["my", "account", "issues", "tickets"]):
            return {"intent": "USER_DATA", "confidence": 0.7, "needs_tools": True}
        elif any(word in message_lower for word in ["analyze", "trend", "pattern"]):
            return {"intent": "ANALYSIS", "confidence": 0.7, "needs_tools": True}
        elif any(word in message_lower for word in ["hello", "hi", "thanks", "bye"]):
            return {"intent": "SIMPLE", "confidence": 0.9, "needs_tools": False}
        elif any(word in message_lower for word in ["how", "what", "where", "when"]):
            return {"intent": "PRODUCT_DOCS", "confidence": 0.6, "needs_tools": False}
        else:
            return {"intent": "UNKNOWN", "confidence": 0.3, "needs_tools": True}

    async def _fallback_complex(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str
    ) -> str:
        """Fallback for complex queries using direct Anthropic API."""
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

            # Convert messages format
            anthropic_messages = [
                {"role": m["role"], "content": m["content"]}
                for m in messages
            ]

            response = client.messages.create(
                model=settings.ANTHROPIC_MODEL,
                max_tokens=4096,
                system=system_prompt,
                messages=anthropic_messages
            )

            return response.content[0].text

        except Exception as e:
            logger.error(f"Fallback complex response error: {e}")
            return "I'm sorry, I encountered an error processing your request."

    async def _fallback_tool_call(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str,
        tools: List[Dict]
    ):
        """Fallback for tool calls using direct Anthropic API."""
        import anthropic
        client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

        # This maintains the original agent behavior
        anthropic_messages = [
            {"role": m["role"], "content": m["content"]}
            for m in messages
        ]

        response = client.messages.create(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=4096,
            system=system_prompt,
            messages=anthropic_messages,
            tools=tools
        )

        return response


# Singleton instance
_llm_service: Optional[LLMService] = None


def get_llm_service() -> LLMService:
    """Get the LLM service singleton."""
    global _llm_service
    if _llm_service is None:
        _llm_service = LLMService()
    return _llm_service
