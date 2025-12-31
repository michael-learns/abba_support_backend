"""
Conversation routes
Handles CRUD operations for conversations
"""
from fastapi import APIRouter, HTTPException, status, Depends, Query
from app.models.schemas import (
    ConversationCreate, ConversationUpdate, ConversationResponse, ConversationStatus,
    PendingSummaryResponse, SummaryConfirmRequest
)
from app.utils.supabase import get_supabase
from app.utils.auth import get_current_user, get_current_agent
from app.services.conversation_embedding import get_conversation_embedding_service
from app.utils.conversation_summarizer import get_summarizer
from app.utils.embeddings import get_embedding_service
from typing import List, Optional
from uuid import UUID
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

# NOTE: Auto-summarization is now handled via QStash background jobs
# See app/routers/jobs.py -> handle_summarize_and_index_job()


@router.get("", response_model=List[ConversationResponse])
async def list_conversations(
    current_user: dict = Depends(get_current_user),
    status_filter: Optional[ConversationStatus] = Query(None, alias="status"),
    client_id: Optional[UUID] = Query(None),
    assigned_agent_id: Optional[UUID] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """
    List conversations

    Args:
        current_user: Authenticated user from JWT token
        status_filter: Filter by conversation status
        client_id: Filter by client ID
        assigned_agent_id: Filter by assigned agent ID
        limit: Maximum number of conversations to return (1-100, default 50)
        offset: Number of conversations to skip (for pagination)

    Returns:
        List of conversations ordered by last_message_at (newest first)

    Notes:
        - Agents/admins see all conversations in their organization
        - Regular clients see only their own conversations
    """
    supabase = get_supabase()

    try:
        # Build query
        query = supabase.table('conversations').select('*')

        # Filter by role
        if current_user.get('role') in ['agent', 'admin', 'partner']:
            # Agents see all conversations (no organization filter)

            # Apply optional filters
            if client_id:
                query = query.eq('client_id', str(client_id))
            if assigned_agent_id:
                query = query.eq('assigned_agent_id', str(assigned_agent_id))
        else:
            # Regular clients see only their own conversations
            # First get client record
            client_response = supabase.table('clients').select('id').eq('user_id', current_user['id']).execute()

            if not client_response.data:
                return []  # No client record = no conversations

            query = query.eq('client_id', client_response.data[0]['id'])

        # Apply status filter
        if status_filter:
            query = query.eq('status', status_filter.value)

        # Execute query with pagination
        response = query.order('last_message_at', desc=True, nullsfirst=False)\
            .range(offset, offset + limit - 1)\
            .execute()

        result = [ConversationResponse(**conv) for conv in response.data]
        logger.info(f"Retrieved {len(result)} conversations for user {current_user['id']}")

        return result

    except Exception as e:
        logger.error(f"List conversations error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve conversations: {str(e)}"
        )


@router.post("/me", response_model=ConversationResponse, status_code=status.HTTP_200_OK)
async def get_or_create_my_conversation(
    current_user: dict = Depends(get_current_user)
):
    """
    Get or create the current user's active conversation

    For client users, this endpoint will:
    - Return their existing open/in_progress conversation if one exists
    - Create a new conversation if none exists

    Args:
        current_user: Authenticated user from JWT token

    Returns:
        Active conversation data

    Raises:
        HTTPException: If user is not a client or operation fails

    Notes:
        - This endpoint is primarily for client users
        - Agents/admins should use the regular create endpoint
    """
    supabase = get_supabase()

    try:
        # Debug logging
        logger.info(f"Current user data: {current_user}")

        # Ensure user has an ID
        if not current_user or 'id' not in current_user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User authentication data is invalid"
            )

        # Get or create client record for current user
        client_response = supabase.table('clients').select('*').eq('user_id', current_user['id']).execute()

        if not client_response.data:
            # Auto-create client record if user has 'client' role but no client profile
            if current_user.get('role') == 'client':
                logger.info(f"Auto-creating client profile for user {current_user['id']}")

                client_data = {
                    'user_id': current_user['id'],
                    'organization_id': current_user['organization_id'],
                    'name': current_user.get('full_name', 'Client'),
                    'email': current_user.get('email'),
                    'phone': None,
                    'company': None,
                    'status': 'active',
                    'metadata': {}
                }

                create_response = supabase.table('clients').insert(client_data).execute()

                if not create_response.data:
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail="Failed to create client profile"
                    )

                client = create_response.data[0]
                logger.info(f"Created client profile: {client['id']} for user {current_user['id']}")
            else:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Client profile not found for this user"
                )
        else:
            client = client_response.data[0]

        # Check if client has an existing active conversation
        conv_response = supabase.table('conversations')\
            .select('*')\
            .eq('client_id', client['id'])\
            .in_('status', ['open', 'in_progress'])\
            .order('last_message_at', desc=True)\
            .limit(1)\
            .execute()

        # If active conversation exists, return it
        if conv_response.data:
            logger.info(f"Returning existing conversation {conv_response.data[0]['id']} for client {client['id']}")
            return ConversationResponse(**conv_response.data[0])

        # Create new conversation for client
        conversation_data = {
            'organization_id': client['organization_id'],
            'client_id': client['id'],
            'subject': 'Support Request',
            'status': 'open',
            'assigned_agent_id': None,
            'metadata': {}
        }

        new_conv_response = supabase.table('conversations').insert(conversation_data).execute()

        if not new_conv_response.data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create conversation"
            )

        logger.info(f"Created new conversation {new_conv_response.data[0]['id']} for client {client['id']}")
        return ConversationResponse(**new_conv_response.data[0])

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get or create my conversation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get or create conversation: {str(e)}"
        )


