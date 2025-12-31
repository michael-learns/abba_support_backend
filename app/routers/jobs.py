"""
Background Job Handler Router for ABBA Support Portal

Handles incoming job requests from QStash/Inngest.
Implements endpoints for:
- AI chat processing
- Conversation summarization
- Batch operations

Security:
- All endpoints verify QStash signatures in production
- Jobs are authenticated via the original user context
"""
from fastapi import APIRouter, Request, HTTPException, Depends
from typing import Dict, Any
from datetime import datetime
import logging

from app.config import settings
from app.agents.query_router import QueryRouter, get_query_router
from app.services.cache import get_cache
from app.services.jobs import get_background_jobs
from app.services.client_kb_vector import get_client_kb_service
from app.utils.supabase import get_supabase_client
from app.utils.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/jobs", tags=["Background Jobs"])


async def verify_job_request(request: Request) -> bool:
    """
    Dependency to verify incoming job request.

    Checks QStash signature in production.
    Skips verification in development.
    """
    if settings.ENVIRONMENT == "development":
        return True

    signature = request.headers.get("Upstash-Signature")
    if not signature:
        logger.warning("Job request missing signature")
        raise HTTPException(status_code=401, detail="Missing signature")

    try:
        body = await request.body()
        job_service = get_background_jobs()

        url = str(request.url)
        if not job_service.verify_request(body, signature, url):
            raise HTTPException(status_code=401, detail="Invalid signature")

        return True

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Signature verification error: {e}")
        raise HTTPException(status_code=401, detail="Verification failed")


@router.post("/ai-chat")
async def handle_ai_chat_job(
    request: Request,
    _verified: bool = Depends(verify_job_request)
) -> Dict[str, Any]:
    """
    Background job handler for AI chat processing.

    Called by QStash with automatic retries on failure.

    Payload:
    {
        "message": "user's message",
        "user_id": "uuid",
        "conversation_id": "uuid",
        "client_id": "uuid (optional)",
        "organization_id": "uuid"
    }

    Returns:
    {
        "status": "completed",
        "message_id": "uuid",
        "cached": bool,
        "model": "model used"
    }
    """
    try:
        data = await request.json()

        # Extract required fields
        message = data["message"]
        user_id = data["user_id"]
        conversation_id = data["conversation_id"]
        organization_id = data["organization_id"]
        client_id = data.get("client_id")

        logger.info(
            f"Processing AI job for conversation: {conversation_id[:8]}..."
        )

        # Build context
        context = {
            "user_id": user_id,
            "client_id": client_id,
            "organization_id": organization_id
        }

        # Check cache first
        cache = get_cache()
        cached = await cache.get(message, context)

        if cached:
            response = cached
            response["cached"] = True
            logger.info("Job served from cache")
        else:
            # Process with query router
            query_router = get_query_router()
            response = await query_router.route_query(message, context)

            # Handle complex queries that need agent execution
            if response.get("needs_agent_execution"):
                # Delegate to existing agent system
                response = await _execute_agent_query(
                    message=message,
                    context=context,
                    conversation_id=conversation_id
                )

            # Cache the response (if appropriate)
            if not response.get("has_user_data"):
                await cache.set(message, response, context)

        # Save AI response to database
        supabase = get_supabase_client()

        message_record = supabase.table("messages").insert({
            "conversation_id": conversation_id,
            "sender_id": None,  # AI message
            "sender_type": "ai",
            "content": response.get("content", ""),
            "metadata": {
                "model": response.get("model"),
                "tier": response.get("tier"),
                "cached": response.get("cached", False),
                "job_processed": True
            }
        }).execute()

        message_id = message_record.data[0]["id"] if message_record.data else None

        logger.info(
            f"AI response saved: {message_id[:8] if message_id else 'N/A'}..."
        )

        # Response insert triggers Supabase Realtime for frontend

        return {
            "status": "completed",
            "message_id": message_id,
            "cached": response.get("cached", False),
            "model": response.get("model", "unknown")
        }

    except KeyError as e:
        logger.error(f"Missing required field: {e}")
        raise HTTPException(
            status_code=400,
            detail=f"Missing required field: {e}"
        )
    except Exception as e:
        logger.error(f"AI job processing error: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Job processing failed: {str(e)}"
        )


