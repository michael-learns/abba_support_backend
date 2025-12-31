"""
Test script for MCP servers

This script tests all three MCP servers independently:
1. Product Knowledge Base MCP
2. Client Knowledge Base MCP
3. Database Tools MCP

Run with: python -m scripts.test_mcp_tools
"""
import sys
import os
import asyncio

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.mcp.product_kb import get_product_kb_mcp
from app.mcp.client_kb import get_client_kb_mcp
from app.mcp.db_tools import get_db_tools_mcp
from app.utils.supabase import get_supabase
from app.config import settings
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def test_product_kb_mcp():
    """Test Product Knowledge Base MCP."""
    logger.info("\n" + "=" * 60)
    logger.info("Testing Product Knowledge Base MCP")
    logger.info("=" * 60)

    mcp = get_product_kb_mcp()
    supabase = get_supabase()

    # Test 1: Get available tools
    logger.info("\n1. Getting available tools...")
    tools = mcp.get_tools()
    logger.info(f"Available tools: {[tool['name'] for tool in tools]}")

    # Test 2: Search product docs
    logger.info("\n2. Testing search_product_docs...")
    result = await mcp.search_product_docs(
        supabase=supabase,
        query="How do I create a new conversation?",
        match_threshold=0.3,
        match_count=3,
        user_role="client"
    )
    logger.info(f"Search result: {result['success']}")
    logger.info(f"Results found: {result['results_count']}")
    if result['results']:
        logger.info(f"First result: {result['results'][0]['content'][:100]}...")

    # Test 3: Get FAQs (you'll need to create a test organization first)
    logger.info("\n3. Testing get_faqs...")
    # Replace with your actual organization ID
    test_org_id = "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11"  # Default from migration

    result = await mcp.get_faqs(
        supabase=supabase,
        organization_id=test_org_id,
        limit=5,
        user_role="client"
    )
    logger.info(f"FAQ result: {result['success']}")
    logger.info(f"FAQs found: {result['faqs_count']}")

    logger.info("\n✅ Product KB MCP tests complete!")


async def test_client_kb_mcp():
    """Test Client Knowledge Base MCP."""
    logger.info("\n" + "=" * 60)
    logger.info("Testing Client Knowledge Base MCP")
    logger.info("=" * 60)

    mcp = get_client_kb_mcp()
    supabase = get_supabase()

    # Test 1: Get available tools (agent role)
    logger.info("\n1. Getting available tools for agent...")
    tools = mcp.get_tools(user_role="agent")
    logger.info(f"Available tools for agent: {[tool['name'] for tool in tools]}")

    # Test 2: Get available tools (client role - should be empty)
    logger.info("\n2. Getting available tools for client...")
    tools = mcp.get_tools(user_role="client")
    logger.info(f"Available tools for client: {[tool['name'] for tool in tools]}")

    # Test 3: Search client history (requires a client with embeddings)
    logger.info("\n3. Testing search_client_history (access control)...")

    # Test with client role (should fail)
    result = await mcp.search_client_history(
        supabase=supabase,
        client_id="test-client-id",
        query="previous issues",
        user_role="client"
    )
    logger.info(f"Client role access: {result['success']} (should be False)")
    logger.info(f"Error message: {result.get('error', 'N/A')}")

    # Test with agent role
    result = await mcp.search_client_history(
        supabase=supabase,
        client_id="test-client-id",
        query="previous issues",
        user_role="agent"
    )
    logger.info(f"Agent role access: {result['success']}")

    logger.info("\n✅ Client KB MCP tests complete!")


