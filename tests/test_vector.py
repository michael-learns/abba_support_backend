"""
Unit Tests for Upstash Vector Client Wrapper (app/utils/vector.py)

Tests the VectorWrapper class and utility functions for:
- Connection management
- Vector upsert operations
- Vector query/search
- Vector deletion and fetching
- Index information
- Health checks
- Graceful degradation when unavailable

All tests use mocked Vector client to avoid external dependencies.
"""
import pytest
from unittest.mock import Mock, patch, AsyncMock
import numpy as np

from app.utils.vector import (
    get_vector_client,
    get_vector_wrapper,
    vector_health_check,
    reset_vector_client,
    VectorWrapper,
    VectorSearchResult
)


@pytest.mark.unit
@pytest.mark.vector
class TestGetVectorClient:
    """Tests for get_vector_client() function."""

    def test_returns_none_when_not_configured(self, mock_settings):
        """Should return None when Vector credentials are not configured."""
        mock_settings.UPSTASH_VECTOR_URL = None
        mock_settings.UPSTASH_VECTOR_TOKEN = None

        with patch('app.utils.vector.settings', mock_settings):
            reset_vector_client()
            client = get_vector_client()

        assert client is None

    def test_returns_client_when_configured(self, mock_settings, mock_vector_client):
        """Should return Vector client when properly configured."""
        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            client = get_vector_client()

        assert client is not None
        assert client == mock_vector_client

    def test_returns_singleton(self, mock_settings, mock_vector_client):
        """Should return same instance on multiple calls (singleton pattern)."""
        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            client1 = get_vector_client()
            client2 = get_vector_client()

        assert client1 is client2

    def test_handles_import_error(self, mock_settings):
        """Should return None when upstash-vector package not installed."""
        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', side_effect=ImportError("Package not found")):
            reset_vector_client()
            client = get_vector_client()

        assert client is None

    def test_handles_initialization_error(self, mock_settings):
        """Should return None when client initialization fails."""
        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', side_effect=Exception("Connection failed")):
            reset_vector_client()
            client = get_vector_client()

        assert client is None


@pytest.mark.unit
@pytest.mark.vector
class TestVectorHealthCheck:
    """Tests for vector_health_check() function."""

    @pytest.mark.asyncio
    async def test_returns_false_when_not_configured(self, mock_settings):
        """Should return False when Vector is not configured."""
        mock_settings.UPSTASH_VECTOR_URL = None

        with patch('app.utils.vector.settings', mock_settings):
            reset_vector_client()
            result = await vector_health_check()

        assert result is False

    @pytest.mark.asyncio
    async def test_returns_true_when_healthy(self, mock_settings, mock_vector_client):
        """Should return True when Vector responds to info()."""
        mock_info = Mock()
        mock_info.vector_count = 100
        mock_vector_client.info.return_value = mock_info

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            result = await vector_health_check()

        assert result is True
        mock_vector_client.info.assert_called_once()

    @pytest.mark.asyncio
    async def test_returns_false_on_error(self, mock_settings, mock_vector_client):
        """Should return False when info() fails."""
        mock_vector_client.info.side_effect = Exception("Connection timeout")

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            result = await vector_health_check()

        assert result is False


@pytest.mark.unit
@pytest.mark.vector
class TestVectorWrapper:
    """Tests for VectorWrapper class."""

    def test_wrapper_disabled_when_client_none(self, mock_settings):
        """Should be disabled when Vector client is None."""
        mock_settings.UPSTASH_VECTOR_URL = None

        with patch('app.utils.vector.settings', mock_settings):
            reset_vector_client()
            wrapper = VectorWrapper()

        assert wrapper.enabled is False

    def test_wrapper_enabled_when_client_available(self, mock_settings, mock_vector_client):
        """Should be enabled when Vector client is available."""
        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()

        assert wrapper.enabled is True


