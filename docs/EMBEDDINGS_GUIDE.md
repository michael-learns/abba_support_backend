# ABBA Support Portal - Embeddings & Knowledge Base Guide

## What Was Fixed

### The Problem
The AI was responding with "I wasn't able to find specific documentation" because:
1. Documents were chunked as one large block (2,143 characters)
2. Vector similarity scores were too low (0.295)
3. Default threshold (0.5) filtered out relevant results

### The Solution ✅
Implemented **section-based chunking** for markdown files:
- Splits by markdown headers (`##`, `###`)
- Creates focused chunks per section
- **Result:** 85 precise chunks vs 7 large chunks
- **Similarity improved:** 0.701 vs 0.295 (136% improvement!)

---

## Quick Stats

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Total chunks | 7 | 85 | 1,114% |
| getting_started.md chunks | 1 | 8 | 700% |
| Query similarity score | 0.295 | 0.701 | 136% |
| Search success | ❌ Filtered out | ✅ Found | Working! |

---

## Adding New Documentation (Easy Way!)

### 1. Add Your Documentation Files

Place markdown or text files in a docs directory:
```bash
docs/
  product/          # Product guides (already configured)
  tutorials/        # Add tutorials here
  troubleshooting/  # Add troubleshooting guides
  api/             # API documentation
```

### 2. Update Configuration

Edit `docs/ingestion_config.yaml`:

```yaml
sources:
  # Product Documentation (already configured)
  - path: "../docs/product"
    type: "product_doc"
    category: "product"
    description: "Main product documentation and guides"

  # Add new sources here:
  - path: "../docs/tutorials"
    type: "tutorial"
    category: "learning"
    description: "Step-by-step tutorials"

  - path: "../docs/api"
    type: "api_doc"
    category: "technical"
    description: "API reference documentation"
```

### 3. Re-ingest All Documentation

```bash
cd backend
python scripts/ingest_docs.py --config ../docs/ingestion_config.yaml --clear-existing
```

**That's it!** The AI will now answer questions about your new documentation.

---

## How It Works

### Section-Based Chunking

**Before (word-based chunking):**
```
[Entire document with mixed topics: Account Setup + Dashboard + Creating Clients + Best Practices]
→ Low semantic match for specific questions
```

**After (section-based chunking):**
```
[Chunk 1: ## Account Setup]
[Chunk 2: ## Dashboard Overview]
[Chunk 3: ## Creating Your First Client]  ← Perfect match!
[Chunk 4: ## Starting a Conversation]
[Chunk 5: ## Best Practices]
```

### Smart Chunking Algorithm

1. **Detects markdown structure** - Splits by `##` and `###` headers
2. **Keeps sections together** - Preserves context within sections
3. **Handles large sections** - Splits oversized sections (>300 words) using word-based chunking
4. **Fallback for plain text** - Uses word-based chunking for non-markdown files

### Configuration Settings

```yaml
settings:
  chunk_size: 300    # Max words per chunk (optimized for semantic search)
  overlap: 30        # Word overlap between chunks (for context preservation)
  batch_size: 50     # Documents per batch for API efficiency
```

---

## Managing Documentation Over Time

### Updating Existing Documents

When you update a markdown file (e.g., add a new FAQ):

```bash
cd backend

# Option 1: Re-ingest everything (recommended)
python scripts/ingest_docs.py --config ../docs/ingestion_config.yaml --clear-existing

# Option 2: Update specific document type
python scripts/ingest_docs.py --docs-dir ../docs/product --type product_doc --clear-existing
```

### Adding a Single New File

```bash
cd backend
python scripts/ingest_docs.py --file ../docs/new_guide.md --type product_doc
```

### Testing Search Quality

```bash
cd backend
python -c "
import sys
sys.path.insert(0, 'app')
from utils.supabase import get_supabase
from utils.embeddings import get_embedding_service
import asyncio

async def test():
    supabase = get_supabase()
    embedding_service = get_embedding_service()

    # Test your question here
    results = await embedding_service.search_product_docs(
        supabase=supabase,
        query='YOUR QUESTION HERE',
        match_threshold=0.5,
        match_count=3
    )

    for i, r in enumerate(results, 1):
        print(f'{i}. [{r[\"similarity\"]:.3f}] {r[\"metadata\"][\"source\"]}: {r[\"content\"][:100]}')

asyncio.run(test())
"
```

