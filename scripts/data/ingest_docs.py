"""
Document ingestion script for indexing product documentation into the vector database.

Usage:
    python scripts/ingest_docs.py --docs-dir ./docs/product --type product_doc
    python scripts/ingest_docs.py --file ./docs/faq.txt --type faq
"""

import asyncio
import argparse
import sys
from pathlib import Path
from typing import List, Dict, Any
import logging
import yaml

# Add parent directory to path to import app modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.utils.embeddings import get_embedding_service
from app.utils.supabase import get_supabase
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def chunk_text_by_words(text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
    """
    Split text into overlapping chunks by word count (fallback method).

    Args:
        text: Text to split
        chunk_size: Maximum words per chunk
        overlap: Number of words to overlap between chunks

    Returns:
        List of text chunks
    """
    words = text.split()
    chunks = []

    if len(words) <= chunk_size:
        return [text]

    for i in range(0, len(words), chunk_size - overlap):
        chunk_words = words[i:i + chunk_size]
        chunk = ' '.join(chunk_words)
        chunks.append(chunk)

        # Stop if this was the last chunk
        if i + chunk_size >= len(words):
            break

    return chunks


def chunk_markdown_by_sections(text: str, max_chunk_size: int = 300) -> List[str]:
    """
    Split markdown text by sections (headers) for better semantic chunking.

    This approach keeps related content together by respecting markdown structure.
    Sections that are too large are split using word-based chunking.

    Args:
        text: Markdown text to split
        max_chunk_size: Maximum words per chunk

    Returns:
        List of text chunks with preserved section context
    """
    import re

    # Split by markdown headers (##, ###, etc.)
    # Pattern matches lines starting with ## or ### (not just #)
    header_pattern = r'^(#{2,})\s+(.+)$'

    lines = text.split('\n')
    chunks = []
    current_section = []
    current_header = ""

    for line in lines:
        match = re.match(header_pattern, line, re.MULTILINE)

        if match:
            # Save previous section if it exists
            if current_section:
                section_text = '\n'.join(current_section).strip()
                if section_text:
                    # Check if section is too large
                    word_count = len(section_text.split())
                    if word_count > max_chunk_size:
                        # Split large section using word-based chunking
                        section_chunks = chunk_text_by_words(section_text, max_chunk_size, overlap=30)
                        chunks.extend(section_chunks)
                    else:
                        chunks.append(section_text)

            # Start new section with header
            current_header = line
            current_section = [current_header]
        else:
            current_section.append(line)

    # Don't forget the last section
    if current_section:
        section_text = '\n'.join(current_section).strip()
        if section_text:
            word_count = len(section_text.split())
            if word_count > max_chunk_size:
                section_chunks = chunk_text_by_words(section_text, max_chunk_size, overlap=30)
                chunks.extend(section_chunks)
            else:
                chunks.append(section_text)

    return chunks if chunks else [text]


def chunk_text(text: str, chunk_size: int = 300, overlap: int = 50, use_sections: bool = True) -> List[str]:
    """
    Smart text chunking that uses section-based splitting for markdown files.

    Args:
        text: Text to split
        chunk_size: Maximum words per chunk
        overlap: Number of words to overlap (used for fallback only)
        use_sections: Whether to use section-based chunking for markdown

    Returns:
        List of text chunks
    """
    # Check if this looks like markdown (has headers)
    if use_sections and ('##' in text or '###' in text):
        return chunk_markdown_by_sections(text, max_chunk_size=chunk_size)
    else:
        # Fallback to word-based chunking for plain text
        return chunk_text_by_words(text, chunk_size, overlap)


def read_file(file_path: Path) -> str:
    """
    Read content from a file.

    Args:
        file_path: Path to the file

    Returns:
        File content as string
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        logger.error(f"Error reading file {file_path}: {e}")
        return ""


def prepare_documents(
    file_paths: List[Path],
    doc_type: str,
    chunk_size: int = 500,
    overlap: int = 50,
    category: str = None
) -> List[Dict[str, Any]]:
    """
    Prepare documents for embedding from file paths.

    Args:
        file_paths: List of file paths to process
        doc_type: Type of document (e.g., "product_doc", "faq")
        chunk_size: Maximum words per chunk
        overlap: Number of words to overlap
        category: Optional category for the documents

    Returns:
        List of document dicts ready for embedding
    """
    documents = []

    for file_path in file_paths:
        logger.info(f"Processing file: {file_path}")

        # Read file content
        content = read_file(file_path)
        if not content:
            continue

        # Split into chunks
        chunks = chunk_text(content, chunk_size, overlap)
        logger.info(f"  Split into {len(chunks)} chunks")

        # Create document records for each chunk
        for i, chunk in enumerate(chunks):
            metadata = {
                'type': doc_type,
                'source': str(file_path.name),
                'chunk_index': i,
                'total_chunks': len(chunks)
            }

            if category:
                metadata['category'] = category

            documents.append({
                'content': chunk,
                'metadata': metadata
            })

    return documents


async def ingest_documents(
    docs_dir: Path = None,
    file_path: Path = None,
    doc_type: str = 'product_doc',
    category: str = None,
    chunk_size: int = 500,
    overlap: int = 50,
    clear_existing: bool = False
):
    """
    Ingest documents into the vector database.

    Args:
        docs_dir: Directory containing documents to ingest
        file_path: Single file to ingest
        doc_type: Type of document (product_doc, faq, etc.)
        category: Optional category
        chunk_size: Maximum words per chunk
        overlap: Number of words to overlap
        clear_existing: Whether to clear existing embeddings of this type first
    """
    # Initialize services
    supabase = get_supabase()
    embedding_service = get_embedding_service()

    # Collect file paths
    file_paths = []
    if docs_dir:
        docs_dir = Path(docs_dir)
        if not docs_dir.exists():
            logger.error(f"Directory not found: {docs_dir}")
            return

        # Find all .txt and .md files
        file_paths.extend(docs_dir.glob('*.txt'))
        file_paths.extend(docs_dir.glob('*.md'))
        logger.info(f"Found {len(file_paths)} files in {docs_dir}")

    elif file_path:
        file_path = Path(file_path)
        if not file_path.exists():
            logger.error(f"File not found: {file_path}")
            return
        file_paths.append(file_path)

    else:
        logger.error("Must provide either --docs-dir or --file")
        return

    if not file_paths:
        logger.warning("No files found to process")
        return

    # Clear existing embeddings if requested
    if clear_existing:
        logger.info(f"Clearing existing embeddings of type: {doc_type}")
        try:
            supabase.table('embeddings').delete().eq(
                'metadata->>type', doc_type
            ).execute()
            logger.info("Existing embeddings cleared")
        except Exception as e:
            logger.error(f"Error clearing embeddings: {e}")

    # Prepare documents
    logger.info("Preparing documents for embedding...")
    documents = prepare_documents(
        file_paths,
        doc_type,
        chunk_size,
        overlap,
        category
    )

    if not documents:
        logger.warning("No documents prepared")
        return

    logger.info(f"Prepared {len(documents)} document chunks")

    # Store embeddings in batches
    batch_size = 50
    total_batches = (len(documents) + batch_size - 1) // batch_size

    for i in range(0, len(documents), batch_size):
        batch = documents[i:i + batch_size]
        batch_num = (i // batch_size) + 1

        logger.info(f"Processing batch {batch_num}/{total_batches} ({len(batch)} documents)...")

        try:
            await embedding_service.store_embeddings_batch(supabase, batch)
            logger.info(f"  Batch {batch_num} stored successfully")
        except Exception as e:
            logger.error(f"  Error storing batch {batch_num}: {e}")
            continue

    logger.info(f"✅ Ingestion complete! Indexed {len(documents)} document chunks")


async def ingest_from_config(config_path: Path):
    """
    Ingest documents based on a YAML configuration file.

    Args:
        config_path: Path to YAML config file
    """
    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
    except Exception as e:
        logger.error(f"Error loading config file: {e}")
        return

    settings = config.get('settings', {})
    chunk_size = settings.get('chunk_size', 300)
    overlap = settings.get('overlap', 30)

    sources = config.get('sources', [])
    if not sources:
        logger.warning("No sources defined in config file")
        return

    logger.info(f"📋 Loaded config with {len(sources)} document sources")
    logger.info(f"Settings: chunk_size={chunk_size}, overlap={overlap}")

    # Process each source
    for i, source in enumerate(sources, 1):
        path = source.get('path')
        doc_type = source.get('type', 'product_doc')
        category = source.get('category')
        description = source.get('description', '')

        if not path:
            logger.warning(f"Source {i} missing 'path', skipping")
            continue

        logger.info(f"\n{'='*60}")
        logger.info(f"Processing source {i}/{len(sources)}: {path}")
        if description:
            logger.info(f"Description: {description}")
        logger.info(f"{'='*60}")

        # Ingest documents from this source
        await ingest_documents(
            docs_dir=path,
            doc_type=doc_type,
            category=category,
            chunk_size=chunk_size,
            overlap=overlap,
            clear_existing=False  # Only clear on first run if needed
        )

    logger.info(f"\n🎉 All {len(sources)} sources processed successfully!")


async def main():
    """Main entry point for the script."""
    parser = argparse.ArgumentParser(
        description='Ingest product documentation into vector database'
    )
    parser.add_argument(
        '--config',
        type=str,
        help='Path to YAML configuration file for bulk ingestion'
    )
    parser.add_argument(
        '--docs-dir',
        type=str,
        help='Directory containing documentation files (alternative to --config)'
    )
    parser.add_argument(
        '--file',
        type=str,
        help='Single file to ingest (alternative to --config)'
    )
    parser.add_argument(
        '--type',
        type=str,
        default='product_doc',
        choices=['product_doc', 'faq', 'tutorial', 'guide'],
        help='Type of documentation'
    )
    parser.add_argument(
        '--category',
        type=str,
        help='Optional category for the documents'
    )
    parser.add_argument(
        '--chunk-size',
        type=int,
        default=300,
        help='Maximum words per chunk (default: 300, optimized for section-based chunking)'
    )
    parser.add_argument(
        '--overlap',
        type=int,
        default=30,
        help='Number of words to overlap between chunks (default: 30)'
    )
    parser.add_argument(
        '--clear-existing',
        action='store_true',
        help='Clear existing embeddings of this type before ingesting'
    )

    args = parser.parse_args()

    # Use config file if provided
    if args.config:
        config_path = Path(args.config)
        if not config_path.exists():
            logger.error(f"Config file not found: {config_path}")
            return

        # Clear existing embeddings if requested
        if args.clear_existing:
            logger.info("Clearing ALL existing embeddings before config-based ingestion...")
            supabase = get_supabase()
            try:
                supabase.table('embeddings').delete().neq('id', '00000000-0000-0000-0000-000000000000').execute()
                logger.info("All embeddings cleared")
            except Exception as e:
                logger.error(f"Error clearing embeddings: {e}")

        await ingest_from_config(config_path)
    else:
        # Run single source ingestion
        await ingest_documents(
            docs_dir=args.docs_dir,
            file_path=args.file,
            doc_type=args.type,
            category=args.category,
            chunk_size=args.chunk_size,
            overlap=args.overlap,
            clear_existing=args.clear_existing
        )


if __name__ == '__main__':
    asyncio.run(main())
