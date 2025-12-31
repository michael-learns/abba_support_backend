# ABBA Support Portal Backend - Unit Tests

Comprehensive unit tests for the Upstash integrations (Redis, Vector, QStash).

## Test Coverage

### 1. Redis Integration (`test_redis.py`)
Tests for `app/utils/redis.py`:
- **Connection Management**: Singleton pattern, configuration handling
- **Basic Operations**: get, set, setex, delete
- **Advanced Operations**: incr, expire, keys, hgetall, hincrby
- **Health Checks**: Redis availability verification
- **Graceful Degradation**: Behavior when Redis is unavailable
- **Error Handling**: Connection failures, operation errors

**Test Count**: ~30 tests

### 2. Cache Service (`test_cache_service.py`)
Tests for `app/services/cache.py`:
- **Initialization**: Enabled/disabled states
- **Message Normalization**: Lowercase, whitespace handling, truncation
- **Context Hashing**: Personalization by client_id and organization_id
- **Cache Operations**: Get, set, invalidate
- **TTL Management**: Type-based TTL selection (simple, complex, FAQ, product)
- **Metrics Tracking**: Hit/miss tracking, hit rate calculation
- **JSON Handling**: Serialization, deserialization errors

**Test Count**: ~35 tests

### 3. Vector Integration (`test_vector.py`)
Tests for `app/utils/vector.py`:
- **Connection Management**: Client initialization, singleton pattern
- **Vector Operations**: Upsert, query, delete, fetch
- **Search Features**: Metadata filtering, top_k limiting, namespace support
- **Index Management**: Info retrieval, reset operations
- **Health Checks**: Vector service availability
- **VectorSearchResult**: Dataclass functionality
- **Error Handling**: Network errors, search failures

**Test Count**: ~30 tests

### 4. Client KB Vector Service (`test_client_kb_vector.py`)
Tests for `app/services/client_kb_vector.py`:
- **Message Indexing**: Embedding generation, vector storage
- **Semantic Search**: Client history search, metadata filtering
- **pgvector Fallback**: Graceful degradation to PostgreSQL
- **Conversation Management**: Deletion, reindexing
- **Index Statistics**: Usage metrics, provider info
- **Integration**: Coordination between Vector, Embeddings, and Supabase

**Test Count**: ~20 tests

### 5. Cache Router (`test_cache_router.py`)
Tests for `app/routers/cache.py`:
- **Health Endpoint**: Redis health status checks
- **Statistics Endpoint**: Cache metrics retrieval
- **Info Endpoint**: Configuration and TTL settings
- **Invalidation Endpoints**: Global and client-specific cache clearing
- **Test Endpoints**: Set/get/delete for testing
- **Analytics Endpoint**: 7-day summary statistics
- **Authentication**: Protected endpoint access

**Test Count**: ~20 tests

### 6. Jobs Router (`test_jobs_router.py`)
Tests for `app/routers/jobs.py`:
- **Signature Verification**: QStash request validation
- **AI Chat Handler**: Message processing, caching
- **Summarization Handler**: Conversation summary generation
- **Reindex Handler**: Vector index rebuilding
- **Job Management**: Trigger, status, cancel operations
- **Schedule Management**: Cron job listing
- **Test Endpoint**: Ping/pong verification

**Test Count**: ~20 tests

## Running Tests

### Run All Tests
```bash
# From backend directory
pytest

# With verbose output
pytest -v

# With output capture disabled (see print statements)
pytest -s

# With coverage report
pytest --cov=app --cov-report=html
```

### Run Specific Test Files
```bash
# Redis tests only
pytest tests/test_redis.py

# Cache service tests only
pytest tests/test_cache_service.py

# Vector tests only
pytest tests/test_vector.py

# Router tests only
pytest tests/test_cache_router.py tests/test_jobs_router.py
```

### Run by Test Category
```bash
# Run only unit tests
pytest -m unit

# Run only Redis-related tests
pytest -m redis

# Run only Vector-related tests
pytest -m vector

# Run only Cache-related tests
pytest -m cache

# Run only QStash-related tests
pytest -m qstash
```

### Run Specific Tests
```bash
# Run tests matching pattern
pytest -k "test_health"

# Run tests for specific class
pytest tests/test_redis.py::TestRedisWrapper

# Run single test
pytest tests/test_redis.py::TestRedisWrapper::test_get_returns_value_when_exists
```

## Test Markers

Tests are organized using pytest markers:

- `@pytest.mark.unit` - Pure unit tests with all external deps mocked
- `@pytest.mark.redis` - Redis-specific tests
- `@pytest.mark.vector` - Vector-specific tests
- `@pytest.mark.cache` - Cache service tests
- `@pytest.mark.qstash` - QStash/background jobs tests
- `@pytest.mark.integration` - Integration tests (if configured)
- `@pytest.mark.slow` - Tests that take longer to run

## Test Structure

All tests follow the AAA pattern:
1. **Arrange**: Set up test data and mocks
2. **Act**: Execute the function being tested
3. **Assert**: Verify the expected behavior

Example:
```python
@pytest.mark.asyncio
async def test_cache_get_returns_cached_response(self, mock_redis_wrapper):
    # Arrange
    cached_data = {"content": "Test response"}
    mock_redis_wrapper.get.return_value = json.dumps(cached_data)

    # Act
    cache = AIResponseCache()
    result = await cache.get("test message")

    # Assert
    assert result == cached_data
```

