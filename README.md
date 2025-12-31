# ABBA Support Portal - Backend API

Python/FastAPI backend for the ABBA Support Portal - an AI-driven customer support platform with multi-agent orchestration.

## Tech Stack

- **Framework**: FastAPI with Uvicorn
- **Database**: Supabase (PostgreSQL + pgvector for embeddings)
- **AI Models**: Claude Sonnet 4.5, Claude Haiku, Gemini 2.0 Flash
- **Embeddings**: Sentence Transformers (local, no API costs)
- **Storage**: Cloudflare R2
- **Auth**: Supabase Auth with JWT
- **Containerization**: Docker + Docker Compose

## Quick Start (Recommended: Docker)

### Prerequisites

- Docker and Docker Compose installed
- Make (optional but recommended)

### 1. Setup Environment

```bash
# Copy environment template
cp .env.example .env

# Edit .env and add your credentials (see "Required Environment Variables" below)
nano .env  # or use your preferred editor
```

### 2. Build and Run with Docker

**Using Make (easiest):**
```bash
# See all available commands
make help

# Build and start services (recommended first time)
make start

# Or step-by-step:
make build      # Build Docker images
make up         # Start services in background
make logs-follow # Watch logs in real-time
```

**Using Docker Compose directly:**
```bash
docker-compose up -d          # Start services
docker-compose logs -f api    # View logs
docker-compose down           # Stop services
```

### 3. Access the API

Once running, the API will be available at:
- **API**: http://localhost:8000
- **API Docs (Swagger)**: http://localhost:8000/api/docs
- **ReDoc**: http://localhost:8000/api/redoc
- **Health Check**: http://localhost:8000/health

## Required Environment Variables

Edit your `.env` file with these required credentials:

```bash
# Supabase (https://app.supabase.com/project/_/settings/api)
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_KEY=your-service-role-key
SUPABASE_ANON_KEY=your-anon-key

# Anthropic API (https://console.anthropic.com/settings/keys)
ANTHROPIC_API_KEY=sk-ant-api03-...
ANTHROPIC_MODEL=claude-sonnet-4-5-20250929

# Google Gemini API (https://aistudio.google.com/apikey)
GOOGLE_API_KEY=your-google-api-key
GEMINI_MODEL=gemini-2.0-flash-exp

# Cloudflare R2 (https://dash.cloudflare.com/)
R2_ACCOUNT_ID=your-account-id
R2_ACCESS_KEY_ID=your-access-key-id
R2_SECRET_ACCESS_KEY=your-secret-access-key
R2_BUCKET_NAME=abba-media

# JWT Settings (generate with: openssl rand -hex 32)
JWT_SECRET_KEY=your-secret-key-change-in-production
JWT_ALGORITHM=HS256
JWT_EXPIRATION_MINUTES=10080

# Frontend URL (for CORS)
FRONTEND_URL=http://localhost:5173
```

**Optional (for Phase 2+):**
- `OPENROUTER_API_KEY` - OpenRouter integration
- `UPSTASH_REDIS_URL` / `UPSTASH_REDIS_TOKEN` - Redis cache
- `QSTASH_TOKEN` - Queue/background jobs

## Alternative: Local Development (without Docker)

If you prefer to run without Docker:

```bash
# 1. Create virtual environment
python -m venv venv

# 2. Activate virtual environment
source venv/bin/activate  # macOS/Linux
# venv\Scripts\activate   # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run development server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Or use the shell script
./run_server.sh
```

## Project Structure

