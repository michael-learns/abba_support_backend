#!/usr/bin/env python3
"""
Script to diagnose and fix embedding summary issues.

This script:
1. Checks if the database migration has been applied
2. Verifies the ANTHROPIC_API_KEY is configured
3. Tests the summarization functionality
"""
import os
import sys
import asyncio
import logging
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.utils.supabase import get_supabase
from app.utils.conversation_summarizer import get_summarizer
from app.config import settings

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def check_migration_applied():
    """Check if the get_session_messages fix migration has been applied."""
    logger.info("\n=== Checking Database Migration ===")

    try:
        supabase = get_supabase()

        # Try calling the function to see if it has the fix
        # The fixed version has explicit column selections
        result = supabase.rpc(
            'get_session_messages',
            {
                'p_conversation_id': '00000000-0000-0000-0000-000000000000',  # Dummy UUID
                'p_end_time': None
            }
        ).execute()

        logger.info("✅ get_session_messages function exists and can be called")
        return True

    except Exception as e:
        error_msg = str(e)
        if 'ambiguous' in error_msg.lower():
            logger.error("❌ Migration NOT applied - column ambiguity error detected")
            logger.error(f"   Error: {error_msg}")
            logger.info("\n📝 To fix: Apply migration 004b_fix_get_session_messages.sql")
            logger.info("   Run: supabase db push")
            return False
        elif 'does not exist' in error_msg.lower():
            logger.error("❌ get_session_messages function does not exist")
            logger.info("\n📝 To fix: Apply both migrations 004 and 004b")
            return False
        else:
            logger.warning(f"⚠️  Unexpected error: {error_msg}")
            return None


def check_api_key():
    """Check if ANTHROPIC_API_KEY is configured."""
    logger.info("\n=== Checking Anthropic API Key ===")

    try:
        api_key = settings.ANTHROPIC_API_KEY
    except Exception as e:
        logger.error(f"❌ Error loading ANTHROPIC_API_KEY from settings: {e}")
        logger.info("\n📝 To fix:")
        logger.info("   1. Add ANTHROPIC_API_KEY to your .env file")
        logger.info("   2. Make sure .env file is in the backend directory")
        return False

    if not api_key:
        logger.error("❌ ANTHROPIC_API_KEY not found in environment")
        logger.info("\n📝 To fix:")
        logger.info("   1. Add ANTHROPIC_API_KEY to your .env file")
        logger.info("   2. Restart the backend server")
        return False

    # Check if it looks valid (starts with 'sk-ant-')
    if api_key.startswith('sk-ant-'):
        logger.info(f"✅ ANTHROPIC_API_KEY is configured: {api_key[:20]}...")
        return True
    else:
        logger.warning(f"⚠️  ANTHROPIC_API_KEY doesn't look like a valid key: {api_key[:20]}...")
        logger.info("   Valid keys should start with 'sk-ant-'")
        return False


async def test_summarization():
    """Test the summarization service."""
    logger.info("\n=== Testing Summarization Service ===")

    try:
        summarizer = get_summarizer()

        if not summarizer.anthropic:
            logger.error("❌ Anthropic client not initialized")
            return False

        logger.info("✅ Summarizer initialized successfully")

        # Try a simple API call to verify authentication
        try:
            from anthropic import Anthropic

            client = Anthropic(api_key=settings.ANTHROPIC_API_KEY)

            response = client.messages.create(
                model="claude-3-haiku-20240307",
                max_tokens=50,
                messages=[{
                    "role": "user",
                    "content": "Say 'API test successful'"
                }]
            )

            logger.info("✅ Anthropic API authentication successful")
            logger.info(f"   Response: {response.content[0].text}")
            return True

        except Exception as e:
            logger.error(f"❌ Anthropic API call failed: {e}")
            return False

    except Exception as e:
        logger.error(f"❌ Error testing summarization: {e}")
        return False


async def main():
    """Run all diagnostic checks."""
    logger.info("🔍 Diagnosing Embedding Summary Issues...\n")

    migration_ok = await check_migration_applied()
    api_key_ok = check_api_key()

    if api_key_ok:
        summarization_ok = await test_summarization()
    else:
        summarization_ok = False

    logger.info("\n=== Summary ===")
    logger.info(f"Database Migration: {'✅' if migration_ok else '❌'}")
    logger.info(f"API Key Configured: {'✅' if api_key_ok else '❌'}")
    logger.info(f"Summarization Works: {'✅' if summarization_ok else '❌'}")

    if migration_ok and api_key_ok and summarization_ok:
        logger.info("\n✅ All checks passed! Summarization should work.")
    else:
        logger.info("\n❌ Some issues found. Please fix them and run this script again.")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
