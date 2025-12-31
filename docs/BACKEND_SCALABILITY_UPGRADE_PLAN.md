# Backend Scalability Upgrade Plan

**Target:** Scale from ~50 concurrent users to 500-1000 concurrent users
**Team Size:** 1-2 developers
**Timeline:** 4-6 weeks
**Date:** December 2025

---

## Table of Contents

1. [Executive Summary](#executive-summary)
2. [Current Architecture Analysis](#current-architecture-analysis)
3. [Scalability Bottlenecks](#scalability-bottlenecks)
4. [Target Architecture](#target-architecture)
5. [AI Cost Optimization Strategy](#ai-cost-optimization-strategy)
6. [Multilingual Support Strategy](#multilingual-support-strategy)
7. [Vector Database Strategy](#vector-database-strategy)
8. [Implementation Phases](#implementation-phases)
9. [Service Recommendations](#service-recommendations)
10. [Cost Projections](#cost-projections)
11. [Risk Mitigation](#risk-mitigation)
12. [Success Metrics](#success-metrics)
13. [Financial & Operational Analysis](#financial--operational-analysis)

---

## Executive Summary

### Current State
- **Backend:** FastAPI + Uvicorn (single instance on Railway)
- **Database:** Supabase PostgreSQL with pgvector
- **AI:** Anthropic Claude (Haiku 3.5 for classification, Sonnet 4 for responses)
- **Realtime:** Supabase Realtime (PostgreSQL WAL-based)
- **Caching:** None (in-memory singletons only)
- **Capacity:** ~50-100 concurrent users

### Target State
- **Backend:** Dockerized FastAPI with horizontal scaling (2-3 replicas)
- **Database:** Supabase Pro with PgBouncer connection pooling
- **Vector DB:** Hybrid - pgvector (Product KB) + Upstash Vector (Client KB, 10M+ vectors)
- **Embeddings:** Sentence Transformers (all-mpnet-base-v2, 768 dims) - upgraded for better semantic search
- **AI:** Optimal hybrid via OpenRouter (Gemini Flash-Lite + GPT-4o Mini + Gemini 2.5 Flash + Claude fallback)
- **Multilingual:** AI-powered translation layer for Philippine languages (Tagalog, Cebuano, Ilocano, etc.)
- **Realtime:** Supabase Pro (500+ connections)
- **Caching + Vector + Jobs:** Upstash (Redis + Vector + QStash) - single serverless platform
- **Capacity:** 500-1000 concurrent users, 5000+ clients

### Key Outcomes
- **80-85% reduction** in AI API costs
- **10x increase** in concurrent user capacity
- **Scalable vector search** for client knowledge bases (via Upstash Vector)
- **Full multilingual support** - AI-powered translation handles Tagalog, Cebuano, Ilocano, Bicolano, Hiligaynon, and code-switching
- **Minimal operational overhead** - single vendor for caching, vectors, and background jobs
- **Sub-3 second** average response times
- **Migration-ready architecture** - abstraction layers allow switching to Pinecone/Inngest if needed

---

## Current Architecture Analysis

### Backend Stack
```
┌─────────────────────────────────────────────────────────────┐
│                    CURRENT ARCHITECTURE                      │
├─────────────────────────────────────────────────────────────┤
│  Frontend: Vue 3 + TypeScript (Vercel)                      │
│  Backend: FastAPI + Uvicorn (Railway - single instance)     │
│  Database: Supabase PostgreSQL + pgvector                   │
│  AI: Anthropic Claude (Haiku 3.5 + Sonnet 4)               │
│  Embeddings: Sentence Transformers (all-MiniLM-L6-v2, local)│
│  Storage: Cloudflare R2                                     │
│  Auth: Supabase Auth + JWT                                  │
└─────────────────────────────────────────────────────────────┘
```

### Request Flow (Current)
```
User Message
    │
    ▼
┌─────────────────────┐
│  FastAPI Endpoint   │ ← Single instance, blocking
│  /api/ai/chat       │
└─────────────────────┘
    │
    ▼
┌─────────────────────┐
│  Intent Classifier  │ ← Claude Haiku 3.5: $1.00/$5.00 per 1M tokens
│  (Orchestrator)     │    ~200-500ms latency
└─────────────────────┘
    │
    ▼
┌─────────────────────┐
│  Agent Selection    │
│  (Product/Data/     │
│   Analysis)         │
└─────────────────────┘
    │
    ▼
┌─────────────────────┐
│  Agent Execution    │ ← Claude Sonnet 4: $3.00/$15.00 per 1M tokens
│  (Tool Calling)     │    Up to 5 iterations, 3-15 seconds
└─────────────────────┘
    │
    ▼
┌─────────────────────┐
│  Save to Database   │ ← Direct Supabase client (no pooling)
│  Return Response    │
└─────────────────────┘
```

### Key Files
| Component | File | Purpose |
|-----------|------|---------|
| Main App | `backend/app/main.py` | FastAPI initialization |
| AI Chat | `backend/app/routers/ai_v2.py` | Multi-agent chat endpoint |
| Orchestrator | `backend/app/agents/orchestrator.py` | Intent classification |
| Product Agent | `backend/app/agents/product_agent.py` | Product queries |
| Data Agent | `backend/app/agents/data_agent_langgraph.py` | User data queries |
| Supabase Client | `backend/app/utils/supabase.py` | Database singleton |
| Embeddings | `backend/app/utils/embeddings.py` | Vector generation |

---

## Scalability Bottlenecks

### Critical Issues

| Bottleneck | Severity | Impact | Solution |
|------------|----------|--------|----------|
| **AI API blocking** | Critical | 3-15s response time per request | Background jobs + tiered models |
| **No caching** | High | Repeated AI calls for similar queries | Redis caching layer |
| **Single instance** | High | No fault tolerance, limited throughput | Horizontal scaling |
| **No connection pooling** | Medium | DB connection exhaustion | PgBouncer |
| **Realtime limits** | Medium | 200 concurrent connections (free tier) | Supabase Pro |
| **In-memory embeddings** | Medium | 100MB+ per worker | Shared cache or API |

### Capacity Limits

| Resource | Current Limit | At 1000 Users |
|----------|---------------|---------------|
| Supabase Realtime | 200 connections | Exceeded |
| Railway memory | ~512MB | Insufficient for multiple workers |
| Anthropic rate limit | 1000-4000 req/min | Potentially exceeded |
| DB connections | ~20-50 | Exhausted |

---

## Target Architecture

### Overview
```
┌─────────────────────────────────────────────────────────────┐
│                      VERCEL (Frontend)                       │
│                    Vue 3 + TypeScript                        │
│                      (Auto-scales)                           │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                 RAILWAY (Docker Containers)                  │
│  ┌─────────────────────────────────────────────────────┐    │
│  │              LOAD BALANCER (Railway)                 │    │
│  └─────────────────────────────────────────────────────┘    │
│         │                    │                    │          │
│         ▼                    ▼                    ▼          │
│  ┌─────────────┐      ┌─────────────┐      ┌─────────────┐  │
│  │   FastAPI   │      │   FastAPI   │      │   FastAPI   │  │
│  │  Replica 1  │      │  Replica 2  │      │  Replica 3  │  │
│  └─────────────┘      └─────────────┘      └─────────────┘  │
│         │                    │                    │          │
│         └────────────────────┼────────────────────┘          │
│                              │                               │
│                              ▼                               │
│  ┌─────────────────────────────────────────────────────┐    │
│  │              UPSTASH PLATFORM (Serverless)          │    │
│  │  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐   │    │
│  │  │    REDIS    │ │   VECTOR    │ │   QSTASH    │   │    │
│  │  │  • Caching  │ │  • Client   │ │  • Bg Jobs  │   │    │
│  │  │  • Rate     │ │    KB       │ │  • Retries  │   │    │
│  │  │    limiting │ │  • 10M+     │ │  • Cron     │   │    │
│  │  │  • Sessions │ │    vectors  │ │  • Webhooks │   │    │
│  │  └─────────────┘ └─────────────┘ └─────────────┘   │    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                 SUPABASE (Pro + PgBouncer)                   │
│  • PostgreSQL + pgvector (Product KB ~10K vectors)          │
│  • Realtime (500+ connections)                               │
│  • Auth + RLS                                                │
│  • Relational data                                           │
└─────────────────────────────────────────────────────────────┘
```

### Request Flow (Optimized)
```
User Message (Any Language: Tagalog, Cebuano, Ilocano, English, etc.)
    │
    ▼
┌─────────────────────┐
│  FastAPI Endpoint   │ ← Load balanced across 2-3 replicas
│  /api/ai/chat       │
└─────────────────────┘
    │
    ▼
┌─────────────────────┐
│  Translation Cache  │ ← Check for cached translation
│  (Upstash Redis)    │    Key: hash(original_query)
└─────────────────────┘
    │
    ├─── Translation Cache HIT ────┐
    │                              │
    ▼ Translation Cache MISS       │
┌─────────────────────┐            │
│  Language Detection │            │
│  + Translation      │ ← Gemini Flash-Lite: $0.075/$0.30
│  (Query Normalizer) │    "Unsaon ko i-reset?" → "How do I reset?"
└─────────────────────┘            │
    │                              │
    ▼ ←────────────────────────────┘
┌─────────────────────┐
│  Response Cache     │ ← Check for cached response (English query)
│  (Upstash Redis)    │    Key: hash(english_query)
└─────────────────────┘
    │
    ├─── Response Cache HIT ─────────────────────────────┐
    │                                                     │
    ▼ Response Cache MISS                                │
┌─────────────────────┐                                  │
│  Simple Query       │ ← Gemini 2.0 Flash-Lite         │
│  Detection          │    $0.075/$0.30 per 1M tokens   │
│                     │    ~100-200ms                    │
└─────────────────────┘                                  │
    │                                                     │
    ├─── Simple (70%) ───┐                               │
    │                    ▼                               │
    │    ┌─────────────────────┐                        │
    │    │  Gemini Flash-Lite  │ ← Direct response      │
    │    │  Response           │    ~500ms              │
    │    └─────────────────────┘                        │
    │                    │                               │
    ▼ Complex (30%)      │                               │
┌─────────────────────┐  │                               │
│  Intent Classifier  │  │ ← GPT-4o Mini (best JSON)    │
│  (Orchestrator)     │  │    $0.15/$0.60 per 1M tokens │
└─────────────────────┘  │    ~200ms                    │
    │                    │                               │
    ├─── Tool Calling ───┼─── Reasoning Only ───┐       │
    │                    │                       │       │
    ▼                    │                       ▼       │
┌─────────────────────┐  │   ┌─────────────────────┐    │
│  GPT-4o Mini        │  │   │  Gemini 2.5 Flash   │    │
│  (Best tool use)    │  │   │  (Analysis/explain) │    │
│  $0.15/$0.60        │  │   │  $0.15/$0.60        │    │
└─────────────────────┘  │   └─────────────────────┘    │
    │                    │           │                   │
    ├─── Fallback (if low confidence) ──┐               │
    ▼                    │              ▼               │
┌─────────────────────┐  │   ┌─────────────────────┐    │
│  Claude Sonnet 4    │  │   │  Claude Sonnet 4    │    │
│  (Fallback ~3%)     │  │   │  (Fallback ~3%)     │    │
└─────────────────────┘  │   └─────────────────────┘    │
    │                    │              │               │
    ▼                    ▼              ▼               ▼
┌─────────────────────────────────────────────────────────┐
│  Cache Response → Save to DB → Stream to Client         │
└─────────────────────────────────────────────────────────┘
```

---

## AI Cost Optimization Strategy

### OpenRouter: Unified LLM Access

Instead of managing separate API keys for Anthropic, OpenAI, and Google, we'll use **OpenRouter** as a unified gateway to all LLM providers.

**Benefits of OpenRouter:**
- **Single API key** instead of 3 separate provider keys
- **Unified billing** - one invoice instead of three
- **OpenAI-compatible API** - use one SDK for all models
- **Built-in fallbacks** - auto-retry with different models if one fails
- **Easy model switching** - change models via config, no code changes

**Cost:** ~5-10% markup on API calls, offset by operational simplicity.

### Current Model Costs

| Model | Input (per 1M) | Output (per 1M) | Current Usage |
|-------|----------------|-----------------|---------------|
| Claude 3.5 Haiku | $1.00 | $5.00 | Intent classification |
| Claude Sonnet 4 | $3.00 | $15.00 | All agent responses |

**Current cost per conversation:** ~$0.025-0.055

### Optimal Hybrid Model Strategy

We use each model for what it does best, minimizing cost while maintaining quality.

#### Model Selection by Strength

| Model | Best For | Cost (per 1M) | Use In Our Stack |
|-------|----------|---------------|------------------|
| Gemini 2.0 Flash-Lite | Fastest, cheapest | $0.075/$0.30 | Simple queries (70%) |
| GPT-4o Mini | JSON output, tool calling | $0.15/$0.60 | Classification + Tools (25%) |
| Gemini 2.5 Flash | Long-form reasoning | $0.15/$0.60 | Analysis/explanations (5%) |
| Claude Sonnet 4 | Best quality | $3.00/$15.00 | Fallback only (~3%) |

#### Tier 1: Simple Queries (70% of traffic)
**Model:** Gemini 2.0 Flash-Lite
**Cost:** $0.075 input / $0.30 output per 1M tokens
**Use Cases:**
- FAQ answers
- Simple greetings ("Hi", "Hello")
- Status checks ("What's my order status?")
- Basic product info
- Follow-up clarifications

#### Tier 2: Classification & Tool Calling (25% of traffic)
**Model:** GPT-4o Mini
**Cost:** $0.15 input / $0.60 output per 1M tokens
**Use Cases:**
- Intent classification (JSON output)
- Agent routing decisions
- Database queries (tool calling)
- API calls and structured actions

**Why GPT-4o Mini:**
- **Best-in-class JSON output** - native JSON mode, most reliable
- **Superior function/tool calling** - extremely reliable for database queries
- **85% cheaper than Haiku 3.5** ($0.15 vs $1.00 input)
- **Fast response times** - good for real-time classification

#### Tier 3: Complex Reasoning (5% of traffic)
**Model:** Gemini 2.5 Flash
**Cost:** $0.15 input / $0.60 output per 1M tokens
**Use Cases:**
- Multi-step analysis
- Long-form explanations
- Data pattern analysis
- Complex product comparisons

**Why Gemini 2.5 Flash for reasoning:**
- Better at long-form, nuanced explanations
- Same price as GPT-4o Mini
- Excellent context handling

#### Tier 4: Fallback (~3% of traffic)
**Model:** Claude Sonnet 4
**Cost:** $3.00 input / $15.00 output per 1M tokens
**Use Cases:**
- When GPT-4o Mini tool calls fail or return low confidence (<0.7)
- Complex multi-tool chains
- Edge cases requiring highest quality

**Decision Matrix:**
| Query Type | Primary Model | Fallback | Reason |
|------------|---------------|----------|--------|
| Simple Q&A | Gemini Flash-Lite | - | Cheapest, fast enough |
| Classification | GPT-4o Mini | - | Best JSON output |
| Tool calling | GPT-4o Mini | Claude Sonnet | Best function calling |
| Analysis/reasoning | Gemini 2.5 Flash | Claude Sonnet | Good explanations |
| Failed queries | Claude Sonnet | - | Quality guarantee |

### Cost Comparison

#### Current Setup (per 1000 conversations)
| Step | Model | Cost |
|------|-------|------|
| Classification (1000x) | Haiku 3.5 | $3.00 |
| Responses (1000x) | Sonnet 4 | $25.00 |
| **Total** | | **$28.00** |

#### Optimized Setup (per 1000 conversations)
| Step | Model | Volume | Cost |
|------|-------|--------|------|
| Simple responses | Gemini Flash-Lite | 700 | $0.35 |
| Classification | GPT-4o Mini | 300 | $0.45 |
| Complex (no tools) | Gemini 2.5 Flash | 200 | $1.00 |
| Complex (tools) | Sonnet 4 | 100 | $2.50 |
| **Total** | | | **$4.30** |

**Savings: 85% reduction** ($28.00 → $4.30 per 1000 conversations)

### Response Caching Strategy

**Cache similar questions to avoid repeated AI calls:**

```python
# backend/app/services/ai_cache.py

import hashlib
from upstash_redis import Redis

redis = Redis.from_env()
CACHE_TTL = 3600  # 1 hour

def get_cache_key(message: str, context_hash: str) -> str:
    """Generate cache key from message + context."""
    normalized = message.lower().strip()
    return f"ai:response:{hashlib.md5(f'{normalized}:{context_hash}'.encode()).hexdigest()}"

async def get_cached_response(message: str, context: dict) -> Optional[str]:
    """Check cache for similar response."""
    key = get_cache_key(message, hash_context(context))
    cached = await redis.get(key)
    if cached:
        return json.loads(cached)
    return None

async def cache_response(message: str, context: dict, response: str):
    """Cache response for future similar queries."""
    key = get_cache_key(message, hash_context(context))
    await redis.setex(key, CACHE_TTL, json.dumps(response))
```

**Expected cache hit rate:** 20-30% (reduces AI calls significantly)

---

## Multilingual Support Strategy

### The Challenge

Our support portal serves users across the Philippines who communicate in multiple languages:

| Language | Also Known As | Speakers | Support Level |
|----------|---------------|----------|---------------|
| Tagalog | Filipino | 28M | Primary |
| Cebuano | Visayan, Bisaya | 21M | Full |
| Ilocano | Iloko | 10M | Full |
| Hiligaynon | Ilonggo | 9M | Full |
| Bicolano | Bikol | 6M | Full |
| English | - | - | Primary |
| Taglish | Tagalog + English | - | Full (code-switching) |
| Bislish | Bisaya + English | - | Full (code-switching) |

**Problem:** Most embedding models don't support Philippine regional languages well. Multilingual models that do are large (2GB+) and slow.

**Solution:** Use the AI layer to translate queries to English before embedding/search, then respond in the user's preferred language.

### AI-Powered Translation Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                 MULTILINGUAL QUERY FLOW                      │
└─────────────────────────────────────────────────────────────┘

User Query: "Unsaon nako i-reset ang akong password?"  (Cebuano)
    │
    ▼
┌─────────────────────────────────────────────────────────────┐
│                  TRANSLATION CACHE CHECK                     │
│                     (Upstash Redis)                          │
│  Key: translate:{md5(original_query)[:16]}                  │
│  TTL: 24 hours                                               │
└─────────────────────────────────────────────────────────────┘
    │
    ├─── HIT: Return cached translation ───────────────────────┐
    │                                                          │
    ▼ MISS                                                     │
┌─────────────────────────────────────────────────────────────┐│
│                   QUERY NORMALIZER                           ││
│              (Gemini Flash-Lite - Tier 1)                   ││
│                                                              ││
│  Input: "Unsaon nako i-reset ang akong password?"           ││
│                                                              ││
│  Output: {                                                   ││
│    "detected_language": "cebuano",                          ││
│    "is_english": false,                                      ││
│    "english_query": "How do I reset my password?",          ││
│    "response_language": "cebuano",                          ││
│    "technical_terms_preserved": ["password", "reset"]       ││
│  }                                                           ││
│                                                              ││
│  Cost: ~$0.0001 per translation                             ││
└─────────────────────────────────────────────────────────────┘│
    │                                                          │
    ▼ ←────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│              USE ENGLISH QUERY FOR:                          │
│  • Response cache lookup (higher hit rate)                   │
│  • Embedding generation (768-dim English model)              │
│  • Vector search (Product KB + Client KB)                    │
│  • Intent classification                                     │
└─────────────────────────────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────────────────────────────┐
│                   AI RESPONSE GENERATION                     │
│                                                              │
│  System prompt includes: "Respond in {response_language}"   │
│  AI naturally responds in Cebuano/Tagalog/etc.              │
└─────────────────────────────────────────────────────────────┘
```

### Why Translation > Multilingual Embeddings

| Approach | Philippine Language Support | Model Size | Speed | Cost |
|----------|----------------------------|------------|-------|------|
| **Multilingual Embeddings** | Limited (Tagalog only) | 2.2GB+ | Slow | Higher storage |
| **AI Translation Layer** ✅ | ALL languages | 420MB | Fast | ~$0.10/1000 queries |

**Key Benefits:**
1. **Universal language support** - Works with ANY Philippine language, including code-switching
2. **Smaller, faster embeddings** - Use optimized English-only model (768 dims)
3. **Cacheable translations** - Same query translated once, reused forever
4. **Higher response cache hits** - "Unsaon i-reset?" and "Paano mag-reset?" both become "How do I reset?"
5. **Natural responses** - AI responds in user's detected language

### Implementation

#### Query Preprocessor Service

```python
# backend/app/services/query_preprocessor.py

import hashlib
import json
from typing import Optional
from app.utils.redis import get_redis
from app.utils.llm_clients import LLMService

class QueryPreprocessor:
    """Normalize multilingual queries to English before embedding/search."""

    TRANSLATION_CACHE_TTL = 86400  # 24 hours

    SYSTEM_PROMPT = """You are a language detection and translation service for a support portal.
Analyze the user's query and respond with JSON only:

{
  "detected_language": "tagalog|cebuano|ilocano|bicolano|hiligaynon|english|taglish|bislish",
  "is_english": true/false,
  "english_query": "the query translated to English",
  "response_language": "language to respond in (same as detected)",
  "technical_terms_preserved": ["list", "of", "technical", "terms"]
}

Rules:
1. If already English, return original as english_query
2. Preserve technical terms without translation: BIR, SSS, PhilHealth, Pag-IBIG, TIN, DTR, payroll, etc.
3. Handle code-switching (Taglish, Bislish) naturally
4. Keep the intent and meaning exact - this is for support queries
5. Return ONLY valid JSON, no other text"""

    def __init__(self):
        self.llm = LLMService()
        self.redis = get_redis()

    def _get_cache_key(self, query: str) -> str:
        """Generate cache key for translation."""
        normalized = query.lower().strip()
        return f"translate:{hashlib.md5(normalized.encode()).hexdigest()[:16]}"

    async def normalize_query(self, query: str) -> dict:
        """
        Detect language and translate to English if needed.
        Returns dict with english_query for search and response_language for reply.
        """
        # Check translation cache
        cache_key = self._get_cache_key(query)
        cached = await self.redis.get(cache_key)
        if cached:
            return json.loads(cached)

        # Quick check: if query looks English, skip AI call
        if self._is_likely_english(query):
            result = {
                "detected_language": "english",
                "is_english": True,
                "english_query": query,
                "response_language": "english",
                "technical_terms_preserved": []
            }
            await self.redis.setex(cache_key, self.TRANSLATION_CACHE_TTL, json.dumps(result))
            return result

        # Use Gemini Flash-Lite for detection + translation (cheapest tier)
        response = await self.llm.simple_response(
            message=query,
            system_prompt=self.SYSTEM_PROMPT
        )

        try:
            result = json.loads(response)
        except json.JSONDecodeError:
            # Fallback: treat as English if parsing fails
            result = {
                "detected_language": "unknown",
                "is_english": True,
                "english_query": query,
                "response_language": "english",
                "technical_terms_preserved": []
            }

        # Cache for 24 hours
        await self.redis.setex(cache_key, self.TRANSLATION_CACHE_TTL, json.dumps(result))

        return result

    def _is_likely_english(self, query: str) -> bool:
        """Quick heuristic check to skip AI call for obvious English queries."""
        # Common Filipino/Cebuano markers
        filipino_markers = [
            'ako', 'ko', 'nako', 'mo', 'niya', 'namin', 'natin', 'nila',
            'ang', 'ng', 'sa', 'mga', 'na', 'pa', 'ba', 'po', 'opo',
            'paano', 'saan', 'kailan', 'sino', 'ano', 'bakit', 'magkano',
            'unsaon', 'asa', 'kanus-a', 'kinsa', 'unsa', 'ngano', 'pila',
            'kumusta', 'salamat', 'paki', 'pakiusap'
        ]

        query_lower = query.lower()
        words = query_lower.split()

        # If any Filipino marker found, not pure English
        for marker in filipino_markers:
            if marker in words:
                return False

        return True
```

#### Integration with Chat Endpoint

```python
# backend/app/routers/ai_v2.py (modified)

from app.services.query_preprocessor import QueryPreprocessor

@router.post("/chat")
async def chat(request: ChatRequest):
    preprocessor = QueryPreprocessor()

    # Step 1: Normalize query to English
    normalized = await preprocessor.normalize_query(request.message)

    # Step 2: Check response cache using ENGLISH query (higher hit rate)
    cache = AIResponseCache()
    cached_response = await cache.get(
        normalized["english_query"],  # Use translated version for cache
        request.user_id
    )
    if cached_response:
        return cached_response

    # Step 3: Use English query for embedding and vector search
    # ... vector search uses normalized["english_query"]

    # Step 4: Include response language in agent context
    agent_context = {
        "user_query": request.message,  # Original for reference
        "english_query": normalized["english_query"],  # For search
        "response_language": normalized["response_language"],  # For reply
        "detected_language": normalized["detected_language"]
    }

    # Step 5: Agent system prompt includes language instruction
    system_prompt = f"""
    {BASE_SYSTEM_PROMPT}

    IMPORTANT: The user's query was in {normalized['detected_language']}.
    You MUST respond in {normalized['response_language']}.
    Use natural, conversational {normalized['response_language']}.
    Technical terms (BIR, SSS, payroll, etc.) can remain in English.
    """

    # ... rest of agent execution
```

### Caching Strategy for Multilingual

```
REDIS CACHE STRUCTURE
─────────────────────

1. TRANSLATION CACHE
   Key: translate:{hash(original_query)[:16]}
   Value: {detected_language, english_query, response_language, ...}
   TTL: 24 hours
   Purpose: Avoid re-translating same queries

   Example:
   translate:a1b2c3d4e5f6g7h8 → {
     "detected_language": "cebuano",
     "english_query": "How do I reset my password?",
     "response_language": "cebuano"
   }

2. RESPONSE CACHE (keyed by ENGLISH query)
   Key: ai:resp:{hash(english_query)[:16]}:{user_id}
   Value: AI response content
   TTL: 1-3 hours
   Purpose: Same meaning = same response

   Benefit: These all hit the SAME cache:
   - "Unsaon nako i-reset ang password?" (Cebuano)
   - "Paano ko i-reset ang password ko?" (Tagalog)
   - "How do I reset my password?" (English)

   All translate to → "How do I reset my password?" → Same cache key!
```

### Cost Analysis

| Component | Cost per 1000 Queries | Notes |
|-----------|----------------------|-------|
| Translation (Gemini Flash-Lite) | ~$0.10 | Only for non-English, non-cached |
| Translation cache hits | $0.00 | 60-70% of queries after warm-up |
| Response cache hits (improved) | $0.00 | Higher hit rate due to normalization |
| **Net additional cost** | **~$0.03-0.05** | Most translations are cached |

**ROI of Translation Layer:**
- Enables support for ALL Philippine languages
- Increases response cache hit rate by ~15-20%
- Uses simple, fast 768-dim English embeddings
- Saves ~$20-40/mo on vector storage vs 1024-dim multilingual

### Supported Languages

| Language | Detection | Translation | Response Generation |
|----------|-----------|-------------|---------------------|
| English | ✅ Native | N/A | ✅ Native |
| Tagalog/Filipino | ✅ Excellent | ✅ Excellent | ✅ Excellent |
| Cebuano/Bisaya | ✅ Good | ✅ Good | ✅ Good |
| Ilocano | ✅ Good | ✅ Good | ✅ Good |
| Hiligaynon/Ilonggo | ✅ Good | ✅ Good | ✅ Good |
| Bicolano | ✅ Fair | ✅ Fair | ✅ Fair |
| Taglish (mixed) | ✅ Excellent | ✅ Excellent | ✅ Excellent |
| Bislish (mixed) | ✅ Good | ✅ Good | ✅ Good |

**Note:** Gemini and GPT models handle Philippine languages well because they're trained on diverse internet data including Filipino social media, news, and forums.

---

## Vector Database Strategy

### The Scale Challenge

Our architecture requires two distinct knowledge bases:

| Knowledge Base | Size | Growth Rate | Access Pattern |
|---------------|------|-------------|----------------|
| **Product KB** | ~10K vectors | Slow (manual updates) | Read-heavy, all users |
| **Client KB** | 10M-100M vectors | Fast (per-client content) | Read-heavy, per-client |

**Why this matters:**
- 10 products × 1,000+ clients × 1,000-10,000 docs/client = **10M-100M embeddings**
- pgvector works great up to ~1M vectors
- Beyond 1M, you need purpose-built vector infrastructure

### Hybrid Architecture: pgvector + Upstash Vector

```
                    VECTOR DATABASE ARCHITECTURE

┌─────────────────────────────────────────────────────────────┐
│                      PRODUCT KB                              │
│                  (Supabase pgvector)                         │
│  • ~10K vectors per product                                  │
│  • Product documentation, FAQs, guides                       │
│  • Shared across all clients                                 │
│  • Simple RLS by organization_id                             │
│  • Cost: Included in Supabase Pro                            │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│                       CLIENT KB                              │
│                   (Upstash Vector)                           │
│  • 10M+ vectors total                                        │
│  • Per-client: tickets, configs, uploaded docs               │
│  • Namespace per client: client_{uuid}                       │
│  • Metadata filtering: product_id, doc_type, timestamp       │
│  • Cost: Free tier + pay-per-query (~$20-50/mo at scale)     │
└─────────────────────────────────────────────────────────────┘
```

### Upstash Vector Architecture

#### Namespace Strategy

```
Index: abba-client-kb
├── Namespace: client_abc123
│   ├── Vector: {id: "ticket_001", product_id: "prod_A", ...}
│   ├── Vector: {id: "config_001", product_id: "prod_A", ...}
│   └── Vector: {id: "doc_001", product_id: "prod_B", ...}
├── Namespace: client_def456
│   ├── Vector: {id: "ticket_002", product_id: "prod_A", ...}
│   └── ...
└── ...
```

**Benefits:**
- **Perfect isolation**: Each client's data in separate namespace
- **Serverless**: Scales to zero, pay only for what you use
- **Fast queries**: DiskANN algorithm for high recall
- **Metadata filtering**: Filter by product_id within client namespace
- **Single vendor**: Same platform as Redis and QStash

#### Metadata Schema

```python
# Each vector stored with metadata
{
    "id": "ticket_12345",
    "vector": [0.123, 0.456, ...],  # 768 dimensions (all-mpnet-base-v2)
    "metadata": {
        "product_id": "prod_abc123",
        "doc_type": "ticket",           # ticket, config, uploaded_doc, conversation
        "content_preview": "User reported login issue...",
        "created_at": "2025-01-15T10:30:00Z",
        "updated_at": "2025-01-15T10:30:00Z",
        "source_id": "ticket_12345",    # Reference to source record
        "version": 1                     # For freshness tracking
    }
}
```

### Migration-Ready Implementation

We use an **abstraction layer** to allow easy switching between vector providers (Upstash, Pinecone, Qdrant, etc.).

#### Abstract Interface

```python
# backend/app/services/vector/base.py

from abc import ABC, abstractmethod
from typing import Optional
from dataclasses import dataclass

@dataclass
class VectorSearchResult:
    """Standardized result format across all providers"""
    id: str
    score: float
    content: str
    doc_type: Optional[str] = None
    product_id: Optional[str] = None
    source_id: Optional[str] = None
    created_at: Optional[str] = None
    metadata: Optional[dict] = None

class VectorStoreBase(ABC):
    """Abstract base class for vector store implementations.

    Implement this interface to add new vector providers (Pinecone, Qdrant, etc.)
    """

    @abstractmethod
    async def search(
        self,
        query_vector: list[float],
        namespace: str,
        top_k: int = 10,
        min_score: float = 0.3,
        filter_metadata: Optional[dict] = None
    ) -> list[VectorSearchResult]:
        """Search for similar vectors"""
        pass

    @abstractmethod
    async def upsert(
        self,
        vectors: list[dict],
        namespace: str
    ) -> None:
        """Insert or update vectors"""
        pass

    @abstractmethod
    async def delete(
        self,
        ids: list[str],
        namespace: str
    ) -> None:
        """Delete vectors by ID"""
        pass

    @abstractmethod
    async def delete_namespace(self, namespace: str) -> None:
        """Delete all vectors in a namespace"""
        pass
```

#### Upstash Vector Implementation (Default)

```python
# backend/app/services/vector/upstash_vector.py

from upstash_vector import Index
from app.config import settings
from .base import VectorStoreBase, VectorSearchResult

class UpstashVectorStore(VectorStoreBase):
    """Upstash Vector implementation - default provider"""

    def __init__(self):
        self.index = Index(
            url=settings.UPSTASH_VECTOR_URL,
            token=settings.UPSTASH_VECTOR_TOKEN
        )

    async def search(
        self,
        query_vector: list[float],
        namespace: str,
        top_k: int = 10,
        min_score: float = 0.3,
        filter_metadata: Optional[dict] = None
    ) -> list[VectorSearchResult]:
        """Search using Upstash Vector"""

        results = self.index.query(
            vector=query_vector,
            top_k=top_k,
            namespace=namespace,
            include_metadata=True,
            filter=self._build_filter(filter_metadata) if filter_metadata else None
        )

        return [
            VectorSearchResult(
                id=r.id,
                score=r.score,
                content=r.metadata.get("content_preview", ""),
                doc_type=r.metadata.get("doc_type"),
                product_id=r.metadata.get("product_id"),
                source_id=r.metadata.get("source_id"),
                created_at=r.metadata.get("created_at"),
                metadata=r.metadata
            )
            for r in results
            if r.score >= min_score
        ]

    async def upsert(self, vectors: list[dict], namespace: str) -> None:
        """Upsert vectors to Upstash"""
        self.index.upsert(
            vectors=[
                {
                    "id": v["id"],
                    "vector": v["vector"],
                    "metadata": v.get("metadata", {})
                }
                for v in vectors
            ],
            namespace=namespace
        )

    async def delete(self, ids: list[str], namespace: str) -> None:
        """Delete vectors by ID"""
        self.index.delete(ids=ids, namespace=namespace)

    async def delete_namespace(self, namespace: str) -> None:
        """Delete all vectors in namespace"""
        self.index.delete_namespace(namespace=namespace)

    def _build_filter(self, filter_metadata: dict) -> str:
        """Build Upstash filter string from metadata dict"""
        conditions = []
        for key, value in filter_metadata.items():
            if isinstance(value, list):
                # IN query
                values = ", ".join(f'"{v}"' for v in value)
                conditions.append(f'{key} IN ({values})')
            else:
                conditions.append(f'{key} = "{value}"')
        return " AND ".join(conditions)
```

#### Pinecone Implementation (Migration Option)

```python
# backend/app/services/vector/pinecone_vector.py

from pinecone import Pinecone
from app.config import settings
from .base import VectorStoreBase, VectorSearchResult

class PineconeVectorStore(VectorStoreBase):
    """Pinecone implementation - use if migrating from Upstash"""

    def __init__(self):
        self.pc = Pinecone(api_key=settings.PINECONE_API_KEY)
        self.index = self.pc.Index(settings.PINECONE_INDEX_NAME)

    async def search(
        self,
        query_vector: list[float],
        namespace: str,
        top_k: int = 10,
        min_score: float = 0.3,
        filter_metadata: Optional[dict] = None
    ) -> list[VectorSearchResult]:
        """Search using Pinecone"""

        results = self.index.query(
            vector=query_vector,
            top_k=top_k,
            namespace=namespace,
            include_metadata=True,
            filter=filter_metadata
        )

        return [
            VectorSearchResult(
                id=match.id,
                score=match.score,
                content=match.metadata.get("content_preview", ""),
                doc_type=match.metadata.get("doc_type"),
                product_id=match.metadata.get("product_id"),
                source_id=match.metadata.get("source_id"),
                created_at=match.metadata.get("created_at"),
                metadata=match.metadata
            )
            for match in results.matches
            if match.score >= min_score
        ]

    async def upsert(self, vectors: list[dict], namespace: str) -> None:
        """Upsert vectors to Pinecone"""
        self.index.upsert(
            vectors=[
                {
                    "id": v["id"],
                    "values": v["vector"],
                    "metadata": v.get("metadata", {})
                }
                for v in vectors
            ],
            namespace=namespace
        )

    async def delete(self, ids: list[str], namespace: str) -> None:
        """Delete vectors by ID"""
        self.index.delete(ids=ids, namespace=namespace)

    async def delete_namespace(self, namespace: str) -> None:
        """Delete all vectors in namespace"""
        self.index.delete(delete_all=True, namespace=namespace)
```

#### Factory Pattern for Provider Selection

```python
# backend/app/services/vector/factory.py

from app.config import settings
from .base import VectorStoreBase
from .upstash_vector import UpstashVectorStore

def get_vector_store() -> VectorStoreBase:
    """Factory function to get the configured vector store.

    To switch providers, change VECTOR_PROVIDER in settings:
    - "upstash" (default): Upstash Vector
    - "pinecone": Pinecone
    - "qdrant": Qdrant (implement QdrantVectorStore)
    """
    provider = settings.VECTOR_PROVIDER.lower()

    if provider == "upstash":
        return UpstashVectorStore()
    elif provider == "pinecone":
        from .pinecone_vector import PineconeVectorStore
        return PineconeVectorStore()
    elif provider == "qdrant":
        from .qdrant_vector import QdrantVectorStore
        return QdrantVectorStore()
    else:
        raise ValueError(f"Unknown vector provider: {provider}")

# Singleton instance
_vector_store: VectorStoreBase = None

def get_client_vector_store() -> VectorStoreBase:
    """Get singleton vector store instance"""
    global _vector_store
    if _vector_store is None:
        _vector_store = get_vector_store()
    return _vector_store
```

#### High-Level VectorSearchService

```python
# backend/app/services/vector_search.py

from app.config import settings
from app.utils.embeddings import EmbeddingService
from app.utils.supabase import get_supabase_client
from app.services.vector.factory import get_client_vector_store
from app.services.vector.base import VectorSearchResult
from datetime import datetime

class VectorSearchService:
    """Hybrid vector search across Product KB (pgvector) and Client KB (configurable)"""

    def __init__(self):
        self.embeddings = EmbeddingService()
        self.supabase = get_supabase_client()
        self.client_store = get_client_vector_store()

    async def search_product_kb(
        self,
        query: str,
        product_id: str,
        top_k: int = 5,
        threshold: float = 0.3
    ) -> list[dict]:
        """Search Product KB using pgvector (Supabase) - always local"""

        embedding = self.embeddings.generate(query)

        result = self.supabase.rpc(
            "match_product_docs",
            {
                "query_embedding": embedding,
                "match_threshold": threshold,
                "match_count": top_k,
                "filter_product_id": product_id
            }
        ).execute()

        return result.data

    async def search_client_kb(
        self,
        query: str,
        client_id: str,
        product_id: str = None,
        doc_types: list[str] = None,
        top_k: int = 10,
        min_score: float = 0.3
    ) -> list[VectorSearchResult]:
        """Search Client KB using configured provider (Upstash/Pinecone/etc.)"""

        embedding = self.embeddings.generate(query)
        namespace = f"client_{client_id}"

        # Build metadata filter
        filter_metadata = {}
        if product_id:
            filter_metadata["product_id"] = product_id
        if doc_types:
            filter_metadata["doc_type"] = doc_types

        return await self.client_store.search(
            query_vector=embedding,
            namespace=namespace,
            top_k=top_k,
            min_score=min_score,
            filter_metadata=filter_metadata if filter_metadata else None
        )

    async def upsert_client_vector(
        self,
        client_id: str,
        doc_id: str,
        content: str,
        metadata: dict
    ):
        """Add or update a vector in Client KB"""

        embedding = self.embeddings.generate(content)
        namespace = f"client_{client_id}"

        await self.client_store.upsert(
            vectors=[{
                "id": doc_id,
                "vector": embedding,
                "metadata": {
                    **metadata,
                    "content_preview": content[:500],
                    "updated_at": datetime.utcnow().isoformat()
                }
            }],
            namespace=namespace
        )

    async def delete_client_vectors(
        self,
        client_id: str,
        doc_ids: list[str] = None,
        delete_all: bool = False
    ):
        """Delete vectors from Client KB"""

        namespace = f"client_{client_id}"

        if delete_all:
            await self.client_store.delete_namespace(namespace)
        elif doc_ids:
            await self.client_store.delete(ids=doc_ids, namespace=namespace)
```

### Freshness Tracking

To ensure AI uses the most up-to-date information:

```python
# When upserting vectors, always include version and timestamp
metadata = {
    "version": current_version + 1,
    "updated_at": datetime.utcnow().isoformat(),
    "supersedes": previous_doc_id  # Optional: track what this replaces
}

# When searching, prefer recent content
results = await vector_service.search_client_kb(
    query=query,
    client_id=client_id,
    top_k=20  # Get more results
)

# Sort by freshness for tie-breaking
results.sort(key=lambda x: (x["score"], x.get("updated_at", "")), reverse=True)
return results[:10]  # Return top 10 after freshness sort
```

### Cost Comparison

| Scale | pgvector Only | Upstash Vector | Pinecone (if migrating) |
|-------|---------------|----------------|-------------------------|
| 1M vectors | $25 (Supabase Pro) | ~$10-20/mo | $70/mo |
| 10M vectors | Degraded performance | ~$30-50/mo | $70/mo |
| 100M vectors | Not viable | ~$100-150/mo | $250/mo |

**Recommendation:** Start with Upstash Vector (free tier includes 10K vectors, then pay-per-query). If you hit performance limits at 100M+ vectors or need specific Pinecone features, migrate using the abstraction layer.

---

## Implementation Phases

### Phase 1: Foundation (Week 1)
**Goal:** Dockerize and prepare for scaling

#### Tasks
- [ ] Create Dockerfile for backend
- [ ] Create docker-compose.yml for local development
- [ ] Add health check endpoint
- [ ] Configure environment variables properly
- [ ] Test Docker build locally

#### Deliverables

**Dockerfile:**
```dockerfile
# backend/Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Download embedding model at build time
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

# Copy application
COPY app/ ./app/

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Run with Gunicorn + Uvicorn workers
CMD ["gunicorn", "app.main:app", "-w", "2", "-k", "uvicorn.workers.UvicornWorker", "-b", "0.0.0.0:8000"]
```

**docker-compose.yml:**
```yaml
# docker-compose.yml
version: '3.8'

services:
  api:
    build: ./backend
    ports:
      - "8000:8000"
    environment:
      - SUPABASE_URL=${SUPABASE_URL}
      - SUPABASE_SERVICE_KEY=${SUPABASE_SERVICE_KEY}
      - OPENROUTER_API_KEY=${OPENROUTER_API_KEY}
      - MODEL_SIMPLE=${MODEL_SIMPLE}
      - MODEL_CLASSIFIER=${MODEL_CLASSIFIER}
      - MODEL_REASONING=${MODEL_REASONING}
      - MODEL_TOOLS=${MODEL_TOOLS}
      - UPSTASH_REDIS_URL=${UPSTASH_REDIS_URL}
      - FRONTEND_URL=${FRONTEND_URL}
      - PROJECT_NAME=${PROJECT_NAME}
    depends_on:
      - redis

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
```

**Health endpoint:**
```python
# backend/app/routers/health.py
from fastapi import APIRouter

router = APIRouter()

@router.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "version": "1.0.0"
    }
```

---

### Phase 2: Caching Layer (Week 2)
**Goal:** Add Redis caching to reduce AI calls and improve response times

#### Tasks
- [ ] Set up Upstash Redis account
- [ ] Install `upstash-redis` package
- [ ] Implement response caching service
- [ ] Add cache invalidation logic
- [ ] Implement rate limiting
- [ ] Add cache metrics/monitoring

#### Deliverables

**Redis client setup:**
```python
# backend/app/utils/redis.py
from upstash_redis import Redis
from app.config import settings

_redis_client = None

def get_redis() -> Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = Redis(
            url=settings.UPSTASH_REDIS_URL,
            token=settings.UPSTASH_REDIS_TOKEN
        )
    return _redis_client
```

**Response caching:**
```python
# backend/app/services/cache.py
import json
import hashlib
from typing import Optional
from app.utils.redis import get_redis

class AIResponseCache:
    TTL_SIMPLE = 3600      # 1 hour for simple responses
    TTL_COMPLEX = 1800     # 30 min for complex responses

    def __init__(self):
        self.redis = get_redis()

    def _make_key(self, message: str, user_id: str) -> str:
        normalized = message.lower().strip()[:200]  # Truncate for key
        return f"ai:resp:{hashlib.sha256(f'{normalized}:{user_id}'.encode()).hexdigest()[:16]}"

    async def get(self, message: str, user_id: str) -> Optional[dict]:
        key = self._make_key(message, user_id)
        cached = await self.redis.get(key)
        if cached:
            return json.loads(cached)
        return None

    async def set(self, message: str, user_id: str, response: dict, ttl: int = None):
        key = self._make_key(message, user_id)
        await self.redis.setex(
            key,
            ttl or self.TTL_SIMPLE,
            json.dumps(response)
        )
```

**Rate limiting:**
```python
# backend/app/middleware/rate_limit.py
from fastapi import HTTPException, Request
from app.utils.redis import get_redis

class RateLimiter:
    def __init__(self, requests_per_minute: int = 30):
        self.rpm = requests_per_minute
        self.redis = get_redis()

    async def check(self, user_id: str) -> bool:
        key = f"ratelimit:{user_id}"
        count = await self.redis.incr(key)

        if count == 1:
            await self.redis.expire(key, 60)

        if count > self.rpm:
            raise HTTPException(
                status_code=429,
                detail="Rate limit exceeded. Please wait a moment."
            )

        return True
```

---

### Phase 3: Tiered AI Models (Week 3)
**Goal:** Implement multi-model strategy for cost optimization via OpenRouter

#### Tasks
- [ ] Set up OpenRouter account and API key
- [ ] Install `openai` package (OpenRouter uses OpenAI-compatible API)
- [ ] Create unified LLM client with OpenRouter
- [ ] Create simple query detector
- [ ] Add model routing logic
- [ ] Test response quality across models
- [ ] Configure model fallbacks

#### Deliverables

**OpenRouter client setup:**
```python
# backend/app/utils/llm_clients.py
from openai import AsyncOpenAI
from app.config import settings
import logging

logger = logging.getLogger(__name__)

class OpenRouterClient:
    """Singleton OpenRouter client - unified access to all LLM providers"""

    _instance: AsyncOpenAI = None

    @classmethod
    def get_client(cls) -> AsyncOpenAI:
        if cls._instance is None:
            cls._instance = AsyncOpenAI(
                base_url="https://openrouter.ai/api/v1",
                api_key=settings.OPENROUTER_API_KEY,
                default_headers={
                    "HTTP-Referer": settings.FRONTEND_URL,
                    "X-Title": settings.PROJECT_NAME
                }
            )
            logger.info("OpenRouter client initialized")
        return cls._instance


def get_llm_client() -> AsyncOpenAI:
    return OpenRouterClient.get_client()


class LLMService:
    """Unified LLM service - all models through one interface"""

    # Model identifiers (OpenRouter format)
    MODEL_SIMPLE = "google/gemini-2.0-flash-lite-001"      # Tier 1
    MODEL_CLASSIFIER = "openai/gpt-4o-mini"                 # Tier 2
    MODEL_REASONING = "google/gemini-2.5-flash-preview"     # Tier 3 (no tools)
    MODEL_TOOLS = "anthropic/claude-sonnet-4"               # Tier 3 (with tools)

    def __init__(self):
        self.client = get_llm_client()

    async def simple_response(self, message: str, system_prompt: str) -> str:
        """Tier 1: Gemini Flash-Lite (~$0.08/$0.32 per 1M tokens)"""
        response = await self.client.chat.completions.create(
            model=self.MODEL_SIMPLE,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": message}
            ],
            max_tokens=1000
        )
        return response.choices[0].message.content

    async def classify_intent(self, message: str) -> dict:
        """Tier 2: GPT-4o Mini (~$0.16/$0.65 per 1M tokens)"""
        response = await self.client.chat.completions.create(
            model=self.MODEL_CLASSIFIER,
            messages=[
                {"role": "system", "content": "Classify intent as JSON: {intent, needs_tools, confidence}"},
                {"role": "user", "content": message}
            ],
            max_tokens=200,
            response_format={"type": "json_object"}
        )
        import json
        return json.loads(response.choices[0].message.content)

    async def complex_response(self, messages: list, system_prompt: str, tools: list = None):
        """Tier 3: Claude Sonnet (with tools) or Gemini Flash (without)"""
        model = self.MODEL_TOOLS if tools else self.MODEL_REASONING

        request = {
            "model": model,
            "messages": [{"role": "system", "content": system_prompt}] + messages,
            "max_tokens": 4096
        }

        if tools:
            request["tools"] = self._convert_tools(tools)

        return await self.client.chat.completions.create(**request)

    def _convert_tools(self, anthropic_tools: list) -> list:
        """Convert Anthropic tool format to OpenAI format"""
        return [{
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t.get("description", ""),
                "parameters": t.get("input_schema", {})
            }
        } for t in anthropic_tools]
```

**Query router:**
```python
# backend/app/agents/router.py
from enum import Enum
from app.utils.llm_clients import LLMClients
from app.services.cache import AIResponseCache

class QueryComplexity(Enum):
    SIMPLE = "simple"       # Gemini Flash-Lite
    MODERATE = "moderate"   # GPT-4o Mini + Gemini Flash
    COMPLEX = "complex"     # Claude Sonnet

class QueryRouter:
    SIMPLE_PATTERNS = [
        "hello", "hi", "hey", "thanks", "bye",
        "what is", "what are", "how do i", "where is",
        "can you", "please help"
    ]

    COMPLEX_INDICATORS = [
        "analyze", "compare", "calculate", "my data",
        "my account", "my orders", "transactions"
    ]

    def classify_complexity(self, message: str) -> QueryComplexity:
        message_lower = message.lower()

        # Check for complex indicators first
        if any(ind in message_lower for ind in self.COMPLEX_INDICATORS):
            return QueryComplexity.COMPLEX

        # Check for simple patterns
        if any(pat in message_lower for pat in self.SIMPLE_PATTERNS):
            if len(message.split()) < 15:  # Short messages
                return QueryComplexity.SIMPLE

        return QueryComplexity.MODERATE

    async def route_query(self, message: str, context: dict) -> dict:
        complexity = self.classify_complexity(message)

        if complexity == QueryComplexity.SIMPLE:
            return await self._handle_simple(message, context)
        elif complexity == QueryComplexity.MODERATE:
            return await self._handle_moderate(message, context)
        else:
            return await self._handle_complex(message, context)
```

---

### Phase 4: Background Jobs (Week 4)
**Goal:** Implement Upstash QStash for non-blocking AI processing (with migration-ready abstraction)

#### Tasks
- [ ] Set up Upstash QStash (same account as Redis/Vector)
- [ ] Install `upstash-qstash` package
- [ ] Create background job abstraction layer
- [ ] Implement AI processing functions
- [ ] Add SSE streaming for long responses
- [ ] Test end-to-end flow

#### Migration-Ready Background Job Architecture

Like vectors, we use an abstraction layer for background jobs to allow switching between providers.

**Abstract Interface:**
```python
# backend/app/services/jobs/base.py

from abc import ABC, abstractmethod
from typing import Any, Callable, Optional
from dataclasses import dataclass

@dataclass
class JobResult:
    """Standardized job result"""
    job_id: str
    status: str  # "queued", "processing", "completed", "failed"
    result: Optional[Any] = None
    error: Optional[str] = None

class BackgroundJobBase(ABC):
    """Abstract base class for background job implementations.

    Implement this interface to add new providers (Inngest, Temporal, etc.)
    """

    @abstractmethod
    async def enqueue(
        self,
        handler_url: str,
        payload: dict,
        delay_seconds: int = 0,
        retries: int = 3
    ) -> str:
        """Enqueue a job for background processing. Returns job ID."""
        pass

    @abstractmethod
    async def schedule(
        self,
        handler_url: str,
        payload: dict,
        cron: str
    ) -> str:
        """Schedule a recurring job with cron expression."""
        pass

    @abstractmethod
    async def get_status(self, job_id: str) -> JobResult:
        """Get the status of a job."""
        pass
```

**Upstash QStash Implementation (Default):**
```python
# backend/app/services/jobs/qstash.py

from upstash_qstash import Client
from app.config import settings
from .base import BackgroundJobBase, JobResult

class QStashJobService(BackgroundJobBase):
    """Upstash QStash implementation - default provider"""

    def __init__(self):
        self.client = Client(token=settings.QSTASH_TOKEN)
        self.base_url = settings.BACKEND_URL  # Your API base URL

    async def enqueue(
        self,
        handler_url: str,
        payload: dict,
        delay_seconds: int = 0,
        retries: int = 3
    ) -> str:
        """Enqueue a job to QStash"""

        full_url = f"{self.base_url}{handler_url}"

        response = self.client.publish_json(
            url=full_url,
            body=payload,
            delay=f"{delay_seconds}s" if delay_seconds > 0 else None,
            retries=retries
        )

        return response.message_id

    async def schedule(
        self,
        handler_url: str,
        payload: dict,
        cron: str
    ) -> str:
        """Schedule a recurring job"""

        full_url = f"{self.base_url}{handler_url}"

        schedule = self.client.schedules.create(
            destination=full_url,
            cron=cron,
            body=payload
        )

        return schedule.schedule_id

    async def get_status(self, job_id: str) -> JobResult:
        """Get job status from QStash"""
        # QStash doesn't have direct status lookup - status comes via callbacks
        # For now, return unknown status
        return JobResult(job_id=job_id, status="unknown")
```

**Inngest Implementation (Migration Option):**
```python
# backend/app/services/jobs/inngest_jobs.py

from inngest import Inngest
from app.config import settings
from .base import BackgroundJobBase, JobResult

class InngestJobService(BackgroundJobBase):
    """Inngest implementation - use if migrating from QStash"""

    def __init__(self):
        self.client = Inngest(
            app_id=settings.INNGEST_APP_ID,
            event_key=settings.INNGEST_EVENT_KEY
        )

    async def enqueue(
        self,
        handler_url: str,
        payload: dict,
        delay_seconds: int = 0,
        retries: int = 3
    ) -> str:
        """Send event to Inngest"""

        # Convert URL to event name (e.g., "/api/jobs/ai-chat" -> "jobs/ai-chat")
        event_name = handler_url.replace("/api/", "").replace("/", ".")

        result = await self.client.send(
            self.client.Event(
                name=event_name,
                data=payload
            )
        )

        return result.ids[0] if result.ids else "unknown"

    async def schedule(
        self,
        handler_url: str,
        payload: dict,
        cron: str
    ) -> str:
        """Schedule with Inngest (requires function decorator)"""
        # Inngest schedules are defined via decorators, not runtime
        raise NotImplementedError("Inngest schedules must be defined with decorators")

    async def get_status(self, job_id: str) -> JobResult:
        """Get job status from Inngest"""
        # Would require Inngest API call
        return JobResult(job_id=job_id, status="unknown")
```

**Factory Pattern:**
```python
# backend/app/services/jobs/factory.py

from app.config import settings
from .base import BackgroundJobBase
from .qstash import QStashJobService

def get_job_service() -> BackgroundJobBase:
    """Factory function to get the configured job service.

    To switch providers, change JOB_PROVIDER in settings:
    - "qstash" (default): Upstash QStash
    - "inngest": Inngest
    """
    provider = settings.JOB_PROVIDER.lower()

    if provider == "qstash":
        return QStashJobService()
    elif provider == "inngest":
        from .inngest_jobs import InngestJobService
        return InngestJobService()
    else:
        raise ValueError(f"Unknown job provider: {provider}")

# Singleton
_job_service: BackgroundJobBase = None

def get_background_jobs() -> BackgroundJobBase:
    """Get singleton job service instance"""
    global _job_service
    if _job_service is None:
        _job_service = get_job_service()
    return _job_service
```

**AI Chat Job Handler:**
```python
# backend/app/routers/jobs.py

from fastapi import APIRouter, Request, HTTPException
from app.agents.router import QueryRouter
from app.services.cache import AIResponseCache
from app.utils.supabase import get_supabase_client

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

@router.post("/ai-chat")
async def handle_ai_chat_job(request: Request):
    """
    Background job handler for AI chat processing.
    Called by QStash/Inngest with retries.
    """
    # Verify request is from QStash (optional but recommended)
    # signature = request.headers.get("Upstash-Signature")
    # verify_qstash_signature(signature, await request.body())

    data = await request.json()
    message = data["message"]
    user_id = data["user_id"]
    conversation_id = data["conversation_id"]

    # Check cache first
    cache = AIResponseCache()
    cached = await cache.get(message, user_id)
    if cached:
        return {"response": cached, "cached": True}

    # Route and process
    router = QueryRouter()
    response = await router.route_query(message, {"user_id": user_id})

    # Cache the response
    await cache.set(message, user_id, response)

    # Save to database
    supabase = get_supabase_client()
    supabase.table("messages").insert({
        "conversation_id": conversation_id,
        "content": response["content"],
        "sender_type": "ai"
    }).execute()

    # Notify client via Supabase Realtime (message saved triggers subscription)
    return {"response": response, "cached": False}
```

**FastAPI Integration:**
```python
# backend/app/routers/ai_v3.py

from fastapi import APIRouter
from app.services.jobs.factory import get_background_jobs

router = APIRouter()

@router.post("/chat")
async def chat(request: ChatRequest):
    """
    Send message for AI processing.
    Returns immediately, response delivered via Realtime.
    """
    jobs = get_background_jobs()

    # Enqueue background job
    job_id = await jobs.enqueue(
        handler_url="/api/jobs/ai-chat",
        payload={
            "message": request.message,
            "user_id": request.user_id,
            "conversation_id": request.conversation_id
        },
        retries=3
    )

    return {"status": "processing", "job_id": job_id}
```

---

### Phase 5: Infrastructure Scaling (Week 5)
**Goal:** Deploy scaled infrastructure

#### Tasks
- [ ] Upgrade Supabase to Pro plan
- [ ] Enable PgBouncer connection pooling
- [ ] Configure Railway for multiple replicas
- [ ] Set up monitoring and alerts
- [ ] Load testing
- [ ] Documentation

#### Railway Configuration

**railway.toml:**
```toml
[build]
builder = "dockerfile"
dockerfilePath = "backend/Dockerfile"

[deploy]
numReplicas = 2
healthcheckPath = "/health"
healthcheckTimeout = 10
restartPolicyType = "ON_FAILURE"
restartPolicyMaxRetries = 3

[service]
internalPort = 8000
```

#### Supabase Configuration

1. **Upgrade to Pro** ($25/month)
2. **Enable PgBouncer:**
   - Go to Project Settings → Database
   - Copy "Connection pooling" connection string
   - Update `SUPABASE_URL` to use pooler endpoint

**Updated connection:**
```python
# backend/app/config.py
class Settings(BaseSettings):
    # Use pooler connection for high concurrency
    SUPABASE_URL: str  # Should be: postgresql://...pooler.supabase.com:6543/postgres
    SUPABASE_DIRECT_URL: str  # For migrations: postgresql://...supabase.co:5432/postgres
```

---

### Phase 6: Optimization & Monitoring (Week 6)
**Goal:** Fine-tune and monitor production deployment

#### Tasks
- [ ] Implement logging and tracing
- [ ] Set up error alerting
- [ ] Create performance dashboard
- [ ] Optimize cache TTLs based on data
- [ ] Document runbooks
- [ ] Train team on new architecture

#### Monitoring Setup

**Logging:**
```python
# backend/app/utils/logging.py
import structlog
from app.config import settings

structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer()
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
)

logger = structlog.get_logger()
```

**Key metrics to track:**
| Metric | Target | Alert Threshold |
|--------|--------|-----------------|
| Response time (p95) | <3s | >5s |
| Cache hit rate | >25% | <15% |
| Error rate | <1% | >3% |
| AI API latency | <2s | >4s |
| DB connection pool | <80% | >90% |

---

## Service Recommendations

### Required Services

| Service | Purpose | Cost | Why |
|---------|---------|------|-----|
| **Upstash** | Redis + Vector + QStash | ~$30-60/mo total | Single vendor for caching, vectors, and background jobs |
| **OpenRouter** | Unified LLM access | ~5-10% markup | Single API key for all models, unified billing |
| **Supabase Pro** | Database + Realtime + Product KB | $25/mo | 500+ realtime connections, PgBouncer, pgvector |
| **Railway** | Backend hosting | ~$20-40/mo | Simple scaling, Docker support |

### Upstash Breakdown

| Service | Purpose | Cost |
|---------|---------|------|
| **Upstash Redis** | Caching, rate limiting, sessions | ~$10-15/mo |
| **Upstash Vector** | Client KB (10M+ vectors) | ~$15-30/mo |
| **Upstash QStash** | Background jobs, retries, cron | ~$5-15/mo (free tier: 500 msgs/day) |

**Why Upstash consolidation:**
- Single dashboard and billing
- Consistent APIs and SDKs
- True serverless - scales to zero
- Great for small teams (minimal ops)

### AI Models via OpenRouter

| Model (OpenRouter ID) | Purpose | Cost (per 1M tokens) |
|----------------------|---------|---------------------|
| `google/gemini-2.0-flash-lite-001` | Simple queries + **Multilingual translation** (Tier 1) | ~$0.08 / $0.32 |
| `openai/gpt-4o-mini` | Intent classification (Tier 2) | ~$0.16 / $0.65 |
| `google/gemini-2.5-flash-preview` | Complex reasoning without tools | ~$0.15 / $1.25 |
| `anthropic/claude-sonnet-4` | Complex reasoning with tools (Tier 3) | ~$3.15 / $15.75 |

**Note:** OpenRouter adds ~5-10% markup but provides unified billing, single API key, and built-in fallbacks.

**Multilingual Support:** Gemini Flash-Lite handles language detection and translation for Tagalog, Cebuano, Ilocano, Bicolano, Hiligaynon, and code-switching (Taglish/Bislish) at minimal cost (~$0.10 per 1000 translations).

### Migration Options (If Needed)

| Service | Purpose | When to Consider |
|---------|---------|------------------|
| **Pinecone** | Vector DB | At 100M+ vectors or need advanced features |
| **Inngest** | Background jobs | Need visual debugging, complex workflows |
| **Qdrant** | Vector DB | Self-hosting preference, cost optimization |

### Optional (Future)

| Service | Purpose | When to Add |
|---------|---------|-------------|
| **Helicone** | AI observability | When debugging AI issues |
| **Sentry** | Error tracking | When errors become common |
| **Datadog** | Full observability | At 500+ users |

---

## Cost Projections

### Monthly Costs by Scale

| Users | Messages/day | Current (All-Claude) | Optimized (Upstash) | Savings |
|-------|--------------|----------------------|---------------------|---------|
| 100 | 1,000 | $750 | $180 | 76% |
| 300 | 3,000 | $2,250 | $280 | 88% |
| 500 | 5,000 | $3,750 | $380 | 90% |
| 1,000 | 10,000 | $7,500 | $530 | 93% |

*Note: Optimized costs include full Upstash stack (~$40-60/mo) and infrastructure.*

### Cost Breakdown (1,000 users)

| Service | Monthly Cost |
|---------|--------------|
| **Infrastructure** | |
| Vercel (Frontend) | $0-20 |
| Railway (2 replicas) | $30-40 |
| Supabase Pro | $25 |
| **Upstash Platform** | |
| └─ Redis (caching + translation cache) | $10-15 |
| └─ Vector (Client KB, 768-dim) | $20-30 |
| └─ QStash (background jobs) | $5-15 |
| **Subtotal** | **$90-145** |
| | |
| **AI APIs (10K msgs/day)** | |
| Gemini Flash-Lite (70% simple + translation) | ~$75 |
| └─ Includes: Multilingual translation (~$10) | |
| GPT-4o Mini (22% classify+tools) | ~$100 |
| Gemini 2.5 Flash (5% reasoning) | ~$25 |
| Claude Sonnet 4 (3% fallback) | ~$75 |
| Cache savings (-25% response + translation) | -$70 |
| **Subtotal** | **~$205** |
| | |
| **Total** | **$295-350/mo** |

*Note: Translation costs are minimal (~$0.10/1000 queries) and mostly cached after initial translation.*

### Comparison: Upstash vs Pinecone+Inngest

| Component | Upstash Stack | Pinecone + Inngest |
|-----------|---------------|-------------------|
| Vector DB | $20-30/mo | $70/mo (Starter) |
| Background Jobs | $5-15/mo | $0 (free tier) |
| Redis | $10-15/mo | $10-15/mo |
| **Total** | **$35-60/mo** | **$80-85/mo** |
| Vendors | 1 | 3 |
| Dashboards | 1 | 3 |

**Upstash saves ~$30-40/mo** and consolidates to a single vendor.

### AI Cost Per Conversation

| Strategy | Cost/Conversation | 1000 Users Monthly |
|----------|-------------------|-------------------|
| All Claude (current) | $0.025-0.055 | $750-1,650 |
| Optimal Hybrid | $0.0045-0.008 | $135-240 |
| **Savings** | **80-85%** | **$600-1,400** |

### Break-Even Analysis

| Investment | One-Time Cost | Monthly Savings |
|------------|---------------|-----------------|
| Implementation (4-6 weeks dev time) | ~$15,000-25,000 | - |
| Monthly infrastructure increase | - | +$50 (Upstash) |
| AI cost reduction | - | -$600 to -$6,000 |
| **Net monthly benefit** | - | **$550-$5,950** |

**Payback period:** 3-5 weeks at 500+ users

---

## Risk Mitigation

### Technical Risks

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Model quality degradation | Medium | High | A/B test before full rollout, keep Sonnet fallback |
| Cache invalidation issues | Low | Medium | Conservative TTLs, manual invalidation endpoint |
| Upstash service issues | Low | Medium | Abstraction layer allows quick switch to Pinecone/Inngest |
| Rate limit exceeded | Medium | Medium | Implement queue with backoff |

### Operational Risks

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Complexity increase | Medium | Medium | Comprehensive documentation, runbooks |
| Debugging difficulty | Medium | Medium | Structured logging, tracing |
| Vendor lock-in | Low | Low | **Abstraction layers for vectors and jobs enable migration** |

### Rollback Plan

Each phase can be rolled back independently:

1. **Phase 1 (Docker):** Revert to direct deployment
2. **Phase 2 (Redis):** Bypass cache, continue without
3. **Phase 3 (Models):** Revert to Anthropic-only
4. **Phase 4 (QStash):** Fall back to synchronous processing
5. **Phase 5 (Scaling):** Reduce replicas to 1

### Migration Plan (If Needed)

If Upstash doesn't meet needs, switch providers with minimal code changes:

| Current | Migration Target | Effort | Steps |
|---------|-----------------|--------|-------|
| Upstash Vector | Pinecone | ~1 day | 1. Set VECTOR_PROVIDER=pinecone<br>2. Add Pinecone env vars<br>3. Export/import vectors |
| Upstash Vector | Qdrant | ~1 day | 1. Implement QdrantVectorStore<br>2. Set VECTOR_PROVIDER=qdrant |
| Upstash QStash | Inngest | ~2 days | 1. Set JOB_PROVIDER=inngest<br>2. Add Inngest env vars<br>3. Register Inngest functions |

---

## Success Metrics

### Performance KPIs

| Metric | Current | Target | Method |
|--------|---------|--------|--------|
| Concurrent users | ~50 | 500+ | Load testing |
| Response time (p95) | 5-15s | <3s | APM monitoring |
| Availability | ~99% | 99.9% | Uptime monitoring |
| Error rate | ~2% | <1% | Error tracking |

### Cost KPIs

| Metric | Current | Target | Method |
|--------|---------|--------|--------|
| Cost per conversation | $0.03-0.05 | <$0.01 | API billing |
| Monthly AI spend | $500-2000 | <$500 | Invoice tracking |
| Cache hit rate | 0% | >25% | Redis metrics |

### Quality KPIs

| Metric | Current | Target | Method |
|--------|---------|--------|--------|
| Response accuracy | Baseline | No degradation | User feedback, sampling |
| User satisfaction | Baseline | No degradation | NPS, support tickets |

---

## Financial & Operational Analysis

### Total Cost of Ownership (TCO)

#### Monthly Operational Costs by Scale

| Scale | Users | Infrastructure | AI APIs | **Total Monthly** | **Annual** |
|-------|-------|----------------|---------|-------------------|------------|
| **Startup** | 100 | $80-100 | $100-150 | **$180-250** | **$2,160-3,000** |
| **Growth** | 500 | $100-130 | $250-350 | **$350-480** | **$4,200-5,760** |
| **Scale** | 1,000 | $120-160 | $350-450 | **$470-610** | **$5,640-7,320** |
| **Enterprise** | 2,500 | $180-250 | $700-900 | **$880-1,150** | **$10,560-13,800** |

#### Infrastructure Cost Breakdown (Monthly)

| Component | Startup (100) | Growth (500) | Scale (1000) | Enterprise (2500) |
|-----------|---------------|--------------|--------------|-------------------|
| Supabase Pro | $25 | $25 | $25 | $75 (Team) |
| Railway (replicas) | $20-25 (1-2) | $30-40 (2) | $45-60 (2-3) | $80-120 (4-5) |
| Upstash Redis | $5-10 | $10-15 | $15-20 | $25-35 |
| Upstash Vector | $10-20 | $20-30 | $30-40 | $50-70 |
| Upstash QStash | $5-10 | $10-15 | $15-20 | $20-30 |
| Vercel (Frontend) | $0 | $0-20 | $20 | $20-40 |
| **Subtotal** | **$65-90** | **$95-145** | **$150-185** | **$270-370** |

#### AI API Cost Breakdown (Monthly at 30 msgs/user/day avg)

| Scale | Daily Messages | Flash-Lite (70%) | GPT-4o Mini (22%) | Claude Fallback (8%) | **Total** |
|-------|----------------|------------------|-------------------|----------------------|-----------|
| 100 users | 3,000 | $15 | $25 | $60 | **$100** |
| 500 users | 15,000 | $75 | $125 | $150 | **$350** |
| 1,000 users | 30,000 | $150 | $250 | $200 | **$600** |
| 2,500 users | 75,000 | $375 | $625 | $300 | **$1,300** |

*Note: Claude fallback percentage decreases as model routing improves with real-world data.*

### One-Time Implementation Costs

| Phase | Effort (Hours) | Developer Cost (@$75/hr) | Notes |
|-------|----------------|--------------------------|-------|
| Phase 1: Dockerization | 16-24 | $1,200-1,800 | Foundation work |
| Phase 2: Caching Layer | 24-32 | $1,800-2,400 | Upstash Redis integration |
| Phase 3: Tiered AI Models | 40-56 | $3,000-4,200 | OpenRouter + model routing |
| Phase 4: Background Jobs | 32-48 | $2,400-3,600 | QStash + async processing |
| Phase 5: Infrastructure | 24-32 | $1,800-2,400 | Scaling + deployment |
| Phase 6: Optimization | 24-32 | $1,800-2,400 | Monitoring + tuning |
| **Total** | **160-224 hrs** | **$12,000-16,800** | ~4-6 weeks |

### Pros and Cons Analysis

#### Pros

| Advantage | Impact | Financial Benefit |
|-----------|--------|-------------------|
| **80-85% AI cost reduction** | High | Save $600-6,000/mo at scale |
| **10x capacity increase** | High | Support 500-1000 concurrent users without proportional cost increase |
| **Single vendor (Upstash)** | Medium | Simplified billing, one dashboard, reduced vendor management overhead |
| **Migration-ready architecture** | Medium | Abstraction layers allow switching providers without code rewrites (1-2 day migration) |
| **Horizontal scaling** | High | Add capacity linearly; 2x users ≠ 2x cost |
| **Response caching** | Medium | 20-30% reduction in AI calls = $50-150/mo savings |
| **Local embeddings** | Medium | Zero embedding API costs ($0 vs $50-200/mo for OpenAI embeddings) |
| **Async processing** | High | Better UX, no request timeouts, improved error recovery |

#### Cons

| Disadvantage | Impact | Mitigation Cost |
|--------------|--------|-----------------|
| **Increased complexity** | Medium | ~8-16 hours/month additional DevOps time ($600-1,200/mo) |
| **Multiple services to monitor** | Medium | Consider Datadog/Sentry at scale (+$50-100/mo) |
| **Learning curve** | Low | 1-2 weeks team ramp-up (one-time) |
| **Potential quality degradation** | Medium | A/B testing infrastructure (+$0-50/mo) |
| **Vendor dependencies** | Low | Mitigated by abstraction layers |
| **Cold start latency (serverless)** | Low | Upstash has <100ms cold starts; acceptable |
| **OpenRouter markup** | Low | 5-10% markup offset by operational simplicity |

### Risk Mitigation with Financial Impact

| Risk | Probability | Financial Impact | Mitigation Strategy | Mitigation Cost |
|------|-------------|------------------|---------------------|-----------------|
| **Model quality degradation** | 30% | -10-20% user satisfaction, potential churn | A/B testing, gradual rollout, Claude fallback threshold tuning | $0-50/mo (testing tools) |
| **Upstash downtime** | 5% | $500-2,000 lost revenue per hour | Implement circuit breakers, fallback to synchronous processing | $0 (code patterns) |
| **Cache stampede** | 15% | Temporary AI cost spike 2-3x | Implement cache warming, staggered TTLs, lock mechanisms | $0 (code patterns) |
| **Vector DB scaling issues** | 10% | Degraded search quality at 50M+ vectors | Monitor query latency, have Pinecone migration ready | $0-70/mo (Pinecone standby) |
| **Rate limiting (AI APIs)** | 20% | Request failures, degraded UX | Implement request queuing, multiple API keys, backoff | $0 (code patterns) |
| **Security breach** | 2% | $10,000-100,000+ (depending on data exposed) | Implement proper JWT validation, RLS enforcement, security audits | $500-2,000/year (audits) |

### Potential Savings Analysis

#### vs. Current Architecture (All-Claude, Single Instance)

| Metric | Current | Proposed | Annual Savings |
|--------|---------|----------|----------------|
| AI cost per 1000 convos | $28.00 | $4.30 | **$8,500+** (at 1000 users) |
| Infrastructure (1000 users) | $150/mo* | $150/mo | $0 |
| Embedding API costs | $50-100/mo | $0 | **$600-1,200** |
| Downtime costs (estimated) | $200/mo | $50/mo | **$1,800** |
| **Total Annual Savings** | | | **$10,900-11,500** |

*Current infrastructure would need significant upgrades to support 1000 users; estimate assumes similar spend.

#### vs. Alternative Architectures

| Alternative | Monthly Cost | vs. Proposed | Trade-offs |
|-------------|--------------|--------------|------------|
| **All-Claude (current)** | $750-2,000 | +$400-1,500/mo | Higher quality, much higher cost |
| **Pinecone + Inngest** | $80-85 infra | +$30-40/mo | More features, more vendors |
| **Self-hosted (K8s + Qdrant)** | $300-500 | +$150-350/mo | Full control, high DevOps burden |
| **Proposed (Upstash stack)** | $150-185 | Baseline | Balanced cost/complexity |

### Manpower Optimization

#### Current State (Estimated)

| Role | Hours/Week | Cost/Month |
|------|------------|------------|
| Backend Developer | 15-20 | $4,500-6,000 |
| DevOps/Infrastructure | 5-10 | $1,500-3,000 |
| AI/ML Engineering | 5-8 | $2,000-3,200 |
| **Total** | **25-38 hrs** | **$8,000-12,200** |

#### Post-Implementation (Projected)

| Role | Hours/Week | Cost/Month | Change |
|------|------------|------------|--------|
| Backend Developer | 10-15 | $3,000-4,500 | -33% |
| DevOps/Infrastructure | 3-5 | $900-1,500 | -50% |
| AI/ML Engineering | 2-4 | $800-1,600 | -50% |
| **Total** | **15-24 hrs** | **$4,700-7,600** | **-38%** |

#### Manpower Savings Breakdown

| Optimization | Hours Saved/Week | Annual Savings |
|--------------|------------------|----------------|
| **Automated scaling** (Railway replicas) | 2-4 | $4,800-9,600 |
| **Unified monitoring** (single Upstash dashboard) | 2-3 | $4,800-7,200 |
| **Simplified deployment** (Docker + Railway) | 1-2 | $2,400-4,800 |
| **Reduced debugging** (structured logging, caching) | 2-3 | $4,800-7,200 |
| **Less AI tuning** (established routing patterns) | 1-2 | $2,400-4,800 |
| **Total** | **8-14 hrs** | **$19,200-33,600** |

### ROI Summary

#### First Year

| Category | Amount |
|----------|--------|
| **Implementation Cost** | -$12,000 to -$16,800 |
| **AI Cost Savings** | +$7,200 to +$10,800 |
| **Infrastructure (neutral)** | $0 |
| **Manpower Savings** | +$19,200 to +$33,600 |
| **Avoided Downtime** | +$1,800 |
| **Net First Year ROI** | **+$16,200 to +$29,400** |

#### Subsequent Years

| Category | Annual Amount |
|----------|---------------|
| AI Cost Savings | +$8,500 to +$12,000 |
| Manpower Savings | +$19,200 to +$33,600 |
| Avoided Downtime | +$1,800 |
| **Net Annual Savings** | **+$29,500 to +$47,400** |

### Recommendations

#### Immediate Actions (High ROI, Low Risk)

1. **Phase 2 (Caching)**: Implement first - immediate 20-30% AI cost reduction with minimal risk
2. **Phase 3 (Tiered Models)**: Second priority - 70%+ of total AI savings
3. **Local embeddings**: Already implemented - continue using (zero API cost)

#### Deferred Actions (Monitor First)

1. **Phase 4 (Background Jobs)**: Implement when response times become problematic (>5s p95)
2. **Phase 5 (Multi-replica)**: Add replicas when concurrent users exceed 200
3. **Pinecone migration**: Only if Upstash Vector shows >500ms query times at 50M+ vectors

#### Cost Control Measures

1. **Set AI budget alerts**: Alert at 80% of expected monthly spend
2. **Monitor cache hit rates**: Target >25%; if lower, review caching strategy
3. **Track model fallback rates**: If Claude fallback exceeds 10%, tune routing logic
4. **Review monthly**: Quarterly cost reviews to optimize model mix

---

## Appendix

### A. Environment Variables

```bash
# Backend Environment Variables

# Supabase (Database + Product KB)
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_SERVICE_KEY=xxx
SUPABASE_POOLER_URL=postgresql://...pooler.supabase.com:6543/postgres

# ============================================
# UPSTASH PLATFORM (Redis + Vector + QStash)
# ============================================

# Upstash Redis (caching, rate limiting)
UPSTASH_REDIS_URL=https://xxx.upstash.io
UPSTASH_REDIS_TOKEN=xxx

# Upstash Vector (Client KB)
UPSTASH_VECTOR_URL=https://xxx-vector.upstash.io
UPSTASH_VECTOR_TOKEN=xxx

# Upstash QStash (background jobs)
QSTASH_TOKEN=xxx
QSTASH_CURRENT_SIGNING_KEY=xxx  # For verifying incoming requests
QSTASH_NEXT_SIGNING_KEY=xxx

# Provider selection (for migration-ready architecture)
VECTOR_PROVIDER=upstash   # Options: upstash, pinecone, qdrant
JOB_PROVIDER=qstash       # Options: qstash, inngest

# ============================================
# MIGRATION OPTIONS (only if switching providers)
# ============================================

# Pinecone (if VECTOR_PROVIDER=pinecone)
# PINECONE_API_KEY=pc-xxxxxxxxxxxxx
# PINECONE_INDEX_NAME=abba-client-kb

# Inngest (if JOB_PROVIDER=inngest)
# INNGEST_APP_ID=abba-support-portal
# INNGEST_EVENT_KEY=xxx
# INNGEST_SIGNING_KEY=xxx

# ============================================
# AI / LLM Configuration
# ============================================

# OpenRouter (unified LLM access)
OPENROUTER_API_KEY=sk-or-v1-xxxxxxxxxxxxx

# Model configuration (OpenRouter model IDs)
MODEL_SIMPLE=google/gemini-2.0-flash-lite-001
MODEL_CLASSIFIER=openai/gpt-4o-mini
MODEL_REASONING=google/gemini-2.5-flash-preview
MODEL_TOOLS=anthropic/claude-sonnet-4

# ============================================
# App Configuration
# ============================================
ENVIRONMENT=production
LOG_LEVEL=INFO
BACKEND_URL=https://your-api.railway.app  # Required for QStash callbacks
FRONTEND_URL=https://your-app.vercel.app
PROJECT_NAME=ABBA Support Portal
```

### B. New Dependencies

```txt
# requirements.txt additions

# ============================================
# Upstash Platform (primary - all three services)
# ============================================
upstash-redis>=1.0.0        # Caching, rate limiting
upstash-vector>=0.5.0       # Client KB vectors
upstash-qstash>=2.0.0       # Background jobs

# ============================================
# AI / LLM
# ============================================
openai>=1.0.0               # OpenRouter uses OpenAI-compatible SDK

# ============================================
# Monitoring
# ============================================
structlog>=23.0.0

# ============================================
# Migration Options (install only if switching)
# ============================================
# pinecone-client>=3.0.0    # If VECTOR_PROVIDER=pinecone
# inngest>=0.4.0            # If JOB_PROVIDER=inngest
# qdrant-client>=1.0.0      # If VECTOR_PROVIDER=qdrant

# Note: No need for anthropic or google-generativeai packages
# OpenRouter provides unified access via OpenAI SDK
```

### C. Quick Reference Commands

```bash
# Local development
docker-compose up -d

# Build and test
docker build -t abba-backend ./backend
docker run -p 8000:8000 --env-file .env abba-backend

# Railway deployment
railway up

# Check logs
railway logs

# Scale replicas
railway scale web=3
```

---

## Next Steps

1. **Review this plan** with team
2. **Set up Upstash account** (https://upstash.com):
   - Create Redis database
   - Create Vector index (768 dimensions, COSINE metric)
   - Enable QStash
   - All three services in one dashboard!
3. **Set up OpenRouter** (https://openrouter.ai):
   - Create account
   - Add $20-50 credits for testing
4. **Begin Phase 1** (Dockerization)
5. **Schedule weekly check-ins** to track progress

### Migration Preparation (Optional)

If you anticipate needing to switch providers later:
- Keep Pinecone/Inngest account credentials ready
- Test abstraction layer with both providers in staging
- Document any provider-specific features you rely on

---

*Document Version: 2.2*
*Last Updated: December 2025*
*Author: Claude Code Assistant*

### Changelog
- **v2.2**: Added Multilingual Support Strategy section with AI-powered translation layer for Philippine languages (Tagalog, Cebuano, Ilocano, Bicolano, Hiligaynon, Taglish, Bislish). Updated embedding model to all-mpnet-base-v2 (768 dimensions). Updated request flow diagram to include translation step. Added translation caching strategy.
- **v2.1**: Added comprehensive Financial & Operational Analysis section with TCO, ROI, pros/cons, risk mitigation strategies, and manpower optimization projections
