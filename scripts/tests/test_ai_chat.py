"""
Test script for AI Chat endpoints
Tests the /api/ai/chat endpoint with tool calling
"""
import requests
import json
import sys
from datetime import datetime

# API Configuration
BASE_URL = "http://localhost:8000"
LOGIN_URL = f"{BASE_URL}/api/auth/login"
AI_CHAT_URL = f"{BASE_URL}/api/ai/chat"
AI_TOOLS_URL = f"{BASE_URL}/api/ai/tools"

# Test credentials
AGENT_EMAIL = "agent@test.com"
AGENT_PASSWORD = "testpassword123"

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
        print(f"✅ Login successful! User: {data.get('user', {}).get('full_name')}")
        return data
    else:
        print(f"❌ Login failed: {response.status_code} - {response.text}")
        sys.exit(1)


def get_available_tools(token: str, user_role: str):
    """Get list of available tools for the user"""
    print(f"\n🔧 Getting available tools for {user_role}...")
    headers = {"Authorization": f"Bearer {token}"}

    response = requests.get(AI_TOOLS_URL, headers=headers)

    if response.status_code == 200:
        data = response.json()
        print(f"✅ Tools loaded: {data['tools_count']} tools available")
        for tool in data['tools']:
            print(f"   - {tool['name']}: {tool['description'][:60]}...")
        return data
    else:
        print(f"❌ Failed to get tools: {response.status_code} - {response.text}")
        return None


def test_ai_chat(token: str, conversation_id: str, message: str, user_role: str, test_name: str, stream: bool = False):
    """Test AI chat endpoint"""
    print(f"\n💬 Testing: {test_name}")
    print(f"   User: {user_role}")
    print(f"   Query: {message}")
    print(f"   Stream: {stream}")

    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "conversation_id": conversation_id,
        "message": message,
        "stream": stream
    }

    if stream:
        # Test streaming response
        response = requests.post(AI_CHAT_URL, headers=headers, json=payload, stream=True)

        if response.status_code == 200:
            print(f"✅ Streaming response:")
            print(f"   ", end='')

            for line in response.iter_lines():
                if line:
                    line_str = line.decode('utf-8')
                    if line_str.startswith('data: '):
                        data_str = line_str[6:].strip()
                        if data_str and data_str != '[DONE]':
                            try:
                                chunk = json.loads(data_str)
                                if chunk.get('type') == 'text' and chunk.get('content'):
                                    print(chunk['content'], end='', flush=True)
                                elif chunk.get('type') == 'tool_use':
                                    print(f"\n   🔧 [Tool: {chunk.get('tool_name')}]", end='', flush=True)
                                elif chunk.get('type') == 'done':
                                    print(f"\n   ✅ Complete!\n")
                            except json.JSONDecodeError:
                                pass
            return True
        else:
            print(f"❌ Chat failed: {response.status_code}")
            print(f"   Error: {response.text}")
            return None
    else:
        # Test non-streaming response
        response = requests.post(AI_CHAT_URL, headers=headers, json=payload)

        if response.status_code == 200:
            data = response.json()
            print(f"✅ Response received!")
            print(f"   Content: {data.get('response', '')[:200]}...")

            if data.get('metadata', {}).get('tools_used'):
                print(f"\n   🔧 Tools used: {len(data['metadata']['tools_used'])}")
                for i, tc in enumerate(data['metadata']['tools_used'], 1):
                    print(f"      {i}. {tc['tool_name']}")

            return data
        else:
            print(f"❌ Chat failed: {response.status_code}")
            print(f"   Error: {response.text}")
            return None


def main():
    """Run all tests"""
    print("="*80)
    print("🤖 ABBA Support Portal - AI Chat Testing (Week 8)")
    print("="*80)

    # Use a test conversation ID
    test_conversation_id = "test-conv-12345"

    # Test 1: Login as client (simulating frontend usage)
    client_auth = login(CLIENT_EMAIL, CLIENT_PASSWORD)
    client_token = client_auth['access_token']

    # Test 2: Get client tools
    get_available_tools(client_token, "client")

    # Test 3: Client asks about product (non-streaming)
    print("\n" + "="*80)
    print("TEST 1: Product Documentation Question (Non-streaming)")
    print("="*80)
    test_ai_chat(
        token=client_token,
        conversation_id=test_conversation_id,
        message="How do I get started with the ABBA Support Portal?",
        user_role="client",
        test_name="Product Question (Non-streaming)",
        stream=False
    )

    # Test 4: Client asks about product (streaming - this is what frontend uses!)
    print("\n" + "="*80)
    print("TEST 2: Product Documentation Question (STREAMING)")
    print("="*80)
    test_ai_chat(
        token=client_token,
        conversation_id=test_conversation_id,
        message="What features are available in the chat system?",
        user_role="client",
        test_name="Product Question (Streaming)",
        stream=True
    )

    # Test 5: Client asks about FAQs
    print("\n" + "="*80)
    print("TEST 3: FAQ Question (STREAMING)")
    print("="*80)
    test_ai_chat(
        token=client_token,
        conversation_id=test_conversation_id,
        message="What are the most frequently asked questions?",
        user_role="client",
        test_name="FAQ Query (Streaming)",
        stream=True
    )

    # Test 6: Login as agent
    print("\n" + "="*80)
    print("AGENT TESTS")
    print("="*80)
    agent_auth = login(AGENT_EMAIL, AGENT_PASSWORD)
    agent_token = agent_auth['access_token']

    # Test 7: Get agent tools (should have more tools)
    get_available_tools(agent_token, "agent")

    # Test 8: Agent asks about client info (should use DB tools)
    print("\n" + "="*80)
    print("TEST 4: Client Information Query (Agent)")
    print("="*80)

    # Get a conversation ID for testing
    print("\n📋 Getting a conversation ID for testing...")
    conv_response = requests.get(
        f"{BASE_URL}/api/conversations",
        headers={"Authorization": f"Bearer {agent_token}"}
    )

    if conv_response.status_code == 200:
        conversations = conv_response.json()
        if conversations:
            real_conv_id = conversations[0]['id']
            print(f"✅ Using conversation ID: {real_conv_id}")

            test_ai_chat(
                token=agent_token,
                conversation_id=real_conv_id,
                message="What issues has this client reported?",
                user_role="agent",
                test_name="Client Issues Query (Agent, Streaming)",
                stream=True
            )
        else:
            print("⚠️  No conversations found, skipping client-specific test")
    else:
        print("⚠️  Could not fetch conversations, skipping client-specific test")

    print("\n" + "="*80)
    print("✅ All tests completed!")
    print("="*80)
    print("\n📝 Next steps:")
    print("  1. Start frontend: cd abba_support_portal_frontend && npm run dev")
    print("  2. Login as client (client@test.com)")
    print("  3. Test AI chat in browser")
    print("  4. Try 'Talk to Agent' escalation button")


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
