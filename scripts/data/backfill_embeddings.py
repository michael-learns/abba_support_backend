"""
Backfill Embeddings for Existing Messages

Creates embeddings for all existing messages in the database
so they can be searched using semantic search.

Run with: python -m scripts.backfill_embeddings
"""
import sys
import os
import asyncio

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.utils.supabase import get_supabase
from app.utils.embeddings import get_embedding_service
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


async def backfill_embeddings():
    """Backfill embeddings for all messages."""
    logger.info("\n" + "=" * 60)
    logger.info("BACKFILLING EMBEDDINGS")
    logger.info("=" * 60)

    supabase = get_supabase()
    embedding_service = get_embedding_service()

    try:
        # Get all messages
        logger.info("\nFetching all messages from database...")
        messages_response = supabase.table('messages')\
            .select('*')\
            .order('created_at', desc=False)\
            .execute()

        messages = messages_response.data
        logger.info(f"Found {len(messages)} messages")

        if not messages:
            logger.info("No messages to process!")
            return

        # Check which messages already have embeddings
        logger.info("\nChecking for existing embeddings...")
        existing_response = supabase.table('embeddings')\
            .select('metadata')\
            .execute()

        existing_message_ids = set()
        if existing_response.data:
            for emb in existing_response.data:
                if emb.get('metadata', {}).get('message_id'):
                    existing_message_ids.add(emb['metadata']['message_id'])

        logger.info(f"Found {len(existing_message_ids)} existing embeddings")

        # Filter messages that don't have embeddings yet
        messages_to_process = [
            msg for msg in messages
            if msg['id'] not in existing_message_ids and msg.get('content')
        ]

        logger.info(f"Need to create embeddings for {len(messages_to_process)} messages\n")

        if not messages_to_process:
            logger.info("All messages already have embeddings!")
            return

        # Process in batches
        batch_size = 50
        total_created = 0

        for i in range(0, len(messages_to_process), batch_size):
            batch = messages_to_process[i:i + batch_size]
            logger.info(f"Processing batch {i//batch_size + 1} ({len(batch)} messages)...")

            # Prepare documents for embedding
            documents = []
            for msg in batch:
                # Get conversation details for metadata
                conv_response = supabase.table('conversations')\
                    .select('client_id')\
                    .eq('id', msg['conversation_id'])\
                    .single()\
                    .execute()

                client_id = conv_response.data.get('client_id') if conv_response.data else None

                documents.append({
                    'content': msg['content'],
                    'metadata': {
                        'type': 'client_history',
                        'message_id': msg['id'],
                        'conversation_id': msg['conversation_id'],
                        'client_id': client_id,
                        'sender_type': msg['sender_type'],
                        'timestamp': msg['created_at']
                    }
                })

            # Create embeddings in batch
            try:
                await embedding_service.store_embeddings_batch(supabase, documents)
                total_created += len(documents)
                logger.info(f"  ✅ Created {len(documents)} embeddings")
            except Exception as e:
                logger.error(f"  ❌ Error creating embeddings: {e}")

        logger.info("\n" + "=" * 60)
        logger.info(f"BACKFILL COMPLETE")
        logger.info(f"Created {total_created} new embeddings")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"Error during backfill: {e}")
        import traceback
        traceback.print_exc()


def main():
    """Run backfill."""
    logger.info("=" * 60)
    logger.info("EMBEDDING BACKFILL SCRIPT")
    logger.info("=" * 60)
    logger.info("\nThis will create embeddings for all existing messages")
    logger.info("so they can be searched using semantic search.\n")

    try:
        asyncio.run(backfill_embeddings())
    except KeyboardInterrupt:
        logger.info("\n\nBackfill interrupted by user")
    except Exception as e:
        logger.error(f"\n❌ Backfill failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
