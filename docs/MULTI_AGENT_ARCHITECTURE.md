# Multi-Agent Architecture Analysis

## Problem Statement

The current single-agent architecture struggles to distinguish between:
- **Product/Documentation Questions**: "What is the Issues feature?"
- **User Data Queries**: "Do I have any issues?" ← Current failure case

This leads to:
- Wrong tool selection (searched docs instead of database)
- Poor user experience
- Difficult to debug routing decisions

## Current Architecture

```
User Query → Claude (Single Agent) → Tool Selection → MCP Servers
                    ↓
            System Prompt (tries to guide tool selection)
                    ↓
         ❌ Confusion: Product vs Data queries
```

**MCP Servers:**
1. Product KB MCP - Documentation, FAQs
2. Client KB MCP - Client history search
3. Database Tools MCP - Client info, issues

## Proposed Multi-Agent Architecture

### Option A: Orchestrator + Specialized Agents

```
User Query → Orchestrator Agent (Router)
                    ↓
         Classify intent & route
                    ↓
    ┌───────────────┼───────────────┐
    ↓               ↓               ↓
Product Agent   Data Agent    Analysis Agent
    ↓               ↓               ↓
Product KB      DB Tools      Client KB
```

**Agents:**

1. **Orchestrator Agent**
   - Model: `claude-haiku-3-5` (fast, cheap)
   - Role: Intent classification & routing
   - Decision: Which specialized agent to use
   - No tool calls, just routing

2. **Product Documentation Agent**
   - Model: `claude-sonnet-4-5`
   - Tools: `search_product_docs`, `get_faqs`
   - Handles: "What is X?", "How do I Y?", "Explain Z"
   - Examples:
     - "What is the Issues feature?"
     - "How do I create a conversation?"
     - "Explain the client workflow"

3. **Client Data Agent**
   - Model: `claude-sonnet-4-5`
   - Tools: `get_client_info`, `get_client_issues`, `get_client_conversations`
   - Handles: "Show my X", "Do I have Y?", "List my Z"
   - Examples:
     - "Do I have any issues?" ← THE FIX
     - "Show my open tickets"
     - "What are my pending conversations?"

4. **Analysis Agent**
   - Model: `claude-sonnet-4-5`
   - Tools: `search_client_history`, `analyze_client_patterns`
   - Handles: "Analyze my X", "Find patterns in Y"
   - Examples:
     - "What issues did I have last month?"
     - "Analyze my conversation patterns"

### Option B: Hierarchical Specialist Agents

```
User Query → Intent Classifier (Haiku)
                    ↓
        ┌───────────┴───────────┐
        ↓                       ↓
    Information          Action-Oriented
    (Read-only)          (Can modify data)
        ↓                       ↓
┌───────┴────────┐     ┌────────┴─────────┐
↓                ↓     ↓                  ↓
Product Docs  Client Data  Ticket Creation  Issue Updates
```

## Comparison

| Aspect | Current (Single Agent) | Multi-Agent (Option A) |
|--------|----------------------|----------------------|
| **Routing Clarity** | ❌ Relies on prompt interpretation | ✅ Explicit orchestrator decision |
| **Latency** | ✅ 1 API call | ⚠️ 2 API calls (orchestrator + agent) |
| **Cost** | ✅ Lower (1 Sonnet call) | ⚠️ Higher (1 Haiku + 1 Sonnet) |
| **Accuracy** | ❌ Prone to confusion | ✅ Clear routing logic |
| **Debuggability** | ❌ Hard to trace decisions | ✅ Easy: see which agent was chosen |
| **Scalability** | ❌ Prompt becomes complex | ✅ Easy to add new agents |
| **Maintenance** | ⚠️ One huge prompt | ✅ Focused, specialized prompts |

## Cost Analysis

**Current (Single Agent):**
- 1 API call: Claude Sonnet 4.5
- Cost per query: ~$0.01-0.03 (varies by length)

**Multi-Agent (Orchestrator + Subagent):**
- Orchestrator: Claude Haiku 3.5 (~$0.001)
- Subagent: Claude Sonnet 4.5 (~$0.01-0.03)
- Total: ~$0.011-0.031 (10% increase)

**Verdict**: Cost increase is minimal (~10%) for significant improvement in accuracy.

## Latency Analysis

**Current:**
- Time to first token: ~500-1000ms