```
backend/
├── app/
│   ├── main.py                      # FastAPI application entry point
│   ├── config.py                    # Settings and environment configuration
│   ├── routers/                     # API route handlers
│   │   ├── auth.py                 # Authentication endpoints
│   │   ├── ai.py                   # Legacy AI chat (deprecated)
│   │   ├── ai_v2.py                # Multi-agent AI chat (active)
│   │   ├── conversations.py        # Conversation management
│   │   ├── messages.py             # Message operations
│   │   ├── clients.py              # Client management
│   │   ├── issues.py               # Issue/ticket management
│   │   ├── faqs.py                 # FAQ management
│   │   └── upload.py               # File upload to R2
│   ├── agents/                      # Multi-agent system
│   │   ├── orchestrator.py         # Intent classification & routing
│   │   ├── product_agent.py        # Product documentation queries
│   │   ├── data_agent.py           # Client data retrieval
│   │   ├── data_agent_langgraph.py # LangGraph implementation
│   │   └── analysis_agent.py       # Pattern analysis
│   ├── mcp/                         # Model Context Protocol servers
│   │   ├── product_kb.py           # Product knowledge base tools
│   │   ├── client_kb.py            # Client history & patterns
│   │   └── db_tools.py             # Database query tools
│   ├── models/                      # Data models
│   │   └── schemas.py              # Pydantic schemas
│   ├── utils/                       # Utilities
│   │   ├── supabase.py             # Supabase client singleton
│   │   ├── auth.py                 # JWT auth middleware
│   │   ├── embeddings.py           # Sentence Transformers wrapper
│   │   ├── anthropic.py            # Anthropic client wrapper
│   │   ├── conversation_summarizer.py # Auto-summarization
│   │   └── r2.py                   # Cloudflare R2 client
│   └── services/                    # Business logic services
│       └── conversation_embedding.py # Conversation embeddings
├── scripts/
│   ├── tests/                       # Test scripts
│   │   ├── test_ai_chat.py
│   │   ├── test_mcp_tools.py
│   │   ├── test_multiagent.py
│   │   └── test_langgraph.py
│   ├── data/                        # Data management
│   │   ├── ingest_docs.py          # Ingest product docs
│   │   ├── backfill_embeddings.py
│   │   └── backfill_conversation_summaries.py
│   └── sql_utilities/               # SQL helper scripts
├── docs/                            # Product documentation (for ingestion)
├── Dockerfile                       # Production Docker image
├── docker-compose.yml              # Local development setup
├── Makefile                        # Make commands for Docker
├── requirements.txt                # Python dependencies
├── .env.example                    # Environment template
├── .dockerignore                   # Docker ignore patterns
├── CLAUDE.md                       # AI assistant instructions
└── README.md                       # This file
```

## Make Commands Reference

All commands assume you're in the `backend/` directory.

### Essential Commands

```bash
make help           # Show all available commands
make start          # Build + start + follow logs (recommended first time)
make up             # Start services in background
make down           # Stop all services
make restart        # Restart all services
make logs-follow    # Watch logs in real-time
```

### Development Commands

```bash
make dev            # Run in foreground (see logs directly)
make logs-api       # View API logs only
make ps             # Show running containers
make shell          # Open bash shell in API container
make python         # Open Python REPL in container
make exec CMD="..." # Execute custom command in container
```

### Testing & Scripts

```bash
make test           # Run pytest
make test-verbose   # Run pytest with verbose output
make ingest-docs    # Ingest product documentation
make backfill-embeddings     # Backfill embeddings
make backfill-summaries      # Backfill conversation summaries
```

### Code Quality

```bash
make format         # Format code with black + isort
make lint           # Check code formatting
```

### Cleanup

```bash
make clean          # Remove containers
make clean-all      # Remove containers + volumes (full reset)
```

## API Endpoints

### Authentication (`/api/auth`)

- `POST /api/auth/signup` - Register new user
- `POST /api/auth/login` - Login user
- `POST /api/auth/logout` - Logout user
- `GET /api/auth/me` - Get current user
- `POST /api/auth/refresh` - Refresh access token

### AI Chat (`/api/ai/v2`)

- `POST /api/ai/v2/chat` - Multi-agent AI chat with message persistence
  - Auto-routes to specialized agents (Product, Data, Analysis)
  - Saves conversation history
  - Auto-generates summaries

### Conversations (`/api/conversations`)

- `GET /api/conversations` - List user's conversations
- `POST /api/conversations` - Create new conversation
- `GET /api/conversations/{id}` - Get conversation details
- `PUT /api/conversations/{id}` - Update conversation
- `DELETE /api/conversations/{id}` - Delete conversation

### Messages (`/api/messages`)

- `GET /api/conversations/{conversation_id}/messages` - List messages
- `POST /api/conversations/{conversation_id}/messages` - Create message

### Clients (`/api/clients`)

- `GET /api/clients` - List clients (agent/admin only)
- `GET /api/clients/{id}` - Get client details

### Issues (`/api/issues`)

- `GET /api/issues` - List issues
- `POST /api/issues` - Create issue
- `GET /api/issues/{id}` - Get issue details
- `PUT /api/issues/{id}` - Update issue

### FAQs (`/api/faqs`)

- `GET /api/faqs` - List FAQs
- `GET /api/faqs/{id}` - Get FAQ details

### File Upload (`/api/upload`)

- `POST /api/upload/media` - Upload file to Cloudflare R2

### Health

- `GET /health` - Health check
- `GET /` - API info

## Development Workflow

### Making Code Changes

When using Docker with hot-reload:

1. Edit files in `app/`
2. Changes are automatically detected (volume mounted as read-only)
3. API server reloads automatically
4. Check logs: `make logs-follow`

