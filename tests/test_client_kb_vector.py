"""
Unit Tests for Client KB Vector Service (app/services/client_kb_vector.py)

Tests the ClientKBVectorService class for:
- Message indexing
- Client history search
- pgvector fallback
- Conversation deletion
- Conversation reindexing
- Index statistics

All tests use mocked Vector and Supabase clients.
"""
import pytest
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime
import numpy as np

from app.services.client_kb_vector import ClientKBVectorService, get_client_kb_service
from app.utils.vector import VectorSearchResult


@pytest.mark.unit
@pytest.mark.vector
class TestClientKBVectorServiceInitialization:
    """Tests for ClientKBVectorService initialization."""

    def test_service_disabled_when_vector_unavailable(self, mock_vector_wrapper, mock_embedding_service, mock_supabase_client):
        """Should be disabled when Vector is unavailable."""
        mock_vector_wrapper.enabled = False

        with patch('app.services.client_kb_vector.get_vector_wrapper', return_value=mock_vector_wrapper), \
             patch('app.services.client_kb_vector.EmbeddingService', return_value=mock_embedding_service), \
             patch('app.services.client_kb_vector.get_supabase_client', return_value=mock_supabase_client):
            service = ClientKBVectorService()

        assert service.enabled is False

    def test_service_enabled_when_vector_available(self, mock_vector_wrapper, mock_embedding_service, mock_supabase_client):
        """Should be enabled when Vector is available."""
        mock_vector_wrapper.enabled = True

        with patch('app.services.client_kb_vector.get_vector_wrapper', return_value=mock_vector_wrapper), \
             patch('app.services.client_kb_vector.EmbeddingService', return_value=mock_embedding_service), \
             patch('app.services.client_kb_vector.get_supabase_client', return_value=mock_supabase_client):
            service = ClientKBVectorService()

        assert service.enabled is True


@pytest.mark.unit
@pytest.mark.vector
class TestIndexMessage:
    """Tests for index_message() method."""

    @pytest.mark.asyncio
    async def test_index_message_returns_false_when_disabled(self, mock_vector_wrapper, mock_embedding_service, mock_supabase_client):
        """Should return False when Vector is disabled."""
        mock_vector_wrapper.enabled = False

        with patch('app.services.client_kb_vector.get_vector_wrapper', return_value=mock_vector_wrapper), \
             patch('app.services.client_kb_vector.EmbeddingService', return_value=mock_embedding_service), \
             patch('app.services.client_kb_vector.get_supabase_client', return_value=mock_supabase_client):
            service = ClientKBVectorService()
            result = await service.index_message(
                message_id="msg-123",
                conversation_id="conv-456",
                client_id="client-789",
                organization_id="org-999",
                content="Test message",
                created_at=datetime.utcnow()
            )

        assert result is False

    @pytest.mark.asyncio
    async def test_index_message_creates_embedding(self, mock_vector_wrapper, mock_embedding_service, mock_supabase_client):
        """Should generate embedding for message content."""
        mock_vector_wrapper.enabled = True
        mock_vector_wrapper.upsert.return_value = True

        with patch('app.services.client_kb_vector.get_vector_wrapper', return_value=mock_vector_wrapper), \
             patch('app.services.client_kb_vector.EmbeddingService', return_value=mock_embedding_service), \
             patch('app.services.client_kb_vector.get_supabase_client', return_value=mock_supabase_client):
            service = ClientKBVectorService()
            await service.index_message(
                message_id="msg-123",
                conversation_id="conv-456",
                client_id="client-789",
                organization_id="org-999",
                content="Test message",
                created_at=datetime.utcnow()
            )

        mock_embedding_service.generate_embedding.assert_called_once_with("Test message")

    @pytest.mark.asyncio
    async def test_index_message_upserts_vector(self, mock_vector_wrapper, mock_embedding_service, mock_supabase_client):
        """Should upsert vector with proper metadata."""
        mock_vector_wrapper.enabled = True
        mock_vector_wrapper.upsert.return_value = True
        mock_embedding = np.random.rand(384)
        mock_embedding_service.generate_embedding.return_value = mock_embedding

        with patch('app.services.client_kb_vector.get_vector_wrapper', return_value=mock_vector_wrapper), \
             patch('app.services.client_kb_vector.EmbeddingService', return_value=mock_embedding_service), \
             patch('app.services.client_kb_vector.get_supabase_client', return_value=mock_supabase_client):
            service = ClientKBVectorService()
            result = await service.index_message(
                message_id="msg-123",
                conversation_id="conv-456",
                client_id="client-789",
                organization_id="org-999",
                content="Test message",
                created_at=datetime.utcnow()
            )

        assert result is True
        mock_vector_wrapper.upsert.assert_called_once()

        # Check metadata
        call_args = mock_vector_wrapper.upsert.call_args[0][0]
        assert call_args[0]["id"] == "msg_msg-123"
        assert call_args[0]["metadata"]["client_id"] == "client-789"

    @pytest.mark.asyncio
    async def test_index_message_handles_error(self, mock_vector_wrapper, mock_embedding_service, mock_supabase_client):
        """Should return False on error."""
        mock_vector_wrapper.enabled = True
        mock_embedding_service.generate_embedding.side_effect = Exception("Embedding error")

        with patch('app.services.client_kb_vector.get_vector_wrapper', return_value=mock_vector_wrapper), \
             patch('app.services.client_kb_vector.EmbeddingService', return_value=mock_embedding_service), \
             patch('app.services.client_kb_vector.get_supabase_client', return_value=mock_supabase_client):
            service = ClientKBVectorService()
            result = await service.index_message(
                message_id="msg-123",
                conversation_id="conv-456",
                client_id="client-789",
                organization_id="org-999",
                content="Test message",
                created_at=datetime.utcnow()
            )

        assert result is False