@pytest.mark.unit
@pytest.mark.vector
class TestVectorUpsert:
    """Tests for upsert() method."""

    @pytest.mark.asyncio
    async def test_upsert_returns_false_when_disabled(self, mock_settings):
        """Should return False when Vector is disabled."""
        mock_settings.UPSTASH_VECTOR_URL = None

        with patch('app.utils.vector.settings', mock_settings):
            reset_vector_client()
            wrapper = VectorWrapper()
            result = await wrapper.upsert([{"id": "test", "vector": [0.1] * 384}])

        assert result is False

    @pytest.mark.asyncio
    async def test_upsert_single_vector(self, mock_settings, mock_vector_client):
        """Should upsert single vector successfully."""
        vectors = [{
            "id": "test_123",
            "vector": [0.1] * 384,
            "metadata": {"content": "test"}
        }]

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            result = await wrapper.upsert(vectors)

        assert result is True
        mock_vector_client.upsert.assert_called_once_with(vectors=vectors)

    @pytest.mark.asyncio
    async def test_upsert_multiple_vectors(self, mock_settings, mock_vector_client):
        """Should upsert multiple vectors in batch."""
        vectors = [
            {"id": "test_1", "vector": [0.1] * 384},
            {"id": "test_2", "vector": [0.2] * 384},
            {"id": "test_3", "vector": [0.3] * 384}
        ]

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            result = await wrapper.upsert(vectors)

        assert result is True
        assert len(mock_vector_client.upsert.call_args[1]["vectors"]) == 3

    @pytest.mark.asyncio
    async def test_upsert_with_namespace(self, mock_settings, mock_vector_client):
        """Should upsert to specific namespace."""
        vectors = [{"id": "test", "vector": [0.1] * 384}]

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            await wrapper.upsert(vectors, namespace="test-namespace")

        call_args = mock_vector_client.upsert.call_args
        assert call_args[1]["namespace"] == "test-namespace"

    @pytest.mark.asyncio
    async def test_upsert_handles_error(self, mock_settings, mock_vector_client):
        """Should return False on error."""
        mock_vector_client.upsert.side_effect = Exception("Network error")

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            result = await wrapper.upsert([{"id": "test", "vector": [0.1] * 384}])

        assert result is False


@pytest.mark.unit
@pytest.mark.vector
class TestVectorQuery:
    """Tests for query() method."""

    @pytest.mark.asyncio
    async def test_query_returns_empty_when_disabled(self, mock_settings):
        """Should return empty list when Vector is disabled."""
        mock_settings.UPSTASH_VECTOR_URL = None

        with patch('app.utils.vector.settings', mock_settings):
            reset_vector_client()
            wrapper = VectorWrapper()
            results = await wrapper.query([0.1] * 384)

        assert results == []

    @pytest.mark.asyncio
    async def test_query_returns_results(self, mock_settings, mock_vector_client):
        """Should return search results."""
        mock_result = Mock()
        mock_result.id = "test_123"
        mock_result.score = 0.95
        mock_result.metadata = {"content": "test content"}
        mock_result.vector = None

        mock_vector_client.query.return_value = [mock_result]

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            results = await wrapper.query([0.1] * 384, top_k=5)

        assert len(results) == 1
        assert results[0].id == "test_123"
        assert results[0].score == 0.95
        assert results[0].metadata["content"] == "test content"

    @pytest.mark.asyncio
    async def test_query_with_filter(self, mock_settings, mock_vector_client):
        """Should apply metadata filter."""
        mock_vector_client.query.return_value = []

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            await wrapper.query(
                [0.1] * 384,
                filter="client_id = '123'"
            )

        call_args = mock_vector_client.query.call_args[1]
        assert call_args["filter"] == "client_id = '123'"

    @pytest.mark.asyncio
    async def test_query_with_top_k(self, mock_settings, mock_vector_client):
        """Should limit results to top_k."""
        mock_vector_client.query.return_value = []

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            await wrapper.query([0.1] * 384, top_k=10)

        call_args = mock_vector_client.query.call_args[1]
        assert call_args["top_k"] == 10

    @pytest.mark.asyncio
    async def test_query_includes_vectors_when_requested(self, mock_settings, mock_vector_client):
        """Should include vectors in results when requested."""
        mock_result = Mock()
        mock_result.id = "test"
        mock_result.score = 0.9
        mock_result.metadata = {}
        mock_result.vector = [0.1] * 384

        mock_vector_client.query.return_value = [mock_result]

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            results = await wrapper.query([0.1] * 384, include_vectors=True)

        assert results[0].vector is not None

    @pytest.mark.asyncio
    async def test_query_handles_error(self, mock_settings, mock_vector_client):
        """Should return empty list on error."""
        mock_vector_client.query.side_effect = Exception("Search error")

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            results = await wrapper.query([0.1] * 384)

        assert results == []