## Fixtures

Common fixtures are defined in `conftest.py`:

### Configuration
- `mock_settings` - Mock application settings

### External Services
- `mock_redis_client` - Mock Upstash Redis client
- `mock_redis_wrapper` - Mock RedisWrapper with async methods
- `mock_vector_client` - Mock Upstash Vector Index client
- `mock_vector_wrapper` - Mock VectorWrapper with async methods
- `mock_qstash_client` - Mock QStash Client
- `mock_supabase_client` - Mock Supabase client
- `mock_embedding_service` - Mock EmbeddingService

### Authentication
- `mock_user` - Mock authenticated user
- `mock_admin_user` - Mock admin user

### Test Data Builders
- `build_conversation` - Factory for conversation data
- `build_message` - Factory for message data
- `build_cache_response` - Factory for cached responses
- `build_vector_result` - Factory for vector search results

## Mocking Strategy

All tests use **comprehensive mocking** to ensure:

1. **No External API Calls**: All Upstash services (Redis, Vector, QStash) are mocked
2. **No Database Queries**: Supabase client is mocked
3. **Fast Execution**: Tests run in milliseconds
4. **Predictable Results**: No dependency on external service state
5. **Safe CI/CD**: Can run anywhere without credentials

### Example Mock Usage

```python
@pytest.mark.asyncio
async def test_with_mocked_redis(mock_redis_wrapper):
    """Test using mocked Redis wrapper."""
    # Configure mock behavior
    mock_redis_wrapper.get.return_value = "cached-value"

    # Use in test
    result = await some_function_that_uses_redis()

    # Verify mock was called
    mock_redis_wrapper.get.assert_called_once_with("expected-key")
```

## Adding New Tests

When adding new tests:

1. **Use Existing Fixtures**: Leverage fixtures from `conftest.py`
2. **Follow Naming Convention**: `test_<function>_<scenario>_<expected_result>`
3. **Add Markers**: Use appropriate `@pytest.mark.*` decorators
4. **Mock External Deps**: Never call real APIs or databases
5. **Test Edge Cases**: Include error handling, empty data, invalid input
6. **Document**: Add docstrings explaining what the test verifies

### Example Template

```python
@pytest.mark.unit
@pytest.mark.redis
class TestNewFeature:
    """Tests for new feature."""

    @pytest.mark.asyncio
    async def test_feature_succeeds_when_valid_input(self, mock_redis_wrapper):
        """Should succeed when input is valid."""
        # Arrange
        mock_redis_wrapper.some_method.return_value = expected_value

        # Act
        result = await function_to_test(valid_input)

        # Assert
        assert result == expected_output
        mock_redis_wrapper.some_method.assert_called_once()

    @pytest.mark.asyncio
    async def test_feature_handles_error_gracefully(self, mock_redis_wrapper):
        """Should handle errors gracefully."""
        # Arrange
        mock_redis_wrapper.some_method.side_effect = Exception("Error")

        # Act
        result = await function_to_test(input)

        # Assert
        assert result is None  # Or appropriate error handling
```

## Continuous Integration

These tests are designed to run in CI/CD pipelines:

```yaml
# .github/workflows/test.yml
name: Tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - uses: actions/setup-python@v2
        with:
          python-version: '3.11'
      - run: pip install -r requirements.txt
      - run: pytest -v --cov=app
```

## Test Configuration

Tests are configured in `pytest.ini`:

```ini
[pytest]
testpaths = tests
asyncio_mode = auto
markers =
    unit: Unit tests with mocked dependencies
    redis: Redis-specific tests
    vector: Vector-specific tests
    cache: Cache service tests
    qstash: QStash/jobs tests
```

## Troubleshooting

### Tests Failing Due to Imports
- Ensure `PYTHONPATH` includes the backend directory
- Run from the `backend/` directory: `cd backend && pytest`

### Async Tests Not Running
- Ensure `pytest-asyncio` is installed: `pip install pytest-asyncio`
- Check `pytest.ini` has `asyncio_mode = auto`

### Mock Not Working
- Verify the patch path matches the import location in the tested code
- Use `patch('app.module.function')` not `patch('module.function')`

### Import Errors
- Check that all required packages are installed from `requirements.txt`
- Verify Python version is 3.11+ (some type hints require it)

## Coverage Goals

Target coverage by module:
- `app/utils/redis.py`: 95%+
- `app/utils/vector.py`: 95%+
- `app/services/cache.py`: 90%+
- `app/services/client_kb_vector.py`: 85%+
- `app/routers/cache.py`: 80%+
- `app/routers/jobs.py`: 75%+

Run coverage report:
```bash
pytest --cov=app --cov-report=html
open htmlcov/index.html
```

## Integration Tests

For integration tests that actually hit Upstash services:
- See `scripts/tests/test_upstash_integration.py`
- These require real API credentials
- Run manually before deployment: `python scripts/tests/test_upstash_integration.py`

## Resources

- [pytest Documentation](https://docs.pytest.org/)
- [pytest-asyncio](https://pytest-asyncio.readthedocs.io/)
- [unittest.mock Guide](https://docs.python.org/3/library/unittest.mock.html)
- [Upstash Redis Docs](https://upstash.com/docs/redis)
- [Upstash Vector Docs](https://upstash.com/docs/vector)
- [QStash Docs](https://upstash.com/docs/qstash)
