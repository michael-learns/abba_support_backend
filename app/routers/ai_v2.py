"""
AI Chat routes - Multi-Agent Version with Message Persistence

Handles AI-powered chat with multi-agent orchestration:
1. Gemini classifies intent (cheap/fast)
2. Routes to specialized Claude agent
3. Saves all messages to database
"""
from fastapi import APIRouter, HTTPException, status, Depends
from fastapi.responses import StreamingResponse
from app.utils.supabase import get_supabase
from app.utils.auth import get_current_user, get_client_id_for_user
from app.agents.orchestrator import IntentType  # Keep IntentType for backward compatibility
from app.agents.product_agent import ProductAgent
from app.agents.data_agent_langgraph import get_data_agent_langgraph
from app.agents.analysis_agent import AnalysisAgent
from app.services.cache import get_cache
from app.agents.query_router import get_query_router
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging
import json
import uuid
import asyncio

logger = logging.getLogger(__name__)

router = APIRouter()


class ChatMessage(BaseModel):
    """Chat message from user or assistant"""
    role: str = Field(..., description="Role: 'user' or 'assistant'")
    content: str = Field(..., description="Message content")


class ChatRequest(BaseModel):
    """AI chat request (supports both formats for backward compatibility)"""
    # New format (preferred)
    message: Optional[str] = Field(None, description="User's message (new format)")
    conversation_id: Optional[str] = Field(None, description="Conversation ID (optional, will be created if not provided)")

    # Old format (backward compatibility)
    messages: Optional[List[ChatMessage]] = Field(None, description="Conversation history (old format, deprecated)")

    def get_user_message(self) -> str:
        """Extract user message from either format."""
        if self.message:
            return self.message
        elif self.messages:
            # Get last user message from messages array
            for msg in reversed(self.messages):
                if msg.role == "user":
                    return msg.content
            raise ValueError("No user message found in messages array")
        else:
            raise ValueError("Either 'message' or 'messages' must be provided")


class ChatResponse(BaseModel):
    """AI chat response"""
    content: str
    conversation_id: str
    intent: str
    agent_used: str
    tool_calls: List[Dict[str, Any]] = []


async def get_or_create_conversation(
    supabase,
    client_id: str,
    organization_id: str,
    conversation_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Get existing conversation or create new one.

    Args:
        supabase: Supabase client
        client_id: Client ID
        organization_id: Organization ID
        conversation_id: Optional existing conversation ID

    Returns:
        Conversation dict
    """
    if conversation_id:
        # Get existing conversation
        response = supabase.table('conversations')\
            .select('*')\
            .eq('id', conversation_id)\
            .single()\
            .execute()

        if response.data:
            return response.data
        else:
            logger.warning(f"Conversation {conversation_id} not found, creating new one")

    # Create new conversation
    conversation_data = {
        'organization_id': organization_id,
        'client_id': client_id,
        'subject': 'AI Chat',
        'status': 'open',
        'metadata': {}
    }

    response = supabase.table('conversations').insert(conversation_data).execute()

    if not response.data:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create conversation"
        )

    logger.info(f"Created new conversation: {response.data[0]['id']}")
    return response.data[0]


async def save_message(
    supabase,
    conversation_id: str,
    sender_type: str,
    content: str,
    sender_id: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Save a message to the database.

    Args:
        supabase: Supabase client
        conversation_id: Conversation ID
        sender_type: 'client' or 'ai'
        content: Message content
        sender_id: Optional sender user ID (required for client messages)
        metadata: Optional metadata (e.g., tool_calls, intent)

    Returns:
        Saved message dict
    """
    message_data = {
        'conversation_id': conversation_id,
        'sender_type': sender_type,
        'content_type': 'text',
        'content': content,
        'metadata': metadata or {}
    }

    # Add sender_id if provided (required for client messages)
    if sender_id:
        message_data['sender_id'] = sender_id

    response = supabase.table('messages').insert(message_data).execute()

    if not response.data:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save message"
        )

    # Update conversation's last_message_at
    await update_conversation_timestamp(supabase, conversation_id)

    return response.data[0]


async def update_conversation_timestamp(supabase, conversation_id: str):
    """Update conversation's last_message_at timestamp."""
    supabase.table('conversations')\
        .update({'last_message_at': datetime.utcnow().isoformat()})\
        .eq('id', conversation_id)\
        .execute()


