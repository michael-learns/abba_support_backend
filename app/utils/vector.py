"""
Upstash Vector Client Utility for ABBA Support Portal

Provides semantic search over client conversation history using Upstash Vector.

Features:
- Serverless vector database (10M+ vectors supported)
- High-performance semantic search
- Metadata filtering (client_id, organization_id)
- Graceful degradation when unavailable
- Async-compatible interface

Architecture:
- Product KB: pgvector (Supabase) - ~10K vectors, slow-changing
- Client KB: Upstash Vector - 10M+ vectors, frequently updated
"""
from typing import Optional, List, Dict, Any
import logging
from dataclasses import dataclass

from app.config import settings

logger = logging.getLogger(__name__)

# Singleton instance
_vector_client = None


@dataclass
class VectorSearchResult:
    """Result from vector search."""
    id: str
    score: float
    metadata: Dict[str, Any]
    vector: Optional[List[float]] = None


def get_vector_client():
    """
    Get or create Upstash Vector client singleton.

    Returns None if Vector is not configured, allowing
    the application to fall back to pgvector.
    """
    global _vector_client

    if _vector_client is not None:
        return _vector_client

    # Check if Vector is configured
    if not settings.UPSTASH_VECTOR_URL or not settings.UPSTASH_VECTOR_TOKEN:
        logger.warning("Upstash Vector not configured - using pgvector fallback")
        return None

    try:
        from upstash_vector import Index

        _vector_client = Index(
            url=settings.UPSTASH_VECTOR_URL,
            token=settings.UPSTASH_VECTOR_TOKEN
        )
        logger.info("Upstash Vector client initialized successfully")
        return _vector_client

    except ImportError:
        logger.error("upstash-vector package not installed. Run: pip install upstash-vector")
        return None
    except Exception as e:
        logger.error(f"Failed to initialize Vector client: {e}")
        return None


async def vector_health_check() -> bool:
    """
    Check if Upstash Vector is available and responding.

    Returns:
        True if Vector is healthy, False otherwise
    """
    try:
        client = get_vector_client()
        if client is None:
            return False

        # Try to get index info
        info = client.info()
        return info is not None

    except Exception as e:
        logger.error(f"Vector health check failed: {e}")
        return False


def reset_vector_client():
    """
    Reset the Vector client singleton.
    Useful for testing or reconnection.
    """
    global _vector_client
    _vector_client = None
    logger.info("Vector client reset")