@pytest.mark.unit
@pytest.mark.vector
class TestVectorDelete:
    """Tests for delete() method."""

    @pytest.mark.asyncio
    async def test_delete_returns_false_when_disabled(self, mock_settings):
        """Should return False when Vector is disabled."""
        mock_settings.UPSTASH_VECTOR_URL = None

        with patch('app.utils.vector.settings', mock_settings):
            reset_vector_client()
            wrapper = VectorWrapper()
            result = await wrapper.delete(["test_123"])

        assert result is False

    @pytest.mark.asyncio
    async def test_delete_single_id(self, mock_settings, mock_vector_client):
        """Should delete single vector by ID."""
        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            result = await wrapper.delete(["test_123"])

        assert result is True
        mock_vector_client.delete.assert_called_once_with(ids=["test_123"])

    @pytest.mark.asyncio
    async def test_delete_multiple_ids(self, mock_settings, mock_vector_client):
        """Should delete multiple vectors by ID."""
        ids = ["test_1", "test_2", "test_3"]

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            result = await wrapper.delete(ids)

        assert result is True
        call_args = mock_vector_client.delete.call_args[1]
        assert call_args["ids"] == ids

    @pytest.mark.asyncio
    async def test_delete_with_namespace(self, mock_settings, mock_vector_client):
        """Should delete from specific namespace."""
        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            await wrapper.delete(["test"], namespace="test-ns")

        call_args = mock_vector_client.delete.call_args[1]
        assert call_args["namespace"] == "test-ns"

    @pytest.mark.asyncio
    async def test_delete_handles_error(self, mock_settings, mock_vector_client):
        """Should return False on error."""
        mock_vector_client.delete.side_effect = Exception("Delete error")

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            result = await wrapper.delete(["test"])

        assert result is False


@pytest.mark.unit
@pytest.mark.vector
class TestVectorFetch:
    """Tests for fetch() method."""

    @pytest.mark.asyncio
    async def test_fetch_returns_empty_when_disabled(self, mock_settings):
        """Should return empty list when Vector is disabled."""
        mock_settings.UPSTASH_VECTOR_URL = None

        with patch('app.utils.vector.settings', mock_settings):
            reset_vector_client()
            wrapper = VectorWrapper()
            results = await wrapper.fetch(["test_123"])

        assert results == []

    @pytest.mark.asyncio
    async def test_fetch_returns_vectors(self, mock_settings, mock_vector_client):
        """Should fetch vectors by IDs."""
        mock_result = Mock()
        mock_result.id = "test_123"
        mock_result.metadata = {"content": "test"}
        mock_result.vector = None

        mock_vector_client.fetch.return_value = [mock_result]

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            results = await wrapper.fetch(["test_123"])

        assert len(results) == 1
        assert results[0].id == "test_123"

    @pytest.mark.asyncio
    async def test_fetch_handles_error(self, mock_settings, mock_vector_client):
        """Should return empty list on error."""
        mock_vector_client.fetch.side_effect = Exception("Fetch error")

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            results = await wrapper.fetch(["test"])

        assert results == []


