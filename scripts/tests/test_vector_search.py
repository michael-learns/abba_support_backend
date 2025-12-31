"""
Test script for vector similarity search

Tests the embedding and search functionality to ensure it's working correctly.
"""

import asyncio
import sys
from pathlib import Path

# Add parent directory to path to import app modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.utils.embeddings import get_embedding_service
from app.utils.supabase import get_supabase
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


async def test_search(query: str, match_threshold: float = 0.3):
    """
    Test vector search with a query.

    Args:
        query: Search query
        match_threshold: Minimum similarity score
    """
    print(f"\n{'='*60}")
    print(f"Query: '{query}'")
    print(f"{'='*60}\n")

    # Initialize services
    supabase = get_supabase()
    embedding_service = get_embedding_service()

    # Search for similar documents
    results = await embedding_service.search_product_docs(
        supabase=supabase,
        query=query,
        match_threshold=match_threshold,
        match_count=5
    )

    if not results:
        print("No results found!")
        return

    print(f"Found {len(results)} results:\n")

    for i, result in enumerate(results, 1):
        similarity = result.get('similarity', 0)
        content = result.get('content', '')
        metadata = result.get('metadata', {})

        # Truncate content for display
        preview = content[:200] + "..." if len(content) > 200 else content

        print(f"{i}. Similarity: {similarity:.3f}")
        print(f"   Source: {metadata.get('source', 'unknown')}")
        print(f"   Preview: {preview}")
        print()


async def main():
    """Run test searches."""
    print("\n🧪 Testing Vector Similarity Search")
    print("=====================================\n")

    # Test queries
    test_queries = [
        "How do I reset my password?",
        "How to send files in chat?",
        "What are the SLA response times?",
        "How to create a new client?",
        "Is my data encrypted?"
    ]

    for query in test_queries:
        await test_search(query)

    print("\n✅ Testing complete!")


if __name__ == '__main__':
    asyncio.run(main())