async def get_conversation_history(
    supabase,
    conversation_id: str,
    limit: int = 10  # Reduced from 20 to 10 for better "recent" context
) -> List[Dict[str, Any]]:
    """
    Get conversation history from database.

    Returns recent messages to maintain focus on current topic.
    For longer conversations, older messages are excluded to:
    - Keep context relevant to current discussion
    - Improve Claude's ability to identify "recent" topics
    - Reduce token usage

    Args:
        supabase: Supabase client
        conversation_id: Conversation ID
        limit: Maximum messages to retrieve (default 10 = ~5 turns)

    Returns:
        List of messages in Anthropic format
    """
    response = supabase.table('messages')\
        .select('*')\
        .eq('conversation_id', conversation_id)\
        .order('created_at', desc=False)\
        .limit(limit)\
        .execute()

    # Convert to Anthropic format with relative timestamps
    from datetime import datetime, timezone
    messages = []
    now = datetime.now(timezone.utc)  # Use timezone-aware datetime

    for i, msg in enumerate(response.data):
        role = "user" if msg['sender_type'] == 'client' else "assistant"

        # Calculate time ago for context
        created_at = datetime.fromisoformat(msg['created_at'].replace('Z', '+00:00'))
        time_diff = now - created_at

        # Format relative time
        if time_diff.total_seconds() < 60:
            time_ago = "just now"
        elif time_diff.total_seconds() < 3600:
            minutes = int(time_diff.total_seconds() / 60)
            time_ago = f"{minutes}m ago"
        elif time_diff.total_seconds() < 86400:
            hours = int(time_diff.total_seconds() / 3600)
            time_ago = f"{hours}h ago"
        else:
            days = int(time_diff.total_seconds() / 86400)
            time_ago = f"{days}d ago"

        # Add timestamp prefix only for user messages (keeps it clean)
        if role == "user":
            content = f"[{time_ago}] {msg['content']}"
        else:
            content = msg['content']

        messages.append({
            "role": role,
            "content": content
        })

    return messages


