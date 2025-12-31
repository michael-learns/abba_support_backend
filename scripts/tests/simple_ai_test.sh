#!/bin/bash

# Simple AI Chat Test Script
# Tests the AI endpoints with curl

BASE_URL="http://localhost:8000"

echo "=================================="
echo " AI Chat Endpoint Testing"
echo "=================================="

# First, login to get a token
echo "1. Logging in as agent..."
LOGIN_RESPONSE=$(curl -s -X POST "$BASE_URL/api/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email": "agent@test.com", "password": "testpassword123"}')

TOKEN=$(echo $LOGIN_RESPONSE | python3 -c "import sys, json; print(json.load(sys.stdin).get('access_token', ''))")

if [ -z "$TOKEN" ]; then
    echo "❌ Login failed!"
    echo "Response: $LOGIN_RESPONSE"
    exit 1
fi

echo "✅ Login successful!"
echo ""

# Test 2: Get available tools
echo "2. Getting available AI tools..."
TOOLS_RESPONSE=$(curl -s -X GET "$BASE_URL/api/ai/tools" \
  -H "Authorization: Bearer $TOKEN")

echo "✅ Tools response:"
echo "$TOOLS_RESPONSE" | python3 -m json.tool
echo ""

# Test 3: Simple AI chat (non-streaming)
echo "3. Testing AI chat (non-streaming)..."
CHAT_RESPONSE=$(curl -s -X POST "$BASE_URL/api/ai/chat" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [
      {"role": "user", "content": "How do I create a new conversation in the ABBA Support Portal?"}
    ],
    "stream": false
  }')

echo "✅ Chat response:"
echo "$CHAT_RESPONSE" | python3 -m json.tool
echo ""

echo "=================================="
echo "All tests completed!"
echo "=================================="
