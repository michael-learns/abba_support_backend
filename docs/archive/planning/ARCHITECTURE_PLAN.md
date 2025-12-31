# ABBA Support Portal - Comprehensive Technical Plan

## Executive Summary

You're building a multi-tenant customer support platform with three user types (agents, clients, partners), AI integration, and media-rich messaging. Based on current industry trends and cost analysis, this plan recommends **avoiding Firebase** for this use case due to unpredictable scaling costs and instead using a more cost-effective architecture.

---

## Recommended Tech Stack (Cost-Optimized)

### Backend Services

| Component | Recommendation | Why | Cost at Scale |
|-----------|---------------|-----|---------------|
| **Real-time Infrastructure** | **Supabase** (PostgreSQL + Realtime) | Zero egress fees, built-in auth, row-level security, WebSocket subscriptions | ~$25-100/mo for 1M users |
| **WebSocket Layer** | **Socket.io** with Redis adapter | Better control, horizontal scaling, proven at scale | ~$50-200/mo (self-hosted) |
| **API Server** | **Node.js/Express** or **FastAPI (Python)** | Works with LangChain, async support | Compute-based pricing |
| **Database** | **PostgreSQL** (via Supabase) | ACID compliance, JSON support, full-text search | Included with Supabase |
| **Media Storage** | **Cloudflare R2** | **Zero egress fees** (vs S3: 98% savings) | $15/TB storage, $0 egress |
| **Caching** | **Redis** (Upstash or self-hosted) | Session management, Socket.io scaling | ~$10-50/mo |
| **Message Queue** | **Kafka** or **RabbitMQ** | AI processing queue, async workflows | ~$30-100/mo |

### AI/ML Layer

| Component | Recommendation | Why | Cost |
|-----------|---------------|-----|------|
| **AI Framework** | **LangGraph** (not just LangChain) | Production-ready, state management, complex workflows | Free (open-source) |
| **Vector Database** | **Qdrant** (self-hosted) or **Turbopuffer** (serverless) | Cost-efficient, fast, RAG-optimized | Qdrant: ~$20-100/mo<br>Turbopuffer: Usage-based |
| **LLM Provider** | **OpenAI GPT-4** + **Anthropic Claude** (fallback) | Best quality, tool calling support | ~$0.01-0.03 per message |
| **Embeddings** | **OpenAI text-embedding-3-small** | Cost-effective ($0.02/1M tokens) | Very low |
| **Monitoring** | **LangSmith** | Essential for production AI (debugging, tracing) | ~$39-99/mo |

### Frontend (Already Set)

- **Vue 3** + TypeScript + Vite ✅
- **Tailwind CSS v4** ✅
- **shadcn-vue** components ✅

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         FRONTEND LAYER                          │
│  Vue 3 App (Agents) │ Vue 3 App (Clients) │ Vue 3 App (Partners)│
└────────────┬────────────────────┬────────────────────┬──────────┘
             │                    │                    │
             └────────────────────┼────────────────────┘
                                  │
                         ┌────────▼────────┐
                         │   CDN/Proxy     │
                         │  (Cloudflare)   │
                         └────────┬────────┘
                                  │
        ┌─────────────────────────┼─────────────────────────┐
        │                         │                         │
┌───────▼────────┐     ┌─────────▼──────────┐    ┌────────▼────────┐
│  Load Balancer │     │  WebSocket Gateway │    │   API Gateway   │
│    (Nginx)     │     │   (Socket.io)      │    │  (Express/Fast) │
└───────┬────────┘     └─────────┬──────────┘    └────────┬────────┘
        │                        │                         │
        │              ┌─────────▼──────────┐              │
        │              │   Redis Adapter    │              │
        │              │  (Pub/Sub scaling) │              │
        │              └─────────┬──────────┘              │
        │                        │                         │