async def test_db_tools_mcp():
    """Test Database Tools MCP."""
    logger.info("\n" + "=" * 60)
    logger.info("Testing Database Tools MCP")
    logger.info("=" * 60)

    mcp = get_db_tools_mcp()
    supabase = get_supabase()

    # Test 1: Get available tools (agent role)
    logger.info("\n1. Getting available tools for agent...")
    tools = mcp.get_tools(user_role="agent")
    logger.info(f"Available tools for agent: {[tool['name'] for tool in tools]}")

    # Test 2: Get available tools (client role - should be empty)
    logger.info("\n2. Getting available tools for client...")
    tools = mcp.get_tools(user_role="client")
    logger.info(f"Available tools for client: {[tool['name'] for tool in tools]}")

    # Test 3: Get client info (requires actual client data)
    logger.info("\n3. Testing get_client_info (access control)...")

    test_org_id = "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11"

    # First, try to get a real client ID from the database
    clients_response = supabase.table('clients')\
        .select('id')\
        .eq('organization_id', test_org_id)\
        .limit(1)\
        .execute()

    if clients_response.data:
        test_client_id = clients_response.data[0]['id']
        logger.info(f"Using test client ID: {test_client_id}")

        # Test with client role (should fail)
        result = await mcp.get_client_info(
            supabase=supabase,
            organization_id=test_org_id,
            client_id=test_client_id,
            user_role="client"
        )
        logger.info(f"Client role access: {result['success']} (should be False)")

        # Test with agent role
        result = await mcp.get_client_info(
            supabase=supabase,
            organization_id=test_org_id,
            client_id=test_client_id,
            user_role="agent"
        )
        logger.info(f"Agent role access: {result['success']}")
        if result['success']:
            logger.info(f"Client name: {result['client']['name']}")
            logger.info(f"Total conversations: {result['client']['total_conversations']}")
            logger.info(f"Total issues: {result['client']['total_issues']}")
    else:
        logger.info("No clients found in database - skipping client info test")

    # Test 4: Get client issues
    logger.info("\n4. Testing get_client_issues...")
    if clients_response.data:
        result = await mcp.get_client_issues(
            supabase=supabase,
            organization_id=test_org_id,
            client_id=test_client_id,
            user_role="agent",
            limit=5
        )
        logger.info(f"Issues result: {result['success']}")
        logger.info(f"Issues found: {result.get('issues_count', 0)}")
    else:
        logger.info("No clients found in database - skipping issues test")

    logger.info("\n✅ Database Tools MCP tests complete!")


async def test_tool_calling():
    """Test the call_tool method for all MCPs."""
    logger.info("\n" + "=" * 60)
    logger.info("Testing call_tool Methods")
    logger.info("=" * 60)

    supabase = get_supabase()
    test_org_id = "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11"

    # Test Product KB MCP call_tool
    logger.info("\n1. Testing ProductKB.call_tool...")
    product_mcp = get_product_kb_mcp()

    result = await product_mcp.call_tool(
        tool_name="search_product_docs",
        supabase=supabase,
        organization_id=test_org_id,
        user_role="client",
        query="chat features"
    )
    logger.info(f"search_product_docs via call_tool: {result['success']}")

    result = await product_mcp.call_tool(
        tool_name="get_faqs",
        supabase=supabase,
        organization_id=test_org_id,
        user_role="agent",
        limit=3
    )
    logger.info(f"get_faqs via call_tool: {result['success']}")

    # Test Client KB MCP call_tool
    logger.info("\n2. Testing ClientKB.call_tool...")
    client_mcp = get_client_kb_mcp()

    result = await client_mcp.call_tool(
        tool_name="search_client_history",
        supabase=supabase,
        organization_id=test_org_id,
        user_role="agent",
        client_id="test-id",
        query="test query"
    )
    logger.info(f"search_client_history via call_tool: {result['success']}")

    # Test DB Tools MCP call_tool
    logger.info("\n3. Testing DBTools.call_tool...")
    db_mcp = get_db_tools_mcp()

    # Get a real client ID
    clients_response = supabase.table('clients')\
        .select('id')\
        .eq('organization_id', test_org_id)\
        .limit(1)\
        .execute()

    if clients_response.data:
        test_client_id = clients_response.data[0]['id']

        result = await db_mcp.call_tool(
            tool_name="get_client_info",
            supabase=supabase,
            organization_id=test_org_id,
            user_role="agent",
            client_id=test_client_id
        )
        logger.info(f"get_client_info via call_tool: {result['success']}")

    logger.info("\n✅ call_tool tests complete!")


async def main():
    """Run all tests."""
    logger.info("=" * 60)
    logger.info("MCP SERVERS TEST SUITE")
    logger.info("=" * 60)

    try:
        # Test each MCP server
        await test_product_kb_mcp()
        await test_client_kb_mcp()
        await test_db_tools_mcp()

        # Test call_tool methods
        await test_tool_calling()

        logger.info("\n" + "=" * 60)
        logger.info("ALL TESTS COMPLETE! ✅")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
