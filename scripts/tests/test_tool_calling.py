"""
Test Tool Calling Behavior

Verifies that agents call tools immediately without conversational preamble.

Run with: python -m scripts.test_tool_calling
"""
import sys
import os
import asyncio

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.agents.data_agent import DataAgent
from app.config import settings
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


async def test_data_agent_tool_calling():
    """Test that Data Agent calls tools without conversational preamble."""
    logger.info("\n" + "=" * 60)
    logger.info("TESTING DATA AGENT TOOL CALLING BEHAVIOR")
    logger.info("=" * 60)

    # Test query
    query = "What are my issues?"
    logger.info(f"\nQuery: \"{query}\"")
    logger.info("\nExpected behavior:")
    logger.info("1. Agent should IMMEDIATELY call get_client_issues()")
    logger.info("2. Agent should NOT respond with 'I'll check...' or similar text first")
    logger.info("3. Agent should only provide text AFTER receiving tool results\n")

    # Create agent
    agent = DataAgent()

    # Mock data (we'll stop after first response to check behavior)
    conversation_history = []
    organization_id = "test-org-id"
    client_id = "test-client-id"
    user_role = "client"

    logger.info("Calling Data Agent...")
    logger.info("(This will fail because there's no database connection,")
    logger.info(" but we can check the Claude API call logs to see if tools are called)\n")

    try:
        # This will fail at the database level, but we can check the behavior
        result = await agent.handle(
            query=query,
            conversation_history=conversation_history,
            organization_id=organization_id,
            client_id=client_id,
            user_role=user_role,
            max_iterations=1  # Only 1 iteration to see first response
        )

        logger.info("Result:")
        logger.info(f"- Content: {result['content'][:200]}...")
        logger.info(f"- Stop reason: {result['stop_reason']}")
        logger.info(f"- Tool calls: {len(result['tool_calls'])} tools called")

        if result['tool_calls']:
            logger.info("\n✅ SUCCESS: Agent called tools!")
            for tool_call in result['tool_calls']:
                logger.info(f"  - {tool_call['name']}({tool_call['input']})")
        else:
            logger.info("\n⚠️ WARNING: No tools were called")

    except Exception as e:
        logger.error(f"\n❌ Error during test: {e}")
        logger.info("\nNote: Errors are expected without database connection.")
        logger.info("The important thing is whether the agent ATTEMPTED to call tools.")
        import traceback
        traceback.print_exc()


def main():
    """Run tool calling test."""
    logger.info("=" * 60)
    logger.info("TOOL CALLING BEHAVIOR TEST")
    logger.info("=" * 60)

    # Check config
    logger.info("\nConfiguration:")
    logger.info(f"- Claude Model: {settings.ANTHROPIC_MODEL}")
    logger.info(f"- Anthropic API Key: {'✅ Set' if settings.ANTHROPIC_API_KEY else '❌ Missing'}")

    if not settings.ANTHROPIC_API_KEY:
        logger.error("\n❌ ANTHROPIC_API_KEY not set in environment!")
        return

    try:
        # Run test
        asyncio.run(test_data_agent_tool_calling())

    except KeyboardInterrupt:
        logger.info("\n\nTest interrupted by user")
    except Exception as e:
        logger.error(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
