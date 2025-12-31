"""
Upstash Integration Tests for ABBA Support Portal

Tests for Redis, Vector, and QStash services.

Run with:
    python scripts/tests/test_upstash_integration.py

Requirements:
    - .env file configured with Upstash credentials
    - upstash-redis, upstash-vector, qstash packages installed
"""
import asyncio
import sys
import os
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_dir))

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

from app.utils.redis import get_redis_wrapper, redis_health_check
from app.utils.vector import get_vector_wrapper, vector_health_check
from app.services.client_kb_vector import get_client_kb_service
from app.services.cache import get_cache
from app.services.jobs import get_background_jobs
from app.utils.embeddings import EmbeddingService
from app.config import settings


class TestResults:
    """Track test results."""
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.skipped = 0
        self.errors = []

    def pass_test(self, name: str):
        self.passed += 1
        print(f"✓ {name}")

    def fail_test(self, name: str, error: str):
        self.failed += 1
        self.errors.append(f"{name}: {error}")
        print(f"✗ {name}: {error}")

    def skip_test(self, name: str, reason: str):
        self.skipped += 1
        print(f"⊘ {name}: {reason}")

    def summary(self):
        total = self.passed + self.failed + self.skipped
        print("\n" + "="*60)
        print(f"Test Summary: {total} total")
        print(f"  ✓ Passed: {self.passed}")
        print(f"  ✗ Failed: {self.failed}")
        print(f"  ⊘ Skipped: {self.skipped}")
        print("="*60)

        if self.errors:
            print("\nErrors:")
            for error in self.errors:
                print(f"  - {error}")

        return self.failed == 0


results = TestResults()


# ==============================================================================
# Redis (Caching) Tests
# ==============================================================================

async def test_redis_connection():
    """Test Redis connection."""
    try:
        if not settings.UPSTASH_REDIS_URL:
            results.skip_test("Redis Connection", "UPSTASH_REDIS_URL not configured")
            return

        healthy = await redis_health_check()
        if healthy:
            results.pass_test("Redis Connection")
        else:
            results.fail_test("Redis Connection", "Health check failed")
    except Exception as e:
        results.fail_test("Redis Connection", str(e))


async def test_redis_set_get():
    """Test Redis set and get operations."""
    try:
        if not settings.UPSTASH_REDIS_URL:
            results.skip_test("Redis Set/Get", "Redis not configured")
            return

        redis = get_redis_wrapper()

        # Set a value
        test_key = "test:integration"
        test_value = "Hello, Redis!"
        await redis.set(test_key, test_value, ex=60)

        # Get the value
        retrieved = await redis.get(test_key)

        if retrieved == test_value:
            results.pass_test("Redis Set/Get")
        else:
            results.fail_test("Redis Set/Get", f"Expected '{test_value}', got '{retrieved}'")

        # Clean up
        await redis.delete(test_key)

    except Exception as e:
        results.fail_test("Redis Set/Get", str(e))


async def test_cache_service():
    """Test AI response cache service."""
    try:
        if not settings.UPSTASH_REDIS_URL or not settings.CACHE_ENABLED:
            results.skip_test("Cache Service", "Cache not enabled")
            return

        cache = get_cache()

        # Set a cached response
        message = "What is ABBA?"
        response = {
            "content": "ABBA is a support portal.",
            "model": "test"
        }
        context = {"client_id": "test-client-123"}

        success = await cache.set(message, response, context, ttl=60)

        if not success:
            results.fail_test("Cache Service (Set)", "Failed to cache response")
            return

        # Retrieve cached response
        cached = await cache.get(message, context)

        if cached and cached.get("content") == response["content"]:
            results.pass_test("Cache Service")
        else:
            results.fail_test("Cache Service (Get)", "Failed to retrieve cached response")

    except Exception as e:
        results.fail_test("Cache Service", str(e))


# ==============================================================================
# Vector (Client KB) Tests
# ==============================================================================

async def test_vector_connection():
    """Test Upstash Vector connection."""
    try:
        if not settings.UPSTASH_VECTOR_URL:
            results.skip_test("Vector Connection", "UPSTASH_VECTOR_URL not configured")
            return

        healthy = await vector_health_check()
        if healthy:
            results.pass_test("Vector Connection")
        else:
            results.fail_test("Vector Connection", "Health check failed")
    except Exception as e:
        results.fail_test("Vector Connection", str(e))


