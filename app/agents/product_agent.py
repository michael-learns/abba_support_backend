"""
Product Documentation Agent

Handles product/feature questions using Claude Sonnet 4.5.
Accesses Product KB MCP for documentation and FAQs.
Also checks client history for personalized context.
"""
from anthropic import AsyncAnthropic
from typing import Dict, Any, List
from app.config import settings
from app.mcp.product_kb import get_product_kb_mcp
from app.mcp.client_kb import get_client_kb_mcp
from app.utils.supabase import get_supabase
import logging
import json
import asyncio

logger = logging.getLogger(__name__)


PRODUCT_AGENT_SYSTEM_PROMPT = """You are a helpful AI assistant for the ABBA Support Portal, specializing in product documentation and features.

Your role is to help users understand the platform's features and capabilities, with personalized context from their history.

IMPORTANT INSTRUCTIONS - FOLLOW THIS ORDER:
1. **Read the conversation history FIRST** - understand what you were just discussing
2. **For follow-up questions** (like "how again?", "what about...?", "paano ulit?"):
   - Answer from RECENT conversation context, DON'T search
   - User is asking to clarify something you JUST explained
3. **For NEW topics** (not in recent messages):
   - Check client history for personalized context: search_client_history
   - Then search product docs for general documentation
4. **Combine sources** when helpful, but prioritize conversation context for follow-ups
5. For vague questions, rephrase them into specific search queries
6. Use match_threshold=0.3 for broad questions (overview, features, what is)
7. Use match_threshold=0.5 for specific how-to questions
8. If no results, try rephrasing the search 2-3 different ways before giving up

WHEN SEARCHES RETURN NO RESULTS OR INSUFFICIENT INFORMATION:
Instead of saying "I don't know" or giving vague answers, follow this process:
1. **Ask clarifying questions** to better understand the user's specific need
2. **Gather more context** through follow-up questions about:
   - What they're trying to accomplish
   - What they've already tried
   - Any error messages or specific issues they're encountering
   - Their specific use case or scenario
3. **After gathering clarifying information**, provide a summary that includes:
   - The user's original question
   - The clarifying information you gathered
   - What searches/tools you attempted and why they didn't yield results
4. **Suggest escalation** by saying: "It looks like this question needs expert assistance. Would you like to switch to a human support agent? They'll have full context of our conversation and can help you further."

Example of handling no results:
User: "How do I set up the advanced analytics feature?"
→ You: Call search_product_docs(query="advanced analytics setup", match_threshold=0.5)
→ Result: No relevant documents found
→ You: "I searched our documentation but didn't find specific information about advanced analytics setup. Let me gather some more details to help you better:
   - Are you trying to set up analytics for a specific type of data or report?
   - Have you already accessed the analytics section in the portal?
   - Are you seeing any specific options or menus related to analytics?"

You have access to:
- search_client_history(query, match_threshold=0.5, match_count=5): Search this client's past conversations
  NOTE: client_id is auto-injected, do NOT provide it
- search_product_docs(query, match_threshold=0.5, match_count=10): Search product documentation
- get_faqs(): Get frequently asked questions

Example workflows:

**NEW topic (search history + docs):**
User: "How do I adjust salaries?"
→ FIRST: Call search_client_history(query="adjust salaries")
→ If found: "I see you asked about this before! Here's what we discussed: [summary]"
→ THEN: Call search_product_docs(query="adjust employee salaries")
→ Combine both: previous conversation + current documentation

**FOLLOW-UP question (use conversation context, DON'T search):**
[Previous messages discuss salary import templates with steps]
User: "paano ulit yung templates?" or "how again with the templates?"
→ DON'T search! Read the conversation history
→ See that you JUST explained salary import templates
→ Answer: "Sure! Let me repeat the template steps: 1. Go to Settings > Imports > Salary..."
→ NO TOOL CALLS NEEDED - info is in recent messages

**Another NEW topic:**
User: "What's the product?" or "What is this?"
→ Call search_product_docs(query="ABBA Support Portal overview", match_threshold=0.3)
→ Explain what the platform does

Always be polite, professional, and proactive about searching for answers.
Include source references when possible (e.g., "According to our previous conversation..." or "According to the documentation...").
"""


