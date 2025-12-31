"""
Test Client KB MCP with Upstash Vector Integration

Tests that the Client KB MCP now searches Upstash Vector for conversation summaries
instead of pgvector for individual messages.

Usage:
    python scripts/tests/test_client_kb_upstash.py
"""
import asyncio
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from app.mcp.client_kb import get_client_kb_mcp
from app.utils.supabase import get_supabase_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def test_client_kb_search():
    """Test that Client KB searches Upstash Vector for summaries."""

    print("\n" + "="*60)
    print("Testing Client KB MCP with Upstash Vector")
    print("="*60 + "\n")

    # Initialize
    supabase = get_supabase_client()
    client_kb = get_client_kb_mcp()

    # Step 1: Get a client with conversation summaries
    print("Step 1: Finding a client with confirmed summaries...")

    # Query for clients who have resolved/closed conversations
    conversations = supabase.table('conversations')\
        .select('client_id, id, subject')\
        .in_('status', ['resolved', 'closed'])\
        .limit(5)\
        .execute()

    if not conversations.data:
        print("❌ No resolved/closed conversations found")
        print("   Create a conversation and resolve it first")
        return

    # Pick the first conversation
    test_conversation = conversations.data[0]
    client_id = test_conversation['client_id']
    conversation_id = test_conversation['id']
    subject = test_conversation.get('subject', 'N/A')

    print(f"✅ Found client: {client_id}")
    print(f"   Conversation: {conversation_id}")
    print(f"   Subject: {subject}\n")

    # Step 2: Check if this conversation has a confirmed summary
    print("Step 2: Checking for confirmed summary...")

    # Check pending_summaries table
    pending = supabase.table('pending_summaries')\
        .select('*')\
        .eq('conversation_id', conversation_id)\
        .execute()

    if pending.data:
        print(f"⚠️  Found pending summary (not yet confirmed)")
        print(f"   Status: {pending.data[0].get('metadata', {}).get('status')}")
        print(f"   Confirm the summary first via the UI or API\n")

    # Step 3: Search client history with a relevant query
    print("Step 3: Testing Client KB search...")

    # Use the conversation subject as the query
    query = subject if subject != 'N/A' else "issue problem help"

    print(f"   Query: '{query}'")
    print(f"   Searching Upstash Vector for summaries...\n")

    # Execute search
    result = await client_kb.search_client_history(
        supabase=supabase,
        client_id=client_id,
        query=query,
        match_count=3,
        user_role='agent'
    )

    # Display results
    print("="*60)
    print("RESULTS")
    print("="*60 + "\n")

    if result['success']:
        print(f"✅ Search successful!")
        print(f"   Source: {result.get('source', 'unknown')}")
        print(f"   Results count: {result['results_count']}\n")

        if result['results_count'] > 0:
            print("Top results:\n")
            for i, res in enumerate(result['results'], 1):
                print(f"{i}. Similarity: {res['similarity']:.3f}")
                print(f"   Type: {res['type']}")
                print(f"   Conversation: {res.get('conversation_id', 'N/A')}")
                print(f"   Content preview: {res['content'][:200]}...")
                print()
        else:
            print("⚠️  No summaries found for this client")
            print("   This could mean:")
            print("   1. No conversations have been resolved/closed yet")
            print("   2. Pending summaries haven't been confirmed yet")
            print("   3. Confirmed summaries haven't been indexed to Upstash Vector yet")

            # Check if Upstash Vector is enabled
            from app.services.client_kb_vector import get_client_kb_service
            kb_service = get_client_kb_service()

            if not kb_service.enabled:
                print("\n⚠️  Upstash Vector is NOT enabled - falling back to pgvector")
                print("   Check your UPSTASH_VECTOR_URL and UPSTASH_VECTOR_TOKEN env vars")
    else:
        print(f"❌ Search failed: {result['error']}")

    print("\n" + "="*60)
    print("Test complete!")
    print("="*60)


if __name__ == "__main__":
    asyncio.run(test_client_kb_search())
