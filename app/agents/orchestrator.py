"""
Orchestrator Agent - Intent Classification using GPT-4o Mini

Routes user queries to appropriate specialized agents based on intent.
Uses GPT-4o Mini via OpenRouter for fast, reliable classification with best-in-class JSON output.
Cost: ~$0.15/$0.60 per 1M tokens (85% cheaper than Claude Haiku)
"""
from typing import Dict, Any
from enum import Enum
from app.services.llm_service import get_llm_service
import logging
import json

logger = logging.getLogger(__name__)


class IntentType(str, Enum):
    """User intent categories"""
    PRODUCT_DOCS = "PRODUCT_DOCS"  # Questions about features, how-to
    USER_DATA = "USER_DATA"        # Requests for personal data
    ANALYSIS = "ANALYSIS"          # Pattern analysis, insights
    UNKNOWN = "UNKNOWN"            # Fallback


# Orchestrator system prompt
ORCHESTRATOR_PROMPT = """You are an intent classifier for the ABBA Support Portal, a customer support platform.

Your ONLY job is to classify the user's intent into ONE category. Be precise and consider the language carefully.

CLASSIFICATION RULES:

1. PRODUCT_DOCS - User wants to LEARN about features/capabilities
   Indicators: "what is", "how do I", "explain", "tell me about", "can I", "how to", "what does"
   Examples:
   - "What is the Issues feature?"
   - "How do I create a conversation?"
   - "Can I assign agents to tickets?"
   - "Explain the client workflow"
   - "What does the dashboard show?"

2. USER_DATA - User wants THEIR OWN data/status
   Indicators: "my", "do I have", "show me", "list my", "what are my", "meron ba ako", "mayroon ba ako"
   Examples:
   - "Do I have any issues?" ← CRITICAL: This is USER_DATA, not PRODUCT_DOCS
   - "What are my pending issues?"
   - "Show my open tickets"
   - "List my conversations"
   - "Meron ba akong pending issues?" (Tagalog for "Do I have pending issues?")

3. ANALYSIS - User wants insights/patterns/trends
   Indicators: "analyze", "patterns", "trends", "summarize", "what happened", "history"
   Examples:
   - "Analyze my conversation patterns"
   - "What issues did I have last month?"
   - "Show me trends in my support tickets"
   - "Summarize my recent activity"

IMPORTANT:
- "Do I have X?" = USER_DATA (they want their data)
- "What is X?" = PRODUCT_DOCS (they want to learn)
- Be especially careful with questions in Tagalog/mixed languages
- When in doubt between PRODUCT_DOCS and USER_DATA, choose USER_DATA if "my", "I", "ako" appears

Respond with ONLY valid JSON in this exact format:
{
  "intent": "PRODUCT_DOCS" | "USER_DATA" | "ANALYSIS" | "UNKNOWN",
  "confidence": 0.95,
  "reasoning": "Brief 1-sentence explanation"
}

Do NOT include any other text. ONLY the JSON object.
"""


def classify_intent(user_query: str) -> Dict[str, Any]:
    """
    Classify user intent using Claude Haiku.

    Args:
        user_query: The user's question/request

    Returns:
        {
            "intent": IntentType,
            "confidence": float (0-1),
            "reasoning": str
        }
    """
    try:
        logger.info(f"Classifying intent for query: {user_query[:100]}...")

        # Get Anthropic client
        client = get_anthropic_client()

        # Prepare request
        prompt = f"{ORCHESTRATOR_PROMPT}\n\nUser query: \"{user_query}\""

        # Call Claude Haiku API
        response = client.messages.create(
            model="claude-3-5-haiku-20241022",  # Haiku for fast classification
            max_tokens=150,
            temperature=0.1,  # Low temperature for consistent classification
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        )

        # Extract text from response
        response_text = response.content[0].text
        logger.debug(f"Claude Haiku raw response: {response_text}")

        # Parse JSON from response (may have markdown code blocks)
        json_match = re.search(r'\{[^}]+\}', response_text, re.DOTALL)
        if json_match:
            response_text = json_match.group(0)

        # Parse JSON response
        result = json.loads(response_text)

        # Validate intent
        intent_str = result.get("intent", "UNKNOWN")
        try:
            intent = IntentType(intent_str)
        except ValueError:
            logger.warning(f"Invalid intent '{intent_str}', defaulting to UNKNOWN")
            intent = IntentType.UNKNOWN

        # Extract confidence and reasoning
        confidence = float(result.get("confidence", 0.5))
        reasoning = result.get("reasoning", "No reasoning provided")

        logger.info(f"Intent classified: {intent.value} (confidence: {confidence:.2f}) - {reasoning}")

        return {
            "intent": intent,
            "confidence": confidence,
            "reasoning": reasoning
        }

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse Gemini JSON response: {e}")
        logger.error(f"Raw response: {response_text if 'response_text' in locals() else 'N/A'}")
        return {
            "intent": IntentType.UNKNOWN,
            "confidence": 0.0,
            "reasoning": f"JSON parse error: {str(e)}"
        }
    except Exception as e:
        logger.error(f"Intent classification error: {e}", exc_info=True)
        return {
            "intent": IntentType.UNKNOWN,
            "confidence": 0.0,
            "reasoning": f"Classification failed: {str(e)}"
        }


def get_agent_for_intent(intent: IntentType) -> str:
    """
    Map intent to agent name for routing.

    Args:
        intent: Classified intent

    Returns:
        Agent name string
    """
    agent_map = {
        IntentType.PRODUCT_DOCS: "product",
        IntentType.USER_DATA: "data",
        IntentType.ANALYSIS: "analysis",
        IntentType.UNKNOWN: "product"  # Default to product agent
    }

    return agent_map.get(intent, "product")
