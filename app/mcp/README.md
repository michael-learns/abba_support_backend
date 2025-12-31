# MCP Servers Documentation

Model Context Protocol (MCP) servers for the ABBA Support Portal. These servers provide tools for AI to access product knowledge, client history, and database information.

## Overview

Three MCP servers are implemented:

1. **Product Knowledge Base MCP** (`product_kb.py`) - Product documentation and FAQs
2. **Client Knowledge Base MCP** (`client_kb.py`) - Client conversation history and analytics
3. **Database Tools MCP** (`db_tools.py`) - Client information and issues

## 1. Product Knowledge Base MCP

### Purpose
Provides access to product documentation via semantic search and FAQs.

### Tools

#### `search_product_docs`
- **Description**: Search product documentation using vector similarity search
- **Access**: All users (agents and clients)
- **Parameters**:
  - `query` (required): Search query text
  - `match_threshold` (optional): Minimum similarity score (0-1, default 0.5)
  - `match_count` (optional): Max results (default 5)
- **Returns**: List of relevant documentation chunks with similarity scores

#### `get_faqs`
- **Description**: Retrieve FAQs from the database
- **Access**: All users (agents see all, clients see general + their own)
- **Parameters**:
  - `category` (optional): Filter by category
  - `limit` (optional): Max results (default 10)
- **Returns**: List of FAQ entries

### Usage Example
```python
from app.mcp.product_kb import get_product_kb_mcp
from app.utils.supabase import get_supabase

mcp = get_product_kb_mcp()
supabase = get_supabase()

# Search product docs
result = await mcp.search_product_docs(
    supabase=supabase,
    query="How do I create a conversation?",
    match_threshold=0.5,
    match_count=3
)

# Get FAQs
result = await mcp.get_faqs(
    supabase=supabase,
    organization_id="org-uuid",
    category="Getting Started",
    limit=5
)
```

## 2. Client Knowledge Base MCP

### Purpose
Provides access to client-specific conversation history and analytics. **Agent-only access.**

### Tools

#### `search_client_history`
- **Description**: Search a client's conversation history using vector similarity
- **Access**: Agents and admins only
- **Parameters**:
  - `client_id` (required): Client UUID
  - `query` (required): Search query text
  - `match_threshold` (optional): Minimum similarity score (0-1, default 0.5)
  - `match_count` (optional): Max results (default 5)
- **Returns**: List of relevant conversation excerpts with similarity scores

#### `analyze_client_patterns`
- **Description**: Analyze patterns in client's conversation history
- **Access**: Agents and admins only
- **Parameters**:
  - `client_id` (required): Client UUID
  - `days` (optional): Days to look back (default 30)
- **Returns**: Analysis including:
  - Total conversations and statuses
  - Message distribution by sender type
  - Issue counts by status/priority
  - Common topics from recent conversations

### Usage Example
```python
from app.mcp.client_kb import get_client_kb_mcp
from app.utils.supabase import get_supabase

mcp = get_client_kb_mcp()
supabase = get_supabase()

# Search client history (agent only)
result = await mcp.search_client_history(
    supabase=supabase,
    client_id="client-uuid",
    query="previous login issues",
    user_role="agent"
)

# Analyze patterns (agent only)
result = await mcp.analyze_client_patterns(
    supabase=supabase,
    organization_id="org-uuid",
    client_id="client-uuid",
    days=30,
    user_role="agent"
)
```

## 3. Database Tools MCP

### Purpose
Provides read-only access to client information and issues. **Agent-only access.**

### Tools

#### `get_client_info`
- **Description**: Get detailed client information
- **Access**: Agents and admins only
- **Parameters**:
  - `client_id` (required): Client UUID
- **Returns**: Client details including:
  - Name, email, phone, company
  - Status and metadata
  - Total conversations and issues
  - Issue breakdown by status

#### `get_client_issues`
- **Description**: Retrieve issues for a specific client
- **Access**: Agents and admins only
- **Parameters**:
  - `client_id` (required): Client UUID
  - `status` (optional): Filter by status (open, in_progress, resolved, closed)
  - `priority` (optional): Filter by priority (low, medium, high, urgent)
  - `limit` (optional): Max results (default 10)