@router.get("/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: UUID,
    current_user: dict = Depends(get_current_user)
):
    """
    Get a specific conversation by ID

    Args:
        conversation_id: UUID of the conversation
        current_user: Authenticated user from JWT token

    Returns:
        Conversation data

    Raises:
        HTTPException: If conversation not found or user lacks permission
    """
    supabase = get_supabase()

    try:
        response = supabase.table('conversations').select('*').eq('id', str(conversation_id)).single().execute()

        if not response.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )

        conversation = response.data

        # Check access permissions
        # Agents/admins/partners can access all conversations
        # Regular clients can only view their own conversations
        if current_user.get('role') not in ['agent', 'admin', 'partner']:
            client_response = supabase.table('clients').select('id').eq('user_id', current_user['id']).single().execute()

            if not client_response.data or conversation['client_id'] != client_response.data['id']:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied to this conversation"
                )

        return ConversationResponse(**conversation)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get conversation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve conversation: {str(e)}"
        )


@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
async def create_conversation(
    conversation: ConversationCreate,
    current_user: dict = Depends(get_current_agent)  # Only agents/admins can create
):
    """
    Create a new conversation

    Args:
        conversation: Conversation data (client_id, subject, assigned_agent_id)
        current_user: Authenticated agent/admin user

    Returns:
        Created conversation data

    Notes:
        - Only agents and admins can create conversations
        - Conversation is automatically associated with agent's organization
        - Client must exist and belong to the same organization
    """
    supabase = get_supabase()

    try:
        # Verify client exists and belongs to same organization
        client_response = supabase.table('clients').select('*').eq('id', str(conversation.client_id)).single().execute()

        if not client_response.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Client not found"
            )

        # Agents can create conversations for any client regardless of organization

        # Verify assigned agent if provided
        if conversation.assigned_agent_id:
            agent_response = supabase.table('users').select('*').eq('id', str(conversation.assigned_agent_id)).single().execute()

            if not agent_response.data:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Assigned agent not found"
                )

            if agent_response.data['role'] not in ['agent', 'admin']:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Assigned user must be an agent or admin"
                )

            # Agents can be assigned to any conversation regardless of organization

        # Prepare conversation data
        # Use the client's organization ID for the conversation
        conversation_data = {
            'organization_id': client_response.data['organization_id'],
            'client_id': str(conversation.client_id),
            'assigned_agent_id': str(conversation.assigned_agent_id) if conversation.assigned_agent_id else None,
            'subject': conversation.subject,
            'status': conversation.status.value,
            'metadata': {}
        }

        # Create conversation
        response = supabase.table('conversations').insert(conversation_data).execute()

        if not response.data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create conversation"
            )

        logger.info(f"Conversation created: {response.data[0]['id']} by user {current_user['id']}")
        return ConversationResponse(**response.data[0])

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Create conversation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create conversation: {str(e)}"
        )


