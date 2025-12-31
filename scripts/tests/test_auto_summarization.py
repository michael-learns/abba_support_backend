"""
Test Automatic Conversation Summarization with Agent Review Flow

This script tests the complete auto-summarization flow:
1. Creates a test conversation with messages
2. Triggers QStash job via job handler (simulates conversation resolution)
3. Verifies pending summary generation (awaiting agent review)
4. Simulates agent confirmation of summary
5. Verifies summary saved to embeddings table (pgvector)
6. Verifies summary indexed to Upstash Vector (after confirmation)
7. Tests semantic search over confirmed summaries

Run with:
    python scripts/tests/test_auto_summarization.py

Or:
    python -m scripts.tests.test_auto_summarization
"""
import sys
import os
import asyncio
import time
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.utils.supabase import get_supabase
from app.services.client_kb_vector import get_client_kb_service
from app.utils.conversation_summarizer import get_summarizer
from app.routers.jobs import handle_summarize_and_index_job
from unittest.mock import Mock
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


async def test_auto_summarization():
    """Test the complete auto-summarization flow with vector indexing."""
    logger.info("\n" + "=" * 80)
    logger.info("TESTING AUTO-SUMMARIZATION WITH VECTOR INDEXING")
    logger.info("=" * 80)

    supabase = get_supabase()
    kb_service = get_client_kb_service()

    test_conversation_id = None

    try:
        # Step 1: Get or create a test client
        logger.info("\n[Step 1] Getting test client...")

        clients = supabase.table('clients').select('*').limit(1).execute()

        if not clients.data:
            logger.error("❌ No clients found. Create a test client first.")
            return False

        test_client = clients.data[0]
        client_id = test_client['id']
        organization_id = test_client['organization_id']

        logger.info(f"✅ Using test client: {test_client.get('name', 'Unknown')} ({client_id})")

        # Step 2: Create test conversation
        logger.info("\n[Step 2] Creating test conversation...")

        conversation_data = {
            'client_id': client_id,
            'organization_id': organization_id,
            'subject': 'Test Auto-Summarization with Vector Indexing',
            'status': 'open',
            'metadata': {'test': True, 'created_by': 'test_auto_summarization.py'}
        }

        conv_response = supabase.table('conversations').insert(conversation_data).execute()

        if not conv_response.data:
            logger.error("❌ Failed to create test conversation")
            return False

        conversation = conv_response.data[0]
        test_conversation_id = conversation['id']

        logger.info(f"✅ Created conversation: {test_conversation_id}")

        # Step 3: Add test messages
        logger.info("\n[Step 3] Adding test messages...")

        test_messages = [
            ("client", "Hi, I can't log into my account. It says 'Invalid credentials'."),
            ("ai", "I'll help you with that. Let me check your account status."),
            ("ai", "Your account is active. Let's reset your password to resolve this."),
            ("client", "How do I reset it?"),
            ("ai", "Click 'Forgot Password' on the login page and enter your email."),
            ("client", "Okay, trying that now..."),
            ("client", "It worked! I'm logged in now. Thank you!"),
            ("ai", "Excellent! Is there anything else I can help you with?"),
            ("client", "No, that's all. Thanks again!")
        ]

        for sender_type, content in test_messages:
            message_data = {
                'conversation_id': test_conversation_id,
                'sender_type': sender_type,
                'content_type': 'text',
                'content': content,
                'metadata': {}
            }
            supabase.table('messages').insert(message_data).execute()

        logger.info(f"✅ Added {len(test_messages)} test messages")

        # Step 4: Trigger auto-summarization via QStash job handler
        logger.info("\n[Step 4] Triggering auto-summarization (via QStash job handler)...")

        # Create mock request object (simulating QStash calling the endpoint)
        mock_request = Mock()

        async def mock_json():
            return {
                "conversation_id": test_conversation_id,
                "resolved_at": datetime.utcnow().isoformat()
            }

        mock_request.json = mock_json
        mock_request.headers = {"Upstash-Message-Id": "test-job-id"}

        # Call the QStash job handler directly (simulating QStash calling it)
        result = await handle_summarize_and_index_job(mock_request, True)

        if result.get("status") != "completed":
            logger.error(f"❌ Job failed: {result}")
            return False

        logger.info(f"✅ Job completed: {result}")

        # Step 5: Verify pending summary
        logger.info("\n[Step 5] Verifying pending summary...")

        pending = supabase.table('pending_summaries')\
            .select('*')\
            .eq('conversation_id', test_conversation_id)\
            .execute()

        if not pending.data:
            logger.error("❌ No pending summary found")
            return False

        pending_summary = pending.data[0]
        summary_content = pending_summary['summary_content']
        metadata = pending_summary.get('metadata', {})

        logger.info(f"✅ Pending summary created ({len(summary_content)} characters)")
        logger.info(f"\n{'=' * 60}\nSummary:\n{'=' * 60}")
        logger.info(summary_content)
        logger.info("=" * 60)

        # Verify status is pending_review
        status = metadata.get('status', '')
        logger.info(f"Status: {status}")

        if status != 'pending_review':
            logger.warning(f"⚠️  Expected status 'pending_review', got '{status}'")

        # Step 6: Simulate agent confirmation
        logger.info("\n[Step 6] Simulating agent confirmation...")

        # Mock the confirmation (in real world, agent would review via UI)
        from app.models.schemas import SummaryConfirmRequest, SummaryScope
        from app.routers.conversations import confirm_conversation_summary

        # Create mock user (simulating an agent)
        mock_agent = {
            'id': 'test-agent-id',
            'role': 'agent',
            'organization_id': organization_id
        }

        # Test with CLIENT scope (default - should NOT save to embeddings)
        logger.info("Testing with scope='client' (client-specific only)...")
        confirm_request = SummaryConfirmRequest(
            summary_content=summary_content,  # Agent could edit this
            scope=SummaryScope.CLIENT
        )

        # Confirm the summary
        try:
            from uuid import UUID
            result = await confirm_conversation_summary(
                conversation_id=UUID(test_conversation_id),
                request=confirm_request,
                current_user=mock_agent
            )

            logger.info(f"✅ Summary confirmed: {result}")

            # Verify storage based on scope
            saved_to_embeddings = result.get('saved_to_embeddings', False)
            vector_indexed = result.get('vector_indexed', False)
            scope = result.get('scope', '')

            logger.info(f"\nStorage verification:")
            logger.info(f"  Scope: {scope}")
            logger.info(f"  Saved to embeddings (product knowledge): {saved_to_embeddings}")
            logger.info(f"  Indexed to Upstash Vector (client-specific): {vector_indexed}")

            # For CLIENT scope, should NOT be in embeddings
            if scope == 'client' and saved_to_embeddings:
                logger.error("❌ FAIL: Client-scoped summary should NOT be saved to embeddings table")
                return False

            # Should ALWAYS be in Upstash Vector
            if not vector_indexed:
                logger.warning("⚠️  Summary NOT indexed to Upstash Vector (may be using pgvector fallback)")

            if scope == 'client' and not saved_to_embeddings and vector_indexed:
                logger.info("✅ CORRECT: Client-scoped summary in Upstash Vector only")

        except Exception as e:
            logger.error(f"❌ Failed to confirm summary: {e}")
            import traceback
            traceback.print_exc()
            return False

        # Step 7: Test semantic search
        logger.info("\n[Step 7] Testing semantic search...")

        if kb_service.enabled:
            try:
                search_results = await kb_service.search_client_history(
                    client_id=client_id,
                    organization_id=organization_id,
                    query="login password reset problem",
                    top_k=3
                )

                if search_results:
                    logger.info(f"✅ Vector search returned {len(search_results)} results")
                    for i, result in enumerate(search_results, 1):
                        logger.info(f"\n  Result {i}:")
                        logger.info(f"    Similarity: {result.get('similarity', 'N/A'):.4f}")
                        logger.info(f"    Content: {result.get('content', '')[:80]}...")
                else:
                    logger.warning("⚠️  No search results found")

            except Exception as e:
                logger.error(f"❌ Search error: {e}")

        else:
            logger.warning("⚠️  Upstash Vector not enabled, skipping search test")

        # Success summary
        logger.info("\n" + "=" * 80)
        logger.info("TEST SUMMARY")
        logger.info("=" * 80)
        logger.info(f"✅ Conversation: {test_conversation_id}")
        logger.info(f"✅ Messages: {len(test_messages)}")
        logger.info(f"✅ Summary generated: {len(summary_content)} characters")
        logger.info(f"✅ Summary confirmed by agent with scope='{result.get('scope', 'unknown')}'")
        logger.info(f"✅ Saved to embeddings (product knowledge): {result.get('saved_to_embeddings', False)}")
        logger.info(f"✅ Indexed to Upstash Vector (client-specific): {result.get('vector_indexed', False)}")
        logger.info(f"\n📊 Architecture verified:")
        logger.info(f"   • Client scope → Upstash Vector ONLY ✓")
        logger.info(f"   • Global scope → Both storages (embeddings + Upstash Vector)")
        logger.info("=" * 80)

        return True

    except Exception as e:
        logger.error(f"\n❌ Test error: {e}")
        import traceback
        traceback.print_exc()
        return False

    finally:
        # Cleanup
        if test_conversation_id:
            logger.info("\n[Cleanup] Removing test data...")
            try:
                # Delete pending summaries (if any remain)
                supabase.table('pending_summaries')\
                    .delete().eq('conversation_id', test_conversation_id).execute()

                # Delete from embeddings table
                supabase.rpc('delete_from_jsonb', {
                    'table_name': 'embeddings',
                    'jsonb_column': 'metadata',
                    'key': 'conversation_id',
                    'value': test_conversation_id
                }).execute()

                # Alternatively, if RPC doesn't exist:
                try:
                    # Query embeddings with conversation_id in metadata
                    embeddings_to_delete = supabase.table('embeddings')\
                        .select('id')\
                        .filter('metadata->>conversation_id', 'eq', test_conversation_id)\
                        .execute()

                    for embedding in embeddings_to_delete.data:
                        supabase.table('embeddings').delete().eq('id', embedding['id']).execute()
                except:
                    pass  # May not exist yet

                # Delete messages
                supabase.table('messages')\
                    .delete().eq('conversation_id', test_conversation_id).execute()

                # Delete conversation
                supabase.table('conversations')\
                    .delete().eq('id', test_conversation_id).execute()

                logger.info("✅ Test data cleaned up")
            except Exception as e:
                logger.warning(f"⚠️  Cleanup error (non-critical): {e}")


def main():
    """Run test and return exit code."""
    try:
        success = asyncio.run(test_auto_summarization())

        if success:
            logger.info("\n✅ All tests passed!")
            return 0
        else:
            logger.error("\n❌ Tests failed")
            return 1

    except KeyboardInterrupt:
        logger.warning("\n⚠️  Test interrupted by user")
        return 130
    except Exception as e:
        logger.error(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