@pytest.mark.unit
@pytest.mark.vector
class TestSearchClientHistory:
    """Tests for search_client_history() method."""

    @pytest.mark.asyncio
    async def test_search_uses_pgvector_when_disabled(self, mock_vector_wrapper, mock_embedding_service, mock_supabase_client):
        """Should use pgvector fallback when Vector is disabled."""
        mock_vector_wrapper.enabled = False

        with patch('app.services.client_kb_vector.get_vector_wrapper', return_value=mock_vector_wrapper), \
             patch('app.services.client_kb_vector.EmbeddingService', return_value=mock_embedding_service), \
             patch('app.services.client_kb_vector.get_supabase_client', return_value=mock_supabase_client):
            service = ClientKBVectorService()

            with patch.object(service, '_search_pgvector', return_value=[]) as mock_pgvector:
                await service.search_client_history(
                    client_id="client-123",
                    organization_id="org-456",
                    query="test query"
                )

            mock_pgvector.assert_called_once()

    @pytest.mark.asyncio
    async def test_search_queries_vector_index(self, mock_vector_wrapper, mock_embedding_service, mock_supabase_client, build_vector_result):
        """Should query vector index with proper filters."""
        mock_vector_wrapper.enabled = True
        mock_vector_wrapper.query.return_value = [build_vector_result()]

        with patch('app.services.client_kb_vector.get_vector_wrapper', return_value=mock_vector_wrapper), \
             patch('app.services.client_kb_vector.EmbeddingService', return_value=mock_embedding_service), \
             patch('app.services.client_kb_vector.get_supabase_client', return_value=mock_supabase_client):
            service = ClientKBVectorService()
            results = await service.search_client_history(
                client_id="client-123",
                organization_id="org-456",
                query="test query",
                top_k=5
            )

        assert len(results) > 0
        mock_vector_wrapper.query.assert_called_once()

    @pytest.mark.asyncio
    async def test_search_filters_by_client_and_org(self, mock_vector_wrapper, mock_embedding_service, mock_supabase_client):
        """Should filter results by client_id and organization_id."""
        mock_vector_wrapper.enabled = True
        mock_vector_wrapper.query.return_value = []

        with patch('app.services.client_kb_vector.get_vector_wrapper', return_value=mock_vector_wrapper), \
             patch('app.services.client_kb_vector.EmbeddingService', return_value=mock_embedding_service), \
             patch('app.services.client_kb_vector.get_supabase_client', return_value=mock_supabase_client):
            service = ClientKBVectorService()
            await service.search_client_history(
                client_id="client-123",
                organization_id="org-456",
                query="test"
            )

        call_args = mock_vector_wrapper.query.call_args[1]
        filter_str = call_args["filter"]
        assert "client_id = 'client-123'" in filter_str
        assert "organization_id = 'org-456'" in filter_str

    @pytest.mark.asyncio
    async def test_search_filters_by_conversation(self, mock_vector_wrapper, mock_embedding_service, mock_supabase_client):
        """Should filter by conversation_id when provided."""
        mock_vector_wrapper.enabled = True
        mock_vector_wrapper.query.return_value = []

        with patch('app.services.client_kb_vector.get_vector_wrapper', return_value=mock_vector_wrapper), \
             patch('app.services.client_kb_vector.EmbeddingService', return_value=mock_embedding_service), \
             patch('app.services.client_kb_vector.get_supabase_client', return_value=mock_supabase_client):
            service = ClientKBVectorService()
            await service.search_client_history(
                client_id="client-123",
                organization_id="org-456",
                query="test",
                conversation_id="conv-789"
            )

        call_args = mock_vector_wrapper.query.call_args[1]
        assert "conversation_id = 'conv-789'" in call_args["filter"]

    @pytest.mark.asyncio
    async def test_search_falls_back_on_error(self, mock_vector_wrapper, mock_embedding_service, mock_supabase_client):
        """Should fall back to pgvector on error."""
        mock_vector_wrapper.enabled = True
        mock_vector_wrapper.query.side_effect = Exception("Search error")

        with patch('app.services.client_kb_vector.get_vector_wrapper', return_value=mock_vector_wrapper), \
             patch('app.services.client_kb_vector.EmbeddingService', return_value=mock_embedding_service), \
             patch('app.services.client_kb_vector.get_supabase_client', return_value=mock_supabase_client):
            service = ClientKBVectorService()

            with patch.object(service, '_search_pgvector', return_value=[]) as mock_pgvector:
                await service.search_client_history(
                    client_id="client-123",
                    organization_id="org-456",
                    query="test"
                )

            mock_pgvector.assert_called_once()