@pytest.mark.unit
@pytest.mark.vector
class TestVectorInfo:
    """Tests for info() method."""

    @pytest.mark.asyncio
    async def test_info_returns_none_when_disabled(self, mock_settings):
        """Should return None when Vector is disabled."""
        mock_settings.UPSTASH_VECTOR_URL = None

        with patch('app.utils.vector.settings', mock_settings):
            reset_vector_client()
            wrapper = VectorWrapper()
            info = await wrapper.info()

        assert info is None

    @pytest.mark.asyncio
    async def test_info_returns_index_stats(self, mock_settings, mock_vector_client):
        """Should return index statistics."""
        mock_info = Mock()
        mock_info.vector_count = 1000
        mock_info.pending_vector_count = 5
        mock_info.index_size = 2048
        mock_info.dimension = 384
        mock_info.similarity_function = "COSINE"

        mock_vector_client.info.return_value = mock_info

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            info = await wrapper.info()

        assert info["vector_count"] == 1000
        assert info["dimension"] == 384
        assert info["similarity_function"] == "COSINE"

    @pytest.mark.asyncio
    async def test_info_handles_error(self, mock_settings, mock_vector_client):
        """Should return None on error."""
        mock_vector_client.info.side_effect = Exception("Info error")

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            info = await wrapper.info()

        assert info is None


@pytest.mark.unit
@pytest.mark.vector
class TestVectorReset:
    """Tests for reset() method."""

    @pytest.mark.asyncio
    async def test_reset_returns_false_when_disabled(self, mock_settings):
        """Should return False when Vector is disabled."""
        mock_settings.UPSTASH_VECTOR_URL = None

        with patch('app.utils.vector.settings', mock_settings):
            reset_vector_client()
            wrapper = VectorWrapper()
            result = await wrapper.reset()

        assert result is False

    @pytest.mark.asyncio
    async def test_reset_clears_entire_index(self, mock_settings, mock_vector_client):
        """Should reset entire index when no namespace specified."""
        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            result = await wrapper.reset()

        assert result is True
        mock_vector_client.reset.assert_called_once()

    @pytest.mark.asyncio
    async def test_reset_clears_namespace(self, mock_settings, mock_vector_client):
        """Should reset specific namespace when provided."""
        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            await wrapper.reset(namespace="test-ns")

        call_args = mock_vector_client.reset.call_args[1]
        assert call_args["namespace"] == "test-ns"

    @pytest.mark.asyncio
    async def test_reset_handles_error(self, mock_settings, mock_vector_client):
        """Should return False on error."""
        mock_vector_client.reset.side_effect = Exception("Reset error")

        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()
            wrapper = VectorWrapper()
            result = await wrapper.reset()

        assert result is False


@pytest.mark.unit
@pytest.mark.vector
class TestVectorSearchResult:
    """Tests for VectorSearchResult dataclass."""

    def test_create_result_with_all_fields(self):
        """Should create result with all fields."""
        result = VectorSearchResult(
            id="test_123",
            score=0.95,
            metadata={"content": "test"},
            vector=[0.1] * 384
        )

        assert result.id == "test_123"
        assert result.score == 0.95
        assert result.metadata["content"] == "test"
        assert result.vector is not None

    def test_create_result_without_vector(self):
        """Should create result without vector (default None)."""
        result = VectorSearchResult(
            id="test_123",
            score=0.95,
            metadata={}
        )

        assert result.vector is None


@pytest.mark.unit
@pytest.mark.vector
class TestGetVectorWrapper:
    """Tests for get_vector_wrapper() singleton."""

    def test_returns_singleton_instance(self, mock_settings, mock_vector_client):
        """Should return same wrapper instance on multiple calls."""
        with patch('app.utils.vector.settings', mock_settings), \
             patch('app.utils.vector.Index', return_value=mock_vector_client):
            reset_vector_client()

            # Reset wrapper singleton
            import app.utils.vector
            app.utils.vector._vector_wrapper = None

            wrapper1 = get_vector_wrapper()
            wrapper2 = get_vector_wrapper()

        assert wrapper1 is wrapper2
