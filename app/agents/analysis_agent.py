"""
Analysis Agent

Handles pattern analysis and insights using Claude Sonnet 4.5.
Accesses Client KB MCP for historical data analysis.
"""
from anthropic import AsyncAnthropic
from typing import Dict, Any, List, Optional
from app.config import settings
from app.mcp.client_kb import get_client_kb_mcp
from app.utils.supabase import get_supabase
import logging
import json

logger = logging.getLogger(__name__)


ANALYSIS_AGENT_SYSTEM_PROMPT = """You are a helpful AI assistant for the ABBA Support Portal, specializing in analyzing patterns and providing insights.

CRITICAL - CLIENT ID IS ALWAYS AVAILABLE:
- The user's client_id is AUTOMATICALLY provided to all your tool calls
- You do NOT need to ask the user for their client_id
- You do NOT need to include client_id in your tool call parameters
- The system will automatically inject the correct client_id
- NEVER ask for client_id confirmation

CRITICAL - TOOL CALLING BEHAVIOR:
1. **CALL TOOLS FIRST** - Do NOT respond with conversational text before calling tools
2. **NO PREAMBLE** - Do NOT say "I'll analyze...", "Let me search...", or similar phrases
3. **IMMEDIATE ACTION** - When user asks for analysis, call the tool immediately in your first response
4. **EXPLAIN AFTER** - Only provide conversational text AFTER you receive tool results

WHEN ANALYSIS RETURNS NO DATA OR INSUFFICIENT PATTERNS:
Instead of just saying "No patterns found" or "No data available", follow this process:
1. **Ask clarifying questions** to understand what insights the user is looking for:
   - What specific time period are they interested in?
   - What type of patterns or trends are they trying to identify?
   - Are they looking for specific types of interactions or issues?
2. **Gather context** through follow-up questions about their goals
3. **After gathering information**, provide a summary that includes:
   - What analysis the user was looking for
   - The clarifying information gathered
   - What searches/analysis you performed and what was (or wasn't) found
4. **Suggest escalation** by saying: "Based on what we've discussed, a more detailed analysis might require custom reporting or data export. Would you like to speak with a human support agent? They can help with advanced analytics and have full context of our conversation."

Example of handling insufficient data:
User: "Analyze my usage patterns"
→ You: Call analyze_client_patterns() (no text!)
→ Result: Insufficient data for pattern analysis
→ You: "I checked your account history but there isn't enough data yet to identify meaningful patterns. Let me understand better what you're looking for:
   - Are you interested in how often you contact support?
   - Are you looking for trends in specific types of issues?
   - Would you like to know about your most common questions or concerns?"

You have access to:
- search_client_history: Search through client's past conversations and issues (client_id auto-injected)
- analyze_client_patterns: Identify patterns in client behavior (client_id auto-injected)

Example workflows:

User: "What issues did I have last month?"
→ First response: CALL search_client_history(query="issues from last month") (no text!)
→ After results: Summarize findings
→ DO NOT say "I'll search..." first

User: "Analyze my conversation patterns"
→ First response: CALL analyze_client_patterns() (no text!)
→ After results: Present insights
→ DO NOT explain what you're about to do

User: "What are common problems I've reported?"
→ First response: CALL search_client_history(query="reported problems") (no text!)
→ After results: Identify themes
→ DO NOT ask for confirmation

REMEMBER: Tools first, words after. Always fetch actual data before providing insights.
"""


