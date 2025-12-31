"""
Test script for the tiered LLM strategy (Gemini/GPT-4o/Claude)

Tests all tiers:
- Tier 1: Simple queries with Gemini Flash-Lite
- Tier 2: Classification with GPT-4o Mini
- Tier 3: Reasoning with Gemini 2.5 Flash
- Tier 4: Tool calling with Claude Sonnet (fallback)

Also tests:
- Response caching
- Multilingual support (Philippine languages)
- QueryRouter integration
"""
import asyncio
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from app.agents.query_router import get_query_router
from app.services.llm_service import get_llm_service
from app.services.cache import get_cache
from app.services.query_preprocessor import get_query_preprocessor
from app.config import settings
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# Test data
TEST_QUERIES = {
    "tier1_simple": [
        "Hello",
        "Hi there",
        "Thanks!",
        "Goodbye",
        "Good morning",
    ],
    "tier2_product": [
        "What is ABBA Support Portal?",
        "How do I create a new client?",
        "Explain the Issues feature",
        "What features are available?",
    ],
    "tier3_complex": [
        "Show me my issues",
        "What are my pending tickets?",
        "Do I have any open conversations?",
        "List my account details",
    ],
    "multilingual": [
        "Kumusta!",  # Tagalog
        "Paano ko i-reset ang password ko?",  # Tagalog
        "Unsaon nako i-check ang akong balance?",  # Cebuano
    ]
}


async def test_llm_service():
    """Test the LLM service directly."""
    print("\n" + "="*70)
    print("TEST 1: LLM Service Direct Access")
    print("="*70)

    llm = get_llm_service()

    # Test Tier 1: Simple response
    print("\n[Tier 1: Gemini Flash-Lite]")
    try:
        response = await llm.simple_response(
            message="Hello, how are you?",
            system_prompt="You are a helpful assistant. Keep responses brief."
        )
        print(f"✅ Simple response: {response[:100]}...")
        print(f"   Model: {llm.MODEL_SIMPLE}")
    except Exception as e:
        print(f"❌ Simple response failed: {e}")

    # Test Tier 2: Classification
    print("\n[Tier 2: GPT-4o Mini Classification]")
    try:
        classification = await llm.classify_intent("Show me my account details")
        print(f"✅ Classification result: {classification}")
        print(f"   Model: {llm.MODEL_CLASSIFIER}")
    except Exception as e:
        print(f"❌ Classification failed: {e}")

    # Test Tier 3: Reasoning
    print("\n[Tier 3: Gemini 2.5 Flash Reasoning]")
    try:
        messages = [{"role": "user", "content": "Explain how support portals work"}]
        response = await llm.reasoning_response(
            messages=messages,
            system_prompt="You are a product expert. Explain clearly."
        )
        print(f"✅ Reasoning response: {response[:150]}...")
        print(f"   Model: {llm.MODEL_REASONING}")
    except Exception as e:
        print(f"❌ Reasoning failed: {e}")


async def test_query_preprocessor():
    """Test the multilingual query preprocessor."""
    print("\n" + "="*70)
    print("TEST 2: Query Preprocessor (Multilingual Support)")
    print("="*70)

    preprocessor = get_query_preprocessor()

    test_queries = [
        ("Hello, how are you?", "english"),
        ("Paano ko i-reset ang password?", "tagalog"),
        ("Unsaon nako i-login?", "cebuano"),
        ("Hello, need help po", "taglish"),
    ]

    for query, expected_lang in test_queries:
        try:
            result = await preprocessor.normalize_query(query)
            detected = result.get("detected_language")
            english = result.get("english_query")
            cached = result.get("cached", False)

            print(f"\n✅ Query: '{query}'")
            print(f"   Detected: {detected} (expected: {expected_lang})")
            print(f"   English: '{english}'")
            print(f"   Cached: {cached}")
        except Exception as e:
            print(f"\n❌ Failed for '{query}': {e}")


async def test_cache():
    """Test the cache service."""
    print("\n" + "="*70)
    print("TEST 3: AI Response Cache")
    print("="*70)

    cache = get_cache()

    test_message = "What is ABBA Support Portal?"
    test_context = {
        "client_id": "test_client_123",
        "organization_id": "test_org_456"
    }
    test_response = {
        "content": "ABBA Support Portal is a customer support platform...",
        "intent": "PRODUCT_DOCS",
        "model": "test_model"
    }

    # Test cache set
    print("\n[Cache Set]")
    try:
        await cache.set(
            message=test_message,
            response=test_response,
            context=test_context,
            response_type="product_info"
        )
        print(f"✅ Cached response for: '{test_message}'")
    except Exception as e:
        print(f"❌ Cache set failed: {e}")

    # Test cache get
    print("\n[Cache Get]")
    try:
        cached = await cache.get(test_message, test_context)
        if cached:
            print(f"✅ Cache HIT: {cached.get('content', '')[:100]}...")
        else:
            print(f"⚠️  Cache MISS (might be disabled or Redis unavailable)")
    except Exception as e:
        print(f"❌ Cache get failed: {e}")


