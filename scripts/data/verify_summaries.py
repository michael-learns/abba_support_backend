"""
Verify Conversation Summaries

Quick script to check conversation summaries in the database.

Run with: python -m scripts.verify_summaries
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.utils.supabase import get_supabase
import json

def verify_summaries():
    """Check conversation summaries in database."""
    print("=" * 70)
    print("VERIFYING CONVERSATION SUMMARIES")
    print("=" * 70)

    supabase = get_supabase()

    # Get all conversation summaries
    response = supabase.table('embeddings')\
        .select('*')\
        .eq('metadata->>type', 'conversation_summary')\
        .execute()

    summaries = response.data if response.data else []

    print(f"\nFound {len(summaries)} conversation summaries\n")

    for i, summary in enumerate(summaries, 1):
        metadata = summary.get('metadata', {})
        content = summary.get('content', '')

        print(f"Summary #{i}")
        print(f"  ID: {summary['id']}")
        print(f"  Conversation ID: {metadata.get('conversation_id')}")
        print(f"  Client ID: {metadata.get('client_id')}")
        print(f"  Status: {metadata.get('status')}")
        print(f"  Message Count: {metadata.get('message_count')}")
        print(f"  Session: {metadata.get('session_start')} → {metadata.get('session_end')}")
        print(f"  Subject: {metadata.get('subject')}")
        print(f"  Created: {summary.get('created_at')}")
        print(f"\n  Content Preview:")
        print(f"  {content[:300]}...")
        print(f"\n  Embedding: {len(summary.get('embedding', []))} dimensions")
        print("-" * 70)

    print("\n✅ Verification complete!")
    print("=" * 70)


if __name__ == "__main__":
    verify_summaries()
