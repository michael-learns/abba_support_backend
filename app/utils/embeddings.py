"""
Embedding utility using Sentence Transformers for semantic search.

Uses the all-MiniLM-L6-v2 model which:
- Generates 384-dimensional vectors
- Is fast and lightweight (~100MB)
- Works well for semantic search tasks
- Runs locally with no API costs

Memory Optimization:
- Lazy loading: Model loaded only when first embedding is generated
- Shared instance: Single model instance per worker process
- Thread-safe: Locks prevent multiple simultaneous loads
"""

from typing import List, Dict, Any, Optional
from sentence_transformers import SentenceTransformer
import numpy as np
from supabase import Client
import logging
import threading
from functools import lru_cache

logger = logging.getLogger(__name__)

# Global model instance and lock for thread-safe lazy loading
_model_instance = None
_model_lock = threading.Lock()


@lru_cache(maxsize=1)
def _get_shared_model() -> SentenceTransformer:
    """
    Get or create the shared embedding model instance.

    This function is cached and thread-safe. The model is loaded only once
    per worker process, reducing memory usage from ~384MB per instance to
    ~384MB total per worker.

    Returns:
        Shared SentenceTransformer model instance
    """
    global _model_instance

    if _model_instance is None:
        with _model_lock:
            # Double-check pattern for thread safety
            if _model_instance is None:
                logger.info("Loading Sentence Transformer model (shared instance)...")
                _model_instance = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')
                logger.info("Sentence Transformer model loaded: all-MiniLM-L6-v2 (384 dimensions, ~100MB)")

    return _model_instance


class EmbeddingService:
    """
    Service for generating and managing document embeddings.

    Uses lazy loading to reduce memory footprint. The model is loaded
    only when the first embedding is requested, and shared across all
    instances within the same worker process.
    """

    def __init__(self):
        """Initialize the service with lazy model loading."""
        # Model will be loaded on first use via _get_shared_model()
        self._model = None
        logger.debug("EmbeddingService initialized (model will load on first use)")

    @property
    def model(self) -> SentenceTransformer:
        """
        Lazy-loaded model property.

        Returns the shared model instance, loading it on first access.
        """
        if self._model is None:
            self._model = _get_shared_model()
        return self._model

    def generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding vector for a single text.

        Args:
            text: Text to embed

        Returns:
            384-dimensional embedding vector as list of floats
        """
        # Normalize whitespace and remove extra spaces
        text = " ".join(text.split())

        # Generate embedding
        embedding = self.model.encode(text, normalize_embeddings=True)

        # Convert numpy array to list for JSON serialization
        return embedding.tolist()

    def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts efficiently.

        Args:
            texts: List of texts to embed

        Returns:
            List of 384-dimensional embedding vectors
        """
        # Normalize whitespace for all texts
        normalized_texts = [" ".join(text.split()) for text in texts]

        # Batch encoding is more efficient than encoding one by one
        embeddings = self.model.encode(
            normalized_texts,
            normalize_embeddings=True,
            batch_size=32,
            show_progress_bar=len(texts) > 10
        )

        # Convert numpy arrays to lists
        return [emb.tolist() for emb in embeddings]

    async def store_embedding(
        self,
        supabase: Client,
        content: str,
        metadata: Dict[str, Any],
        embedding: Optional[List[float]] = None
    ) -> Dict[str, Any]:
        """
        Store a document embedding in the database.

        Args:
            supabase: Supabase client
            content: The text content
            metadata: Metadata dict (type, client_id, source, etc.)
            embedding: Pre-computed embedding (will generate if not provided)

        Returns:
            The inserted database record
        """
        # Generate embedding if not provided
        if embedding is None:
            embedding = self.generate_embedding(content)

        # Insert into database
        result = supabase.table('embeddings').insert({
            'content': content,
            'embedding': embedding,
            'metadata': metadata
        }).execute()

        logger.info(f"Stored embedding: {metadata.get('type', 'unknown')} - {content[:50]}...")
        return result.data[0] if result.data else None

    async def store_embeddings_batch(
        self,
        supabase: Client,
        documents: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Store multiple document embeddings efficiently.

        Args:
            supabase: Supabase client
            documents: List of dicts with keys: content, metadata

        Returns:
            List of inserted database records
        """
        # Generate all embeddings in batch
        texts = [doc['content'] for doc in documents]
        embeddings = self.generate_embeddings_batch(texts)

        # Prepare records for insertion
        records = [
            {
                'content': doc['content'],
                'embedding': embedding,
                'metadata': doc['metadata']
            }
            for doc, embedding in zip(documents, embeddings)
        ]

        # Batch insert
        result = supabase.table('embeddings').insert(records).execute()

        logger.info(f"Stored {len(records)} embeddings in batch")
        return result.data if result.data else []

    async def search_similar(
        self,
        supabase: Client,
        query: str,
        match_threshold: float = 0.5,
        match_count: int = 10,
        filter_metadata: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for documents similar to the query.

        Args:
            supabase: Supabase client
            query: Search query text
            match_threshold: Minimum similarity score (0-1)
            match_count: Maximum number of results
            filter_metadata: Optional metadata filter (e.g., {"type": "product_doc"})

        Returns:
            List of matching documents with similarity scores
        """
        # Generate query embedding
        query_embedding = self.generate_embedding(query)

        # Call the database function
        result = supabase.rpc(
            'match_documents',
            {
                'query_embedding': query_embedding,
                'match_threshold': match_threshold,
                'match_count': match_count,
                'filter_metadata': filter_metadata
            }
        ).execute()

        return result.data if result.data else []

    async def search_product_docs(
        self,
        supabase: Client,
        query: str,
        match_threshold: float = 0.5,
        match_count: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search product documentation specifically.

        Args:
            supabase: Supabase client
            query: Search query text
            match_threshold: Minimum similarity score (0-1)
            match_count: Maximum number of results

        Returns:
            List of matching product docs with similarity scores
        """
        query_embedding = self.generate_embedding(query)

        result = supabase.rpc(
            'match_product_docs',
            {
                'query_embedding': query_embedding,
                'match_threshold': match_threshold,
                'match_count': match_count
            }
        ).execute()

        return result.data if result.data else []

    async def search_client_history(
        self,
        supabase: Client,
        query: str,
        client_id: str,
        match_threshold: float = 0.5,
        match_count: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search client-specific conversation history.

        Args:
            supabase: Supabase client
            query: Search query text
            client_id: Client UUID to filter by
            match_threshold: Minimum similarity score (0-1)
            match_count: Maximum number of results

        Returns:
            List of matching client history with similarity scores
        """
        query_embedding = self.generate_embedding(query)

        result = supabase.rpc(
            'match_client_history',
            {
                'query_embedding': query_embedding,
                'client_id': client_id,
                'match_threshold': match_threshold,
                'match_count': match_count
            }
        ).execute()

        return result.data if result.data else []


# Global instance (loaded once at startup)
_embedding_service: Optional[EmbeddingService] = None


def get_embedding_service() -> EmbeddingService:
    """Get or create the global embedding service instance."""
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = EmbeddingService()
    return _embedding_service
