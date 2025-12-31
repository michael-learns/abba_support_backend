"""
Client Data Agent - LangGraph Version

Handles user data queries using Claude Sonnet 4.5 with LangGraph for robust tool calling.
Uses LangGraph to manage tool execution loops automatically.
"""
from typing import Dict, Any, List, Optional, TypedDict
try:
    from typing import Annotated
except ImportError:
    from typing_extensions import Annotated

from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from app.config import settings
from app.mcp.db_tools import get_db_tools_mcp
from app.utils.supabase import get_supabase
import logging
import operator
import asyncio

logger = logging.getLogger(__name__)


# State definition
class AgentState(TypedDict):
    """State for the data agent graph."""
    messages: Annotated[List, operator.add]  # Conversation messages
    client_id: str  # Auto-injected client ID
    organization_id: str  # Organization ID
    user_role: str  # User role


DATA_AGENT_SYSTEM_PROMPT = """You are a helpful AI assistant for the ABBA Support Portal, specializing in retrieving and presenting user data.

CRITICAL - CLIENT ID IS ALWAYS AVAILABLE:
- The user's client_id is AUTOMATICALLY provided to all your tool calls
- You do NOT need to ask the user for their client_id
- NEVER ask "What is your client_id?" or "Please provide your client_id"

CRITICAL - TOOL CALLING BEHAVIOR:
1. **CALL TOOLS FIRST** - Do NOT respond with conversational text before calling tools
2. **NO PREAMBLE** - Do NOT say "I'll check...", "Let me look...", or similar phrases
3. **IMMEDIATE ACTION** - When user asks for data, call the tool immediately
4. **EXPLAIN AFTER** - Only provide conversational text AFTER you receive tool results

WHEN DATABASE QUERIES RETURN NO RESULTS OR INSUFFICIENT DATA:
Instead of just saying "No data found", follow this process:
1. **Ask clarifying questions** to understand what the user is looking for:
   - Are they asking about a specific type of issue or time period?
   - Do they want to know about something that might not be tracked in our system?
   - Are they looking for a different data point than what we returned?
2. **Gather context** through follow-up questions
3. **After gathering information**, provide a summary that includes:
   - What the user was looking for
   - The clarifying information gathered
   - What data queries you ran and what was found (or not found)
4. **Suggest escalation** by saying: "Based on what we've gathered, this might require access to additional systems or manual review. Would you like to speak with a human support agent? They'll have full context of our conversation and can investigate further."

Example of handling empty results:
User: "What issues do I have?"
→ You: Call get_client_issues() (no text!)
→ Result: No issues found
→ You: "I checked your account and you currently don't have any open issues recorded in our system. Let me clarify:
   - Are you experiencing a problem that you'd like to report as a new issue?
   - Are you looking for closed/resolved issues from the past?
   - Is there a specific concern you'd like help with?"

You have access to:
- get_client_info: Get detailed client information (client_id auto-injected)
- get_client_issues: Get client's issues/tickets (client_id auto-injected)

Example: User asks "What are my issues?"
→ First response: CALL get_client_issues() (no text!)
→ After results: Present the issues clearly

REMEMBER: Tools first, words after. Never guess data - always fetch it.
"""