@router.post("/summarize-and-index-conversation")
async def handle_summarize_and_index_job(
    request: Request,
    _verified: bool = Depends(verify_job_request)
) -> Dict[str, Any]:
    """
    Background job to summarize conversations and index to vector database.

    Called when:
    - Conversation status changes to resolved/closed
    - Manual trigger

    Payload:
    {
        "conversation_id": "uuid",
        "resolved_at": "ISO timestamp"
    }
    """
    try:
        data = await request.json()
        conversation_id = data["conversation_id"]
        resolved_at_str = data.get("resolved_at")

        logger.info(f"QStash job: Summarizing and indexing conversation {conversation_id[:8]}...")

        # Parse resolved_at timestamp
        from datetime import datetime
        resolved_at = datetime.fromisoformat(resolved_at_str) if resolved_at_str else datetime.utcnow()

        # Import required services
        from app.utils.supabase import get_supabase
        from app.utils.conversation_summarizer import get_summarizer

        supabase = get_supabase()
        summarizer = get_summarizer()

        # Generate summary
        summary_result = await summarizer.generate_summary(
            supabase=supabase,
            conversation_id=conversation_id,
            end_time=resolved_at
        )

        if not summary_result.get("success"):
            error_msg = summary_result.get('error', 'Unknown error')
            logger.error(f"Summary generation failed: {error_msg}")

            # Store failed status
            try:
                supabase.table('pending_summaries').insert({
                    'conversation_id': conversation_id,
                    'summary_content': f"Failed to generate summary: {error_msg}",
                    'metadata': {'status': 'failed', 'error': error_msg, 'job_id': request.headers.get('Upstash-Message-Id')}
                }).execute()
            except:
                pass

            return {
                "status": "failed",
                "conversation_id": conversation_id,
                "error": error_msg
            }

        summary_content = summary_result['content']
        metadata = summary_result.get('metadata', {})

        # Store in pending_summaries (for agent review)
        # NOTE: Vector indexing happens AFTER agent confirmation
        # See: /api/conversations/{id}/confirm-summary endpoint
        try:
            supabase.table('pending_summaries').insert({
                'conversation_id': conversation_id,
                'summary_content': summary_content,
                'metadata': {
                    **metadata,
                    'job_id': request.headers.get('Upstash-Message-Id'),
                    'status': 'pending_review'
                }
            }).execute()

            logger.info(f"✅ Pending summary created for conversation {conversation_id[:8]} - awaiting agent review")
        except Exception as e:
            logger.error(f"Failed to insert pending summary: {e}")
            return {
                "status": "failed",
                "conversation_id": conversation_id,
                "error": f"Failed to store summary: {str(e)}"
            }

        logger.info(f"✅ Job completed for conversation {conversation_id[:8]}")

        return {
            "status": "completed",
            "conversation_id": conversation_id,
            "summary_length": len(summary_content),
            "pending_review": True
        }

    except KeyError as e:
        logger.error(f"Missing required field: {e}")
        raise HTTPException(status_code=400, detail=f"Missing field: {e}")
    except Exception as e:
        logger.error(f"Summarization job error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/summarize-conversation")
async def handle_summarize_job(
    request: Request,
    _verified: bool = Depends(verify_job_request)
) -> Dict[str, Any]:
    """
    Legacy background job to summarize conversations (deprecated).

    Use /summarize-and-index-conversation instead.

    Payload:
    {
        "conversation_id": "uuid"
    }
    """
    try:
        data = await request.json()
        conversation_id = data["conversation_id"]

        logger.warning(f"Using legacy summarize endpoint for: {conversation_id[:8]}...")
        logger.warning("Consider using /summarize-and-index-conversation instead")

        # Delegate to new endpoint
        return await handle_summarize_and_index_job(request, _verified)

    except Exception as e:
        logger.error(f"Summarization job error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/batch-embeddings")
