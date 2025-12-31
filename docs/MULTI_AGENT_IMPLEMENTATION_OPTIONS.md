# Multi-Agent Implementation: Framework Comparison

## Options Analysis

### Option 1: LangGraph 🔷

**What is it?**
- From LangChain team
- Purpose-built for stateful multi-agent workflows
- Graph-based orchestration
- Built-in state management

**Pros:**
- ✅ Purpose-built for agent workflows
- ✅ State management built-in
- ✅ Excellent for complex multi-step workflows
- ✅ Visualization tools (can see agent graph)
- ✅ Well-documented
- ✅ Checkpointing & replay capabilities
- ✅ Human-in-the-loop support
- ✅ Good for branching/conditional flows

**Cons:**
- ❌ Heavy dependency (brings in LangChain ecosystem)
- ❌ Might be overkill for simple routing
- ❌ Learning curve
- ❌ Adds ~50MB to deployment
- ❌ Another abstraction layer over Anthropic
- ❌ Debugging can be harder (more layers)

**When to use:**
- Complex multi-step workflows
- Multiple conditional branches
- Need state persistence across steps
- Want visualization of agent flow
- Building complex agentic systems

**Code Example:**
```python
from langgraph.graph import StateGraph, END
from langchain_anthropic import ChatAnthropic

# Define state
class AgentState(TypedDict):
    messages: list
    intent: str
    routed_agent: str

# Create graph
workflow = StateGraph(AgentState)

# Add nodes
workflow.add_node("orchestrator", orchestrator_node)
workflow.add_node("product_agent", product_agent_node)
workflow.add_node("data_agent", data_agent_node)

# Add edges
workflow.add_conditional_edges(
    "orchestrator",
    route_based_on_intent,
    {
        "PRODUCT_DOCS": "product_agent",
        "USER_DATA": "data_agent"
    }
)

# Compile
app = workflow.compile()

# Execute
result = app.invoke({"messages": [user_message]})
```

---

### Option 2: Anthropic Native (Direct API) ⚡

**What is it?**
- Use AsyncAnthropic client directly
- Custom routing logic
- Lightweight, no framework

**Pros:**
- ✅ We're already using it
- ✅ Zero new dependencies
- ✅ Full control over behavior
- ✅ Easier to debug (less abstraction)
- ✅ Lighter deployment
- ✅ Faster to implement
- ✅ Simpler codebase
- ✅ Better performance (no framework overhead)

**Cons:**
- ❌ Have to build orchestration ourselves
- ❌ No built-in state management
- ❌ Manual error handling
- ❌ No visualization tools
- ❌ More code to maintain

**When to use:**
- Simple routing/orchestration
- Linear workflows
- Want to keep things lightweight
- Already using Anthropic API

**Code Example:**
```python
async def orchestrate_query(
    user_message: str,
    user_role: str,
    client_id: str
) -> Dict[str, Any]:
    """Orchestrate query through multi-agent system."""

    # Step 1: Classify intent using Haiku (fast/cheap)
    intent = await classify_intent(user_message)

    # Step 2: Route to appropriate agent
    if intent == "PRODUCT_DOCS":
        return await product_agent.handle(user_message)
    elif intent == "USER_DATA":
        return await data_agent.handle(user_message, client_id)
    elif intent == "ANALYSIS":
        return await analysis_agent.handle(user_message, client_id)
    else:
        return {"error": "Unknown intent"}

async def classify_intent(message: str) -> str:
    """Use Haiku to classify user intent."""
    client = get_anthropic()

    response = await client.messages.create(
        model="claude-haiku-3-5-20241022",
        max_tokens=100,
        messages=[{
            "role": "user",
            "content": f"Classify intent: {message}"
        }],
        system=ORCHESTRATOR_PROMPT
    )

    # Parse response to get intent
    return parse_intent(response.content[0].text)
```

---

### Option 3: CrewAI 🚢

**What is it?**
- Framework for role-based multi-agent systems
- Focuses on agent collaboration
- Task delegation between agents

**Pros:**
- ✅ Simple API
- ✅ Role-based agents
- ✅ Good for collaborative workflows

**Cons:**
- ❌ Another framework dependency
- ❌ Less control than native
- ❌ Smaller community than LangChain
- ❌ Primarily built for OpenAI (Anthropic support added later)

---

### Option 4: AutoGen (Microsoft) 🤖

**What is it?**
- Microsoft's multi-agent framework
- Conversational agents
- Good for coding tasks

**Pros:**
- ✅ Mature framework
- ✅ Good documentation

**Cons:**
- ❌ Heavy framework
- ❌ Overkill for our use case
- ❌ Primarily OpenAI-focused

---

## Recommendation for ABBA Support Portal

### **Use: Anthropic Native** ⚡

**Why?**

1. **Your workflow is simple**: Intent classification → Route → Execute
   - This is a linear flow, not a complex graph
   - No branching, no loops, no complex state

2. **You're already using Anthropic**:
   - `backend/app/utils/anthropic.py` already has the client
   - No need to add abstraction layers

3. **Lightweight is better**:
   - Your app is FastAPI + Supabase + Anthropic
   - Adding LangGraph = +50MB, more complexity
   - Keep it simple and maintainable

4. **Easier debugging**:
   - Direct API calls are easy to trace
   - Less "magic" happening behind the scenes

5. **Better performance**:
   - No framework overhead
   - Faster response times