async def test_vector_upsert_query():
    """Test Vector upsert and query operations."""
    try:
        if not settings.UPSTASH_VECTOR_URL:
            results.skip_test("Vector Upsert/Query", "Vector not configured")
            return

        vector = get_vector_wrapper()
        embeddings = EmbeddingService()

        # Create test vectors
        test_id = "test_integration_msg_1"
        test_content = "How do I reset my password?"
        test_embedding = embeddings.generate_embedding(test_content)

        # Upsert vector
        success = await vector.upsert([{
            "id": test_id,
            "vector": test_embedding.tolist(),
            "metadata": {
                "client_id": "test-client",
                "content": test_content
            }
        }])

        if not success:
            results.fail_test("Vector Upsert", "Failed to upsert vector")
            return

        # Wait a bit for indexing
        await asyncio.sleep(1)

        # Query for similar vectors
        query_embedding = embeddings.generate_embedding("password reset help")
        results_list = await vector.query(
            vector=query_embedding.tolist(),
            top_k=5,
            filter="client_id = 'test-client'",
            include_metadata=True
        )

        if results_list and any(r.id == test_id for r in results_list):
            results.pass_test("Vector Upsert/Query")
        else:
            results.fail_test("Vector Query", "Failed to find inserted vector")

        # Clean up
        await vector.delete([test_id])

    except Exception as e:
        results.fail_test("Vector Upsert/Query", str(e))


async def test_client_kb_service():
    """Test Client KB Vector Service."""
    try:
        if not settings.UPSTASH_VECTOR_URL:
            results.skip_test("Client KB Service", "Vector not configured")
            return

        kb_service = get_client_kb_service()
        embeddings = EmbeddingService()

        # Index a test message
        from datetime import datetime
        test_msg_id = "test_msg_integration"
        test_conv_id = "test_conv_123"
        test_client_id = "test_client_456"
        test_org_id = "test_org_789"
        test_content = "I need help with billing issues"

        success = await kb_service.index_message(
            message_id=test_msg_id,
            conversation_id=test_conv_id,
            client_id=test_client_id,
            organization_id=test_org_id,
            content=test_content,
            created_at=datetime.utcnow()
        )

        if not success:
            results.fail_test("Client KB Service (Index)", "Failed to index message")
            return

        # Wait for indexing
        await asyncio.sleep(1)

        # Search client history
        search_results = await kb_service.search_client_history(
            client_id=test_client_id,
            organization_id=test_org_id,
            query="billing problem",
            top_k=5
        )

        if search_results:
            results.pass_test("Client KB Service")
        else:
            results.fail_test("Client KB Service (Search)", "No results found")

        # Clean up
        vector = get_vector_wrapper()
        await vector.delete([f"msg_{test_msg_id}"])

    except Exception as e:
        results.fail_test("Client KB Service", str(e))


# ==============================================================================
# QStash (Background Jobs) Tests
# ==============================================================================

async def test_qstash_connection():
    """Test QStash connection."""
    try:
        if not settings.QSTASH_TOKEN:
            results.skip_test("QStash Connection", "QSTASH_TOKEN not configured")
            return

        jobs = get_background_jobs()

        if jobs:
            results.pass_test("QStash Connection")
        else:
            results.fail_test("QStash Connection", "Failed to initialize job service")

    except Exception as e:
        results.fail_test("QStash Connection", str(e))


async def test_qstash_enqueue():
    """Test QStash job enqueue (won't actually deliver without deployed backend)."""
    try:
        if not settings.QSTASH_TOKEN:
            results.skip_test("QStash Enqueue", "QStash not configured")
            return

        jobs = get_background_jobs()

        # Try to enqueue a job (will fail if BACKEND_URL not accessible)
        # This just tests the client works
        try:
            job_id = await jobs.enqueue(
                handler_url="/api/jobs/test/ping",
                payload={"test": "integration"},
                delay_seconds=60,
                retries=1
            )

            if job_id:
                results.pass_test("QStash Enqueue")
                # Try to cancel the job immediately
                await jobs.cancel(job_id)
            else:
                results.fail_test("QStash Enqueue", "No job ID returned")

        except Exception as e:
            # If backend URL is not accessible, that's expected in local testing
            if "BACKEND_URL" in str(e) or "connection" in str(e).lower():
                results.skip_test("QStash Enqueue", "Backend URL not accessible (expected in local testing)")
            else:
                raise

    except Exception as e:
        results.fail_test("QStash Enqueue", str(e))


# ==============================================================================
# Main Test Runner
# ==============================================================================

async def run_all_tests():
    """Run all integration tests."""
    print("="*60)
    print("Upstash Integration Tests")
    print("="*60)
    print()

    print("Configuration:")
    print(f"  Redis URL: {'✓' if settings.UPSTASH_REDIS_URL else '✗ Not configured'}")
    print(f"  Vector URL: {'✓' if settings.UPSTASH_VECTOR_URL else '✗ Not configured'}")
    print(f"  QStash Token: {'✓' if settings.QSTASH_TOKEN else '✗ Not configured'}")
    print()

    print("Running tests...")
    print()

    # Redis tests
    print("Redis Tests:")
    await test_redis_connection()
    await test_redis_set_get()
    await test_cache_service()
    print()

    # Vector tests
    print("Vector Tests:")
    await test_vector_connection()
    await test_vector_upsert_query()
    await test_client_kb_service()
    print()

    # QStash tests
    print("QStash Tests:")
    await test_qstash_connection()
    await test_qstash_enqueue()
    print()

    # Print summary
    success = results.summary()

    return success


if __name__ == "__main__":
    success = asyncio.run(run_all_tests())
    sys.exit(0 if success else 1)