### Running Tests

```bash
# Inside Docker (recommended)
make test

# Or locally (if running without Docker)
pytest
pytest -v          # Verbose output
pytest -s          # Show print statements
```

### Adding New Dependencies

```bash
# 1. Add to requirements.txt
echo "new-package==1.2.3" >> requirements.txt

# 2. Rebuild Docker image
make build

# 3. Restart services
make restart
```

### Database Scripts

```bash
# Ingest product documentation
make ingest-docs

# Backfill embeddings for existing data
make backfill-embeddings

# Generate conversation summaries
make backfill-summaries
```

### Code Formatting

```bash
# Format code (inside Docker)
make format

# Check formatting without changes
make lint
```

## Multi-Agent Architecture

The backend uses a multi-agent orchestration system:

1. **Orchestrator Agent** - Routes queries based on intent classification
   - Uses Claude Haiku for fast, cost-effective classification
   - Intent types: `PRODUCT_DOCS`, `USER_DATA`, `ANALYSIS`, `UNKNOWN`

2. **Product Agent** - Handles product/feature questions
   - Searches product documentation via Product KB MCP
   - Checks conversation history first for follow-ups
   - Provides personalized responses

3. **Data Agent** - Retrieves client-specific data
   - Gets issues, tickets, and account information
   - Uses Database Tools MCP
   - Two implementations: standard and LangGraph-based

4. **Analysis Agent** - Analyzes patterns and trends
   - Uses Client KB MCP for historical analysis
   - Provides insights from conversation patterns

### MCP Servers (Model Context Protocol)

Located in `app/mcp/`, these provide structured tool access:

- **Product KB** - Search product docs, get FAQs
- **Client KB** - Search conversation history, analyze patterns
- **Database Tools** - Get client info, retrieve issues

## Deployment

### Docker Production

The Dockerfile is production-ready with:
- Gunicorn + Uvicorn workers (2 workers by default)
- Non-root user for security
- Health checks
- Pre-downloaded embedding model
- 120s timeout for long AI requests

### Railway/Heroku

```bash
# The Procfile is already configured
web: uvicorn app.main:app --host 0.0.0.0 --port $PORT

# Set environment variables in the dashboard
```

### Environment Variables for Production

Make sure to set all required environment variables (see "Required Environment Variables" above) in your deployment platform dashboard.

## Troubleshooting

### Docker Issues

```bash
# Container won't start
make logs-api           # Check error logs
make clean-all          # Full reset
make build              # Rebuild from scratch

# Permission denied
sudo chown -R $USER:$USER .  # Fix file permissions

# Port already in use
docker-compose down     # Stop all services
lsof -ti:8000 | xargs kill  # Kill process on port 8000
```

### Environment Issues

```bash
# Check if .env exists
make env-check

# Verify environment variables are loaded
make shell
env | grep SUPABASE  # Check specific variables
```

### Database Connection Issues

- Verify Supabase credentials in `.env`
- Check Supabase project is not paused
- Ensure database migrations are applied

### AI Model Issues

- Verify Anthropic API key is valid
- Check API quota/limits
- Ensure embedding model downloaded successfully

## Common Development Tasks

### Add a New API Endpoint

1. Create route handler in `app/routers/`
2. Register in `app/main.py`
3. Add authentication dependency if needed
4. Test with Swagger UI at `/api/docs`

### Add a New Agent

1. Create agent file in `app/agents/`
2. Define system prompt and tool configuration
3. Update orchestrator to route to new agent
4. Test with `scripts/tests/test_multiagent.py`

### Add New MCP Tools

1. Add tool function to appropriate MCP server
2. Update `get_tools()` method with role-based access
3. Test with `scripts/tests/test_mcp_tools.py`
4. Update agent prompts to use new tools

### Ingest New Documentation

```bash
# 1. Add docs to docs/ directory
mkdir -p docs/product
cp your-docs.md docs/product/

# 2. Run ingestion script
make ingest-docs

# 3. Verify in database
make shell
python -c "from app.utils.supabase import supabase; print(supabase.table('product_docs_embeddings').select('*').execute())"
```

## Additional Resources

- **CLAUDE.md** - Detailed technical documentation and guidelines for AI assistants
- **API Documentation** - http://localhost:8000/api/docs (when running)
- **Supabase Dashboard** - https://app.supabase.com
- **Anthropic Console** - https://console.anthropic.com

## Getting Help

- Check `make logs-follow` for error messages
- Review API documentation at `/api/docs`
- See CLAUDE.md for architecture details
- Test endpoints with Swagger UI

## License

Proprietary - ABBA Support Portal
