# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

The **ABBA Support Portal Backend** is a FastAPI-based API powering an AI-driven customer support platform. It features multi-agent AI orchestration using Claude (Anthropic), semantic search with local embeddings, and Supabase (PostgreSQL + Auth + RLS) as the data layer.

## Tech Stack

- **Framework**: FastAPI with Uvicorn
- **Database**: Supabase (PostgreSQL with pgvector for embeddings)
- **AI Models**:
  - Claude Sonnet 4.5 (`claude-sonnet-4-5-20250929`) for main agent responses
  - Claude Haiku for intent classification
  - Gemini 2.0 Flash for orchestration (alternative to Claude Haiku)
- **Embeddings**: Sentence Transformers (`all-MiniLM-L6-v2`) - local, no API costs, 384 dimensions
- **Storage**: Cloudflare R2 (S3-compatible) for file uploads
- **Authentication**: Supabase Auth with JWT tokens

## Development Commands

### Setup and Running

```bash
# Activate virtual environment
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Copy and configure environment variables
cp .env.example .env
# Edit .env with your API keys and credentials

# Run development server (auto-reload enabled)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Alternative: run via Python
python -m app.main

# Alternative: run via shell script
./run_server.sh
```

### Testing

```bash
# Run all tests
pytest

# Run specific test file
pytest scripts/tests/test_mcp_tools.py

# Run with verbose output
pytest -v

# Run with output capture disabled (see print statements)
pytest -s

# Test scripts are in scripts/tests/
python scripts/tests/test_ai_chat.py
python scripts/tests/test_mcp_tools.py
python scripts/tests/test_multiagent.py
python scripts/tests/test_langgraph.py
```

### Code Formatting

```bash
# Format code
black app/
isort app/

# Format specific file
black app/routers/ai_v2.py
```

### Database and Data Scripts

```bash
# Data management scripts are in scripts/data/

# Ingest product documentation into vector database
python scripts/data/ingest_docs.py --docs-dir ./docs/product --type product_doc

# Backfill embeddings for existing data
python scripts/data/backfill_embeddings.py

# Backfill conversation summaries
python scripts/data/backfill_conversation_summaries.py

# Regenerate all summaries
python scripts/data/regenerate_summaries.py

# Verify summaries in database
python scripts/data/verify_summaries.py
```

### Migrations

```bash
# Migration scripts are in /supabase/migrations/ (project root)
# Apply via Supabase SQL Editor or psql

# Utility SQL scripts are in scripts/sql_utilities/
```

## Architecture

### Multi-Agent System

The backend uses a **multi-agent orchestration pattern**:

1. **Orchestrator** (`app/agents/orchestrator.py`):
   - Uses Claude Haiku for fast, cheap intent classification
   - Routes queries to specialized agents based on intent
   - Intent types: `PRODUCT_DOCS`, `USER_DATA`, `ANALYSIS`, `UNKNOWN`

2. **Product Agent** (`app/agents/product_agent.py`):
   - Handles product/feature questions
   - Uses Product KB MCP for documentation search
   - Uses Client KB MCP for personalized context from conversation history
   - Follows specific logic: check conversation history first for follow-ups, then search for new topics

3. **Data Agent** (`app/agents/data_agent.py` and `data_agent_langgraph.py`):
   - Retrieves client-specific data (issues, account info)
   - Uses Database Tools MCP
   - Two implementations: standard and LangGraph-based
   - CRITICAL: Always calls tools FIRST without preamble text

4. **Analysis Agent** (`app/agents/analysis_agent.py`):
   - Analyzes patterns and trends in client data
   - Uses Client KB MCP for historical analysis

### MCP (Model Context Protocol) Servers

Located in `app/mcp/`, these provide structured tool access for AI agents:

1. **Product KB MCP** (`product_kb.py`):
   - `search_product_docs()`: Vector search over product documentation
   - `get_faqs()`: Retrieve FAQs with category filtering
   - **Access**: All users (public)

2. **Client KB MCP** (`client_kb.py`):
   - `search_client_history()`: Search client's conversation history
   - `analyze_client_patterns()`: Analyze conversation patterns
   - **Access**: Agents/admins only

3. **Database Tools MCP** (`db_tools.py`):
   - `get_client_info()`: Get client details
   - `get_client_issues()`: Get client's issues/tickets
   - **Access**: Agents/admins only

**Role-Based Access**: Each MCP server has `get_tools(user_role)` method that returns only tools available to that role.

### API Routes (`app/routers/`)