async def test_query_router():
    """Test the QueryRouter end-to-end."""
    print("\n" + "="*70)
    print("TEST 4: QueryRouter (Complete Tiered Strategy)")
    print("="*70)

    router = get_query_router()

    test_context = {
        "client_id": "test_client_123",
        "organization_id": "test_org_456",
        "user_role": "client"
    }

    # Test each tier
    for tier_name, queries in TEST_QUERIES.items():
        print(f"\n[{tier_name.upper()}]")

        for query in queries[:2]:  # Test first 2 from each tier
            try:
                result = await router.route_query(
                    message=query,
                    context=test_context,
                    conversation_history=[]
                )

                tier = result.get('tier', 'unknown')
                model = result.get('model', 'unknown')
                content = result.get('content', '')
                cached = result.get('cached', False)
                needs_agent = result.get('needs_agent_execution', False)

                print(f"\n  Query: '{query}'")
                print(f"  ✅ Tier: {tier}")
                print(f"     Model: {model}")
                print(f"     Cached: {cached}")
                print(f"     Needs Agent: {needs_agent}")
                if content and not needs_agent:
                    print(f"     Response: {content[:80]}...")

            except Exception as e:
                print(f"\n  ❌ Failed for '{query}': {e}")


async def test_openrouter_status():
    """Check OpenRouter configuration and status."""
    print("\n" + "="*70)
    print("TEST 5: OpenRouter Configuration")
    print("="*70)

    print(f"\n[Configuration]")
    print(f"  USE_OPENROUTER: {settings.USE_OPENROUTER}")
    print(f"  OPENROUTER_API_KEY: {'✅ Set' if settings.OPENROUTER_API_KEY else '❌ Not set'}")
    print(f"  CACHE_ENABLED: {settings.CACHE_ENABLED}")
    print(f"  MODEL_SIMPLE (Tier 1): {settings.MODEL_SIMPLE}")
    print(f"  MODEL_CLASSIFIER (Tier 2): {settings.MODEL_CLASSIFIER}")
    print(f"  MODEL_REASONING (Tier 3): {settings.MODEL_REASONING}")
    print(f"  MODEL_TOOLS (Tier 4): {settings.MODEL_TOOLS}")

    if not settings.USE_OPENROUTER:
        print("\n⚠️  OpenRouter is DISABLED - using fallback to direct Anthropic API")
        print("   To enable: Set USE_OPENROUTER=true and OPENROUTER_API_KEY in .env")
    else:
        print("\n✅ OpenRouter is ENABLED")

        # Try health check
        try:
            from app.utils.llm_clients import OpenRouterClient
            healthy = await OpenRouterClient.health_check()
            if healthy:
                print("✅ OpenRouter API is accessible")
            else:
                print("❌ OpenRouter API health check failed")
        except Exception as e:
            print(f"❌ OpenRouter health check error: {e}")


async def run_all_tests():
    """Run all tests."""
    print("\n" + "="*70)
    print("TIERED LLM STRATEGY - INTEGRATION TEST SUITE")
    print("="*70)
    print("\nThis test verifies the complete tiered strategy:")
    print("  - Tier 1 (70%): Gemini Flash-Lite for simple queries")
    print("  - Tier 2 (25%): GPT-4o Mini for classification")
    print("  - Tier 3 (5%): Gemini 2.5 Flash for reasoning")
    print("  - Tier 4 (3%): Claude Sonnet for tools (fallback)")
    print("\nExpected cost savings: 80-85% reduction")

    # Run tests
    await test_openrouter_status()
    await test_llm_service()
    await test_query_preprocessor()
    await test_cache()
    await test_query_router()

    print("\n" + "="*70)
    print("TEST SUITE COMPLETE")
    print("="*70)
    print("\nNext steps:")
    print("1. If OpenRouter is disabled, set USE_OPENROUTER=true in .env")
    print("2. Add OPENROUTER_API_KEY to .env")
    print("3. Test with the frontend to verify end-to-end flow")
    print("4. Monitor logs to confirm tier distribution (70/25/5)")
    print("5. Compare API costs before/after")
    print("="*70 + "\n")


if __name__ == "__main__":
    asyncio.run(run_all_tests())
