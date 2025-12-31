"""
Test Multi-Agent System

Tests the new multi-agent orchestration:
1. Gemini intent classification
2. Routing to correct agent
3. Response quality

Run with: python -m scripts.test_multiagent
"""
import sys
import os
import asyncio

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.agents.orchestrator import classify_intent, IntentType
from app.agents.product_agent import ProductAgent
from app.agents.data_agent import DataAgent
from app.agents.analysis_agent import AnalysisAgent
from app.config import settings
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Test queries
TEST_QUERIES = [
    # USER_DATA queries (should route to Data Agent)
    {
        "query": "Do I have any issues?",
        "expected_intent": IntentType.USER_DATA,
        "description": "Original failing query - should fetch user's actual issues"
    },
    {
        "query": "What are my pending issues?",
        "expected_intent": IntentType.USER_DATA,
        "description": "User asking for their pending issues"
    },
    {
        "query": "Show my open tickets",
        "expected_intent": IntentType.USER_DATA,
        "description": "User asking for their tickets"
    },
    {
        "query": "Meron ba akong pending issues?",
        "expected_intent": IntentType.USER_DATA,
        "description": "Tagalog: Do I have pending issues?"
    },

    # PRODUCT_DOCS queries (should route to Product Agent)
    {
        "query": "What is the Issues feature?",
        "expected_intent": IntentType.PRODUCT_DOCS,
        "description": "User asking to learn about the feature"
    },
    {
        "query": "How do I create a conversation?",
        "expected_intent": IntentType.PRODUCT_DOCS,
        "description": "User asking how-to question"
    },
    {
        "query": "Can I assign agents to tickets?",
        "expected_intent": IntentType.PRODUCT_DOCS,
        "description": "User asking about capabilities"
    },

    # ANALYSIS queries (should route to Analysis Agent)
    {
        "query": "What issues did I have last month?",
        "expected_intent": IntentType.ANALYSIS,
        "description": "User asking for historical analysis"
    },
    {
        "query": "Analyze my conversation patterns",
        "expected_intent": IntentType.ANALYSIS,
        "description": "User asking for pattern analysis"
    },
]


def test_orchestrator():
    """Test Gemini orchestrator intent classification."""
    logger.info("\n" + "=" * 60)
    logger.info("TESTING GEMINI ORCHESTRATOR")
    logger.info("=" * 60)

    correct = 0
    total = len(TEST_QUERIES)

    for i, test_case in enumerate(TEST_QUERIES, 1):
        query = test_case["query"]
        expected = test_case["expected_intent"]
        description = test_case["description"]

        logger.info(f"\n{i}. Testing: {description}")
        logger.info(f"   Query: \"{query}\"")
        logger.info(f"   Expected: {expected.value}")

        # Classify intent
        result = classify_intent(query)
        actual = result["intent"]
        confidence = result["confidence"]
        reasoning = result["reasoning"]

        # Check if correct
        is_correct = actual == expected
        if is_correct:
            correct += 1
            status = "✅ PASS"
        else:
            status = "❌ FAIL"

        logger.info(f"   Actual: {actual.value} (confidence: {confidence:.2f})")
        logger.info(f"   Reasoning: {reasoning}")
        logger.info(f"   Status: {status}")

    # Summary
    accuracy = (correct / total) * 100
    logger.info(f"\n" + "=" * 60)
    logger.info(f"ORCHESTRATOR ACCURACY: {correct}/{total} ({accuracy:.1f}%)")
    logger.info("=" * 60)

    return accuracy


def test_critical_query():
    """Test the original failing query: 'Do I have any issues?'"""
    logger.info("\n" + "=" * 60)
    logger.info("TESTING CRITICAL QUERY")
    logger.info("=" * 60)

    query = "Do I have any issues?"

    logger.info(f"\nQuery: \"{query}\"")
    logger.info("This query was originally failing - routing to Product Agent (wrong)")
    logger.info("Should now route to Data Agent (correct)\n")

    # Step 1: Classify intent
    logger.info("Step 1: Classifying intent with Claude Haiku...")
    result = classify_intent(query)

    intent = result["intent"]
    confidence = result["confidence"]
    reasoning = result["reasoning"]

    logger.info(f"Intent: {intent.value}")
    logger.info(f"Confidence: {confidence:.2f}")
    logger.info(f"Reasoning: {reasoning}")

    # Step 2: Check routing
    if intent == IntentType.USER_DATA:
        logger.info("\n✅ SUCCESS: Correctly routed to Data Agent!")
        logger.info("This agent will call get_client_issues() to fetch actual user data")
        return True
    elif intent == IntentType.PRODUCT_DOCS:
        logger.info("\n❌ FAILURE: Incorrectly routed to Product Agent!")
        logger.info("This was the original bug - would explain the feature instead of fetching data")
        return False
    else:
        logger.info(f"\n⚠️ UNEXPECTED: Routed to {intent.value} agent")
        return False


def main():
    """Run all tests."""
    logger.info("=" * 60)
    logger.info("MULTI-AGENT SYSTEM TESTS")
    logger.info("=" * 60)

    # Check config
    logger.info("\nConfiguration:")
    logger.info(f"- Claude Haiku (Orchestrator): claude-haiku-3-5-20241022")
    logger.info(f"- Claude Sonnet (Agents): {settings.ANTHROPIC_MODEL}")
    logger.info(f"- Anthropic API Key: {'✅ Set' if settings.ANTHROPIC_API_KEY else '❌ Missing'}")

    if not settings.ANTHROPIC_API_KEY:
        logger.error("\n❌ ANTHROPIC_API_KEY not set in environment!")
        logger.error("Add it to your .env file:")
        logger.error("ANTHROPIC_API_KEY=your-key-here")
        return

    try:
        # Test 1: Orchestrator accuracy
        accuracy = test_orchestrator()

        # Test 2: Critical query
        critical_pass = test_critical_query()

        # Summary
        logger.info("\n" + "=" * 60)
        logger.info("TEST SUMMARY")
        logger.info("=" * 60)
        logger.info(f"Orchestrator Accuracy: {accuracy:.1f}%")
        logger.info(f"Critical Query Test: {'✅ PASS' if critical_pass else '❌ FAIL'}")

        if accuracy >= 90 and critical_pass:
            logger.info("\n🎉 ALL TESTS PASSED! Multi-agent system is working correctly.")
        else:
            logger.info("\n⚠️ Some tests failed. Review the orchestrator prompt.")

        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
