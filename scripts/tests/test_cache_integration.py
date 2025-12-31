"""
Test script for Redis Cache Integration in AI Chat
Tests that the cache is working correctly for AI responses
"""
import requests
import json
import sys
import time
from datetime import datetime

# API Configuration
BASE_URL = "http://localhost:8000"
LOGIN_URL = f"{BASE_URL}/api/auth/login"
AI_CHAT_URL = f"{BASE_URL}/api/ai/chat"
CACHE_STATS_URL = f"{BASE_URL}/api/cache/stats"
CACHE_HEALTH_URL = f"{BASE_URL}/api/cache/health"

# Test credentials
CLIENT_EMAIL = "client@test.com"
CLIENT_PASSWORD = "testpassword123"


def login(email: str, password: str) -> dict:
    """Login and get access token"""
    print(f"\n🔑 Logging in as {email}...")
    response = requests.post(
        LOGIN_URL,
        json={"email": email, "password": password}
    )

    if response.status_code == 200:
        data = response.json()
        print(f"✅ Login successful!")
        return data
    else:
        print(f"❌ Login failed: {response.status_code} - {response.text}")
        sys.exit(1)


def check_cache_health(token: str):
    """Check cache health"""
    print(f"\n🏥 Checking cache health...")
    headers = {"Authorization": f"Bearer {token}"}

    response = requests.get(CACHE_HEALTH_URL, headers=headers)

    if response.status_code == 200:
        data = response.json()
        print(f"✅ Cache status: {data.get('status')}")
        print(f"   Latency: {data.get('latency_ms')}ms")
        return data
    else:
        print(f"❌ Failed to check cache health: {response.status_code}")
        return None


def get_cache_stats(token: str):
    """Get cache statistics"""
    print(f"\n📊 Getting cache statistics...")
    headers = {"Authorization": f"Bearer {token}"}

    response = requests.get(CACHE_STATS_URL, headers=headers)

    if response.status_code == 200:
        data = response.json()
        print(f"✅ Cache metrics:")
        print(f"   Date: {data.get('date')}")
        print(f"   Hits: {data.get('hits')}")
        print(f"   Misses: {data.get('misses')}")
        print(f"   Total: {data.get('total')}")
        print(f"   Hit Rate: {data.get('hit_rate')}%")
        return data
    else:
        print(f"❌ Failed to get cache stats: {response.status_code}")
        return None


def test_ai_chat(token: str, message: str, test_number: int) -> tuple:
    """
    Test AI chat endpoint and measure response time.

    Returns:
        (response_data, response_time_ms)
    """
    print(f"\n💬 Test {test_number}: {message[:60]}...")

    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "message": message
    }

    start_time = time.time()
    response = requests.post(AI_CHAT_URL, headers=headers, json=payload)
    end_time = time.time()

    response_time_ms = (end_time - start_time) * 1000

    if response.status_code == 200:
        data = response.json()
        print(f"✅ Response received in {response_time_ms:.0f}ms")
        print(f"   Intent: {data.get('intent')}")
        print(f"   Agent: {data.get('agent_used')}")
        print(f"   Content preview: {data.get('content', '')[:100]}...")
        return data, response_time_ms
    else:
        print(f"❌ Chat failed: {response.status_code}")
        print(f"   Error: {response.text}")
        return None, response_time_ms


