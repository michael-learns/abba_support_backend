"""Test Anthropic API connection"""
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from anthropic import Anthropic

def test_anthropic():
    api_key = os.getenv("ANTHROPIC_API_KEY")
    print(f"API Key loaded: {api_key[:20] if api_key else 'NONE'}...")

    try:
        client = Anthropic(api_key=api_key)

        response = client.messages.create(
            model="claude-3-haiku-20240307",
            max_tokens=100,
            messages=[{
                "role": "user",
                "content": "Say 'API works!' and nothing else."
            }]
        )

        print(f"✅ Success! Response: {response.content[0].text}")

    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_anthropic()