@pytest.mark.unit
@pytest.mark.vector
class TestDeleteConversationVectors:
    """Tests for delete_conversation_vectors() method."""

    @pytest.mark.asyncio
    async def test_delete_returns_false_when_disabled(self, mock_vector_wrapper, mock_embedding_service, mock_supabase_client):
        """Should return False when Vector is disabled."""
        mock_vector_wrapper.enabled = False

        with patch('app.services.client_kb_vector.get_vector_wrapper', return_value=mock_vector_wrapper), \
             patch('app.services.client_kb_vector.EmbeddingService', return_value=mock_embedding_service), \
             patch('app.services.client_kb_vector.get_supabase_client', return_value=mock_supabase_client):
            service = ClientKBVectorService()
            result = await service.delete_conversation_vectors("conv-123")

        assert result is False

    @pytest.mark.asyncio
    async def test_delete_queries_conversation_vectors(self, mock_vector_wrapper, mock_embedding_service, mock_supabase_client, build_vector_result):
        """Should query for conversation vectors before deleting."""
        mock_vector_wrapper.enabled = True
        mock_vector_wrapper.query.return_value = [
            build_vector_result(result_id="msg_1"),
            build_vector_result(result_id="msg_2")
        ]
        mock_vector_wrapper.delete.return_value = True

        with patch('app.services.client_kb_vector.get_vector_wrapper', return_value=mock_vector_wrapper), \
             patch('app.services.client_kb_vector.EmbeddingService', return_value=mock_embedding_service), \
             patch('app.services.client_kb_vector.get_supabase_client', return_value=mock_supabase_client):
            service = ClientKBVectorService()
            result = await service.delete_conversation_vectors("conv-123")

        assert result is True
        mock_vector_wrapper.delete.assert_called_once_with(ids=["msg_1", "msg_2"])