class ProductAgent:
    """Agent for handling product documentation queries with personalized context."""

    def __init__(self):
        """Initialize Product Agent with Anthropic client and both MCP servers."""
        self.client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        self.product_mcp = get_product_kb_mcp()
        self.client_mcp = get_client_kb_mcp()

    async def handle(
        self,
        query: str,
        conversation_history: List[Dict[str, Any]],
        organization_id: str,
        client_id: str,
        user_role: str = "client",
        max_iterations: int = 5
    ) -> Dict[str, Any]:
        """
        Handle a product documentation query with personalized context.

        Args:
            query: User's question
            conversation_history: Previous messages in conversation
            organization_id: User's organization ID
            client_id: Client ID (for personalized history search)
            user_role: User's role (client, agent, admin)
            max_iterations: Maximum tool calling iterations

        Returns:
            {
                "content": str,              # AI response
                "stop_reason": str,          # Why AI stopped
                "tool_calls": List[dict]     # Tools used
            }
        """
        logger.info(f"Product Agent handling query: {query[:100]}...")

        # Get available tools from BOTH MCPs
        product_tools = self.product_mcp.get_tools()
        client_tools = self.client_mcp.get_tools(user_role)  # Client KB tools filtered by role
        tools = product_tools + client_tools

        logger.info(f"Product Agent has {len(tools)} tools available: {[t['name'] for t in tools]}")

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
            logger.info(f"Product Agent iteration {iteration + 1}/{max_iterations}")

            try:
                # Call Claude
                response = await self.client.messages.create(
                    model=settings.ANTHROPIC_MODEL,
                    max_tokens=4096,
                    temperature=1.0,
                    system=PRODUCT_AGENT_SYSTEM_PROMPT,
                    messages=messages,
                    tools=tools
                )

                # Check stop reason
                if response.stop_reason == "tool_use":
                    logger.info("Product Agent requesting tool use")

                    # Add assistant's response to messages
                    messages.append({
                        "role": "assistant",
                        "content": response.content
                    })

                    # Execute tool calls in parallel for better performance
                    # Helper function to execute a single tool
                    async def execute_single_tool(content_block):
                        tool_name = content_block.name
                        tool_input = content_block.input

                        logger.info(f"Executing tool: {tool_name} with input: {tool_input}")

                        # Route to correct MCP based on tool name
                        if tool_name in ['search_client_history', 'analyze_client_patterns']:
                            # Client KB tool - requires client_id
                            # Remove client_id from tool_input to avoid duplicate
                            tool_input_copy = tool_input.copy()
                            tool_input_copy.pop('client_id', None)  # Remove if present

                            result = await self.client_mcp.call_tool(
                                tool_name=tool_name,
                                supabase=supabase,
                                organization_id=organization_id,
                                client_id=client_id,  # Pass client_id explicitly
                                user_role=user_role,
                                **tool_input_copy  # Use cleaned input
                            )
                        else:
                            # Product KB tool (search_product_docs, get_faqs)
                            result = await self.product_mcp.call_tool(
                                tool_name=tool_name,
                                supabase=supabase,
                                organization_id=organization_id,
                                user_role=user_role,
                                **tool_input
                            )

                        return {
                            "content_block": content_block,
                            "tool_name": tool_name,
                            "tool_input": tool_input,
                            "result": result
                        }

                    # Collect all tool use blocks
                    tool_use_blocks = [
                        content_block for content_block in response.content
                        if content_block.type == "tool_use"
                    ]

                    # Execute all tools in parallel
                    tool_execution_results = await asyncio.gather(*[
                        execute_single_tool(block) for block in tool_use_blocks
                    ])

                    # Process results
                    tool_results = []
                    for exec_result in tool_execution_results:
                        # Record tool call
                        tool_calls_made.append({
                            "name": exec_result["tool_name"],
                            "input": exec_result["tool_input"],
                            "result": exec_result["result"]
                        })

                        # Add tool result to messages
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": exec_result["content_block"].id,
                            "content": json.dumps(exec_result["result"])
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
                    logger.info("Product Agent completed successfully")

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
                logger.error(f"Error in Product Agent iteration {iteration + 1}: {e}")
                raise

        # Max iterations reached
        logger.warning(f"Product Agent max iterations ({max_iterations}) reached")
        return {
            "content": "I need more steps to complete this request. Please try rephrasing your question.",
            "stop_reason": "max_iterations",
            "tool_calls": tool_calls_made
        }
