#!/usr/bin/env python3
"""
Apply the get_session_messages fix migration to the database.
"""
import sys
import logging
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.utils.supabase import get_supabase

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """Apply the migration fix."""
    logger.info("📝 Applying get_session_messages fix migration...")

    # Read the migration file
    migration_file = Path(__file__).parent.parent.parent / 'supabase' / 'migrations' / '004b_fix_get_session_messages.sql'

    if not migration_file.exists():
        logger.error(f"❌ Migration file not found: {migration_file}")
        return False

    logger.info(f"Reading migration from: {migration_file}")

    with open(migration_file, 'r') as f:
        sql_content = f.read()

    logger.info(f"SQL content ({len(sql_content)} chars):\n{sql_content[:200]}...")

    # Execute the SQL
    try:
        supabase = get_supabase()

        # Execute the migration SQL
        # Note: Supabase PostgREST doesn't support arbitrary SQL execution via rpc
        # We need to use the SQL editor in Supabase dashboard or use psycopg2 directly
        logger.warning("⚠️  Cannot execute migration directly via Supabase client")
        logger.info("\n📋 To apply this migration, you have two options:")
        logger.info("\n1. Use Supabase Dashboard:")
        logger.info("   - Go to https://supabase.com/dashboard")
        logger.info("   - Navigate to SQL Editor")
        logger.info("   - Paste and run the migration SQL")
        logger.info("\n2. Use Supabase CLI:")
        logger.info("   - Install: npm install -g supabase")
        logger.info("   - Link project: supabase link --project-ref <your-project-ref>")
        logger.info("   - Push migration: supabase db push")

        logger.info(f"\n📄 Migration file location:")
        logger.info(f"   {migration_file}")

        return True

    except Exception as e:
        logger.error(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