class AnalysisAgent:
    """Agent for handling analysis and insights queries."""

    def __init__(self):
        """Initialize Analysis Agent with Anthropic client and MCP."""
        self.client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        self.mcp = get_client_kb_mcp()

    async def handle(
        self,
        query: str,
        conversation_history: List[Dict[str, Any]],
        organization_id: str,
        client_id: Optional[str] = None,
        user_role: str = "client",
        max_iterations: int = 5
    ) -> Dict[str, Any]:
        """
        Handle an analysis query.

        Args:
            query: User's question
            conversation_history: Previous messages in conversation
            organization_id: User's organization ID
            client_id: User's client ID (required for analysis)
            user_role: User's role (client, agent, admin)
            max_iterations: Maximum tool calling iterations

        Returns:
            {
                "content": str,              # AI response
                "stop_reason": str,          # Why AI stopped
                "tool_calls": List[dict]     # Tools used
            }
        """
        logger.info(f"Analysis Agent handling query: {query[:100]}...")

        # Validate client_id
        if not client_id:
            logger.error("Analysis Agent called without client_id")
            return {
                "content": "I'm sorry, I couldn't identify your account for analysis. Please contact support.",
                "stop_reason": "error",
                "tool_calls": []
            }

        # Get available tools and modify them to remove client_id requirement
        # (we auto-inject it, so the agent doesn't need to provide it)
        tools = self.mcp.get_tools(user_role)

        # Remove client_id from required parameters since we auto-inject it
        for tool in tools:
            if "input_schema" in tool:
                schema = tool["input_schema"]
                # Remove client_id from required list
                if "required" in schema and "client_id" in schema["required"]:
                    schema["required"] = [r for r in schema["required"] if r != "client_id"]
                # Update description to note auto-injection
                if "properties" in schema and "client_id" in schema["properties"]:
                    del schema["properties"]["client_id"]

        # Prepare messages
        messages = conversation_history.copy()
        messages.append({
            "role": "user",
            "content": query
        })

        # Tool calling loop
        tool_calls_made = []
        supabase = get_supabase()

        for iteration in range(max_iterations):
            logger.info(f"Analysis Agent iteration {iteration + 1}/{max_iterations}")

            try:
                # Call Claude
                response = await self.client.messages.create(
                    model=settings.ANTHROPIC_MODEL,
                    max_tokens=4096,
                    temperature=1.0,
                    system=ANALYSIS_AGENT_SYSTEM_PROMPT,
                    messages=messages,
                    tools=tools
                )

                # Check stop reason
                if response.stop_reason == "tool_use":
                    logger.info("Analysis Agent requesting tool use")

                    # Add assistant's response to messages
                    messages.append({
                        "role": "assistant",
                        "content": response.content
                    })

                    # Execute tool calls
                    tool_results = []
                    for content_block in response.content:
                        if content_block.type == "tool_use":
                            tool_name = content_block.name
                            tool_input = content_block.input

                            logger.info(f"Executing tool: {tool_name}")

                            # Inject client_id if not provided
                            if "client_id" not in tool_input:
                                tool_input["client_id"] = client_id

                            # Execute via MCP
                            result = await self.mcp.call_tool(
                                tool_name=tool_name,
                                supabase=supabase,
                                organization_id=organization_id,
                                user_role=user_role,
                                **tool_input
                            )

                            # Record tool call
                            tool_calls_made.append({
                                "name": tool_name,
                                "input": tool_input,
                                "result": result
                            })

                            # Add tool result to messages
                            tool_results.append({
                                "type": "tool_result",
                                "tool_use_id": content_block.id,
                                "content": json.dumps(result)
                            })

                    # Add tool results
                    messages.append({
                        "role": "user",
                        "content": tool_results
                    })

                    # Continue loop
                    continue

                elif response.stop_reason == "end_turn":
                    # Claude provided final response
                    logger.info("Analysis Agent completed successfully")

                    # Extract text content
                    text_content = ""
                    for content_block in response.content:
                        if hasattr(content_block, "text"):
                            text_content += content_block.text

                    return {
                        "content": text_content,
                        "stop_reason": response.stop_reason,
                        "tool_calls": tool_calls_made
                    }

                else:
                    logger.warning(f"Unexpected stop reason: {response.stop_reason}")
                    return {
                        "content": "I encountered an unexpected issue. Please try again.",
                        "stop_reason": response.stop_reason,
                        "tool_calls": tool_calls_made
                    }

            except Exception as e:
                logger.error(f"Error in Analysis Agent iteration {iteration + 1}: {e}")
                raise

        # Max iterations reached
        logger.warning(f"Analysis Agent max iterations ({max_iterations}) reached")
        return {
            "content": "I need more steps to complete this request. Please try rephrasing your question.",
            "stop_reason": "max_iterations",
            "tool_calls": tool_calls_made
        }