- **auth.py**: Authentication (signup, login, logout, token refresh)
- **ai_v2.py**: Main AI chat endpoint with multi-agent orchestration and message persistence (ACTIVE)
- **ai.py**: Legacy AI chat endpoint (DEPRECATED)
- **conversations.py**: Conversation CRUD operations, auto-summarization
- **messages.py**: Message operations within conversations
- **clients.py**: Client management
- **issues.py**: Issue/ticket management
- **faqs.py**: FAQ management
- **upload.py**: File upload to Cloudflare R2

### Core Utilities (`app/utils/`)

- **supabase.py**: Supabase client singleton, user utilities
- **auth.py**: JWT token verification, authentication middleware
- **embeddings.py**: Sentence Transformers wrapper for local embeddings
- **anthropic.py**: Anthropic client wrapper and utilities
- **conversation_summarizer.py**: Auto-summarization of conversations using Claude
- **r2.py**: Cloudflare R2 file upload utilities

### Services (`app/services/`)

- **conversation_embedding.py**: Service for generating and storing conversation embeddings

### Configuration

- **app/config.py**: Settings class using pydantic-settings
- **.env**: Environment variables (not checked in)
- **.env.example**: Template for environment variables

## Key Design Patterns

### 1. Client ID Auto-Injection

Client IDs are automatically injected into MCP tool calls. Agents should **NEVER** ask users for their client_id or include it in tool parameters. The system extracts `client_id` from the authenticated user context.

### 2. Conversation History Context

The Product Agent follows a specific pattern:
- **For follow-up questions**: Answer from recent conversation context WITHOUT searching
- **For new topics**: Search client history first (personalization), then product docs (general)
- **Key indicators**: "how again?", "paano ulit?" (Tagalog) = follow-up, don't search

### 3. Tool Calling Behavior (Data Agent)

Data Agent must **call tools FIRST** without conversational preamble:
- ❌ "I'll check your issues..." then call tool
- ✅ Call `get_client_issues()` immediately, then respond with results

### 4. Auto-Summarization

Conversations are automatically summarized when they exceed 15 messages. Summaries are stored in the `conversations` table (`summary` column) and used to provide context for future queries.

### 5. Embedding Strategy

- **Model**: Sentence Transformers `all-MiniLM-L6-v2` (384 dimensions)
- **Storage**: PostgreSQL with pgvector extension
- **Tables**:
  - `product_docs_embeddings`: Product documentation chunks
  - `conversation_embeddings`: Conversation message embeddings
- **Search**: Cosine similarity via pgvector's `<=>` operator

### 6. Message Persistence

All AI chat messages are saved to the database (`messages` table) with:
- `sender_type`: 'user' | 'agent' | 'ai'
- `conversation_id`: Links to parent conversation
- Proper RLS (Row Level Security) policies for data isolation

## Database Schema (Key Tables)

**users**
- Primary key: `id` (UUID)
- `auth_user_id`: Links to Supabase Auth
- `organization_id`: Multi-tenancy
- `role`: 'client' | 'agent' | 'admin'
- `client_id`: For client users (references clients.id)

**clients**
- Client records (customers of the organization)
- Linked to users via `client_id`

**conversations**
- `id`, `organization_id`, `client_id`, `agent_id`
- `status`: 'active' | 'resolved' | 'closed'
- `summary`: Auto-generated summary (nullable)
- `title`: Auto-generated title

**messages**
- `id`, `conversation_id`, `sender_id`, `sender_type`
- `content`: Message text
- `created_at`, `updated_at`

**issues**
- Support tickets/issues
- `status`: 'open' | 'in_progress' | 'resolved' | 'closed'
- `priority`: 'low' | 'medium' | 'high' | 'urgent'

**faqs**
- FAQ entries with category filtering
- `target_audience`: 'general' | 'client_specific'
- `organization_id`: For client-specific FAQs

**product_docs_embeddings**
- `id`, `content`, `embedding` (vector(384))
- `metadata`: JSONB for source info
- `doc_type`: 'product_doc' | 'user_guide' | etc.

**conversation_embeddings**
- `id`, `conversation_id`, `content`, `embedding` (vector(384))
- For semantic search over conversation history

## Environment Variables

Required variables (see `.env.example`):

- `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `SUPABASE_ANON_KEY`
- `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`
- `OPENAI_API_KEY` (legacy, may not be used)
- `GOOGLE_API_KEY`, `GEMINI_MODEL` (for orchestrator alternative)
- `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`
- `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_EXPIRATION_MINUTES`
- `FRONTEND_URL` (for CORS)

## Deployment

**Railway/Heroku**: Uses `Procfile`:
```
web: uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Set environment variables in the Railway/Heroku dashboard.

## Important Notes for Development

### When working with AI agents:

