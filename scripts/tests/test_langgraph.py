"""
Test LangGraph Data Agent

Verifies that the LangGraph-based data agent works correctly.

Run with: python -m scripts.test_langgraph
"""
import sys
import os
import asyncio

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.agents.data_agent_langgraph import get_data_agent_langgraph
from app.config import settings
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


async def test_langgraph_agent():
    """Test that LangGraph Data Agent works."""
    logger.info("\n" + "=" * 60)
    logger.info("TESTING LANGGRAPH DATA AGENT")
    logger.info("=" * 60)

    # Test query
    query = "What are my issues?"
    logger.info(f"\nQuery: \"{query}\"")
    logger.info("\nExpected behavior:")
    logger.info("1. Agent calls get_client_issues() automatically")
    logger.info("2. LangGraph manages the tool-calling loop")
    logger.info("3. Agent provides final response without hitting max iterations\n")

    # Create agent
    agent = get_data_agent_langgraph()

    # Mock data
    conversation_history = []
    organization_id = "550e8400-e29b-41d4-a716-446655440000"  # Valid UUID
    client_id = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"  # Valid UUID
    user_role = "client"

    logger.info("Calling LangGraph Data Agent...")
    logger.info("(This will fail at the database level due to non-existent UUIDs,")
    logger.info(" but we can verify the agent behavior)\n")

    try:
        result = await agent.handle(
            query=query,
            conversation_history=conversation_history,
            organization_id=organization_id,
            client_id=client_id,
            user_role=user_role
        )

        logger.info("\n" + "=" * 60)
        logger.info("RESULT")
        logger.info("=" * 60)
        logger.info(f"Content: {result['content'][:300]}...")
        logger.info(f"Stop reason: {result['stop_reason']}")
        logger.info(f"Tool calls: {len(result['tool_calls'])} tools called\n")

        if result['tool_calls']:
            logger.info("✅ SUCCESS: Agent called tools!")
            for tool_call in result['tool_calls']:
                logger.info(f"  - {tool_call['name']}({tool_call.get('input', {})})")

            if result['stop_reason'] == 'end_turn':
                logger.info("\n✅ SUCCESS: Agent completed without max iterations!")
            else:
                logger.info(f"\n⚠️ WARNING: Unexpected stop reason: {result['stop_reason']}")
        else:
            logger.info("\n⚠️ WARNING: No tools were called")

    except Exception as e:
        logger.error(f"\n❌ Error during test: {e}")
        import traceback
        traceback.print_exc()


def main():
    """Run LangGraph test."""
    logger.info("=" * 60)
    logger.info("LANGGRAPH DATA AGENT TEST")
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
        asyncio.run(test_langgraph_agent())

        logger.info("\n" + "=" * 60)
        logger.info("Test completed!")
        logger.info("=" * 60)

    except KeyboardInterrupt:
        logger.info("\n\nTest interrupted by user")
    except Exception as e:
        logger.error(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