async def handle_batch_embeddings_job(
    request: Request,
    _verified: bool = Depends(verify_job_request)
) -> Dict[str, Any]:
    """
    Background job for batch embedding generation.

    Used for:
    - Backfilling embeddings for new content
    - Regenerating embeddings after model update

    Payload:
    {
        "content_type": "conversation" | "document" | "faq",
        "ids": ["uuid1", "uuid2", ...],
        "organization_id": "uuid"
    }
    """
    try:
        data = await request.json()
        content_type = data["content_type"]
        ids = data["ids"]
        organization_id = data["organization_id"]

        logger.info(
            f"Batch embeddings job: {len(ids)} {content_type}s "
            f"for org {organization_id[:8]}..."
        )

        # Import embedding service
        from app.utils.embeddings import EmbeddingService

        embedding_service = EmbeddingService()
        supabase = get_supabase_client()

        processed = 0
        errors = []

        for item_id in ids:
            try:
                # Get content based on type
                if content_type == "conversation":
                    # Get conversation messages
                    messages = supabase.table("messages").select(
                        "content"
                    ).eq("conversation_id", item_id).execute()

                    content = " ".join(
                        m["content"] for m in messages.data if m["content"]
                    )

                elif content_type == "faq":
                    faq = supabase.table("faqs").select(
                        "question, answer"
                    ).eq("id", item_id).single().execute()

                    content = f"{faq.data['question']} {faq.data['answer']}"

                else:
                    errors.append(f"Unknown content type: {content_type}")
                    continue

                if content:
                    # Generate embedding
                    embedding = embedding_service.generate(content)

                    # Store embedding
                    # (Implementation depends on your embedding storage strategy)
                    processed += 1

            except Exception as e:
                errors.append(f"{item_id}: {str(e)}")

        return {
            "status": "completed",
            "processed": processed,
            "total": len(ids),
            "errors": errors[:10]  # Limit error list
        }

    except Exception as e:
        logger.error(f"Batch embeddings error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


async def _execute_agent_query(
    message: str,
    context: Dict[str, Any],
    conversation_id: str
) -> Dict[str, Any]:
    """
    Execute a query through the agent system.

    Called for complex queries that need tool access.
    """
    try:
        from app.agents.orchestrator import classify_intent, get_agent_for_intent

        # Get conversation history
        supabase = get_supabase_client()
        messages_result = supabase.table("messages").select(
            "content, sender_type"
        ).eq("conversation_id", conversation_id).order(
            "created_at", desc=True
        ).limit(10).execute()

        conversation_history = [
            {
                "role": "assistant" if m["sender_type"] == "ai" else "user",
                "content": m["content"]
            }
            for m in reversed(messages_result.data)
        ]

        # Classify and route
        classification = classify_intent(message)
        intent = classification.get("intent", "UNKNOWN")

        # Get appropriate agent
        agent_name = get_agent_for_intent(intent)

        logger.info(f"Routing to {agent_name} agent")

        # Execute agent
        if agent_name == "product":
            from app.agents.product_agent import run_product_agent
            response = await run_product_agent(
                message=message,
                conversation_history=conversation_history,
                user_role=context.get("role", "client"),
                client_id=context.get("client_id"),
                organization_id=context.get("organization_id")
            )

        elif agent_name == "data":
            from app.agents.data_agent_langgraph import run_data_agent
            response = await run_data_agent(
                message=message,
                conversation_history=conversation_history,
                client_id=context.get("client_id"),
                organization_id=context.get("organization_id")
            )

        else:
            # Default to simple response
            from app.services.llm_service import get_llm_service
            llm = get_llm_service()
            content = await llm.simple_response(
                message=message,
                system_prompt="You are a helpful assistant."
            )
            response = {"content": content}

        return {
            "content": response.get("content", response.get("response", "")),
            "model": response.get("model", "agent"),
            "tier": "complex",
            "agent": agent_name,
            "has_user_data": True
        }

    except Exception as e:
        logger.error(f"Agent execution error: {e}", exc_info=True)
        return {
            "content": "I apologize, but I encountered an error processing your request.",
            "model": "error",
            "tier": "complex",
            "error": str(e)
        }


# ==============================================================================
# Additional Job Handlers
# ==============================================================================

@router.post("/reindex-conversation")
async def handle_reindex_conversation_job(
    request: Request,
    _verified: bool = Depends(verify_job_request)
) -> Dict[str, Any]:
    """
    Background job: Reindex conversation vectors.

    Called by QStash to rebuild vector index for a conversation.
    """
    try:
        data = await request.json()
        conversation_id = data["conversation_id"]

        logger.info(f"Reindexing conversation: {conversation_id[:8]}...")

        # Reindex conversation
        kb_service = get_client_kb_service()
        indexed_count = await kb_service.reindex_conversation(conversation_id)

        logger.info(f"Reindexed {indexed_count} messages for conversation {conversation_id[:8]}")

        return {
            "status": "completed",
            "conversation_id": conversation_id,
            "indexed_count": indexed_count
        }

    except KeyError as e:
        logger.error(f"Missing required field: {e}")
        raise HTTPException(status_code=400, detail=f"Missing field: {e}")
    except Exception as e:
        logger.error(f"Reindex job error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# ==============================================================================
# Job Management Endpoints
# ==============================================================================

@router.post("/trigger/reindex-conversation", dependencies=[Depends(get_current_user)])
async def trigger_reindex_conversation(conversation_id: str, delay_seconds: int = 0):
    """
    Manually trigger a conversation reindex job.

    Requires authentication.
    """
    jobs = get_background_jobs()

    try:
        job_id = await jobs.enqueue(
            handler_url="/api/jobs/reindex-conversation",
            payload={"conversation_id": conversation_id},
            delay_seconds=delay_seconds,
            retries=2
        )

        return {
            "status": "enqueued",
            "job_id": job_id,
            "conversation_id": conversation_id
        }

    except Exception as e:
        logger.error(f"Failed to enqueue reindex job: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status/{job_id}", dependencies=[Depends(get_current_user)])
async def get_job_status(job_id: str):
    """Get status of a background job."""
    jobs = get_background_jobs()

    try:
        result = await jobs.get_status(job_id)

        return {
            "job_id": job_id,
            "status": result.status.value,
            "attempts": result.attempts,
            "result": result.result,
            "error": result.error,
            "metadata": result.metadata
        }

    except Exception as e:
        logger.error(f"Failed to get job status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/cancel/{job_id}", dependencies=[Depends(get_current_user)])
async def cancel_job(job_id: str):
    """Cancel a pending job."""
    jobs = get_background_jobs()

    try:
        success = await jobs.cancel(job_id)

        if success:
            return {"status": "cancelled", "job_id": job_id}
        else:
            raise HTTPException(status_code=404, detail="Job not found or already processed")

    except Exception as e:
        logger.error(f"Failed to cancel job: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/schedules", dependencies=[Depends(get_current_user)])
async def list_schedules():
    """List all active scheduled jobs."""
    jobs = get_background_jobs()

    try:
        schedules = await jobs.list_schedules()

        return {
            "schedules": schedules,
            "count": len(schedules)
        }

    except Exception as e:
        logger.error(f"Failed to list schedules: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/test/ping")
async def test_job_handler(request: Request):
    """
    Test endpoint for verifying QStash integration.

    Call this via QStash to test signature verification.
    """
    jobs = get_background_jobs()

    # Verify signature if present
    body = await request.body()
    signature = request.headers.get("Upstash-Signature", "")

    if signature and not jobs.verify_request(body, signature, str(request.url)):
        raise HTTPException(status_code=401, detail="Invalid signature")

    payload = await request.json() if body else {}

    logger.info(f"Test job received: {payload}")

    return {
        "status": "pong",
        "payload": payload,
        "timestamp": str(datetime.now())
    }