---

## Advanced Configuration

### Document Types

Use different types to organize knowledge:
- `product_doc` - Product documentation and guides
- `faq` - Frequently asked questions
- `tutorial` - Step-by-step tutorials
- `api_doc` - API reference
- `troubleshooting` - Troubleshooting guides
- `release_notes` - Version updates and changes

### Categories

Add categories for filtering:
```yaml
- path: "../docs/product"
  type: "product_doc"
  category: "product"      # Used for filtering searches

- path: "../docs/security"
  type: "product_doc"
  category: "security"     # Different category, same type
```

### Custom Chunk Sizes

Adjust chunking based on content:
```yaml
settings:
  chunk_size: 200   # Smaller chunks = more precise, more chunks
  chunk_size: 500   # Larger chunks = more context, fewer chunks
```

**Recommendation:** Keep `chunk_size: 300` for balanced precision and context.

---

## Monitoring & Maintenance

### Check Current Embeddings

```bash
cd backend
python -c "
import sys
sys.path.insert(0, 'app')
from utils.supabase import get_supabase

supabase = get_supabase()
result = supabase.table('embeddings').select('id,metadata').execute()

sources = {}
for row in result.data:
    source = row['metadata'].get('source', 'unknown')
    sources[source] = sources.get(source, 0) + 1

print(f'Total embeddings: {len(result.data)}')
print('\nBy source:')
for source, count in sorted(sources.items()):
    print(f'  {source}: {count} chunks')
"
```

### Clear All Embeddings

```bash
cd backend
python -c "
import sys
sys.path.insert(0, 'app')
from utils.supabase import get_supabase

supabase = get_supabase()
supabase.table('embeddings').delete().neq('id', '00000000-0000-0000-0000-000000000000').execute()
print('All embeddings cleared')
"
```

---

## Best Practices

### Documentation Writing
1. **Use clear markdown headers** (`##`, `###`) for sections
2. **Keep sections focused** - One topic per section
3. **Write descriptive headers** - Headers are indexed with content
4. **Include keywords** - Think about what users will search for

### Example:
```markdown
## How to Create a New Client

To add a new client to the system:

1. Navigate to the "Clients" section
2. Click "Add New Client"
3. Enter client information (name, email, company)
4. Click "Save"
```

### Ingestion Workflow
1. **Add/update documentation files**
2. **Update `ingestion_config.yaml`** if adding new source directories
3. **Run ingestion** with `--clear-existing` for cleanest results
4. **Test search** with common user questions
5. **Monitor AI responses** in production

### Performance Tips
- Re-ingest weekly or when docs change significantly
- Use `--clear-existing` to avoid duplicate/stale embeddings
- Test search quality after ingestion with representative queries
- Monitor similarity scores (>0.5 is good, >0.7 is excellent)

---

## Troubleshooting

### "No results found" even after ingestion
- Check if files were actually processed (look for "Split into X chunks" in logs)
- Verify path in `ingestion_config.yaml` is correct
- Test with very generic queries first ("getting started", "features")

### Low similarity scores (<0.4)
- Check if question matches documentation content
- Consider adding more relevant documentation
- Question might be too vague or too specific

### AI still says "I don't have that information"
- Verify embeddings exist: Check database with monitoring script above
- Check threshold: Default is 0.5, might need lower for some content
- Verify system prompt: AI should be instructed to use `search_product_docs` tool

### Ingestion fails with "Directory not found"
- Paths in config are relative to where script is run (backend/)
- Use `../docs/product` not `docs/product` when running from backend/

---

## What's Next?

As you scale up documentation:

1. **Add more doc types**: Tutorials, API docs, release notes
2. **Implement versioning**: Store doc version in metadata
3. **Add reranking**: Use a reranking model to improve top results
4. **Track usage**: Monitor which docs are most searched
5. **Auto-update**: Set up CI/CD to re-ingest on doc changes

The foundation is solid - just add your docs and go! 🚀
