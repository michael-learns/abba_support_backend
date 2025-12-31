"""
Query Router for ABBA Support Portal

Routes queries to appropriate model tier based on complexity:
- Simple (70%): Greetings, FAQs, basic questions -> Gemini Flash-Lite
- Moderate (25%): Classification + product queries -> GPT-4o Mini + Gemini Flash
- Complex (5%): Tool calling, data queries -> Claude Sonnet

Includes multilingual support for Philippine languages:
- Tagalog, Cebuano, Ilocano, Hiligaynon, Bicolano
- Code-switching (Taglish, Bislish)

Expected cost savings: 80-85% compared to using Claude for everything
"""
from enum import Enum
from typing import Dict, Any, Optional, List
import logging

from app.services.llm_service import LLMService, get_llm_service
from app.services.cache import AIResponseCache, get_cache
from app.services.query_preprocessor import QueryPreprocessor, get_query_preprocessor

logger = logging.getLogger(__name__)


class QueryComplexity(str, Enum):
    """Query complexity levels for model tier selection."""
    SIMPLE = "simple"       # Tier 1: Gemini Flash-Lite
    MODERATE = "moderate"   # Tier 2: GPT-4o Mini + Gemini Flash
    COMPLEX = "complex"     # Tier 3/4: Claude Sonnet


class IntentType(str, Enum):
    """Intent types from classification."""
    PRODUCT_DOCS = "PRODUCT_DOCS"
    USER_DATA = "USER_DATA"
    ANALYSIS = "ANALYSIS"
    SIMPLE = "SIMPLE"
    UNKNOWN = "UNKNOWN"


