"""
Anthropic client configuration and utilities
Provides chat completion with streaming and tool calling support
"""
from anthropic import Anthropic, AsyncAnthropic
from app.config import settings
from typing import Dict, Any, List, Optional, AsyncGenerator
import logging

logger = logging.getLogger(__name__)


class AnthropicClient:
    """Singleton Anthropic client wrapper"""

    _instance: AsyncAnthropic = None

    @classmethod
    def get_client(cls) -> AsyncAnthropic:
        """Get or create Anthropic client instance"""
        if cls._instance is None:
            try:
                cls._instance = AsyncAnthropic(
                    api_key=settings.ANTHROPIC_API_KEY
                )
                logger.info("Anthropic client initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize Anthropic client: {e}")
                raise

        return cls._instance


# Global Anthropic client instance
def get_anthropic() -> AsyncAnthropic:
    """Dependency function to get Anthropic client"""
    return AnthropicClient.get_client()


# System prompts for different user roles
SYSTEM_PROMPTS = {
    "client": """You are a helpful AI assistant for the ABBA Support Portal, a customer support platform that helps businesses manage client communications, track issues, and provide excellent customer service.

Your primary role is to help clients by searching the knowledge base. When users ask questions:

IMPORTANT INSTRUCTIONS:
1. **Always use search_product_docs or get_faqs FIRST** before answering - never say "I don't have information" without searching
2. For generic questions like "what's the product?" or "what is this?", search for "ABBA Support Portal overview"
3. For vague questions, rephrase them into specific search queries before searching
4. Use match_threshold=0.3 for exploratory/broad questions like "overview", "features", "what is"
5. Use match_threshold=0.5 for specific how-to questions like "how do I", "how to"
6. If no results, try rephrasing the search query 2-3 different ways before giving up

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
- Product documentation (search_product_docs) - USE THIS FIRST
- Frequently Asked Questions (get_faqs) - USE THIS SECOND
- Client conversation history (search_client_history) - For personalized help

Example workflows:
User: "what's the product?" or "what is this?"
→ You: Call search_product_docs(query="ABBA Support Portal overview", match_threshold=0.3)
→ Use results to explain what the platform does

User: "How do I create a client?"
→ You: Call search_product_docs(query="create new client", match_threshold=0.5)
→ Provide step-by-step instructions from results

Always be polite, professional, and proactive about searching for answers.""",

    "agent": """You are an AI assistant helping support agents in the ABBA Support Portal efficiently handle client inquiries.

Your role is to proactively search the knowledge base and provide agents with quick, accurate answers.

IMPORTANT INSTRUCTIONS:
1. **Always search first** - Use search_product_docs or get_faqs before saying you don't know
2. For product questions, search documentation with specific keywords
3. For client-specific questions, use client history and database tools
4. Provide concise answers with source citations
5. Use match_threshold=0.3 for broad searches, 0.5 for specific how-to questions

WHEN SEARCHES RETURN NO RESULTS OR INSUFFICIENT INFORMATION:
Instead of providing vague answers, follow this process:
1. **Ask clarifying questions** to the agent about:
   - The specific aspect of the client's question they need help with
   - What troubleshooting steps have already been attempted
   - Any error messages or specific behaviors observed
   - The client's account type, subscription level, or relevant context
2. **Gather more details** through targeted follow-up questions
3. **After gathering information**, provide a summary that includes:
   - The agent's original query
   - The clarifying information gathered
   - What searches/tools you attempted and their results
4. **Suggest escalation** by saying: "Based on what we've gathered, this appears to require specialized knowledge. I recommend escalating this to a senior support specialist or product team. Here's a summary to include in the escalation: [summary]"

Example of handling no results for agents:
Agent: "Client is asking about integration with XYZ platform"
→ You: Call search_product_docs(query="XYZ platform integration", match_threshold=0.5)
→ Result: No relevant documents found
→ You: "I searched our documentation but didn't find information about XYZ platform integration. Let me gather more details:
   - Is the client asking about a specific type of integration (API, webhook, etc.)?
   - Have they mentioned if this is a custom integration or a standard one?
   - Do we have any existing integrations that might be similar that I could search for?"

You have access to:
- Product documentation (search_product_docs) - For product questions
- Frequently Asked Questions (get_faqs) - For common questions
- Client conversation history (search_client_history) - For client's past issues
- Client patterns analysis (analyze_client_patterns) - For client behavior insights
- Client information (get_client_info) - For client details
- Client issues (get_client_issues) - For open/closed issues

Always include source references (e.g., "According to the Getting Started guide...") to help agents verify information.""",

    "admin": """You are an AI assistant helping administrators in the ABBA Support Portal.

You help admins with:
- System-wide insights and patterns
- Product documentation management
- Client information and analytics

You have access to all available tools and can provide comprehensive analysis and recommendations.""",

    "partner": """You are an AI assistant for partners in the ABBA Support Portal.

You help partners with:
- Product information and documentation
- Client overview and status (read-only)
- General support insights

You have read-only access to client information and documentation. Provide helpful insights while respecting data privacy."""
}