class VectorWrapper:
    """
    Wrapper class providing async-compatible interface for Upstash Vector.

    Upstash Vector operations are HTTP-based and can be run directly
    in async context.
    """

    def __init__(self):
        self._client = get_vector_client()

    @property
    def enabled(self) -> bool:
        """Check if Vector is available."""
        return self._client is not None

    async def upsert(
        self,
        vectors: List[Dict[str, Any]],
        namespace: Optional[str] = None
    ) -> bool:
        """
        Upsert vectors into the index.

        Args:
            vectors: List of dicts with 'id', 'vector', and optional 'metadata'
            namespace: Optional namespace for multi-tenancy

        Returns:
            True if successful, False otherwise

        Example:
            await vector.upsert([
                {
                    "id": "conv_123_msg_456",
                    "vector": [0.1, 0.2, ...],  # 384 dimensions
                    "metadata": {
                        "client_id": "123",
                        "organization_id": "org_1",
                        "content": "How do I reset password?",
                        "timestamp": "2024-01-01T00:00:00Z"
                    }
                }
            ])
        """
        if not self.enabled:
            logger.warning("Vector upsert skipped - client not available")
            return False

        try:
            if namespace:
                self._client.upsert(vectors=vectors, namespace=namespace)
            else:
                self._client.upsert(vectors=vectors)

            logger.debug(f"Upserted {len(vectors)} vectors")
            return True

        except Exception as e:
            logger.error(f"Vector upsert error: {e}")
            return False

    async def query(
        self,
        vector: List[float],
        top_k: int = 5,
        filter: Optional[str] = None,
        include_vectors: bool = False,
        include_metadata: bool = True,
        namespace: Optional[str] = None
    ) -> List[VectorSearchResult]:
        """
        Query the vector index for similar vectors.

        Args:
            vector: Query vector (must match index dimensions)
            top_k: Number of results to return
            filter: Metadata filter (e.g., "client_id = '123'")
            include_vectors: Whether to return vectors in results
            include_metadata: Whether to return metadata
            namespace: Optional namespace

        Returns:
            List of VectorSearchResult objects

        Example:
            results = await vector.query(
                vector=query_embedding,
                top_k=5,
                filter="client_id = '123' AND organization_id = 'org_1'"
            )
        """
        if not self.enabled:
            logger.warning("Vector query skipped - client not available")
            return []

        try:
            query_kwargs = {
                "vector": vector,
                "top_k": top_k,
                "include_vectors": include_vectors,
                "include_metadata": include_metadata
            }

            if filter:
                query_kwargs["filter"] = filter

            if namespace:
                query_kwargs["namespace"] = namespace

            results = self._client.query(**query_kwargs)

            # Convert to VectorSearchResult objects
            search_results = []
            for result in results:
                search_results.append(VectorSearchResult(
                    id=result.id,
                    score=result.score,
                    metadata=result.metadata if include_metadata else {},
                    vector=result.vector if include_vectors else None
                ))

            logger.debug(f"Vector query returned {len(search_results)} results")
            return search_results

        except Exception as e:
            logger.error(f"Vector query error: {e}")
            return []

    async def delete(
        self,
        ids: List[str],
        namespace: Optional[str] = None
    ) -> bool:
        """
        Delete vectors by ID.

        Args:
            ids: List of vector IDs to delete
            namespace: Optional namespace

        Returns:
            True if successful
        """
        if not self.enabled:
            return False

        try:
            if namespace:
                self._client.delete(ids=ids, namespace=namespace)
            else:
                self._client.delete(ids=ids)

            logger.debug(f"Deleted {len(ids)} vectors")
            return True

        except Exception as e:
            logger.error(f"Vector delete error: {e}")
            return False

    async def fetch(
        self,
        ids: List[str],
        include_vectors: bool = False,
        include_metadata: bool = True,
        namespace: Optional[str] = None
    ) -> List[VectorSearchResult]:
        """
        Fetch vectors by ID.

        Args:
            ids: List of vector IDs to fetch
            include_vectors: Whether to return vectors
            include_metadata: Whether to return metadata
            namespace: Optional namespace

        Returns:
            List of VectorSearchResult objects
        """
        if not self.enabled:
            return []

        try:
            fetch_kwargs = {
                "ids": ids,
                "include_vectors": include_vectors,
                "include_metadata": include_metadata
            }

            if namespace:
                fetch_kwargs["namespace"] = namespace

            results = self._client.fetch(**fetch_kwargs)

            # Convert to VectorSearchResult objects
            search_results = []
            for result in results:
                search_results.append(VectorSearchResult(
                    id=result.id,
                    score=1.0,  # Fetch doesn't return scores
                    metadata=result.metadata if include_metadata else {},
                    vector=result.vector if include_vectors else None
                ))

            return search_results

        except Exception as e:
            logger.error(f"Vector fetch error: {e}")
            return []

    async def info(self) -> Optional[Dict[str, Any]]:
        """
        Get index information.

        Returns:
            Dict with index stats or None
        """
        if not self.enabled:
            return None

        try:
            info = self._client.info()
            return {
                "vector_count": info.vector_count,
                "pending_vector_count": info.pending_vector_count,
                "index_size": info.index_size,
                "dimension": info.dimension,
                "similarity_function": info.similarity_function
            }
        except Exception as e:
            logger.error(f"Vector info error: {e}")
            return None

    async def reset(self, namespace: Optional[str] = None) -> bool:
        """
        Reset (clear) the entire index or namespace.

        WARNING: This deletes all vectors!

        Args:
            namespace: Optional namespace to reset (if None, resets entire index)

        Returns:
            True if successful
        """
        if not self.enabled:
            return False

        try:
            if namespace:
                self._client.reset(namespace=namespace)
            else:
                self._client.reset()

            logger.warning(f"Vector index reset: {'namespace=' + namespace if namespace else 'entire index'}")
            return True

        except Exception as e:
            logger.error(f"Vector reset error: {e}")
            return False


# Create a singleton wrapper instance
_vector_wrapper: Optional[VectorWrapper] = None


def get_vector_wrapper() -> VectorWrapper:
    """Get the Vector wrapper singleton."""
    global _vector_wrapper
    if _vector_wrapper is None:
        _vector_wrapper = VectorWrapper()
    return _vector_wrapper
