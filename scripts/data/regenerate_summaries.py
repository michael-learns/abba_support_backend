"""
Regenerate Conversation Summaries

Deletes existing summaries and regenerates them with proper Claude API.

Run with: python -m scripts.regenerate_summaries
"""
import sys
import os
import asyncio
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.utils.supabase import get_supabase
from app.services.conversation_embedding import get_conversation_embedding_service
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


async def regenerate():
    """Delete old summaries and regenerate."""
    logger.info("\n" + "=" * 70)
    logger.info("REGENERATING CONVERSATION SUMMARIES")
    logger.info("=" * 70)

    supabase = get_supabase()

    # Step 1: Delete existing summaries
    logger.info("\n1. Deleting existing summaries...")
    delete_response = supabase.table('embeddings')\
        .delete()\
        .eq('metadata->>type', 'conversation_summary')\
        .execute()

    deleted_count = len(delete_response.data) if delete_response.data else 0
    logger.info(f"   Deleted {deleted_count} old summaries")

    # Step 2: Regenerate
    logger.info("\n2. Regenerating summaries with Claude API...")
    service = get_conversation_embedding_service()

    results = await service.backfill_resolved_conversations(
        supabase=supabase,
        limit=10  # Start with 10 to test
    )

    # Print results
    logger.info("\n" + "=" * 70)
    logger.info("REGENERATION COMPLETE")
    logger.info("=" * 70)
    logger.info(f"✅ Succeeded: {results.get('succeeded', 0)}")
    logger.info(f"⏭️  Skipped: {results.get('skipped', 0)}")
    logger.info(f"❌ Failed: {results.get('failed', 0)}")

    if results.get('errors'):
        logger.info("\nErrors:")
        for error in results['errors'][:3]:
            logger.error(f"  - {error['conversation_id']}: {error['error']}")

    logger.info("=" * 70)


def main():
    asyncio.run(regenerate())


if __name__ == "__main__":
    main()
