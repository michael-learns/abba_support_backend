# Orchestrator Model Comparison: Claude vs Gemini

## The Question

For the orchestrator (intent classifier), should we use:
- **Claude Haiku** (current plan)
- **Gemini Flash** (cheaper!)
- **GPT-4o Mini** (another option)

---

## Cost Comparison

### Task: Intent Classification
- Input: ~50 tokens (user query)
- Output: ~50 tokens (JSON response with intent)
- **Total per query: ~100 tokens**

| Model | Input Cost | Output Cost | Cost per Query | Free Tier |
|-------|------------|-------------|----------------|-----------|
| **Claude Haiku 3.5** | $1.00/M | $5.00/M | **$0.00030** | ❌ None |
| **Gemini 2.0 Flash** | $0.075/M | $0.30/M | **$0.000019** | ✅ 2M tokens/day |
| **Gemini 1.5 Flash** | $0.075/M | $0.30/M | **$0.000019** | ✅ 1500 req/day |
| **GPT-4o Mini** | $0.15/M | $0.60/M | **$0.000038** | ❌ None |

### Cost Analysis

**Per 1,000 queries:**
- Claude Haiku: **$0.30**
- Gemini Flash: **$0.019** (16x cheaper!) or **FREE**
- GPT-4o Mini: $0.038

**Per 100,000 queries:**
- Claude Haiku: **$30**
- Gemini Flash: **$1.90** or **FREE**
- GPT-4o Mini: $3.80

**Savings with Gemini: 94% cost reduction** 🎉

---

## Free Tier Limits

### Gemini 2.0 Flash Free Tier
- **2 million tokens per day**
- ~20,000 classification queries per day
- ~600,000 queries per month
- Perfect for early stage!

### When you exceed free tier:
- Still only $0.000019 per query
- 16x cheaper than Haiku

---

## Quality Comparison

For **simple intent classification** (PRODUCT_DOCS vs USER_DATA vs ANALYSIS):

| Model | Classification Accuracy | Latency | Reliability |
|-------|------------------------|---------|-------------|
| **Claude Haiku** | ⭐⭐⭐⭐⭐ Excellent | ~200-300ms | ✅ Very high |
| **Gemini 2.0 Flash** | ⭐⭐⭐⭐ Very Good | ~150-250ms | ✅ High |
| **GPT-4o Mini** | ⭐⭐⭐⭐ Very Good | ~200-300ms | ✅ High |

**Verdict**: For simple classification, Gemini 2.0 Flash is **more than sufficient**.

---

## Hybrid Approach: Best of Both Worlds

### Recommended Architecture

```
User Query
    ↓
┌─────────────────────────────┐
│   Orchestrator Agent        │
│   Model: Gemini 2.0 Flash   │  ← FREE/Cheap
│   Task: Intent Classification│
│   Cost: ~$0.00002/query     │
└─────────────┬───────────────┘
              ↓
      Route to agent
              ↓
    ┌─────────┼─────────┐
    ↓         ↓         ↓
┌──────┐  ┌──────┐  ┌──────┐
│Product│  │ Data │  │Analysis│
│Agent  │  │Agent │  │ Agent │
│       │  │      │  │       │
│Sonnet │  │Sonnet│  │Sonnet │  ← High quality
│4.5    │  │4.5   │  │4.5   │
└──────┘  └──────┘  └──────┘
```

### Why This Works

1. **Orchestrator** (Gemini 2.0 Flash)
   - Simple task: classify intent
   - Speed matters more than quality
   - Cost matters (high volume)
   - Gemini is fast and cheap

2. **Agents** (Claude Sonnet 4.5)
   - Complex task: answer questions, use tools
   - Quality matters most
   - Lower volume (1 per query)
   - Claude excels at reasoning & tool use

---

## Total Cost Comparison

### Scenario: 1,000 queries

**Option A: All Claude**
- Orchestrator (Haiku): $0.30
- Agent (Sonnet): $15.00
- **Total: $15.30**

**Option B: Gemini + Claude (Hybrid)**
- Orchestrator (Gemini): $0.019 or FREE
- Agent (Sonnet): $15.00
- **Total: $15.02 or $15.00**

**Savings: 2%** (not huge, but FREE tier is nice)

### Scenario: 100,000 queries

**Option A: All Claude**
- Orchestrator (Haiku): $30.00
- Agent (Sonnet): $1,500.00
- **Total: $1,530.00**

**Option B: Gemini + Claude (Hybrid)**
- Orchestrator (Gemini): $1.90
- Agent (Sonnet): $1,500.00
- **Total: $1,501.90**