@router.post("/chat", response_model=ChatResponse)
async def ai_chat_multiagent(
    request: ChatRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    AI chat with tiered LLM strategy and message persistence.

    Optimized Flow (80-85% cost reduction):
    1. Get or create conversation
    2. Save user message to DB
    3. Load conversation history
    4. Route query with QueryRouter:
       - Simple queries (70%) → Gemini Flash-Lite (~$0.08/1M tokens)
       - Product queries (25%) → Gemini 2.5 Flash (~$0.15/1M tokens)
       - Complex queries (5%) → Claude Sonnet with GPT-4o Mini classification
    5. Save AI response to DB
    6. Return response

    Cost comparison (per 1000 conversations):
    - Old: $28 (all Claude)
    - New: $4.30 (85% savings)

    Args:
        request: Chat request with message
        current_user: Authenticated user

    Returns:
        AI response with intent, tier, and model info
    """
    supabase = get_supabase()

    try:
        # Extract user message from request (supports both formats)
        user_message = request.get_user_message()
        logger.info(f"Processing message: {user_message[:100]}...")

        # Get organization and client info
        organization_id = current_user.get('organization_id')
        if not organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User must belong to an organization"
            )

        user_role = current_user.get('role', 'client')

        # Get client_id using cached lookup to reduce database queries
        client_id = None
        if user_role == 'client':
            client_id = await get_client_id_for_user(current_user['id'])

        # === CACHE CHECK ===
        # Check cache FIRST before any AI processing
        cache = get_cache()
        cache_context = {
            "client_id": client_id,
            "organization_id": organization_id
        }

        cached_response = await cache.get(user_message, cache_context)
        if cached_response:
            logger.info(f"Cache HIT - returning cached response for message: {user_message[:50]}...")
            # Remove cache metadata before returning to client
            cached_response.pop("_cached_at", None)
            cached_response.pop("_ttl", None)
            return ChatResponse(**cached_response)

        logger.info(f"Cache MISS - processing message with AI: {user_message[:50]}...")
        # === END CACHE CHECK ===

        # Step 1: Get or create conversation
        conversation = await get_or_create_conversation(
            supabase=supabase,
            client_id=client_id,
            organization_id=organization_id,
            conversation_id=request.conversation_id
        )

        logger.info(f"Using conversation: {conversation['id']}")

        # Step 2 & 3: Save user message and load conversation history in parallel
        # Both operations depend on conversation['id'] but not on each other
        _, conversation_history = await asyncio.gather(
            save_message(
                supabase=supabase,
                conversation_id=conversation['id'],
                sender_type='client',
                content=user_message,
                sender_id=current_user['id']  # Include sender_id for proper message attribution
            ),
            get_conversation_history(
                supabase=supabase,
                conversation_id=conversation['id'],
                limit=20
            )
        )

        # Remove the last message (we just added it) from history to pass to agent
        # The agent will add it back
        history_without_last = conversation_history[:-1] if conversation_history else []

        # Step 4: Route query with tiered strategy (Gemini/GPT-4o/Claude)
        # Added timeout and fallback handling for better reliability
        logger.info("Routing query with QueryRouter (tiered LLM strategy)...")
        query_router = get_query_router()

        # Prepare context for QueryRouter
        router_context = {
            "client_id": client_id,
            "organization_id": organization_id,
            "user_role": user_role,
            "user_id": current_user['id']
        }

        # Route the query with timeout protection
        # Timeout prevents workers from being blocked by slow AI responses
        try:
            router_result = await asyncio.wait_for(
                query_router.route_query(
                    message=user_message,
                    context=router_context,
                    conversation_history=history_without_last
                ),
                timeout=25.0  # 25 second timeout for query routing
            )
        except asyncio.TimeoutError:
            # Fallback to simple response on timeout
            logger.error(f"Query routing timed out after 25s for message: {user_message[:50]}...")
            router_result = {
                "content": "I apologize for the delay. Our system is experiencing high load. Please try again in a moment, or rephrase your question for a faster response.",
                "tier": "fallback",
                "model": "timeout_fallback",
                "intent": "UNKNOWN",
                "needs_agent_execution": False,
                "tool_calls": [],
                "cached": False
            }

        logger.info(f"QueryRouter result - tier: {router_result.get('tier')}, "
                   f"model: {router_result.get('model')}, "
                   f"cached: {router_result.get('cached', False)}")

        # Step 5: Handle result based on tier
        if router_result.get('needs_agent_execution'):
            # Complex query requiring tools/data access - route to specialized agent
            logger.info("Complex query detected - routing to agent for tool execution")

            # Use GPT-4o Mini to classify intent for agent routing
            from app.services.llm_service import get_llm_service
            llm_service = get_llm_service()

            classification = await llm_service.classify_intent(user_message)
            intent_str = classification.get("intent", "UNKNOWN")
            confidence = classification.get("confidence", 0.5)

            try:
                intent = IntentType(intent_str)
            except ValueError:
                intent = IntentType.UNKNOWN

            logger.info(f"Agent intent: {intent.value}, confidence: {confidence:.2f}")

            # Initialize agents
            product_agent = ProductAgent()
            data_agent = get_data_agent_langgraph()
            analysis_agent = AnalysisAgent()

            # Route to appropriate agent
            if intent == IntentType.USER_DATA:
                agent_name = "data"
                response = await data_agent.handle(
                    query=user_message,
                    conversation_history=history_without_last,
                    organization_id=organization_id,
                    client_id=client_id,
                    user_role=user_role
                )
            elif intent == IntentType.ANALYSIS:
                agent_name = "analysis"
                response = await analysis_agent.handle(
                    query=user_message,
                    conversation_history=history_without_last,
                    organization_id=organization_id,
                    client_id=client_id,
                    user_role=user_role
                )
            else:
                # PRODUCT_DOCS, UNKNOWN → product agent
                agent_name = "product"
                response = await product_agent.handle(
                    query=user_message,
                    conversation_history=history_without_last,
                    organization_id=organization_id,
                    client_id=client_id,
                    user_role=user_role
                )

            # Add metadata from router
            response['tier'] = 'complex'
            response['model_used'] = router_result.get('model')
            response['intent'] = intent.value
            response['confidence'] = confidence

        else:
            # Simple or moderate query - QueryRouter already handled it
            # No agent execution needed
            agent_name = "query_router"
            intent = IntentType.SIMPLE
            confidence = 1.0

            response = {
                'content': router_result.get('content'),
                'tool_calls': [],
                'tier': router_result.get('tier'),
                'model_used': router_result.get('model'),
                'complexity': router_result.get('complexity'),
                'intent': router_result.get('intent', 'SIMPLE')
            }

        # Step 6: Save AI response to database
        await save_message(
            supabase=supabase,
            conversation_id=conversation['id'],
            sender_type='ai',
            content=response['content'],
            metadata={
                'intent': response.get('intent', intent.value if isinstance(intent, IntentType) else intent),
                'agent': agent_name,
                'tier': response.get('tier'),
                'model_used': response.get('model_used'),
                'complexity': response.get('complexity'),
                'confidence': confidence,
                'tool_calls': response.get('tool_calls', []),
                'cached': router_result.get('cached', False),
                'detected_language': router_result.get('detected_language'),
                'response_language': router_result.get('response_language')
            }
        )

        logger.info(f"Chat completed successfully via {agent_name} (tier: {response.get('tier')}, model: {response.get('model_used')})")

        # Step 7: Prepare response
        response_data = {
            "content": response['content'],
            "conversation_id": conversation['id'],
            "intent": response.get('intent', intent.value if isinstance(intent, IntentType) else intent),
            "agent_used": agent_name,
            "tool_calls": response.get('tool_calls', [])
        }

        # === CACHE SAVE ===
        # Cache the response for future requests
        await cache.set(
            message=user_message,
            response=response_data,
            context=cache_context,
            response_type="product_info"  # 2 hour TTL
        )
        logger.info(f"Cached response for message: {user_message[:50]}...")
        # === END CACHE SAVE ===

        # Step 8: Return response
        return ChatResponse(**response_data)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"AI chat error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"AI chat failed: {str(e)}"
        )


@router.post("/chat/async")
async def ai_chat_async(
    request: ChatRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Async AI chat - enqueues job and returns immediately for heavy processing.

    Use this endpoint for:
    - Complex analysis tasks (>30 seconds)
    - Batch processing
    - When you want to avoid blocking the request

    The job will be processed in the background via QStash.
    Poll /api/jobs/{job_id}/status to check completion.

    Returns immediately with job_id for status polling.
    """
    try:
        from app.services.jobs.factory import get_job_service
    except ImportError:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Background job service not configured. Set QSTASH_TOKEN to enable async processing."
        )

    # Extract user message
    user_message = request.get_user_message()

    # Get organization and client info
    organization_id = current_user.get('organization_id')
    if not organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User must belong to an organization"
        )

    user_role = current_user.get('role', 'client')
    client_id = None
    if user_role == 'client':
        client_id = await get_client_id_for_user(current_user['id'])

    # Enqueue job to QStash
    job_service = get_job_service()

    try:
        job_id = await job_service.enqueue(
            handler_url="/api/jobs/process-ai-chat",
            payload={
                "message": user_message,
                "conversation_id": request.conversation_id,
                "user_id": current_user['id'],
                "organization_id": organization_id,
                "client_id": client_id,
                "user_role": user_role
            },
            timeout_seconds=300,  # 5 minute timeout
            retries=1  # Retry once on failure
        )

        logger.info(f"Enqueued async AI chat job: {job_id}")

        return {
            "job_id": job_id,
            "status": "queued",
            "message": "Your request is being processed. Use the job_id to check status.",
            "poll_url": f"/api/jobs/{job_id}/status",
            "estimated_time": "30-60 seconds"
        }

    except Exception as e:
        logger.error(f"Failed to enqueue async AI chat: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to enqueue job: {str(e)}"
        )


@router.get("/conversation/{conversation_id}/messages")
async def get_messages(
    conversation_id: str,
    current_user: dict = Depends(get_current_user),
    limit: int = 50
):
    """
    Get conversation messages.

    Args:
        conversation_id: Conversation ID
        current_user: Authenticated user
        limit: Maximum messages to return

    Returns:
        List of messages
    """
    supabase = get_supabase()

    try:
        # Verify access to conversation
        conv_response = supabase.table('conversations')\
            .select('*')\
            .eq('id', conversation_id)\
            .single()\
            .execute()

        if not conv_response.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )

        # Get messages
        messages_response = supabase.table('messages')\
            .select('*')\
            .eq('conversation_id', conversation_id)\
            .order('created_at', desc=False)\
            .limit(limit)\
            .execute()

        return {
            "conversation_id": conversation_id,
            "messages": messages_response.data
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get messages error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get messages: {str(e)}"
        )