┌───────▼────────────────────────▼─────────────────────────▼───────┐
│                      BACKEND SERVICES                             │
│                                                                   │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │ Chat Service │  │ Auth Service │  │ Issue Service│           │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘           │
│         │                  │                  │                   │
│         └──────────────────┼──────────────────┘                   │
│                            │                                      │
│                   ┌────────▼────────┐                             │
│                   │   PostgreSQL    │                             │
│                   │   (Supabase)    │                             │
│                   │  - Users        │                             │
│                   │  - Messages     │                             │
│                   │  - Issues       │                             │
│                   │  - Clients      │                             │
│                   └─────────────────┘                             │
└───────────────────────────────────────────────────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        │                   │                   │
┌───────▼────────┐  ┌──────▼───────┐  ┌────────▼────────┐
│  AI Processing │  │ Media Storage│  │  Vector Store   │
│   (LangGraph)  │  │ Cloudflare R2│  │    (Qdrant)     │
│                │  │              │  │                 │
│ ┌────────────┐ │  │ Images/Videos│  │ ┌─────────────┐ │
│ │  General   │ │  │ Documents    │  │ │  Product KB │ │
│ │ Knowledge  │ │  └──────────────┘  │ └─────────────┘ │
│ │    Base    │ │                    │ ┌─────────────┐ │
│ └────────────┘ │                    │ │  Client 1   │ │
│ ┌────────────┐ │                    │ │   History   │ │
│ │   Tools    │ │                    │ └─────────────┘ │
│ │  (DB Read) │ │                    │ ┌─────────────┐ │
│ └────────────┘ │                    │ │  Client 2   │ │
│ ┌────────────┐ │                    │ │   History   │ │
│ │ LangSmith  │ │                    │ └─────────────┘ │
│ │ Monitoring │ │                    │      ...        │
│ └────────────┘ │                    └─────────────────┘
└────────────────┘
        │
┌───────▼────────┐
│ Message Queue  │
│ (Kafka/RMQ)    │
│ - AI Tasks     │
│ - Async Jobs   │
└────────────────┘
```

---

## Detailed Implementation Breakdown

### Phase 1: Core Infrastructure (Weeks 1-3)

#### 1.1 Backend Setup
- [ ] Set up Supabase project (PostgreSQL + Auth + Realtime)
- [ ] Design database schema:
  ```sql
  - organizations (multi-tenant support)
  - users (agents, clients, partners)
  - clients (customer records)
  - conversations (chat threads)
  - messages (text, images, videos, AI responses)
  - issues (support tickets)
  - faqs (per-client knowledge base)
  - attachments (media metadata)
  ```
- [ ] Configure Row Level Security (RLS) policies for multi-tenant isolation
- [ ] Set up Cloudflare R2 buckets for media storage
- [ ] Create CDN integration for media delivery

#### 1.2 Real-time Communication
- [ ] Deploy Socket.io server cluster (3+ nodes)
- [ ] Configure Redis adapter for horizontal scaling
- [ ] Implement connection authentication (JWT tokens)
- [ ] Set up presence system (online/offline status)
- [ ] Implement typing indicators
- [ ] Add read receipts functionality

#### 1.3 API Development
- [ ] RESTful API for CRUD operations
- [ ] WebSocket handlers for real-time events
- [ ] File upload endpoints (multipart/form-data)
- [ ] Authentication middleware (Supabase Auth)
- [ ] Rate limiting (per user/organization)
- [ ] API documentation (OpenAPI/Swagger)

### Phase 2: Frontend Development (Weeks 3-5)

#### 2.1 Agent Dashboard
- [ ] Client list view (searchable, filterable)
- [ ] Conversation view (threaded messages)
- [ ] Client profile sidebar (details, FAQs, issues)
- [ ] Issue management panel (create, update, close)
- [ ] Multi-conversation support (tabs or split view)
- [ ] Media viewer (images, videos, documents)
- [ ] Real-time notifications

#### 2.2 Client Portal
- [ ] Chat interface (similar to WhatsApp/Messenger)
- [ ] Chat history (infinite scroll, search)
- [ ] Issue tracker (view pending issues)
- [ ] AI chat toggle (switch between AI/human)
- [ ] File attachment support (drag-drop)
- [ ] Mobile-responsive design

#### 2.3 Partner Dashboard
- [ ] Read-only client list
- [ ] Read-only conversation viewer
- [ ] Issue status dashboard
- [ ] Export functionality (PDF reports)
- [ ] Permission-based filtering

### Phase 3: AI Integration (Weeks 5-8)

#### 3.1 Vector Database Setup
- [ ] Deploy Qdrant (self-hosted on DigitalOcean/Hetzner)
- [ ] Create collections:
  - `product_knowledge` (general product docs)
  - `client_{id}_history` (per-client chat history)
  - `faqs` (frequently asked questions)
- [ ] Implement embedding pipeline (OpenAI text-embedding-3-small)
- [ ] Set up scheduled re-indexing jobs

#### 3.2 LangGraph AI Agent

Based on LangChain's customer support tutorial:

```python
# AI Agent Architecture (LangGraph)
from langgraph.graph import StateGraph
from langchain_openai import ChatOpenAI