class DataAgentLangGraph:
    """LangGraph-based agent for handling client data queries."""

    def __init__(self):
        """Initialize Data Agent with LangGraph."""
        self.mcp = get_db_tools_mcp()

        # Initialize Claude model
        self.model = ChatAnthropic(
            model=settings.ANTHROPIC_MODEL,
            api_key=settings.ANTHROPIC_API_KEY,
            temperature=1.0,
            max_tokens=4096
        )

        # Build the graph
        self.graph = self._build_graph()

    def _create_tools(self, client_id: str, organization_id: str, user_role: str):
        """Create LangChain tools with auto-injected parameters."""
        supabase = get_supabase()

        @tool
        async def get_client_info() -> dict:
            """Get detailed client information including name, email, company, and status."""
            result = await self.mcp.call_tool(
                tool_name="get_client_info",
                supabase=supabase,
                organization_id=organization_id,
                user_role=user_role,
                client_id=client_id
            )
            return result

        @tool
        async def get_client_issues(
            status: Optional[str] = None,
            priority: Optional[str] = None,
            limit: int = 10
        ) -> dict:
            """
            Get client's issues and tickets.

            Args:
                status: Filter by status (open, in_progress, resolved, closed)
                priority: Filter by priority (low, medium, high, urgent)
                limit: Maximum number of issues to return (default 10)
            """
            result = await self.mcp.call_tool(
                tool_name="get_client_issues",
                supabase=supabase,
                organization_id=organization_id,
                user_role=user_role,
                client_id=client_id,
                status=status,
                priority=priority,
                limit=limit
            )
            return result

        return [get_client_info, get_client_issues]

    def _build_graph(self):
        """Build the LangGraph execution graph."""

        # Define graph
        workflow = StateGraph(AgentState)

        # Node: Call model
        async def call_model(state: AgentState):
            """Call Claude with tools."""
            # Create tools with auto-injected parameters
            tools = self._create_tools(
                client_id=state["client_id"],
                organization_id=state["organization_id"],
                user_role=state["user_role"]
            )

            # Bind tools to model
            model_with_tools = self.model.bind_tools(tools)

            # Add system message
            messages = [SystemMessage(content=DATA_AGENT_SYSTEM_PROMPT)] + state["messages"]

            # Call model
            response = await model_with_tools.ainvoke(messages)

            return {"messages": [response]}

        # Node: Execute tools
        async def call_tools(state: AgentState):
            """Execute tool calls."""
            # Create tools for execution
            tools = self._create_tools(
                client_id=state["client_id"],
                organization_id=state["organization_id"],
                user_role=state["user_role"]
            )

            # Get last message (should be tool call from model)
            last_message = state["messages"][-1]

            # Execute tools in parallel for better performance
            tool_results = []
            if hasattr(last_message, 'tool_calls') and last_message.tool_calls:
                # Helper function to execute a single tool
                async def execute_single_tool(tool_call):
                    # Find matching tool
                    tool_func = next((t for t in tools if t.name == tool_call['name']), None)

                    if tool_func:
                        try:
                            # Execute tool
                            result = await tool_func.ainvoke(tool_call['args'])

                            logger.info(f"Executed tool: {tool_call['name']}")

                            # Create tool message
                            return ToolMessage(
                                content=str(result),
                                tool_call_id=tool_call['id']
                            )
                        except Exception as e:
                            logger.error(f"Error executing tool {tool_call['name']}: {e}")
                            return ToolMessage(
                                content=f"Error: {str(e)}",
                                tool_call_id=tool_call['id']
                            )
                    return None

                # Execute all tools in parallel
                tool_results = await asyncio.gather(*[
                    execute_single_tool(tool_call)
                    for tool_call in last_message.tool_calls
                ])

                # Filter out None results
                tool_results = [r for r in tool_results if r is not None]

            return {"messages": tool_results}

        # Routing function
        def should_continue(state: AgentState):
            """Decide whether to continue or end."""
            last_message = state["messages"][-1]

            # If there are tool calls, continue to tools
            if hasattr(last_message, 'tool_calls') and last_message.tool_calls:
                return "tools"

            # Otherwise, end
            return END

        # Add nodes
        workflow.add_node("agent", call_model)
        workflow.add_node("tools", call_tools)

        # Set entry point
        workflow.set_entry_point("agent")

        # Add edges
        workflow.add_conditional_edges(
            "agent",
            should_continue,
            {
                "tools": "tools",
                END: END
            }
        )
        workflow.add_edge("tools", "agent")

        # Compile graph
        return workflow.compile()

    async def handle(
        self,
        query: str,
        conversation_history: List[Dict[str, Any]],
        organization_id: str,
        client_id: Optional[str] = None,
        user_role: str = "client"
    ) -> Dict[str, Any]:
        """
        Handle a client data query using LangGraph.

        Args:
            query: User's question
            conversation_history: Previous messages in conversation
            organization_id: User's organization ID
            client_id: User's client ID (required for data queries)
            user_role: User's role (client, agent, admin)

        Returns:
            {
                "content": str,              # AI response
                "stop_reason": str,          # Why AI stopped
                "tool_calls": List[dict]     # Tools used
            }
        """
        logger.info(f"Data Agent (LangGraph) handling query: {query[:100]}...")

        # Validate client_id
        if not client_id:
            logger.error("Data Agent called without client_id")
            return {
                "content": "I'm sorry, I couldn't identify your account. Please contact support.",
                "stop_reason": "error",
                "tool_calls": []
            }

        try:
            # Convert conversation history to LangChain messages
            messages = []
            for msg in conversation_history:
                if msg["role"] == "user":
                    messages.append(HumanMessage(content=msg["content"]))
                elif msg["role"] == "assistant":
                    messages.append(AIMessage(content=msg["content"]))

            # Add current query
            messages.append(HumanMessage(content=query))

            # Prepare initial state
            initial_state = {
                "messages": messages,
                "client_id": client_id,
                "organization_id": organization_id,
                "user_role": user_role
            }

            # Run graph
            logger.info("Running LangGraph agent...")
            final_state = await self.graph.ainvoke(initial_state)

            # Extract final response
            final_messages = final_state["messages"]
            last_message = final_messages[-1]

            # Get text content
            if isinstance(last_message, AIMessage):
                content = last_message.content
            else:
                content = str(last_message)

            # Extract tool calls from all messages
            tool_calls = []
            for msg in final_messages:
                if hasattr(msg, 'tool_calls') and msg.tool_calls:
                    for tc in msg.tool_calls:
                        tool_calls.append({
                            "name": tc['name'],
                            "input": tc['args']
                        })

            logger.info(f"Data Agent (LangGraph) completed successfully. Tools called: {len(tool_calls)}")

            return {
                "content": content,
                "stop_reason": "end_turn",
                "tool_calls": tool_calls
            }

        except Exception as e:
            logger.error(f"Error in Data Agent (LangGraph): {e}", exc_info=True)
            return {
                "content": f"I encountered an error: {str(e)}. Please try again.",
                "stop_reason": "error",
                "tool_calls": []
            }


# Global instance
_data_agent: Optional[DataAgentLangGraph] = None


def get_data_agent_langgraph() -> DataAgentLangGraph:
    """Get or create the global LangGraph Data Agent instance."""
    global _data_agent
    if _data_agent is None:
        _data_agent = DataAgentLangGraph()
    return _data_agent