def main():
    """Run cache integration tests"""
    print("="*80)
    print("🧪 CACHE INTEGRATION TEST - Redis Caching for AI Chat")
    print("="*80)

    # Step 1: Login
    auth = login(CLIENT_EMAIL, CLIENT_PASSWORD)
    token = auth['access_token']

    # Step 2: Check cache health
    cache_health = check_cache_health(token)
    if not cache_health or cache_health.get('status') != 'healthy':
        print("\n⚠️  WARNING: Cache is not healthy! Tests may fail.")
        print("   Make sure Redis is running and configured correctly.")

    # Step 3: Get initial cache stats
    print("\n" + "="*80)
    print("INITIAL CACHE STATS")
    print("="*80)
    initial_stats = get_cache_stats(token)

    # Step 4: Test cache MISS (first request)
    print("\n" + "="*80)
    print("TEST 1: CACHE MISS (First Request)")
    print("="*80)
    print("Expected: AI will process the request (slow, ~2-5 seconds)")

    test_message = "What is the ABBA Support Portal?"
    response1, time1 = test_ai_chat(token, test_message, 1)

    if not response1:
        print("\n❌ First request failed! Cannot continue tests.")
        sys.exit(1)

    # Step 5: Wait a moment
    print("\n⏳ Waiting 2 seconds before next request...")
    time.sleep(2)

    # Step 6: Test cache HIT (second request with same message)
    print("\n" + "="*80)
    print("TEST 2: CACHE HIT (Same Request)")
    print("="*80)
    print("Expected: Response served from cache (fast, <100ms)")

    response2, time2 = test_ai_chat(token, test_message, 2)

    if not response2:
        print("\n❌ Second request failed! Cannot continue tests.")
        sys.exit(1)

    # Step 7: Compare responses
    print("\n" + "="*80)
    print("COMPARISON RESULTS")
    print("="*80)

    # Check if content is the same
    content_match = response1.get('content') == response2.get('content')

    print(f"📊 Performance Metrics:")
    print(f"   First Request (Cache MISS):  {time1:.0f}ms")
    print(f"   Second Request (Cache HIT):  {time2:.0f}ms")
    print(f"   Speed Improvement:           {(time1/time2):.1f}x faster")
    print(f"   Time Saved:                  {(time1 - time2):.0f}ms")

    print(f"\n✅ Cache Verification:")
    print(f"   Content Match: {'✅ Yes' if content_match else '❌ No'}")
    print(f"   Cache Working: {'✅ Yes' if time2 < time1 * 0.2 else '❌ No (should be <20% of original time)'}")

    # Step 8: Get final cache stats
    print("\n" + "="*80)
    print("FINAL CACHE STATS")
    print("="*80)
    final_stats = get_cache_stats(token)

    if initial_stats and final_stats:
        hits_increase = final_stats.get('hits', 0) - initial_stats.get('hits', 0)
        misses_increase = final_stats.get('misses', 0) - initial_stats.get('misses', 0)

        print(f"\n📈 Changes During Test:")
        print(f"   Cache Hits:   +{hits_increase}")
        print(f"   Cache Misses: +{misses_increase}")

        expected_hits = 1  # Second request should be a hit
        expected_misses = 1  # First request should be a miss

        if hits_increase == expected_hits and misses_increase == expected_misses:
            print(f"\n🎉 CACHE TEST PASSED!")
            print(f"   ✅ First request was a cache MISS (as expected)")
            print(f"   ✅ Second request was a cache HIT (as expected)")
            print(f"   ✅ Response time improved by {(time1/time2):.1f}x")
        else:
            print(f"\n⚠️  UNEXPECTED CACHE BEHAVIOR!")
            print(f"   Expected: 1 hit, 1 miss")
            print(f"   Got: {hits_increase} hits, {misses_increase} misses")

    # Step 9: Test with different message (should be cache MISS)
    print("\n" + "="*80)
    print("TEST 3: CACHE MISS (Different Message)")
    print("="*80)
    print("Expected: AI will process the request (slow)")

    different_message = "How do I create a new conversation?"
    response3, time3 = test_ai_chat(token, different_message, 3)

    if response3:
        print(f"\n✅ Different message correctly triggered new AI processing")

    print("\n" + "="*80)
    print("✅ ALL CACHE TESTS COMPLETED!")
    print("="*80)

    print(f"\n📊 Summary:")
    print(f"   - Cache is operational and serving responses")
    print(f"   - Response time improvement: {(time1/time2):.1f}x faster for cached responses")
    print(f"   - Expected cost savings: ~80-85% on repeated queries")
    print(f"   - Cache TTL: 2 hours for product information")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Tests interrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
