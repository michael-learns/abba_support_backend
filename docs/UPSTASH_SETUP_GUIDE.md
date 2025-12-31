## Upstash Platform Setup Guide

**Complete guide for Redis, Vector, and QStash integration**

---

## Table of Contents

1. [Overview](#overview)
2. [Why Upstash?](#why-upstash)
3. [Service Breakdown](#service-breakdown)
4. [Step-by-Step Setup](#step-by-step-setup)
5. [Configuration](#configuration)
6. [Testing](#testing)
7. [Usage Examples](#usage-examples)
8. [Troubleshooting](#troubleshooting)
9. [Cost Estimates](#cost-estimates)

---

## Overview

The ABBA Support Portal uses **three Upstash services** for scalability:

| Service | Purpose | When to Use |
|---------|---------|-------------|
| **Redis** | Caching + Rate Limiting | Active now - reduces AI costs |
| **Vector** | Client KB Search (10M+ vectors) | When scaling to 1000+ clients |
| **QStash** | Background Jobs + Cron | When requests take >30 seconds |

All three are **serverless** and **pay-per-use**, perfect for gradual scaling.

---

## Why Upstash?

✅ **Serverless** - No infrastructure management
✅ **Pay-per-use** - No idle costs
✅ **Global edge** - Low latency worldwide
✅ **Generous free tier** - Test without paying
✅ **Single vendor** - One dashboard, one billing

---

## Service Breakdown

### 1. Upstash Redis (Caching + Rate Limiting)

**What it does:**
- Caches AI responses to reduce API costs (80-85% savings)
- Implements rate limiting to prevent abuse
- Stores session data

**Free tier:**
- 10,000 commands/day
- 256 MB storage
- Single region

**When to enable:** **NOW** - Immediate cost savings

---

### 2. Upstash Vector (Client Knowledge Base)

**What it does:**
- Semantic search over conversation history
- Scales to 10M+ vectors (vs pgvector's ~100K limit)
- Client-specific search with metadata filtering

**Architecture decision:**
- **Product KB** (docs, FAQs): pgvector in Supabase (~10K vectors, slow-changing)
- **Client KB** (conversations): Upstash Vector (~10M+ vectors, frequently updated)

**Free tier:**
- 10,000 vectors
- 100,000 queries/month

**When to enable:** When conversation search becomes slow (100+ clients with 1000+ messages)

---

### 3. Upstash QStash (Background Jobs)

**What it does:**
- Offloads long-running tasks (AI chat, summarization)
- Automatic retries with exponential backoff
- Scheduled jobs (cron)
- Prevents request timeouts

**Free tier:**
- 500 messages/day
- 3 schedules

**When to enable:** When AI responses take >30 seconds or you need scheduled tasks

---

## Step-by-Step Setup

### Prerequisites

```bash
# Install packages
pip install upstash-redis upstash-vector qstash

# Or update from requirements.txt
pip install -r requirements.txt
```

---

### 1. Upstash Redis Setup

#### Create Database

1. Go to [console.upstash.com/redis](https://console.upstash.com/redis)
2. Click **Create Database**
3. Choose:
   - **Name:** `abba-support-cache`
   - **Region:** Closest to your backend (e.g., `us-east-1`)
   - **Type:** Regional (or Global for multi-region)
4. Click **Create**

#### Get Credentials

After creation, click on your database and copy:
- **REST URL** (e.g., `https://xxx-yyy.upstash.io`)
- **REST TOKEN** (starts with `Axx...`)

#### Add to `.env`

```bash
# Upstash Redis
UPSTASH_REDIS_URL=https://your-db-name.upstash.io
UPSTASH_REDIS_TOKEN=Axx...your-token
CACHE_ENABLED=true
RATE_LIMIT_REQUESTS_PER_MINUTE=60
```

#### Test

```bash
# Start server
uvicorn app.main:app --reload

# Check logs for:
# "Upstash Redis client initialized successfully"

# Test cache health
curl http://localhost:8000/api/cache/health

# Test set/get
curl "http://localhost:8000/api/cache/test/set?key=hello&value=world" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"

curl "http://localhost:8000/api/cache/test/get?key=hello" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

---

### 2. Upstash Vector Setup

#### Create Index

1. Go to [console.upstash.com/vector](https://console.upstash.com/vector)
2. Click **Create Index**
3. Choose:
   - **Name:** `abba-client-kb`
   - **Dimensions:** `384` (matches `sentence-transformers/all-MiniLM-L6-v2`)
   - **Similarity Function:** `COSINE`
   - **Region:** Same as Redis
4. Click **Create**

#### Get Credentials

After creation, copy:
- **Endpoint URL** (e.g., `https://xxx-yyy.upstash.io`)
- **Token** (starts with `Axx...`)

#### Add to `.env`

```bash
# Upstash Vector
UPSTASH_VECTOR_URL=https://your-index-name.upstash.io
UPSTASH_VECTOR_TOKEN=Axx...your-token
VECTOR_PROVIDER=upstash
```

#### Test

```bash
# Run integration tests
python scripts/tests/test_upstash_integration.py

# Or test via API
curl http://localhost:8000/health/ready
```

---

### 3. Upstash QStash Setup

#### Get Credentials

1. Go to [console.upstash.com/qstash](https://console.upstash.com/qstash)
2. Copy:
   - **QSTASH_TOKEN** (starts with `eyJ...`)
   - **QSTASH_CURRENT_SIGNING_KEY** (starts with `sig_...`)
   - **QSTASH_NEXT_SIGNING_KEY** (starts with `sig_...`)

#### Add to `.env`

```bash
# Upstash QStash
QSTASH_TOKEN=eyJ...your-qstash-token
QSTASH_CURRENT_SIGNING_KEY=sig_...current-key
QSTASH_NEXT_SIGNING_KEY=sig_...next-key
JOB_PROVIDER=qstash

# IMPORTANT: Set your deployed backend URL
BACKEND_URL=https://your-backend.railway.app
```

**Note:** QStash sends HTTP POST requests to your backend. In local development, jobs won't deliver unless you use a tunnel (ngrok, localtunnel, etc.) or test after deployment.

#### Test (after deployment)

```bash
# Trigger a test job
curl -X POST "http://localhost:8000/api/jobs/trigger/reindex-conversation?conversation_id=test_conv_123" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"

# Check QStash dashboard
# Visit console.upstash.com/qstash to see job status
```

---

## Configuration

### Full `.env` Example

```bash
# ============================================
# Upstash Platform Configuration
# ============================================

# Upstash Redis (Caching + Rate Limiting)
UPSTASH_REDIS_URL=https://abba-support-cache.upstash.io
UPSTASH_REDIS_TOKEN=Axx...
CACHE_ENABLED=true
RATE_LIMIT_REQUESTS_PER_MINUTE=60

# Upstash Vector (Client Knowledge Base)
UPSTASH_VECTOR_URL=https://abba-client-kb.upstash.io
UPSTASH_VECTOR_TOKEN=Axx...
VECTOR_PROVIDER=upstash

# Upstash QStash (Background Jobs)
QSTASH_TOKEN=eyJ...
QSTASH_CURRENT_SIGNING_KEY=sig_...
QSTASH_NEXT_SIGNING_KEY=sig_...
JOB_PROVIDER=qstash
BACKEND_URL=https://your-backend.railway.app
```

---

## Testing

### 1. Integration Tests

Run comprehensive integration tests:

```bash
python scripts/tests/test_upstash_integration.py
```

Expected output:
```
==============================================================
Upstash Integration Tests
==============================================================

Configuration:
  Redis URL: ✓
  Vector URL: ✓
  QStash Token: ✓

Running tests...

Redis Tests:
✓ Redis Connection
✓ Redis Set/Get
✓ Cache Service

Vector Tests:
✓ Vector Connection
✓ Vector Upsert/Query
✓ Client KB Service

QStash Tests:
✓ QStash Connection
⊘ QStash Enqueue: Backend URL not accessible (expected in local testing)

==============================================================
Test Summary: 8 total
  ✓ Passed: 7
  ✗ Failed: 0
  ⊘ Skipped: 1
==============================================================
```

### 2. Health Checks

```bash
# Overall health
curl http://localhost:8000/health/ready

# Cache-specific health
curl http://localhost:8000/api/cache/health
```

### 3. Manual Tests

#### Redis Cache

```bash
# Get cache stats
curl "http://localhost:8000/api/cache/stats" \
  -H "Authorization: Bearer YOUR_JWT"

# Invalidate all cache
curl -X POST "http://localhost:8000/api/cache/invalidate?pattern=*" \
  -H "Authorization: Bearer YOUR_JWT"
```

#### Vector Search

```bash
# This requires actual conversation data
# After indexing messages, search via Client KB MCP tool
```

#### QStash Jobs

```bash
# List schedules
curl "http://localhost:8000/api/jobs/schedules" \
  -H "Authorization: Bearer YOUR_JWT"

# Trigger summary job
curl -X POST "http://localhost:8000/api/jobs/trigger/reindex-conversation?conversation_id=CONV_ID" \
  -H "Authorization: Bearer YOUR_JWT"
```

---

## Usage Examples

### 1. Using Redis Cache

```python
from app.services.cache import get_cache

# In your AI chat endpoint
cache = get_cache()

# Check cache first
cached = await cache.get(message, context={"client_id": client_id})

if cached:
    return cached  # Instant response!

# If not cached, generate response
response = await ai_agent.run(message)

# Cache for next time
await cache.set(message, response, context={"client_id": client_id}, response_type="faq")
```

### 2. Using Vector Search

```python
from app.services.client_kb_vector import get_client_kb_service

kb_service = get_client_kb_service()

# Index new message
await kb_service.index_message(
    message_id=msg_id,
    conversation_id=conv_id,
    client_id=client_id,
    organization_id=org_id,
    content="How do I reset my password?",
    created_at=datetime.utcnow()
)

# Search client history
results = await kb_service.search_client_history(
    client_id=client_id,
    organization_id=org_id,
    query="password problems",
    top_k=5
)
```

### 3. Using QStash Jobs

```python
from app.services.jobs import get_background_jobs

jobs = get_background_jobs()

# Enqueue a job
job_id = await jobs.enqueue(
    handler_url="/api/jobs/conversation-summary",
    payload={"conversation_id": conv_id},
    delay_seconds=0,  # Execute immediately
    retries=3
)

# Schedule a cron job
schedule_id = await jobs.schedule(
    handler_url="/api/jobs/daily-report",
    payload={"type": "analytics"},
    cron="0 0 * * *"  # Daily at midnight
)
```

---

## Troubleshooting

### Redis Connection Errors

**Error:** `Redis not configured - caching disabled`

**Solution:**
- Check `UPSTASH_REDIS_URL` and `UPSTASH_REDIS_TOKEN` in `.env`
- Ensure no typos in environment variables
- Restart server after updating `.env`

---

### Vector Index Errors

**Error:** `upstash-vector package not installed`

**Solution:**
```bash
pip install upstash-vector
```

**Error:** `Vector dimension mismatch`

**Solution:**
- Verify index dimension is `384`
- Check embedding model matches `sentence-transformers/all-MiniLM-L6-v2`

---

### QStash Delivery Failures

**Error:** Jobs not being delivered

**Possible causes:**
1. `BACKEND_URL` not set or incorrect
2. Backend not publicly accessible (firewall/local-only)
3. QStash signature verification failing

**Solutions:**
- Verify `BACKEND_URL` matches your deployed backend URL
- Check QStash dashboard logs at [console.upstash.com/qstash](https://console.upstash.com/qstash)
- Ensure signature keys are correct in `.env`
- In development, skip signature verification (set `ENVIRONMENT=development`)

---

### Cache Not Working

**Error:** Cache hit rate is 0%

**Possible causes:**
1. `CACHE_ENABLED=false` in config
2. Redis connection failing silently
3. Query variations preventing cache hits

**Solutions:**
- Check `CACHE_ENABLED=true` in `.env`
- Review Redis health: `/api/cache/health`
- Check cache stats: `/api/cache/stats`
- Verify AI responses are being cached (not all responses are cacheable)

---

## Cost Estimates

### Free Tier Limits

| Service | Free Tier | Estimated Capacity |
|---------|-----------|-------------------|
| **Redis** | 10K cmds/day, 256 MB | ~1000 requests/day with caching |
| **Vector** | 10K vectors, 100K queries/month | ~50 clients with 200 messages each |
| **QStash** | 500 msgs/day | ~500 background jobs/day |

### Paid Tier (Pay-As-You-Go)

Estimated costs at **1000 concurrent users**:

| Service | Usage | Monthly Cost |
|---------|-------|-------------|
| **Redis** | 1M commands, 1 GB | ~$10 |
| **Vector** | 100K vectors, 1M queries | ~$20 |
| **QStash** | 50K messages | ~$5 |
| **Total** | - | **~$35/month** |

**Compare to alternatives:**
- Redis Cloud: ~$40/month (same specs)
- Pinecone: ~$70/month (100K vectors)
- Inngest: ~$20/month (50K jobs)
- **Upstash Total: ~$35/month** ✓

---

## Next Steps

1. ✅ **Enable Redis now** - Immediate cost savings from caching
2. ⏳ **Monitor performance** - Use `/health/ready` and cache stats
3. 📊 **Scale when needed:**
   - Enable Vector when conversation search slows down
   - Enable QStash when requests timeout
4. 🔄 **Optimize over time:**
   - Tune cache TTLs based on hit rate
   - Adjust rate limits based on usage patterns
   - Monitor QStash delivery times

---

## API Endpoints Reference

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/cache/health` | GET | Redis health check |
| `/api/cache/stats` | GET | Cache hit/miss statistics |
| `/api/cache/invalidate` | POST | Clear cache (pattern-based) |
| `/api/jobs/trigger/reindex-conversation` | POST | Reindex conversation vectors |
| `/api/jobs/status/{job_id}` | GET | Get job status |
| `/api/jobs/schedules` | GET | List cron schedules |
| `/health/ready` | GET | Check all services |

---

## Support

- **Upstash Docs:** [docs.upstash.com](https://docs.upstash.com)
- **Upstash Discord:** [discord.gg/upstash](https://discord.gg/upstash)
- **GitHub Issues:** File issues for bugs/feature requests

---

**Last Updated:** December 2024
**Version:** 1.0.0
