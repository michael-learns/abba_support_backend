"""
Pytest Configuration and Shared Fixtures for ABBA Support Portal Tests

This module provides:
- Mock configuration for testing
- Common fixtures for mocking external services
- Test data builders
- Utility functions

All tests should use mocked external services (Redis, Vector, QStash, etc.)
to ensure they run fast and don't require actual API credentials.
"""
import pytest
from unittest.mock import Mock, AsyncMock, MagicMock, patch
from typing import Dict, Any, List
from datetime import datetime
import json


# ==============================================================================
# Configuration Fixtures
# ==============================================================================

@pytest.fixture
def mock_settings():
    """Mock settings for testing."""
    mock = Mock()
    mock.UPSTASH_REDIS_URL = "https://test-redis.upstash.io"
    mock.UPSTASH_REDIS_TOKEN = "test-token"
    mock.UPSTASH_VECTOR_URL = "https://test-vector.upstash.io"
    mock.UPSTASH_VECTOR_TOKEN = "test-token"
    mock.QSTASH_TOKEN = "test-qstash-token"
    mock.QSTASH_CURRENT_SIGNING_KEY = "test-signing-key"
    mock.QSTASH_NEXT_SIGNING_KEY = "test-next-key"
    mock.BACKEND_URL = "http://localhost:8000"
    mock.CACHE_ENABLED = True
    mock.ENVIRONMENT = "testing"
    return mock


# ==============================================================================
# Redis Fixtures
# ==============================================================================

@pytest.fixture
def mock_redis_client():
    """Mock Upstash Redis client."""
    mock = Mock()
    mock.ping = Mock(return_value="PONG")
    mock.get = Mock(return_value=None)
    mock.set = Mock(return_value=True)
    mock.setex = Mock(return_value=True)
    mock.delete = Mock(return_value=1)
    mock.incr = Mock(return_value=1)
    mock.expire = Mock(return_value=True)
    mock.keys = Mock(return_value=[])
    mock.hgetall = Mock(return_value={})
    mock.hincrby = Mock(return_value=1)
    return mock


@pytest.fixture
def mock_redis_wrapper():
    """Mock RedisWrapper with async methods."""
    mock = AsyncMock()
    mock.enabled = True
    mock.get = AsyncMock(return_value=None)
    mock.set = AsyncMock(return_value=True)
    mock.setex = AsyncMock(return_value=True)
    mock.delete = AsyncMock(return_value=1)
    mock.incr = AsyncMock(return_value=1)
    mock.expire = AsyncMock(return_value=True)
    mock.keys = AsyncMock(return_value=[])
    mock.hgetall = AsyncMock(return_value={})
    mock.hincrby = AsyncMock(return_value=1)
    mock.ping = AsyncMock(return_value=True)
    return mock


# ==============================================================================
# Vector Fixtures
# ==============================================================================

@pytest.fixture
def mock_vector_client():
    """Mock Upstash Vector Index client."""
    mock = Mock()

    # Mock info response
    mock_info = Mock()
    mock_info.vector_count = 100
    mock_info.pending_vector_count = 0
    mock_info.index_size = 1024
    mock_info.dimension = 384
    mock_info.similarity_function = "COSINE"
    mock.info = Mock(return_value=mock_info)

    # Mock query response
    mock_result = Mock()
    mock_result.id = "test_id"
    mock_result.score = 0.95
    mock_result.metadata = {"test": "metadata"}
    mock_result.vector = None
    mock.query = Mock(return_value=[mock_result])

    mock.upsert = Mock(return_value=None)
    mock.delete = Mock(return_value=None)
    mock.fetch = Mock(return_value=[])
    mock.reset = Mock(return_value=None)

    return mock


@pytest.fixture
def mock_vector_wrapper():
    """Mock VectorWrapper with async methods."""
    mock = AsyncMock()
    mock.enabled = True
    mock.upsert = AsyncMock(return_value=True)
    mock.query = AsyncMock(return_value=[])
    mock.delete = AsyncMock(return_value=True)
    mock.fetch = AsyncMock(return_value=[])
    mock.info = AsyncMock(return_value={
        "vector_count": 100,
        "pending_vector_count": 0,
        "index_size": 1024,
        "dimension": 384,
        "similarity_function": "COSINE"
    })
    mock.reset = AsyncMock(return_value=True)
    return mock


# ==============================================================================
# QStash Fixtures
# ==============================================================================

@pytest.fixture
def mock_qstash_client():
    """Mock QStash Client."""
    mock = Mock()

    # Mock publish response
    mock_response = Mock()
    mock_response.message_id = "test-job-123"
    mock.publish_json = Mock(return_value=mock_response)

    # Mock schedules
    mock.schedules = Mock()
    mock_schedule = Mock()
    mock_schedule.schedule_id = "schedule-123"
    mock_schedule.cron = "0 * * * *"
    mock_schedule.destination = "http://test.com/handler"
    mock.schedules.create = Mock(return_value=mock_schedule)
    mock.schedules.list = Mock(return_value=[mock_schedule])
    mock.schedules.delete = Mock(return_value=None)

    # Mock messages
    mock.messages = Mock()
    mock_message = Mock()
    mock_message.message_id = "test-job-123"
    mock.messages.get = Mock(return_value=mock_message)
    mock.messages.delete = Mock(return_value=None)

    return mock


