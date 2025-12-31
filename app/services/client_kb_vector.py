"""
Client Knowledge Base Vector Service for ABBA Support Portal

Manages semantic search over client conversation history using Upstash Vector.

Features:
- Index conversation messages for semantic search
- Client-specific search with metadata filtering
- Auto-sync new messages to vector index
- Graceful fallback to database search when Vector unavailable

Architecture:
- Uses Upstash Vector for scalable storage (10M+ conversations)
- Falls back to pgvector (conversation_embeddings table) if unavailable
- Integrates with EmbeddingService for vector generation
"""
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging

from app.utils.vector import get_vector_wrapper, VectorSearchResult
from app.utils.embeddings import EmbeddingService
from app.utils.supabase import get_supabase_client

logger = logging.getLogger(__name__)


class ClientKBVectorService:
    """
    Service for managing client conversation vectors in Upstash Vector.

    Provides semantic search over a client's conversation history
    to enable personalized AI responses.
    """

    def __init__(self):
        self.vector = get_vector_wrapper()
        self.embeddings = EmbeddingService()
        self.supabase = get_supabase_client()
        self.enabled = self.vector.enabled

        if not self.enabled:
            logger.warning("Client KB Vector service using pgvector fallback")

    async def index_message(
        self,
        message_id: str,
        conversation_id: str,
        client_id: str,
        organization_id: str,
        content: str,
        created_at: datetime
    ) -> bool:
        """
        Index a conversation message for semantic search.

        Args:
            message_id: Unique message ID
            conversation_id: Parent conversation ID
            client_id: Client who owns this conversation
            organization_id: Organization ID for multi-tenancy
            content: Message text content
            created_at: Timestamp of message

        Returns:
            True if indexed successfully
        """
        if not self.enabled:
            # Fall back to conversation_embeddings table (existing behavior)
            logger.debug(f"Skipping vector index for message {message_id} - using pgvector")
            return False

        try:
            # Generate embedding
            embedding = self.embeddings.generate_embedding(content)

            # Create vector ID
            vector_id = f"msg_{message_id}"

            # Prepare metadata for filtering
            metadata = {
                "message_id": message_id,
                "conversation_id": conversation_id,
                "client_id": client_id,
                "organization_id": organization_id,
                "content": content[:500],  # Store truncated content for preview
                "timestamp": created_at.isoformat()
            }

            # Upsert to vector index
            success = await self.vector.upsert([{
                "id": vector_id,
                "vector": embedding.tolist(),
                "metadata": metadata
            }])

            if success:
                logger.info(f"Indexed message {message_id} in Upstash Vector")

            return success

        except Exception as e:
            logger.error(f"Failed to index message {message_id}: {e}")
            return False

    async def search_client_history(
        self,
        client_id: str,
        organization_id: str,
        query: str,
        top_k: int = 5,
        conversation_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Search a client's conversation history semantically.

        Args:
            client_id: Client ID to search for
            organization_id: Organization ID for filtering
            query: Search query text
            top_k: Number of results to return
            conversation_id: Optional - filter to specific conversation

        Returns:
            List of matching messages with metadata

        Example result:
            [
                {
                    "message_id": "msg_123",
                    "conversation_id": "conv_456",
                    "content": "How do I reset my password?",
                    "timestamp": "2024-01-01T00:00:00Z",
                    "similarity": 0.92
                }
            ]
        """
        if not self.enabled:
            # Fall back to pgvector search
            return await self._search_pgvector(
                client_id, organization_id, query, top_k, conversation_id
            )

        try:
            # Generate query embedding
            query_embedding = self.embeddings.generate_embedding(query)

            # Build metadata filter
            filter_parts = [
                f"client_id = '{client_id}'",
                f"organization_id = '{organization_id}'"
            ]

            if conversation_id:
                filter_parts.append(f"conversation_id = '{conversation_id}'")

            filter_str = " AND ".join(filter_parts)

            # Query vector index
            results = await self.vector.query(
                vector=query_embedding.tolist(),
                top_k=top_k,
                filter=filter_str,
                include_metadata=True
            )

            # Format results
            formatted_results = []
            for result in results:
                formatted_results.append({
                    "message_id": result.metadata.get("message_id"),
                    "conversation_id": result.metadata.get("conversation_id"),
                    "content": result.metadata.get("content"),
                    "timestamp": result.metadata.get("timestamp"),
                    "similarity": result.score
                })

            logger.info(
                f"Found {len(formatted_results)} results for client {client_id} "
                f"(query: '{query[:50]}...')"
            )

            return formatted_results

        except Exception as e:
            logger.error(f"Client KB vector search error: {e}")
            # Fall back to pgvector on error
            return await self._search_pgvector(
                client_id, organization_id, query, top_k, conversation_id
            )

    async def _search_pgvector(
        self,
        client_id: str,
        organization_id: str,
        query: str,
        top_k: int,
        conversation_id: Optional[str]
    ) -> List[Dict[str, Any]]:
        """
        Fallback search using pgvector (conversation_embeddings table).

        This is used when Upstash Vector is unavailable or errors occur.
        """
        try:
            # Generate query embedding
            query_embedding = self.embeddings.generate_embedding(query)

            # Build Supabase query
            query_builder = self.supabase.table("conversation_embeddings").select(
                "id, conversation_id, content, created_at"
            ).eq("organization_id", organization_id)

            # Join with conversations table to filter by client_id
            # Note: This assumes conversation_embeddings has conversation_id foreign key
            query_builder = query_builder.filter(
                "conversation_id",
                "in",
                f"(SELECT id FROM conversations WHERE client_id = '{client_id}')"
            )

            if conversation_id:
                query_builder = query_builder.eq("conversation_id", conversation_id)

            # Execute vector similarity search
            # Note: pgvector uses <=> operator for cosine distance
            results = query_builder.order(
                f"embedding <=> '{query_embedding.tolist()}'",
                desc=False
            ).limit(top_k).execute()

            # Format results
            formatted_results = []
            for row in results.data:
                formatted_results.append({
                    "message_id": row["id"],
                    "conversation_id": row["conversation_id"],
                    "content": row["content"],
                    "timestamp": row["created_at"],
                    "similarity": 0.8  # Placeholder - pgvector doesn't return score
                })

            logger.info(f"pgvector fallback returned {len(formatted_results)} results")
            return formatted_results

        except Exception as e:
            logger.error(f"pgvector fallback search error: {e}")
            return []

    async def delete_conversation_vectors(
        self,
        conversation_id: str
    ) -> bool:
        """
        Delete all vectors for a conversation.

        Useful when a conversation is deleted or needs to be re-indexed.

        Args:
            conversation_id: Conversation ID to delete

        Returns:
            True if successful
        """
        if not self.enabled:
            return False

        try:
            # We need to query first to get all message IDs in this conversation
            # Note: Upstash Vector doesn't support deleting by metadata filter
            # So we need a two-step process

            # Query all vectors for this conversation (without vector data)
            results = await self.vector.query(
                vector=[0.0] * 384,  # Dummy vector
                top_k=1000,  # Get many results
                filter=f"conversation_id = '{conversation_id}'",
                include_metadata=False,
                include_vectors=False
            )

            if not results:
                logger.info(f"No vectors found for conversation {conversation_id}")
                return True

            # Extract IDs
            vector_ids = [result.id for result in results]

            # Delete all vectors
            success = await self.vector.delete(ids=vector_ids)

            if success:
                logger.info(f"Deleted {len(vector_ids)} vectors for conversation {conversation_id}")

            return success

        except Exception as e:
            logger.error(f"Failed to delete conversation vectors: {e}")
            return False

    async def reindex_conversation(
        self,
        conversation_id: str
    ) -> int:
        """
        Reindex all messages in a conversation.

        Useful after data migration or when vectors become stale.

        Args:
            conversation_id: Conversation to reindex

        Returns:
            Number of messages indexed
        """
        try:
            # Delete existing vectors
            await self.delete_conversation_vectors(conversation_id)

            # Get all messages in conversation from database
            messages = self.supabase.table("messages").select(
                "id, conversation_id, content, created_at"
            ).eq("conversation_id", conversation_id).execute()

            # Get conversation details for client_id and organization_id
            conversation = self.supabase.table("conversations").select(
                "client_id, organization_id"
            ).eq("id", conversation_id).single().execute()

            if not conversation.data:
                logger.error(f"Conversation {conversation_id} not found")
                return 0

            client_id = conversation.data["client_id"]
            organization_id = conversation.data["organization_id"]

            # Index each message
            indexed_count = 0
            for msg in messages.data:
                success = await self.index_message(
                    message_id=msg["id"],
                    conversation_id=conversation_id,
                    client_id=client_id,
                    organization_id=organization_id,
                    content=msg["content"],
                    created_at=datetime.fromisoformat(msg["created_at"])
                )

                if success:
                    indexed_count += 1

            logger.info(f"Reindexed {indexed_count}/{len(messages.data)} messages for conversation {conversation_id}")
            return indexed_count

        except Exception as e:
            logger.error(f"Failed to reindex conversation {conversation_id}: {e}")
            return 0

    async def get_index_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the vector index.

        Returns:
            Dict with vector count, size, etc.
        """
        if not self.enabled:
            return {
                "enabled": False,
                "provider": "pgvector (fallback)"
            }

        info = await self.vector.info()

        if info:
            return {
                "enabled": True,
                "provider": "upstash",
                **info
            }

        return {
            "enabled": True,
            "provider": "upstash",
            "error": "Failed to get stats"
        }


# Singleton instance
_client_kb_service: Optional[ClientKBVectorService] = None


def get_client_kb_service() -> ClientKBVectorService:
    """Get the Client KB Vector service singleton."""
    global _client_kb_service
    if _client_kb_service is None:
        _client_kb_service = ClientKBVectorService()
    return _client_kb_service