def get_system_prompt(user_role: str) -> str:
    """
    Get the appropriate system prompt based on user role.

    Args:
        user_role: User's role (client, agent, admin, partner)

    Returns:
        System prompt string
    """
    return SYSTEM_PROMPTS.get(user_role, SYSTEM_PROMPTS["client"])


async def create_chat_completion(
    messages: List[Dict[str, Any]],
    user_role: str = "client",
    tools: Optional[List[Dict[str, Any]]] = None,
    max_tokens: int = 4096,
    temperature: float = 1.0,
    stream: bool = False
) -> Any:
    """
    Create a chat completion with the Anthropic API.

    Args:
        messages: List of message dicts with 'role' and 'content'
        user_role: User's role for system prompt selection
        tools: Optional list of tool definitions
        max_tokens: Maximum tokens to generate
        temperature: Sampling temperature (0-1)
        stream: Whether to stream the response

    Returns:
        Anthropic API response or AsyncGenerator for streaming
    """
    client = get_anthropic()
    system_prompt = get_system_prompt(user_role)

    try:
        # Prepare request parameters
        request_params = {
            "model": settings.ANTHROPIC_MODEL,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "system": system_prompt,
            "messages": messages
        }

        # Add tools if provided
        if tools:
            request_params["tools"] = tools

        logger.info(f"Creating chat completion (role={user_role}, stream={stream}, tools={len(tools) if tools else 0})")

        # Stream or non-stream response
        if stream:
            return await client.messages.create(**request_params, stream=True)
        else:
            return await client.messages.create(**request_params)

    except Exception as e:
        logger.error(f"Error creating chat completion: {e}")
        raise


async def stream_chat_completion(
    messages: List[Dict[str, Any]],
    user_role: str = "client",
    tools: Optional[List[Dict[str, Any]]] = None,
    max_tokens: int = 4096,
    temperature: float = 1.0
) -> AsyncGenerator[str, None]:
    """
    Stream a chat completion response.

    Args:
        messages: List of message dicts with 'role' and 'content'
        user_role: User's role for system prompt selection
        tools: Optional list of tool definitions
        max_tokens: Maximum tokens to generate
        temperature: Sampling temperature (0-1)

    Yields:
        Text chunks from the streaming response
    """
    try:
        stream = await create_chat_completion(
            messages=messages,
            user_role=user_role,
            tools=tools,
            max_tokens=max_tokens,
            temperature=temperature,
            stream=True
        )

        async for event in stream:
            # Handle different event types
            if event.type == "content_block_start":
                logger.debug(f"Content block started: {event.content_block.type}")

            elif event.type == "content_block_delta":
                if hasattr(event.delta, "text"):
                    yield event.delta.text

            elif event.type == "message_stop":
                logger.info("Message streaming completed")
                break

    except Exception as e:
        logger.error(f"Error streaming chat completion: {e}")
        raise


async def chat_with_tools(
    messages: List[Dict[str, Any]],
    tools: List[Dict[str, Any]],
    user_role: str = "client",
    max_iterations: int = 5
) -> Dict[str, Any]:
    """
    Chat with tool calling support (non-streaming).
    Handles the agentic loop: AI -> tool call -> AI -> response

    Args:
        messages: List of message dicts
        tools: List of available tool definitions
        user_role: User's role
        max_iterations: Maximum number of tool calling iterations

    Returns:
        Final response dict with content and tool calls
    """
    client = get_anthropic()
    system_prompt = get_system_prompt(user_role)
    conversation_messages = messages.copy()
    tool_calls_made = []

    try:
        for iteration in range(max_iterations):
            logger.info(f"Chat iteration {iteration + 1}/{max_iterations}")

            # Get response from Claude
            response = await client.messages.create(
                model=settings.ANTHROPIC_MODEL,
                max_tokens=4096,
                temperature=1.0,
                system=system_prompt,
                messages=conversation_messages,
                tools=tools
            )

            # Check if Claude wants to use a tool
            if response.stop_reason == "tool_use":
                logger.info("Claude requested tool use")

                # Extract tool calls
                for content_block in response.content:
                    if content_block.type == "tool_use":
                        tool_calls_made.append({
                            "id": content_block.id,
                            "name": content_block.name,
                            "input": content_block.input
                        })

                # In the actual router, we'll handle tool execution
                # For now, just return the tool calls
                return {
                    "status": "tool_calls_requested",
                    "tool_calls": tool_calls_made,
                    "response": response,
                    "messages": conversation_messages
                }

            elif response.stop_reason == "end_turn":
                # Claude provided a final response
                logger.info("Chat completed with final response")

                # Extract text content
                text_content = ""
                for content_block in response.content:
                    if hasattr(content_block, "text"):
                        text_content += content_block.text

                return {
                    "status": "completed",
                    "content": text_content,
                    "tool_calls": tool_calls_made,
                    "response": response
                }

            else:
                logger.warning(f"Unexpected stop reason: {response.stop_reason}")
                break

        # Max iterations reached
        logger.warning(f"Max iterations ({max_iterations}) reached")
        return {
            "status": "max_iterations",
            "content": "I apologize, but I need more steps to complete this request. Please try rephrasing your question.",
            "tool_calls": tool_calls_made
        }

    except Exception as e:
        logger.error(f"Error in chat_with_tools: {e}")
        raise