**Multi-Agent:**
- Orchestrator routing: ~200-400ms (Haiku is fast)
- Subagent response: ~500-1000ms
- Total: ~700-1400ms (40% increase)

**Mitigation**: Can stream orchestrator decision to show "Routing to Data Agent..." feedback.

## Recommendation

**YES, implement Multi-Agent architecture** for these reasons:

### Pros (Why Multi-Agent is Better)

1. **Solves the root cause**: Explicit routing eliminates ambiguity
2. **Better user experience**: Correct agent every time
3. **Easier to extend**: Adding new capabilities = new agent
4. **Better observability**: Track which agent handled each query
5. **Role-specific optimization**: Each agent has perfect prompts
6. **Minimal cost impact**: Only ~10% cost increase

### Cons (Manageable Trade-offs)

1. **Slight latency increase**: ~40% slower (700ms → 1000ms)
   - Mitigation: Show routing feedback to user
2. **More code complexity**: More endpoints/functions
   - Benefit: Each piece is simpler and focused
3. **Debugging**: More moving parts
   - Benefit: Better logging and traceability

## Implementation Plan

### Phase 1: Quick Fix (Today)
- ✅ Fix system prompt to be more explicit
- ✅ Add examples for data vs product queries
- Test with your original question

### Phase 2: Multi-Agent Foundation (This Week)
1. Create orchestrator agent with intent classification
2. Refactor existing logic into specialized agents
3. Add routing logic and observability
4. Test routing accuracy

### Phase 3: Enhancements (Next Week)
1. Add streaming feedback ("Routing to Data Agent...")
2. Optimize orchestrator prompts for speed
3. Add analytics on agent usage
4. Consider caching common routes

## Example Flows

### Example 1: "Do I have any issues?"

**Current Flow (BROKEN):**
```
User: "Do I have any issues?"
  ↓
Claude: Interprets as product question
  ↓
Calls: search_product_docs("issues feature")
  ↓
Response: "The Issues section allows you to..." ❌
```

**Multi-Agent Flow (FIXED):**
```
User: "Do I have any issues?"
  ↓
Orchestrator (Haiku): Classify intent
  ↓
Intent: DATA_QUERY (user wants their data)
  ↓
Route to: Client Data Agent
  ↓
Client Data Agent: Calls get_client_issues(client_id=user.id)
  ↓
Response: "You have 2 open issues: 1) Payment issue (high priority)..." ✅
```

### Example 2: "What is the Issues feature?"

**Multi-Agent Flow:**
```
User: "What is the Issues feature?"
  ↓
Orchestrator (Haiku): Classify intent
  ↓
Intent: PRODUCT_QUESTION (user wants to learn)
  ↓
Route to: Product Documentation Agent
  ↓
Product Agent: Calls search_product_docs("issues feature")
  ↓
Response: "The Issues feature allows you to track support tickets..." ✅
```

## Orchestrator Prompt (Draft)

```
You are a routing agent. Classify the user's intent and route to the appropriate specialist agent.

CLASSIFICATION RULES:

1. PRODUCT_DOCS - User wants to learn about features
   Indicators: "what is", "how do I", "explain", "tell me about"
   Examples:
   - "What is the Issues feature?"
   - "How do I create a conversation?"
   → Route to: Product Documentation Agent

2. USER_DATA - User wants their own data
   Indicators: "my", "do I have", "show me", "list my"
   Examples:
   - "Do I have any issues?"
   - "Show my open tickets"
   → Route to: Client Data Agent

3. ANALYSIS - User wants insights/patterns
   Indicators: "analyze", "patterns", "trends", "summarize"
   Examples:
   - "Analyze my conversation patterns"
   - "What issues did I have last month?"
   → Route to: Analysis Agent

Respond with JSON:
{
  "intent": "PRODUCT_DOCS" | "USER_DATA" | "ANALYSIS",
  "confidence": 0.0-1.0,
  "reasoning": "brief explanation",
  "route_to": "agent_name"
}
```

## Next Steps

1. **Immediate**: Fix system prompt (Phase 1)
2. **This conversation**: Decide on multi-agent approach
3. **Implementation**: Build orchestrator + refactor agents

## Questions to Consider

1. Do we want streaming feedback during routing?
2. Should orchestrator have fallback logic if confidence is low?
3. Do we want to log all routing decisions for analytics?
4. Should we cache routing decisions for common queries?