@pytest.mark.unit
@pytest.mark.vector
class TestReindexConversation:
    """Tests for reindex_conversation() method."""

    @pytest.mark.asyncio
    async def test_reindex_deletes_existing_vectors(self, mock_vector_wrapper, mock_embedding_service, mock_supabase_client):
        """Should delete existing vectors before reindexing."""
        mock_vector_wrapper.enabled = True
        mock_vector_wrapper.query.return_value = []

        # Mock Supabase responses
        mock_messages_response = Mock()
        mock_messages_response.data = []
        mock_conv_response = Mock()
        mock_conv_response.data = {
            "client_id": "client-123",
            "organization_id": "org-456"
        }

        query_builder = Mock()
        query_builder.select.return_value = query_builder
        query_builder.eq.return_value = query_builder
        query_builder.single.return_value = query_builder
        query_builder.execute.side_effect = [mock_messages_response, mock_conv_response]

        mock_supabase_client.table.return_value = query_builder

        with patch('app.services.client_kb_vector.get_vector_wrapper', return_value=mock_vector_wrapper), \
             patch('app.services.client_kb_vector.EmbeddingService', return_value=mock_embedding_service), \
             patch('app.services.client_kb_vector.get_supabase_client', return_value=mock_supabase_client):
            service = ClientKBVectorService()

            with patch.object(service, 'delete_conversation_vectors', return_value=True) as mock_delete:
                await service.reindex_conversation("conv-123")

            mock_delete.assert_called_once_with("conv-123")


@pytest.mark.unit
@pytest.mark.vector
class TestGetIndexStats:
    """Tests for get_index_stats() method."""

    @pytest.mark.asyncio
    async def test_stats_indicate_pgvector_when_disabled(self, mock_vector_wrapper, mock_embedding_service, mock_supabase_client):
        """Should indicate pgvector fallback when disabled."""
        mock_vector_wrapper.enabled = False

        with patch('app.services.client_kb_vector.get_vector_wrapper', return_value=mock_vector_wrapper), \
             patch('app.services.client_kb_vector.EmbeddingService', return_value=mock_embedding_service), \
             patch('app.services.client_kb_vector.get_supabase_client', return_value=mock_supabase_client):
            service = ClientKBVectorService()
            stats = await service.get_index_stats()

        assert stats["enabled"] is False
        assert stats["provider"] == "pgvector (fallback)"

    @pytest.mark.asyncio
    async def test_stats_return_upstash_info(self, mock_vector_wrapper, mock_embedding_service, mock_supabase_client):
        """Should return Upstash Vector stats when enabled."""
        mock_vector_wrapper.enabled = True
        mock_vector_wrapper.info.return_value = {
            "vector_count": 1000,
            "dimension": 384
        }

        with patch('app.services.client_kb_vector.get_vector_wrapper', return_value=mock_vector_wrapper), \
             patch('app.services.client_kb_vector.EmbeddingService', return_value=mock_embedding_service), \
             patch('app.services.client_kb_vector.get_supabase_client', return_value=mock_supabase_client):
            service = ClientKBVectorService()
            stats = await service.get_index_stats()

        assert stats["enabled"] is True
        assert stats["provider"] == "upstash"
        assert stats["vector_count"] == 1000


@pytest.mark.unit
@pytest.mark.vector
class TestGetClientKBService:
    """Tests for get_client_kb_service() singleton."""

    def test_returns_singleton_instance(self, mock_vector_wrapper, mock_embedding_service, mock_supabase_client):
        """Should return same service instance on multiple calls."""
        with patch('app.services.client_kb_vector.get_vector_wrapper', return_value=mock_vector_wrapper), \
             patch('app.services.client_kb_vector.EmbeddingService', return_value=mock_embedding_service), \
             patch('app.services.client_kb_vector.get_supabase_client', return_value=mock_supabase_client):
            # Reset singleton
            import app.services.client_kb_vector
            app.services.client_kb_vector._client_kb_service = None

            service1 = get_client_kb_service()
            service2 = get_client_kb_service()

        assert service1 is service2