# State management
class SupportState(TypedDict):
    messages: list[BaseMessage]
    client_id: str
    conversation_id: str
    context: dict
    tools_used: list[str]

# Agent nodes
def retrieve_knowledge(state: SupportState):
    """RAG retrieval from product KB"""
    # Query vector DB with user message
    # Return relevant docs
    pass

def retrieve_client_history(state: SupportState):
    """RAG retrieval from client-specific history"""
    # Query client's past conversations
    pass

def check_database(state: SupportState):
    """Tool calling - read-only DB access"""
    # Execute SQL queries for live data
    pass

def generate_response(state: SupportState):
    """LLM generation with context"""
    llm = ChatOpenAI(model="gpt-4")
    # Generate response with all context
    pass

# Build graph
workflow = StateGraph(SupportState)
workflow.add_node("retrieve_knowledge", retrieve_knowledge)
workflow.add_node("retrieve_history", retrieve_client_history)
workflow.add_node("check_db", check_database)
workflow.add_node("generate", generate_response)

# Add conditional edges based on query type
workflow.add_conditional_edges(
    "classify",
    route_query,  # Determines which retrieval to use
)

# Compile with checkpointer for conversation memory
from langgraph.checkpoint.sqlite import SqliteSaver
memory = SqliteSaver.from_conn_string(":memory:")
app = workflow.compile(checkpointer=memory)
```

#### 3.3 AI Features Implementation
- [ ] Query classification (product question vs. client-specific)
- [ ] Multi-stage RAG (product KB → client history → DB tools)
- [ ] Response streaming (token-by-token)
- [ ] Confidence scoring (escalate low-confidence to human)
- [ ] Citation/source attribution
- [ ] LangSmith integration for monitoring

#### 3.4 Knowledge Base Management
- [ ] Admin interface for uploading product docs
- [ ] Automatic chunking and embedding
- [ ] Client chat history indexing (async job)
- [ ] FAQ management UI (per client)
- [ ] Knowledge base versioning

### Phase 4: Production Readiness (Weeks 8-10)

#### 4.1 Performance Optimization
- [ ] Database indexing strategy
- [ ] Query optimization (N+1 prevention)
- [ ] Redis caching layer (frequently accessed data)
- [ ] CDN configuration for static assets
- [ ] Image/video compression pipeline
- [ ] Lazy loading and pagination

#### 4.2 Security
- [ ] End-to-end encryption for messages (optional)
- [ ] Input sanitization (XSS prevention)
- [ ] SQL injection protection (parameterized queries)
- [ ] File upload validation (mime type, size limits)
- [ ] Rate limiting per endpoint
- [ ] CORS configuration
- [ ] CSP headers

#### 4.3 Monitoring & Observability
- [ ] Application metrics (Prometheus/Grafana)
- [ ] Error tracking (Sentry)
- [ ] LangSmith for AI debugging
- [ ] Database query monitoring
- [ ] Real-time connection monitoring
- [ ] Cost tracking dashboard

#### 4.4 Testing
- [ ] Unit tests (Jest/Vitest)
- [ ] Integration tests (API endpoints)
- [ ] E2E tests (Playwright)
- [ ] Load testing (k6 or Artillery)
- [ ] AI response quality testing

---

## Cost Breakdown (Monthly)

### At 100K Users (10K concurrent)

| Service | Cost | Notes |
|---------|------|-------|
| Supabase Pro | $25 | Covers DB + Auth + Realtime |
| Compute (3x servers) | $90 | DigitalOcean/Hetzner droplets |
| Redis (Upstash) | $10 | 1GB cache |
| Cloudflare R2 (5TB storage, 50TB transfer) | $75 | Zero egress! |
| Qdrant (self-hosted) | $30 | Vector DB compute |
| OpenAI API (50K AI messages/day) | $450 | ~$0.03 per message |
| LangSmith | $99 | Pro plan |
| CDN/DDoS (Cloudflare) | $20 | Pro plan |
| **Total** | **~$800/mo** | **$0.008/user** |

### At 1M Users (100K concurrent)

| Service | Cost | Notes |
|---------|------|-------|
| Supabase Team | $599 | Higher limits |
| Compute (10x servers) | $500 | Horizontal scaling |
| Redis Cluster | $100 | Dedicated cluster |
| Cloudflare R2 (50TB storage, 500TB transfer) | $750 | Still zero egress! |
| Qdrant Cluster | $200 | 3-node cluster |
| OpenAI API (500K messages/day) | $4,500 | Bulk pricing possible |
| LangSmith Team | $199 | Team plan |
| CDN/Monitoring | $150 | Enterprise tools |
| **Total** | **~$7,000/mo** | **$0.007/user** |

**Cost Savings vs. Firebase:**
- Firebase at this scale: **$15,000-30,000/mo** (unpredictable egress)
- **Our stack: ~$7,000/mo** (50-75% savings)

---

## Scalability Strategy

### Horizontal Scaling Points

1. **API servers**: Stateless, add more nodes behind load balancer
2. **Socket.io servers**: Redis pub/sub enables multi-node clusters
3. **PostgreSQL**: Read replicas for analytics/reporting
4. **Vector DB**: Qdrant supports sharding and replication
5. **AI processing**: Queue-based (Kafka) for async processing

### Database Optimization

- Partition `messages` table by date (monthly partitions)
- Archive old conversations to cold storage (S3 Glacier)
- Use materialized views for analytics
- Connection pooling (PgBouncer)

### Caching Strategy

- **Hot data** (active conversations): Redis (5min TTL)
- **Warm data** (recent clients): Redis (1hr TTL)
- **Cold data** (archived): S3 + CloudFront

### Media Handling

- Client-side compression before upload
- Generate thumbnails asynchronously
- Serve via CDN (Cloudflare)
- Use signed URLs for private content
- Lazy load images in chat history

---

## Why NOT Firebase?

Based on research, Firebase has critical issues at scale:

1. **Unpredictable Costs**: Can spike from $100/mo to $5,000+/mo with no warning
2. **Egress Fees**: Charged for every image/video download (kills you at scale)
3. **Limited Querying**: Firestore has poor complex query support vs. PostgreSQL
4. **Vendor Lock-in**: Difficult to migrate away once committed
5. **No Vector Search**: Can't natively support RAG without external DB

**Our recommended stack gives you:**
- ✅ Predictable costs
- ✅ Zero egress fees (R2)
- ✅ Full SQL power (PostgreSQL)
- ✅ Easy migration path (open-source components)
- ✅ Native vector search support

---

## Technology Decisions Deep Dive

### Why Supabase over Custom PostgreSQL?

- Built-in realtime subscriptions (saves Socket.io complexity)
- Row Level Security out-of-the-box
- Auto-generated REST API
- Built-in authentication
- Still lets you drop to raw SQL when needed

### Why LangGraph over plain LangChain?

From Vodafone's production case study:
- **State management**: Maintains conversation context across turns
- **Complex workflows**: Supervisor agents, multi-step planning
- **Observability**: Required for production ("Can't run agents without it")
- **Error handling**: Retry logic, fallbacks built-in

### Why Qdrant over Pinecone/Chroma?

- **Cost**: Self-hosted = $30/mo vs. Pinecone $70-200/mo
- **Performance**: Rust-based, memory efficient
- **Filtering**: Superior metadata filtering for multi-tenant
- **Privacy**: Your data stays on your infrastructure

### Why Cloudflare R2 over S3?

At 1M users with heavy media usage:
- **S3**: $1,050/mo (egress kills you)
- **R2**: $75/mo (zero egress)
- **Savings**: 93% cost reduction

---

## Implementation Priorities

### MVP (4-6 weeks)

1. Basic chat (agent ↔ client)
2. File uploads (images only)
3. Simple AI responses (no RAG, just LLM)
4. Client list view
5. Basic auth

### V1 (8-10 weeks)

1. Full AI with RAG (product knowledge base)
2. Issue tracking
3. Partner read-only access
4. Video support
5. Advanced search

### V2 (12-16 weeks)

1. Client-specific AI knowledge bases
2. AI tool calling (database access)
3. Analytics dashboard
4. Mobile apps (React Native)
5. Advanced permissions

---

## Next Steps

Recommended starting points:

1. **Start with backend architecture**: Set up Supabase + PostgreSQL schema
2. **Prototype real-time**: Build Socket.io proof-of-concept
3. **AI MVP**: Simple LangGraph agent without RAG first
4. **Frontend integration**: Connect Vue 3 app to backend
5. **Iterate**: Add complexity incrementally

### Options to proceed:

- **A)** Create the database schema design
- **B)** Set up the backend project structure (Node.js + Express or Python + FastAPI)
- **C)** Build a simple LangGraph AI agent prototype
- **D)** Design the API endpoints specification
- **E)** Create a detailed project timeline with tasks

---

## Research Sources

- [Scalable chat app architecture: How to get it right](https://ably.com/blog/chat-app-architecture)
- [Building a Scalable Chat Application: Architecture Guide](https://medium.com/@anusuyadevi/building-a-scalable-chat-application-a-high-level-architecture-and-design-guide-51d0d34c0dd7)
- [WebSockets vs. Firebase: which is best for real-time chat?](https://connectycube.com/2025/07/17/websockets-vs-firebase-which-is-best-for-real-time-chat/)
- [Top 10 Firebase Alternatives in 2025](https://blog.back4app.com/firebase-alternatives/)
- [Build a Customer Support Bot - LangGraph Tutorial](https://langchain-ai.github.io/langgraph/tutorials/customer-support/customer-support/)
- [Vodafone: Transforming Customer Experience with LangGraph](https://blog.langchain.com/customers-vodafone-italy/)
- [Best Vector Databases for RAG: 2025 Comparison Guide](https://latenode.com/blog/best-vector-databases-for-rag-complete-2025-comparison-guide)
- [Cloudflare R2 vs AWS S3 Cost Comparison](https://www.vantage.sh/blog/cloudflare-r2-aws-s3-comparison)
- [Exploring Cloudflare R2 Storage: Cost-Effective Alternative to S3](https://blog.inivac.com/2024/07/exploring-cloudflare-r2-storage-cost.html)
- [Socket.IO Scalability](https://ably.com/compare/firebase-vs-socketio)
- [Top Vector Database Solutions for RAG Applications: 2025](https://azumo.com/artificial-intelligence/ai-insights/top-vector-database-solutions)

---

**Document Version**: 1.0
**Last Updated**: 2025-12-28
**Status**: Initial Planning Phase
