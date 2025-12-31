"""
Backfill Conversation Summaries

Generates and embeds summaries for all existing resolved/closed conversations.

Run with: python -m scripts.backfill_conversation_summaries
"""
import sys
import os
import asyncio
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.utils.supabase import get_supabase
from app.services.conversation_embedding import get_conversation_embedding_service
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


async def backfill_summaries(limit: int = None):
    """Backfill conversation summaries for resolved conversations."""
    logger.info("\n" + "=" * 70)
    logger.info("BACKFILLING CONVERSATION SUMMARIES")
    logger.info("=" * 70)

    supabase = get_supabase()
    service = get_conversation_embedding_service()

    try:
        # Run backfill
        results = await service.backfill_resolved_conversations(
            supabase=supabase,
            limit=limit
        )

        # Print results
        logger.info("\n" + "=" * 70)
        logger.info("BACKFILL COMPLETE")
        logger.info("=" * 70)
        logger.info(f"Total conversations: {results.get('total', 0)}")
        logger.info(f"✅ Succeeded: {results.get('succeeded', 0)}")
        logger.info(f"⏭️  Skipped (already exists): {results.get('skipped', 0)}")
        logger.info(f"❌ Failed: {results.get('failed', 0)}")

        if results.get('errors'):
            logger.info("\nErrors:")
            for error in results['errors'][:5]:  # Show first 5 errors
                logger.error(f"  - {error['conversation_id']}: {error['error']}")

            if len(results['errors']) > 5:
                logger.info(f"  ... and {len(results['errors']) - 5} more errors")

        logger.info("=" * 70)

    except Exception as e:
        logger.error(f"Error during backfill: {e}")
        import traceback
        traceback.print_exc()


def main():
    """Run backfill."""
    logger.info("=" * 70)
    logger.info("CONVERSATION SUMMARY BACKFILL SCRIPT")
    logger.info("=" * 70)
    logger.info("\nThis will:")
    logger.info("1. Find all resolved/closed conversations")
    logger.info("2. Generate summaries for each session")
    logger.info("3. Create embeddings for semantic search")
    logger.info("4. Skip conversations that already have summaries\n")

    # Parse command line arguments
    import argparse
    parser = argparse.ArgumentParser(description='Backfill conversation summaries')
    parser.add_argument('--limit', type=int, help='Max conversations to process')
    args = parser.parse_args()

    try:
        asyncio.run(backfill_summaries(limit=args.limit))
    except KeyboardInterrupt:
        logger.info("\n\nBackfill interrupted by user")
    except Exception as e:
        logger.error(f"\n❌ Backfill failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