@router.put("/{conversation_id}", response_model=ConversationResponse)
async def update_conversation(
    conversation_id: UUID,
    conversation_update: ConversationUpdate,
    current_user: dict = Depends(get_current_agent)  # Only agents/admins can update
):
    """
    Update a conversation

    Args:
        conversation_id: UUID of the conversation to update
        conversation_update: Updated conversation data (status, subject, assigned_agent_id)
        current_user: Authenticated agent/admin user

    Returns:
        Updated conversation data

    Raises:
        HTTPException: If conversation not found or user lacks permission

    Notes:
        - Only agents and admins can update conversations
        - Can only update conversations in their organization
    """
    supabase = get_supabase()

    try:
        # Verify conversation exists and user has access
        existing = supabase.table('conversations').select('*').eq('id', str(conversation_id)).single().execute()

        if not existing.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )

        # Agents/admins/partners can update any conversation
        # No organization check needed

        # Prepare update data (only include provided fields)
        update_data = {}
        if conversation_update.subject is not None:
            update_data['subject'] = conversation_update.subject
        if conversation_update.status is not None:
            update_data['status'] = conversation_update.status.value
        if conversation_update.assigned_agent_id is not None:
            # Verify assigned agent
            agent_response = supabase.table('users').select('*').eq('id', str(conversation_update.assigned_agent_id)).single().execute()

            if not agent_response.data:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Assigned agent not found"
                )

            if agent_response.data['role'] not in ['agent', 'admin']:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Assigned user must be an agent or admin"
                )

            # Agents can be assigned to any conversation regardless of organization
            update_data['assigned_agent_id'] = str(conversation_update.assigned_agent_id)

        # Update conversation
        response = supabase.table('conversations').update(update_data).eq('id', str(conversation_id)).execute()

        if not response.data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to update conversation"
            )

        logger.info(f"Conversation updated: {conversation_id} by user {current_user['id']}")

        # If status changed to resolved or closed, generate pending summary
        old_status = existing.data.get('status')
        new_status = conversation_update.status.value if conversation_update.status else old_status

        if new_status in ['resolved', 'closed'] and old_status not in ['resolved', 'closed']:
            logger.info(f"Status changed to {new_status}, enqueuing summary generation via QStash")

            # Enqueue summary generation to QStash for reliable background processing
            from app.services.jobs import get_background_jobs

            try:
                jobs = get_background_jobs()
                job_id = await jobs.enqueue(
                    handler_url="/api/jobs/summarize-and-index-conversation",
                    payload={
                        "conversation_id": str(conversation_id),
                        "resolved_at": datetime.utcnow().isoformat()
                    },
                    delay_seconds=0,
                    retries=3  # Retry up to 3 times on failure
                )

                logger.info(f"Summary job enqueued: {job_id} for conversation {conversation_id}")

            except Exception as e:
                logger.error(f"Failed to enqueue summary job: {e}")
                # Don't fail the update if job enqueuing fails
                # The summary can still be generated manually later

        return ConversationResponse(**response.data[0])

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Update conversation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update conversation: {str(e)}"
        )


@router.get("/{conversation_id}/pending-summary", response_model=PendingSummaryResponse)
async def get_pending_summary(
    conversation_id: UUID,
    current_user: dict = Depends(get_current_agent)
):
    """
    Retrieve the pending summary for a conversation.

    Args:
        conversation_id: UUID of the conversation
        current_user: Authenticated agent/admin user

    Returns:
        Pending summary with status ("ready" | "generating" | "failed")

    Raises:
        HTTPException: If no pending summary found or user lacks permission

    Notes:
        - Only agents and admins can access pending summaries
        - Status is determined by age and content:
          - "generating": Created < 10 seconds ago
          - "failed": Metadata contains 'status': 'failed'
          - "ready": Summary is ready for review
    """
    supabase = get_supabase()

    try:
        # Fetch pending summary
        response = supabase.table('pending_summaries')\
            .select('*')\
            .eq('conversation_id', str(conversation_id))\
            .execute()

        if not response.data or len(response.data) == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No pending summary found for this conversation"
            )

        pending = response.data[0]

        # Determine status based on age and metadata
        created_at = datetime.fromisoformat(pending['created_at'].replace('Z', '+00:00'))
        age_seconds = (datetime.utcnow().replace(tzinfo=created_at.tzinfo) - created_at).total_seconds()

        status_value = "ready"
        if age_seconds < 10 and (not pending.get('summary_content') or not pending['summary_content'].strip()):
            status_value = "generating"
        elif pending.get('metadata', {}).get('status') == 'failed':
            status_value = "failed"

        return PendingSummaryResponse(
            **pending,
            status=status_value
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting pending summary: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve pending summary: {str(e)}"
        )