1. **Never break the tool-first pattern**: Data Agent must call tools immediately, no preamble
2. **Respect conversation context**: Product Agent should read recent messages for follow-ups
3. **Client ID is sacred**: Never ask for it, it's auto-injected
4. **Embeddings are local**: No API calls, fast and free
5. **RLS is enabled**: Always filter by `organization_id` in queries

### When modifying MCP servers:

1. Update both the server file and `app/mcp/README.md`
2. Test with `scripts/test_mcp_tools.py`
3. Ensure role-based access control is enforced
4. Update agent system prompts if tool signatures change

### When adding new routes:

1. Register in `app/main.py` with appropriate prefix and tags
2. Use `get_current_user` dependency for authentication
3. Filter all queries by user's `organization_id` for multi-tenancy
4. Return proper HTTP status codes and error messages

### When working with embeddings:

1. Use `EmbeddingService` from `app/utils/embeddings.py`
2. Embeddings are 384 dimensions (match pgvector column definition)
3. Use `match_threshold` parameter for similarity filtering (0.3-0.5 typical range)
4. Batch operations when possible for performance

## API Documentation

When server is running:
- Swagger UI: http://localhost:8000/api/docs
- ReDoc: http://localhost:8000/api/redoc
- OpenAPI JSON: http://localhost:8000/api/openapi.json

## Scripts Directory

Organized into subfolders:

```
scripts/
├── tests/           # Test scripts
│   ├── test_ai_chat.py
│   ├── test_mcp_tools.py
│   ├── test_multiagent.py
│   ├── test_langgraph.py
│   └── ...
├── data/            # Data management scripts
│   ├── ingest_docs.py
│   ├── backfill_embeddings.py
│   ├── backfill_conversation_summaries.py
│   └── verify_summaries.py
└── sql_utilities/   # Ad-hoc SQL scripts and utilities
    ├── clear_summaries.sql
    ├── fix_organization.sql
    ├── verify_migration.sql
    └── apply_migration_fix.py
```

**Note**: Database migrations are in `/supabase/migrations/` at the project root.

Run scripts from project root: `python scripts/tests/script_name.py`

## Scalability Configuration

The backend is optimized to handle **50-100+ concurrent connections** with the following configuration:

### Infrastructure Scaling (Railway)

**Current Configuration:**
- **Replicas**: 3 (horizontal scaling)
- **Workers per replica**: 8 Gunicorn workers with Uvicorn
- **Total capacity**: 3 replicas × 8 workers × ~15 connections = **~360 concurrent connections**

**Resource Requirements:**
- **Memory**: 2GB RAM per replica (for embedding models)
- **CPU**: 2 vCPUs per replica
- **Total**: 6GB RAM, 6 vCPUs across all replicas

Configuration in `railway.toml`:
```toml
[deploy]
numReplicas = 3
healthcheckTimeout = 5
healthcheckInterval = 10
```

### Database Connection Pooling

**Supabase PgBouncer Integration:**
- **Transaction pooling**: For API calls (supports 1000+ concurrent connections)
- **Session pooling**: For migrations and long-running operations

**Environment Variables** (required for high concurrency):
```bash
# Transaction pooling (primary - for all API calls)
SUPABASE_POOLER_URL=postgresql://postgres.[project-ref].pooler.supabase.com:6543/postgres?pgbouncer=true

# Session pooling (for migrations/DDL)
SUPABASE_DIRECT_URL=postgresql://postgres.[project-ref].supabase.co:5432/postgres
```

**How it works:**
- `app/utils/supabase.py` automatically uses pooled connections for API calls
- Falls back to direct connection if pooler URL not configured
- Separate clients for transaction vs session modes

**Get connection strings:**
1. Go to Supabase Dashboard → Project Settings → Database
2. Connection Pooling tab → Copy connection strings for both modes

### Worker Configuration

**Procfile** (production deployment):
```bash
gunicorn app.main:app \
  -w ${WORKERS:-8} \                    # 8 workers per replica
  -k uvicorn.workers.UvicornWorker \     # Async ASGI workers
  --timeout 300 \                        # 5 minute timeout for AI processing
  --worker-tmp-dir /dev/shm \            # Use shared memory for better performance
  --graceful-timeout 30 \                # Graceful shutdown
  --keep-alive 5 \                       # Connection reuse
  --worker-connections 1000              # Max connections per worker
```

**Worker Calculation:**
```
Workers = (2 × CPU cores) + 1

For 2 CPUs: (2 × 2) + 1 = 5 workers (recommended)
For 4 CPUs: (2 × 4) + 1 = 9 workers (maximum)
```

Set via environment variable: `WORKERS=8`

### Memory Optimization

**Embedding Model Lazy Loading:**
- Model loaded only once per worker process (not per request)
- Shared instance pattern in `app/utils/embeddings.py`
- Reduces memory from ~3GB (8 instances) to ~768MB (2 instances with --preload)