6. **Can add LangGraph later**:
   - If you need complex workflows later (e.g., multi-step ticket resolution)
   - Start simple, add complexity when needed

### **When to revisit LangGraph:**

Add LangGraph if you later need:
- Multi-step workflows with branching (e.g., "Analyze issue → Create ticket → Assign agent → Follow up")
- State persistence across multiple interactions
- Complex conditional routing
- Agent collaboration (agents calling each other)
- Visualization of agent workflows

---

## Proposed Implementation (Anthropic Native)

### Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    FastAPI Endpoint                      │
│                     /api/ai/chat                         │
└─────────────────────┬───────────────────────────────────┘
                      ↓
┌─────────────────────────────────────────────────────────┐
│            Orchestrator (Claude Haiku)                   │
│  - Classify intent (PRODUCT_DOCS, USER_DATA, ANALYSIS)  │
│  - Fast classification (~200ms)                          │
│  - Return: intent + confidence                           │
└─────────────────────┬───────────────────────────────────┘
                      ↓
              Route based on intent
                      ↓
        ┌─────────────┼─────────────┐
        ↓             ↓             ↓
┌──────────────┐ ┌────────────┐ ┌──────────────┐
│ Product      │ │ Data       │ │ Analysis     │
│ Agent        │ │ Agent      │ │ Agent        │
│ (Sonnet)     │ │ (Sonnet)   │ │ (Sonnet)     │
├──────────────┤ ├────────────┤ ├──────────────┤
│ Tools:       │ │ Tools:     │ │ Tools:       │
│ - search_    │ │ - get_     │ │ - search_    │
│   product_   │ │   client_  │ │   client_    │
│   docs       │ │   info     │ │   history    │
│ - get_faqs   │ │ - get_     │ │ - analyze_   │
│              │ │   client_  │ │   patterns   │
│              │ │   issues   │ │              │
└──────────────┘ └────────────┘ └──────────────┘
```

### File Structure

```
backend/app/
├── agents/
│   ├── __init__.py
│   ├── orchestrator.py       # Intent classifier (Haiku)
│   ├── product_agent.py      # Product docs agent (Sonnet)
│   ├── data_agent.py         # Client data agent (Sonnet)
│   └── analysis_agent.py     # Analysis agent (Sonnet)
├── routers/
│   └── ai.py                 # Modified to use orchestrator
└── utils/
    └── anthropic.py          # Keep existing Anthropic utils
```

### Implementation Steps

1. **Create `agents/orchestrator.py`**:
   - Classify intent using Haiku
   - Fast, cheap classification
   - Return intent + confidence

2. **Create specialized agents**:
   - `ProductAgent`: Handle product/doc questions
   - `DataAgent`: Handle user data queries
   - `AnalysisAgent`: Handle analysis requests

3. **Update `routers/ai.py`**:
   - Replace single agent with orchestrator
   - Route to appropriate agent
   - Return response

4. **Add observability**:
   - Log which agent handled each query
   - Track routing decisions
   - Monitor accuracy

### Cost Comparison

**Before (Single Agent):**
- 1x Sonnet call: ~$0.015 per query

**After (Multi-Agent):**
- 1x Haiku (orchestrator): ~$0.0004
- 1x Sonnet (subagent): ~$0.015
- **Total: ~$0.0154 per query** (3% increase)

**Verdict**: Negligible cost increase!

---

## Decision Matrix

| Criteria | LangGraph | Anthropic Native | Winner |
|----------|-----------|------------------|--------|
| Simplicity | ⚠️ Complex | ✅ Simple | Native |
| Learning Curve | ⚠️ Steep | ✅ Flat | Native |
| Dependencies | ❌ Heavy | ✅ None | Native |
| Performance | ⚠️ Framework overhead | ✅ Direct | Native |
| Debugging | ⚠️ Harder | ✅ Easier | Native |
| Deployment Size | ❌ +50MB | ✅ +0MB | Native |
| State Management | ✅ Built-in | ⚠️ Manual | LangGraph |
| Visualization | ✅ Built-in | ❌ None | LangGraph |
| Future-proof | ✅ Scales well | ⚠️ May need refactor | LangGraph |
| Time to Implement | ⚠️ 2-3 days | ✅ 1 day | Native |

**Score: Anthropic Native wins 7-3**

For simple routing, native wins. Use LangGraph when you need complex stateful workflows.

---

## Final Recommendation

**Start with Anthropic Native, keep LangGraph in mind for future**

**Phase 1 (This week)**: Implement with Anthropic native
- Build orchestrator with Haiku
- Create 3 specialized agents
- Add routing logic
- Test and deploy

**Phase 2 (Later)**: Monitor and evaluate
- Track routing accuracy
- Measure user satisfaction
- Identify complex workflow needs

**Phase 3 (If needed)**: Migrate to LangGraph
- Only if you need:
  - Multi-step workflows
  - State persistence
  - Complex branching
  - Agent collaboration

**Estimated implementation time:**
- Anthropic Native: **1 day**
- LangGraph: **2-3 days** (learning curve + integration)

---

## Next Steps

1. ✅ Decision made: Anthropic Native
2. ⏭️ Design orchestrator prompt
3. ⏭️ Implement orchestrator.py
4. ⏭️ Create specialized agents
5. ⏭️ Update router
6. ⏭️ Test with original failing query