**Savings: ~$30 (2%)**

---

## Implementation Complexity

### Option 1: All Claude (Simpler)
```python
# One client
from anthropic import AsyncAnthropic

client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)

# Orchestrator
response = await client.messages.create(
    model="claude-haiku-3-5-20241022",
    ...
)

# Agent
response = await client.messages.create(
    model="claude-sonnet-4-5-20250929",
    ...
)
```

### Option 2: Gemini + Claude (Slightly More Complex)
```python
# Two clients
from anthropic import AsyncAnthropic
from google import generativeai as genai

anthropic_client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
genai.configure(api_key=settings.GOOGLE_API_KEY)
gemini_model = genai.GenerativeModel('gemini-2.0-flash-exp')

# Orchestrator
response = await gemini_model.generate_content_async(...)

# Agent
response = await anthropic_client.messages.create(...)
```

**Complexity difference: Minimal** (just one extra import)

---

## Recommendation

### **Use Gemini 2.0 Flash for Orchestrator** 🎯

**Why:**
1. ✅ **FREE tier**: 2M tokens/day = ~20k classifications/day
2. ✅ **16x cheaper** when you exceed free tier
3. ✅ **Fast enough**: ~200ms latency
4. ✅ **Good enough**: Simple classification doesn't need Sonnet
5. ✅ **Minimal complexity**: Easy to add Google client
6. ✅ **Hedge your bets**: Not locked into one vendor

**Keep Claude Sonnet for agents because:**
- Tool use is superior in Claude
- Reasoning quality is better
- You're already using it
- The cost is in the agents, not orchestrator

---

## Alternative: GPT-4o Mini

If you don't want Google dependency:
- Use **GPT-4o Mini** for orchestrator
- Still 8x cheaper than Haiku
- OpenAI has good reliability
- Familiar API

---

## Implementation Plan

### Phase 1: Gemini Orchestrator (Recommended)

```python
# backend/app/agents/orchestrator.py

import google.generativeai as genai
from app.config import settings

genai.configure(api_key=settings.GOOGLE_API_KEY)

ORCHESTRATOR_PROMPT = """
You are an intent classifier. Analyze the user query and classify it into one of these categories:

1. PRODUCT_DOCS - Questions about features, how-to, explanations
   Examples: "What is the Issues feature?", "How do I create a conversation?"

2. USER_DATA - Requests for personal data
   Examples: "Do I have any issues?", "Show my open tickets"

3. ANALYSIS - Pattern analysis requests
   Examples: "Analyze my conversation patterns", "What issues did I have last month?"

Respond with JSON only:
{
  "intent": "PRODUCT_DOCS" | "USER_DATA" | "ANALYSIS",
  "confidence": 0.0-1.0,
  "reasoning": "brief explanation"
}
"""

async def classify_intent(user_query: str) -> dict:
    """
    Classify user intent using Gemini 2.0 Flash (cheap/free).

    Returns:
        {"intent": str, "confidence": float, "reasoning": str}
    """
    model = genai.GenerativeModel(
        'gemini-2.0-flash-exp',
        generation_config={
            "temperature": 0.1,  # Low temp for consistent classification
            "max_output_tokens": 100,
        }
    )

    response = await model.generate_content_async(
        f"{ORCHESTRATOR_PROMPT}\n\nUser query: {user_query}"
    )

    # Parse JSON response
    import json
    result = json.loads(response.text)

    return result
```

### Phase 2: Keep Claude for Agents

```python
# backend/app/agents/product_agent.py

from anthropic import AsyncAnthropic

async def handle_product_query(query: str, tools: list):
    """Handle product documentation queries using Claude Sonnet."""
    client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)

    response = await client.messages.create(
        model="claude-sonnet-4-5-20250929",
        max_tokens=4096,
        tools=tools,
        messages=[{"role": "user", "content": query}]
    )

    return response
```

---

## Cost Optimization Strategy

### Start Free, Scale Smart

1. **Month 1-3**: Use Gemini free tier
   - 0 cost for orchestrator
   - Learn usage patterns

2. **Month 4+**: Evaluate
   - Still under free tier? Keep it!
   - Exceeded? Still only $2/100k queries

3. **Scale**: If you hit millions of queries
   - Consider batch processing
   - Cache common intents
   - Use embeddings for similar queries

---

## Final Answer

**Yes, use Gemini 2.0 Flash for the orchestrator!**

It's a smart optimization that gives you:
- FREE tier to start
- 16x cost savings at scale
- Minimal complexity
- Vendor diversification

Then keep Claude Sonnet for the actual agents where quality matters.

**Best of both worlds!** 🎉