**Implementation:**
```python
# Lazy loading with thread-safe singleton
@lru_cache(maxsize=1)
def _get_shared_model() -> SentenceTransformer:
    # Model loaded on first use, shared across all requests in worker
    pass
```

### Rate Limiting

**Redis-based Rate Limiting** (via Upstash):
- **Per-user limit**: 30 requests/minute (configurable via `RATE_LIMIT_REQUESTS_PER_MINUTE`)
- **Global limit**: 200 requests/minute (protects overall capacity)
- **Graceful degradation**: Allows requests if Redis unavailable

**Middleware:** `app/middleware/rate_limit.py`
- Registered in `app/main.py`
- Returns 429 (user limit) or 503 (global limit) when exceeded

**Configuration:**
```bash
RATE_LIMIT_REQUESTS_PER_MINUTE=30
```

### Async Job Processing

**Background Jobs via QStash:**
For heavy AI processing that takes >30 seconds, use async endpoint:

```bash
POST /api/ai/chat/async
```

**Benefits:**
- Immediate response with job_id
- Doesn't block workers
- Auto-retry on failure
- Poll for results via `/api/jobs/{job_id}/status`

**Use cases:**
- Complex analysis (>30 seconds)
- Batch processing
- High-concurrency periods

### Timeout & Fallback Handling

**Query Router Timeout:**
- 25 second timeout on AI query routing
- Fallback to simple response on timeout
- Prevents workers from being blocked

**Implementation in `app/routers/ai_v2.py`:**
```python
router_result = await asyncio.wait_for(
    query_router.route_query(...),
    timeout=25.0  # Timeout protection
)
```

### Caching Strategy

**Redis Cache** (Upstash):
- Semantic-aware caching with context hashing
- TTL by response type (1-24 hours)
- Cache hit rate target: 60-70%

**Cache Types:**
- Simple queries: 1 hour
- Product info: 2 hours
- FAQs: 24 hours

**Graceful degradation:** Falls through if Redis unavailable

### Monitoring & Alerts

**Real-time Monitoring:**
- Active requests tracking
- P95 response time
- Error rate monitoring
- CPU/memory usage

**Automatic Alerts:**
- **High capacity**: >80 active requests → Scale immediately
- **Slow responses**: >30s for AI endpoints → Enable async processing
- **High error rate**: >2% → Check logs and consider scaling

**Metrics endpoint:** `/api/metrics`

**View logs:**
```bash
# Railway CLI
railway logs

# Filter for scaling alerts
railway logs | grep "SCALING ALERT"
```

### Performance Metrics

| Metric | Target | Current (Optimized) |
|--------|--------|---------------------|
| Concurrent connections | 50-100 | **100-150** ✅ |
| Database connections | 500+ | **1000+ (pooled)** ✅ |
| Memory per worker | <200MB | **96MB (shared model)** ✅ |
| AI request latency (p95) | <10s | **3-8s (cached)** ✅ |
| Cache hit rate | >50% | **60-70%** ✅ |
| Worker utilization | <80% | **60-70%** ✅ |

### Scaling Checklist

**When to scale (add replicas):**
- [ ] CPU usage consistently >85%
- [ ] Active requests frequently >50
- [ ] P95 response time >5 seconds
- [ ] Error rate >2%
- [ ] Memory usage >85%

**How to scale:**
1. Update `railway.toml`: `numReplicas = 4` (or higher)
2. Push changes: `git push`
3. Monitor via Railway dashboard
4. Adjust workers if needed: `WORKERS=10`

**Cost estimate:**
- 3 replicas: ~$60/month
- 4 replicas: ~$80/month
- 5 replicas: ~$100/month

### Troubleshooting Scalability Issues

**High memory usage:**
- Check embedding model instances (should be shared)
- Review worker count (reduce if memory constrained)
- Monitor via `/api/metrics`

**Database connection errors:**
- Verify `SUPABASE_POOLER_URL` is set
- Check connection limit in Supabase dashboard
- Consider upgrading Supabase plan

**Slow AI responses:**
- Enable caching (check `UPSTASH_REDIS_URL`)
- Use async endpoint for heavy tasks
- Review timeout configuration

**Rate limit errors:**
- Adjust `RATE_LIMIT_REQUESTS_PER_MINUTE`
- Check Redis connectivity
- Review user behavior patterns

### Additional Resources

- **Railway Docs**: https://docs.railway.app/reference/scaling
- **Supabase Pooler**: https://supabase.com/docs/guides/database/connecting-to-postgres#connection-pooler
- **Upstash Redis**: https://docs.upstash.com/redis
- **Gunicorn Config**: https://docs.gunicorn.org/en/stable/settings.html