class QueryRouter:
    """
    Routes queries to appropriate model tier based on complexity.

    Implements a multi-tier routing strategy:
    1. Pattern-based pre-filter (no AI cost)
    2. Cache check (no AI cost)
    3. LLM classification if needed (cheap model)
    4. Route to appropriate tier
    """

    # Patterns indicating simple queries (70% of traffic)
    SIMPLE_PATTERNS = [
        # English greetings
        "hello", "hi", "hey", "good morning", "good afternoon",
        "thanks", "thank you", "bye", "goodbye", "see you",
        # Simple questions
        "what is", "what are", "what does", "how do i", "how to",
        "where is", "where can i", "can you", "can i",
        "please help", "help me", "tell me about",
        # Tagalog equivalents
        "ano", "paano", "saan", "salamat", "kamusta", "magandang",
        "araw", "umaga", "hapon", "gabi"
    ]

    # Patterns indicating complex queries requiring tools/data access
    COMPLEX_INDICATORS = [
        # Data requests (need database tools)
        "my data", "my account", "my issues", "my tickets", "my orders",
        "my conversations", "my history", "show me my", "list my",
        "get my", "fetch my", "retrieve my",
        # Analysis (need data + computation)
        "analyze", "analyse", "compare", "calculate", "summarize",
        "summarise", "trend", "pattern", "statistics", "average",
        # Tagalog equivalents (more specific patterns to avoid false positives)
        # Note: "ko" alone is too broad - it's a common pronoun meaning "my/I"
        "meron ba ako", "mayroon ba ako", "aking mga", "mga issue ko",
        "mga ticket ko", "ilista ang", "ilista lahat", "ipakita ang aking"
    ]

    # Follow-up indicators (use conversation context, not search)
    FOLLOWUP_INDICATORS = [
        "how again", "paano ulit", "say that again", "repeat",
        "more about", "explain more", "what do you mean",
        "can you clarify", "i don't understand"
    ]

    def __init__(self):
        self.llm_service: LLMService = get_llm_service()
        self.cache: AIResponseCache = get_cache()
        self.preprocessor: QueryPreprocessor = get_query_preprocessor()

    def classify_complexity(self, message: str) -> QueryComplexity:
        """
        Classify query complexity using fast pattern matching.

        This is a cheap pre-filter before any AI calls.
        ~90% accuracy for routing decisions.

        Args:
            message: User's message

        Returns:
            QueryComplexity enum value
        """
        message_lower = message.lower().strip()
        word_count = len(message.split())

        # Check for complex indicators first (they override simple patterns)
        for indicator in self.COMPLEX_INDICATORS:
            if indicator in message_lower:
                logger.debug(f"Complex indicator found: '{indicator}'")
                return QueryComplexity.COMPLEX

        # Check for simple patterns
        for pattern in self.SIMPLE_PATTERNS:
            if pattern in message_lower:
                # Short messages with simple patterns are Tier 1
                if word_count < 20:
                    logger.debug(f"Simple pattern matched: '{pattern}'")
                    return QueryComplexity.SIMPLE

        # Longer messages without complex indicators -> moderate
        return QueryComplexity.MODERATE

    def is_followup(self, message: str) -> bool:
        """Check if message is a follow-up question."""
        message_lower = message.lower()
        return any(ind in message_lower for ind in self.FOLLOWUP_INDICATORS)

    async def route_query(
        self,
        message: str,
        context: Dict[str, Any],
        conversation_history: Optional[List[Dict]] = None
    ) -> Dict[str, Any]:
        """
        Route query to appropriate model tier and return response.

        Flow:
        1. Normalize query (translate to English if needed)
        2. Check cache using English query (higher hit rate)
        3. Classify complexity (pattern-based)
        4. Route to appropriate tier
        5. Cache response using English query

        Args:
            message: User's query (in any supported language)
            context: Context dict with client_id, organization_id, etc.
            conversation_history: Previous messages for context

        Returns:
            Dict with response content, model used, tier, cached flag,
            and language metadata (detected_language, response_language)
        """
        # Step 1: Normalize query (detect language, translate to English)
        normalized = await self.preprocessor.normalize_query(message)
        english_query = normalized.get("english_query", message)
        response_language = normalized.get("response_language", "english")
        detected_language = normalized.get("detected_language", "english")

        logger.info(
            f"Query preprocessed: {detected_language} -> english, "
            f"translation_cached={normalized.get('cached', False)}"
        )

        # Add language info to context for downstream use
        lang_context = {
            **context,
            "response_language": response_language,
            "detected_language": detected_language,
            "original_query": message,
            "english_query": english_query
        }

        # Step 2: Check cache using ENGLISH query (higher hit rate)
        cached = await self.cache.get(english_query, context)
        if cached:
            logger.info("Query served from cache (using English query)")
            return {
                **cached,
                "cached": True,
                "model": "cache",
                "detected_language": detected_language,
                "response_language": response_language
            }

        # Step 3: Check for follow-up (use context, don't search)
        if self.is_followup(message) and conversation_history:
            logger.info("Follow-up detected - using conversation context")
            response = await self._handle_followup(
                message, lang_context, conversation_history
            )
            await self.cache.set(english_query, response, context, response_type="simple")
            return {
                **response,
                "cached": False,
                "is_followup": True,
                "detected_language": detected_language,
                "response_language": response_language
            }

        # Step 4: Classify complexity using English query
        complexity = self.classify_complexity(english_query)
        logger.info(f"Query complexity: {complexity.value}")

        # Step 5: Route based on complexity
        if complexity == QueryComplexity.SIMPLE:
            response = await self._handle_simple(english_query, lang_context)
            await self.cache.set(english_query, response, context, response_type="simple")

        elif complexity == QueryComplexity.MODERATE:
            response = await self._handle_moderate(
                english_query, lang_context, conversation_history
            )
            await self.cache.set(english_query, response, context, response_type="complex")

        else:  # COMPLEX
            response = await self._handle_complex(
                english_query, lang_context, conversation_history
            )
            # Don't cache complex responses with user-specific data
            if not response.get("has_user_data", False):
                await self.cache.set(english_query, response, context, response_type="complex")

        # Add language metadata to response
        return {
            **response,
            "cached": False,
            "detected_language": detected_language,
            "response_language": response_language,
            "translation_cached": normalized.get("cached", False)
        }

    async def _handle_simple(
        self,
        message: str,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Handle simple queries with Gemini Flash-Lite (Tier 1).

        Fastest and cheapest option for ~70% of queries.
        """
        # Get language instruction if responding in non-English
        lang_instruction = self.preprocessor.get_response_instruction(context)

        system_prompt = f"""You are a helpful customer support assistant for ABBA Support Portal.

Your role:
- Answer questions briefly and clearly
- Be friendly and professional
- If you don't know something, say so
- Keep responses concise (1-3 sentences for simple queries)

Important: You are answering a SIMPLE query. Keep your response focused and brief.
{lang_instruction}"""

        try:
            content = await self.llm_service.simple_response(message, system_prompt)

            return {
                "content": content,
                "model": self.llm_service.MODEL_SIMPLE,
                "tier": "simple",
                "complexity": QueryComplexity.SIMPLE.value
            }
        except Exception as e:
            logger.error(f"Simple query handling error: {e}")
            return {
                "content": "I apologize, but I encountered an error. Please try again.",
                "model": "error",
                "tier": "simple",
                "error": str(e)
            }

    async def _handle_moderate(
        self,
        message: str,
        context: Dict[str, Any],
        conversation_history: Optional[List[Dict]] = None
    ) -> Dict[str, Any]:
        """
        Handle moderate complexity queries.

        Flow:
        1. Classify intent with GPT-4o Mini
        2. Route based on intent
        """
        # Classify intent
        classification = await self.llm_service.classify_intent(message)

        intent_str = classification.get("intent", "UNKNOWN")
        confidence = classification.get("confidence", 0.5)
        needs_tools = classification.get("needs_tools", False)

        logger.info(f"Intent: {intent_str} (confidence: {confidence})")

        # Low confidence or needs tools -> escalate to complex
        if confidence < 0.6 or needs_tools:
            logger.info("Escalating to complex handling")
            result = await self._handle_complex(message, context, conversation_history)
            result["escalated_from"] = "moderate"
            return result

        # Handle based on intent
        try:
            intent = IntentType(intent_str)
        except ValueError:
            intent = IntentType.UNKNOWN

        if intent == IntentType.SIMPLE:
            return await self._handle_simple(message, context)

        elif intent == IntentType.PRODUCT_DOCS:
            return await self._handle_product_query(message, context, conversation_history)

        else:
            # USER_DATA, ANALYSIS, UNKNOWN -> complex
            return await self._handle_complex(message, context, conversation_history)

    async def _handle_complex(
        self,
        message: str,
        context: Dict[str, Any],
        conversation_history: Optional[List[Dict]] = None
    ) -> Dict[str, Any]:
        """
        Handle complex queries requiring tools or data access.

        This integrates with the existing agent system.
        Uses Claude Sonnet for best tool-calling performance.
        """
        # For now, flag that this needs agent execution
        # The actual agent execution happens in the main AI router
        return {
            "content": None,
            "model": self.llm_service.MODEL_TOOLS,
            "tier": "complex",
            "complexity": QueryComplexity.COMPLEX.value,
            "needs_agent_execution": True,
            "context": context,
            "has_user_data": True  # Assume complex queries may access user data
        }

    async def _handle_product_query(
        self,
        message: str,
        context: Dict[str, Any],
        conversation_history: Optional[List[Dict]] = None
    ) -> Dict[str, Any]:
        """
        Handle product documentation queries with Gemini 2.5 Flash.

        Uses Tier 3 for good explanations without tool overhead.
        """
        messages = []
        if conversation_history:
            # Include last 5 messages for context
            for msg in conversation_history[-5:]:
                messages.append({
                    "role": msg.get("role", "user"),
                    "content": msg.get("content", "")
                })

        messages.append({"role": "user", "content": message})

        # Get language instruction if responding in non-English
        lang_instruction = self.preprocessor.get_response_instruction(context)

        system_prompt = f"""You are a product expert for ABBA Support Portal.

Your role:
- Answer questions about product features and capabilities
- Explain how things work clearly
- Provide step-by-step guidance when needed
- Reference documentation when relevant

Use the conversation history for context. Be thorough but concise.
{lang_instruction}"""

        try:
            content = await self.llm_service.reasoning_response(
                messages=messages,
                system_prompt=system_prompt
            )

            return {
                "content": content,
                "model": self.llm_service.MODEL_REASONING,
                "tier": "moderate",
                "intent": IntentType.PRODUCT_DOCS.value,
                "complexity": QueryComplexity.MODERATE.value
            }
        except Exception as e:
            logger.error(f"Product query handling error: {e}")
            return {
                "content": "I apologize, but I encountered an error. Please try again.",
                "model": "error",
                "tier": "moderate",
                "error": str(e)
            }

    async def _handle_followup(
        self,
        message: str,
        context: Dict[str, Any],
        conversation_history: List[Dict]
    ) -> Dict[str, Any]:
        """
        Handle follow-up questions using conversation context.

        Uses cheaper model since we already have context.
        """
        messages = []
        for msg in conversation_history[-10:]:  # More context for follow-ups
            messages.append({
                "role": msg.get("role", "user"),
                "content": msg.get("content", "")
            })
        messages.append({"role": "user", "content": message})

        # Get language instruction if responding in non-English
        lang_instruction = self.preprocessor.get_response_instruction(context)

        system_prompt = f"""You are answering a FOLLOW-UP question.

The user is asking for clarification or more details about something
discussed in the conversation history. Use the context to provide
a helpful response without repeating everything.

Be concise and directly address what they're asking.
{lang_instruction}"""

        try:
            content = await self.llm_service.reasoning_response(
                messages=messages,
                system_prompt=system_prompt,
                max_tokens=1500
            )

            return {
                "content": content,
                "model": self.llm_service.MODEL_REASONING,
                "tier": "moderate",
                "complexity": "followup"
            }
        except Exception as e:
            logger.error(f"Follow-up handling error: {e}")
            return {
                "content": "I apologize, could you please repeat your question?",
                "model": "error",
                "tier": "moderate",
                "error": str(e)
            }


# Singleton instance
_query_router: Optional[QueryRouter] = None


def get_query_router() -> QueryRouter:
    """Get the query router singleton."""
    global _query_router
    if _query_router is None:
        _query_router = QueryRouter()
    return _query_router