- **Returns**: List of issues with details

### Usage Example
```python
from app.mcp.db_tools import get_db_tools_mcp
from app.utils.supabase import get_supabase

mcp = get_db_tools_mcp()
supabase = get_supabase()

# Get client info (agent only)
result = await mcp.get_client_info(
    supabase=supabase,
    organization_id="org-uuid",
    client_id="client-uuid",
    user_role="agent"
)

# Get client issues (agent only)
result = await mcp.get_client_issues(
    supabase=supabase,
    organization_id="org-uuid",
    client_id="client-uuid",
    status="open",
    priority="high",
    user_role="agent"
)
```

## Role-Based Access Control

All MCP servers implement role-based access control:

### Public Tools (All Users)
- `search_product_docs` - Anyone can search product documentation
- `get_faqs` - Anyone can view FAQs (with filters based on role)

### Agent-Only Tools
- `search_client_history` - Requires agent/admin role
- `analyze_client_patterns` - Requires agent/admin role
- `get_client_info` - Requires agent/admin role
- `get_client_issues` - Requires agent/admin role

### Access Control Implementation
Each MCP server has a `get_tools(user_role)` method that returns only the tools available to that role:

```python
# Get tools for an agent
agent_tools = mcp.get_tools(user_role="agent")  # Returns all tools

# Get tools for a client
client_tools = mcp.get_tools(user_role="client")  # Returns only public tools
```

## Testing

Run the comprehensive test suite:

```bash
cd backend
python -m scripts.test_mcp_tools
```

The test suite verifies:
- Tool availability for different roles
- Access control enforcement
- Vector search functionality
- Database queries
- Error handling

## Integration with AI Chat

These MCP servers will be integrated into the AI chat endpoint in Week 7. The AI will:

1. Receive a list of available tools based on the user's role
2. Choose which tools to call based on the conversation context
3. Call tools via the `call_tool()` method
4. Receive structured results to incorporate into responses

## Architecture

```
┌─────────────────────────────────────────────────┐
│           AI Chat Endpoint (Week 7)             │
│         (backend/app/routers/ai.py)             │
└────────────────┬────────────────────────────────┘
                 │
                 ├──────────────────────────────────┐
                 │                                  │
                 ▼                                  ▼
┌────────────────────────────┐   ┌─────────────────────────────┐
│   Product KB MCP           │   │   Client KB MCP             │
│   - search_product_docs    │   │   - search_client_history   │
│   - get_faqs               │   │   - analyze_client_patterns │
└────────────┬───────────────┘   └────────────┬────────────────┘
             │                                 │
             ▼                                 ▼
┌────────────────────────────────────────────────────────┐
│              Vector Search (pgvector)                  │
│          backend/app/utils/embeddings.py               │
└────────────────────────────────────────────────────────┘

                 ┌─────────────────────────────┐
                 │    Database Tools MCP       │
                 │    - get_client_info        │
                 │    - get_client_issues      │
                 └────────────┬────────────────┘
                              │
                              ▼
                 ┌─────────────────────────────┐
                 │    Supabase Database        │
                 │    (PostgreSQL + RLS)       │
                 └─────────────────────────────┘
```

## Next Steps (Week 7)

1. Create Anthropic client wrapper (`backend/app/utils/anthropic.py`)
2. Create AI chat endpoint (`backend/app/routers/ai.py`)
3. Integrate all three MCP servers with tool calling
4. Implement streaming responses
5. Add role-based system prompts
6. Test complete AI chat flow with all tools

## Files Created

- `backend/app/mcp/product_kb.py` - Product Knowledge Base MCP
- `backend/app/mcp/client_kb.py` - Client Knowledge Base MCP
- `backend/app/mcp/db_tools.py` - Database Tools MCP
- `backend/scripts/test_mcp_tools.py` - Comprehensive test suite
- `backend/app/mcp/README.md` - This documentation

## Dependencies

All MCP servers depend on:
- `app.utils.supabase` - Supabase client
- `app.utils.embeddings` - Vector search (for KB MCPs)
- `app.config` - Settings and configuration

No additional Python packages are required beyond what's in `requirements.txt`.