@pytest.fixture
def mock_qstash_receiver():
    """Mock QStash Receiver for signature verification."""
    mock = Mock()
    mock.verify = Mock(return_value=None)  # Doesn't raise = valid
    return mock


# ==============================================================================
# Embedding Fixtures
# ==============================================================================

@pytest.fixture
def mock_embedding_service():
    """Mock EmbeddingService."""
    import numpy as np

    mock = Mock()
    # Return a 384-dimension vector
    mock.generate_embedding = Mock(
        return_value=np.random.rand(384)
    )
    mock.generate = Mock(
        return_value=np.random.rand(384)
    )
    return mock


# ==============================================================================
# Supabase Fixtures
# ==============================================================================

@pytest.fixture
def mock_supabase_client():
    """Mock Supabase client."""
    mock = Mock()

    # Create chainable mock for query builder
    query_builder = Mock()
    query_builder.select = Mock(return_value=query_builder)
    query_builder.eq = Mock(return_value=query_builder)
    query_builder.filter = Mock(return_value=query_builder)
    query_builder.order = Mock(return_value=query_builder)
    query_builder.limit = Mock(return_value=query_builder)
    query_builder.single = Mock(return_value=query_builder)
    query_builder.insert = Mock(return_value=query_builder)
    query_builder.update = Mock(return_value=query_builder)

    # Mock execute response
    mock_response = Mock()
    mock_response.data = []
    query_builder.execute = Mock(return_value=mock_response)

    mock.table = Mock(return_value=query_builder)

    return mock


# ==============================================================================
# Authentication Fixtures
# ==============================================================================

@pytest.fixture
def mock_user():
    """Mock authenticated user."""
    return {
        "id": "user-123",
        "email": "test@example.com",
        "role": "client",
        "client_id": "client-456",
        "organization_id": "org-789"
    }


@pytest.fixture
def mock_admin_user():
    """Mock admin user."""
    return {
        "id": "admin-123",
        "email": "admin@example.com",
        "role": "admin",
        "client_id": None,
        "organization_id": "org-789"
    }


# ==============================================================================
# Test Data Builders
# ==============================================================================

@pytest.fixture
def build_conversation():
    """Factory for creating test conversation data."""
    def _build(
        conversation_id: str = "conv-123",
        client_id: str = "client-456",
        organization_id: str = "org-789",
        status: str = "active"
    ):
        return {
            "id": conversation_id,
            "client_id": client_id,
            "organization_id": organization_id,
            "status": status,
            "title": "Test Conversation",
            "summary": None,
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat()
        }
    return _build


@pytest.fixture
def build_message():
    """Factory for creating test message data."""
    def _build(
        message_id: str = "msg-123",
        conversation_id: str = "conv-123",
        sender_type: str = "user",
        content: str = "Test message"
    ):
        return {
            "id": message_id,
            "conversation_id": conversation_id,
            "sender_type": sender_type,
            "sender_id": "user-123" if sender_type == "user" else None,
            "content": content,
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat()
        }
    return _build


@pytest.fixture
def build_cache_response():
    """Factory for creating test cached AI responses."""
    def _build(
        content: str = "Test response",
        model: str = "test-model",
        cached: bool = False
    ):
        return {
            "content": content,
            "model": model,
            "tier": "simple",
            "cached": cached,
            "_cached_at": datetime.utcnow().isoformat(),
            "_ttl": 3600
        }
    return _build


@pytest.fixture
def build_vector_result():
    """Factory for creating test vector search results."""
    from app.utils.vector import VectorSearchResult

    def _build(
        result_id: str = "msg_123",
        score: float = 0.95,
        metadata: Dict[str, Any] = None
    ):
        if metadata is None:
            metadata = {
                "message_id": "123",
                "conversation_id": "conv-123",
                "client_id": "client-456",
                "organization_id": "org-789",
                "content": "Test content",
                "timestamp": datetime.utcnow().isoformat()
            }

        return VectorSearchResult(
            id=result_id,
            score=score,
            metadata=metadata,
            vector=None
        )
    return _build


# ==============================================================================
# FastAPI Test Client Fixtures
# ==============================================================================

@pytest.fixture
def mock_fastapi_request():
    """Mock FastAPI Request object."""
    mock = AsyncMock()
    mock.headers = {}
    mock.url = "http://testserver/api/test"
    mock.body = AsyncMock(return_value=b'{"test": "data"}')
    mock.json = AsyncMock(return_value={"test": "data"})
    return mock


# ==============================================================================
# Utility Functions
# ==============================================================================

def assert_dict_subset(subset: Dict, full: Dict):
    """
    Assert that subset is contained in full dictionary.

    Useful for checking that response contains expected fields
    without requiring exact match.
    """
    for key, value in subset.items():
        assert key in full, f"Key '{key}' not found in response"
        assert full[key] == value, f"Expected {key}={value}, got {full[key]}"


def make_async_mock_return(mock_method, return_value):
    """Helper to set return value for AsyncMock."""
    mock_method.return_value = return_value
    return mock_method


# ==============================================================================
# Pytest Markers
# ==============================================================================

# These markers can be used to categorize tests:
# @pytest.mark.unit - Pure unit tests with all external deps mocked
# @pytest.mark.integration - Tests that may hit real services (if configured)
# @pytest.mark.redis - Redis-specific tests
# @pytest.mark.vector - Vector-specific tests
# @pytest.mark.qstash - QStash-specific tests
# @pytest.mark.cache - Cache service tests
# @pytest.mark.slow - Tests that take longer to run
