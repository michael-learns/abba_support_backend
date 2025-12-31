"""
Conversation Embedding Service

Handles the end-to-end process of:
1. Detecting when a conversation is resolved
2. Generating a summary of the session
3. Creating and storing the embedding

Called automatically when conversation status changes to 'resolved' or 'closed'.
"""
import logging
from typing import Dict, Any, Optional
from datetime import datetime
from supabase import Client
from app.utils.conversation_summarizer import get_summarizer
from app.utils.embeddings import get_embedding_service

logger = logging.getLogger(__name__)


class ConversationEmbeddingService:
    """Service for embedding conversation summaries."""

    def __init__(self):
        """Initialize the service."""
        self.summarizer = get_summarizer()
        self.embedding_service = get_embedding_service()

    async def process_resolved_conversation(
        self,
        supabase: Client,
        conversation_id: str,
        resolved_at: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Process a resolved conversation: generate summary and create embedding.

        This is the main entry point called when a conversation is marked as resolved.

        Args:
            supabase: Supabase client
            conversation_id: Conversation UUID
            resolved_at: When it was resolved (defaults to now)

        Returns:
            Result dictionary with success status
        """
        try:
            logger.info(f"Processing resolved conversation: {conversation_id}")

            # Check if we already have a summary for this session
            existing = await self._check_existing_summary(supabase, conversation_id, resolved_at)
            if existing:
                logger.info(f"Summary already exists for conversation {conversation_id}")
                return {
                    "success": True,
                    "message": "Summary already exists",
                    "summary_id": existing
                }

            # Generate summary
            summary_result = await self.summarizer.generate_summary(
                supabase=supabase,
                conversation_id=conversation_id,
                end_time=resolved_at
            )

            if not summary_result.get("success"):
                logger.error(f"Failed to generate summary: {summary_result.get('error')}")
                return summary_result

            # Create embedding
            content = summary_result["content"]
            metadata = summary_result["metadata"]

            # Generate embedding vector
            embedding = self.embedding_service.generate_embedding(content)

            # Store in embeddings table
            insert_response = supabase.table('embeddings').insert({
                'content': content,
                'embedding': embedding,
                'metadata': metadata
            }).execute()

            if not insert_response.data:
                raise Exception("Failed to insert embedding")

            summary_id = insert_response.data[0]['id']

            logger.info(f"Successfully created embedding for conversation {conversation_id}: {summary_id}")

            return {
                "success": True,
                "summary_id": summary_id,
                "conversation_id": conversation_id,
                "message_count": metadata.get("message_count"),
                "content_preview": content[:200] + "..." if len(content) > 200 else content
            }

        except Exception as e:
            logger.error(f"Error processing resolved conversation: {e}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "error": str(e),
                "conversation_id": conversation_id
            }

    async def _check_existing_summary(
        self,
        supabase: Client,
        conversation_id: str,
        resolved_at: Optional[datetime]
    ) -> Optional[str]:
        """
        Check if we already have a summary for this conversation session.

        We might have multiple summaries for the same conversation if it was
        reopened multiple times. Check based on session_end timestamp.

        Args:
            supabase: Supabase client
            conversation_id: Conversation UUID
            resolved_at: When resolved

        Returns:
            Existing summary ID if found, None otherwise
        """
        try:
            # Query embeddings table for existing summaries
            response = supabase.table('embeddings')\
                .select('id, metadata')\
                .eq('metadata->>type', 'conversation_summary')\
                .eq('metadata->>conversation_id', conversation_id)\
                .execute()

            if not response.data:
                return None

            # If resolved_at provided, check for matching session
            if resolved_at:
                for summary in response.data:
                    session_end = summary.get('metadata', {}).get('session_end')
                    if session_end:
                        # If session ends within 1 minute of resolved_at, consider it the same
                        session_end_dt = datetime.fromisoformat(session_end.replace('Z', '+00:00'))
                        diff = abs((session_end_dt - resolved_at).total_seconds())
                        if diff < 60:  # Within 1 minute
                            return summary['id']

            # Otherwise, just return the most recent one
            return response.data[0]['id'] if response.data else None

        except Exception as e:
            logger.error(f"Error checking existing summary: {e}")
            return None

    async def backfill_resolved_conversations(
        self,
        supabase: Client,
        limit: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Backfill summaries for existing resolved conversations.

        Args:
            supabase: Supabase client
            limit: Max conversations to process (None = all)

        Returns:
            Summary of backfill results
        """
        try:
            logger.info("Starting conversation summary backfill...")

            # Get all resolved/closed conversations
            query = supabase.table('conversations')\
                .select('id, status, updated_at')\
                .in_('status', ['resolved', 'closed'])\
                .order('updated_at', desc=True)

            if limit:
                query = query.limit(limit)

            response = query.execute()
            conversations = response.data if response.data else []

            logger.info(f"Found {len(conversations)} resolved conversations")

            results = {
                "total": len(conversations),
                "succeeded": 0,
                "failed": 0,
                "skipped": 0,
                "errors": []
            }

            for conv in conversations:
                conv_id = conv['id']
                resolved_at = datetime.fromisoformat(conv['updated_at'].replace('Z', '+00:00'))

                result = await self.process_resolved_conversation(
                    supabase=supabase,
                    conversation_id=conv_id,
                    resolved_at=resolved_at
                )

                if result.get("success"):
                    if result.get("message") == "Summary already exists":
                        results["skipped"] += 1
                    else:
                        results["succeeded"] += 1
                        logger.info(f"  ✅ {conv_id}")
                else:
                    results["failed"] += 1
                    results["errors"].append({
                        "conversation_id": conv_id,
                        "error": result.get("error")
                    })
                    logger.error(f"  ❌ {conv_id}: {result.get('error')}")

            logger.info(f"Backfill complete: {results['succeeded']} succeeded, {results['failed']} failed, {results['skipped']} skipped")

            return results

        except Exception as e:
            logger.error(f"Error during backfill: {e}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "error": str(e)
            }


# Global instance
_conversation_embedding_service: Optional[ConversationEmbeddingService] = None


def get_conversation_embedding_service() -> ConversationEmbeddingService:
    """Get or create the global conversation embedding service."""
    global _conversation_embedding_service
    if _conversation_embedding_service is None:
        _conversation_embedding_service = ConversationEmbeddingService()
    return _conversation_embedding_service