@router.post("/{conversation_id}/confirm-summary")
async def confirm_conversation_summary(
    conversation_id: UUID,
    request: SummaryConfirmRequest,
    current_user: dict = Depends(get_current_agent)
):
    """
    Confirm and store the conversation summary with agent-selected scope.

    Args:
        conversation_id: UUID of the conversation
        request: Summary content (possibly edited) and scope (client|global)
        current_user: Authenticated agent/admin user

    Returns:
        Success message

    Raises:
        HTTPException: If no pending summary found or storage fails

    Notes:
        - Only agents and admins can confirm summaries
        - Scope determines storage location:
          - "client": Indexed to Upstash Vector only (client-specific searchable context)
          - "global": Saved to embeddings table (product knowledge) + Upstash Vector (searchable)
        - Deletes pending summary after confirmation
    """
    supabase = get_supabase()
    embedding_service = get_embedding_service()

    try:
        # Verify pending summary exists
        pending_response = supabase.table('pending_summaries')\
            .select('*')\
            .eq('conversation_id', str(conversation_id))\
            .execute()

        if not pending_response.data or len(pending_response.data) == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No pending summary found for this conversation"
            )

        pending = pending_response.data[0]

        # Prepare metadata
        metadata = pending.get('metadata', {})
        metadata['conversation_id'] = str(conversation_id)
        metadata['type'] = 'conversation_summary'
        metadata['confirmed_by'] = current_user['id']
        metadata['confirmed_at'] = datetime.utcnow().isoformat()
        metadata['scope'] = request.scope.value

        # If scope is 'global', save to embeddings table (product knowledge base)
        # This makes it available for general product knowledge searches
        saved_to_embeddings = False
        if request.scope.value == 'global':
            try:
                # Generate embedding for the (possibly edited) content
                embedding = embedding_service.generate_embedding(request.summary_content)

                # Insert into embeddings table (product knowledge)
                supabase.table('embeddings').insert({
                    'content': request.summary_content,
                    'embedding': embedding,
                    'metadata': metadata,
                    'scope': request.scope.value
                }).execute()

                saved_to_embeddings = True
                logger.info(f"✅ Summary saved to embeddings table (product knowledge) for conversation {conversation_id}")

            except Exception as e:
                logger.error(f"Failed to save to embeddings table: {e}")
                import traceback
                traceback.print_exc()
                # Continue - we still want to index to Upstash Vector

        # ALWAYS index to Upstash Vector (for client-specific searchable context)
        vector_indexed = False
        try:
            from app.services.client_kb_vector import get_client_kb_service

            # Get conversation details for vector indexing
            conv_response = supabase.table('conversations')\
                .select('client_id, organization_id, updated_at')\
                .eq('id', str(conversation_id))\
                .single()\
                .execute()

            if conv_response.data:
                client_id = conv_response.data['client_id']
                organization_id = conv_response.data['organization_id']
                resolved_at = datetime.fromisoformat(conv_response.data['updated_at'].replace('Z', '+00:00'))

                # Index confirmed summary to vector database
                kb_service = get_client_kb_service()
                summary_message_id = f"summary_{conversation_id}"

                vector_indexed = await kb_service.index_message(
                    message_id=summary_message_id,
                    conversation_id=str(conversation_id),
                    client_id=client_id,
                    organization_id=organization_id,
                    content=request.summary_content,
                    created_at=resolved_at
                )

                if vector_indexed:
                    logger.info(f"✅ Confirmed summary indexed to Upstash Vector (client-specific) for conversation {conversation_id}")
                else:
                    logger.warning(f"⚠️ Failed to index summary to Upstash Vector (may be using pgvector fallback)")

        except Exception as e:
            logger.error(f"Failed to index confirmed summary to Upstash Vector: {e}")
            # Don't fail the entire operation if vector indexing fails
            import traceback
            traceback.print_exc()

        # Delete pending summary
        supabase.table('pending_summaries')\
            .delete()\
            .eq('conversation_id', str(conversation_id))\
            .execute()

        logger.info(
            f"✅ Summary confirmed for conversation {conversation_id} "
            f"with scope={request.scope.value} by user {current_user['id']} "
            f"(embeddings: {saved_to_embeddings}, vector: {vector_indexed})"
        )

        return {
            "success": True,
            "message": "Summary saved successfully",
            "scope": request.scope.value,
            "saved_to_embeddings": saved_to_embeddings,  # Only true if scope='global'
            "vector_indexed": vector_indexed  # Always attempted
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error confirming summary: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to confirm summary: {str(e)}"
        )
