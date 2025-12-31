"""
Message routes
Handles creating and retrieving messages in conversations
"""
from fastapi import APIRouter, HTTPException, status, Depends, Query
from app.models.schemas import MessageCreate, MessageResponse
from app.utils.supabase import get_supabase
from app.utils.auth import get_current_user
from typing import List
from uuid import UUID
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_message(
    message: MessageCreate,
    current_user: dict = Depends(get_current_user)
):
    """
    Create a new message in a conversation

    Args:
        message: Message data (content, conversation_id, sender_type, etc.)
        current_user: Authenticated user from JWT token

    Returns:
        Created message data

    Raises:
        HTTPException: If conversation not found or user lacks permission
    """
    supabase = get_supabase()

    try:
        # Verify conversation exists and user has access
        conversation = supabase.table('conversations').select('*').eq('id', str(message.conversation_id)).single().execute()

        if not conversation.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )

        # Check user has access to this conversation
        # Agents/admins/partners can access all conversations
        # Client access: must be their conversation
        if current_user.get('role') not in ['agent', 'admin', 'partner']:
            # Get client record for this user
            client_response = supabase.table('clients').select('id').eq('user_id', current_user['id']).single().execute()

            if not client_response.data:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Client record not found"
                )

            if conversation.data.get('client_id') != client_response.data['id']:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied to this conversation"
                )

        # Create message
        message_data = {
            'conversation_id': str(message.conversation_id),
            'sender_id': current_user['id'],
            'sender_type': message.sender_type.value,
            'content_type': message.content_type.value,
            'content': message.content,
            'media_url': message.media_url,
            'metadata': {}
        }

        response = supabase.table('messages').insert(message_data).execute()

        if not response.data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create message"
            )

        created_message = response.data[0]
        logger.info(f"Message created: {created_message['id']} by user {current_user['id']}")

        # Auto-reopen conversation if client messages a closed/resolved conversation
        if current_user.get('role') not in ['agent', 'admin', 'partner']:
            conversation_status = conversation.data.get('status')
            if conversation_status in ['resolved', 'closed']:
                logger.info(f"Auto-reopening conversation {conversation.data['id']} from status '{conversation_status}' to 'open'")
                supabase.table('conversations').update({'status': 'open'}).eq('id', str(message.conversation_id)).execute()

        # Return raw response (response_model validation removed temporarily)
        return created_message

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Create message error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create message: {str(e)}"
        )


@router.get("/{conversation_id}")
async def get_messages(
    conversation_id: UUID,
    current_user: dict = Depends(get_current_user),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """
    Get messages for a conversation

    Args:
        conversation_id: UUID of the conversation
        current_user: Authenticated user from JWT token
        limit: Maximum number of messages to return (1-100, default 50)
        offset: Number of messages to skip (for pagination)

    Returns:
        List of messages ordered by creation time (oldest first)

    Raises:
        HTTPException: If conversation not found or user lacks permission
    """
    supabase = get_supabase()

    try:
        # Verify conversation exists and user has access
        conversation = supabase.table('conversations').select('*').eq('id', str(conversation_id)).single().execute()

        if not conversation.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found"
            )

        # Check user has access to this conversation
        # Agents/admins/partners can access all conversations
        # Client access: must be their conversation
        if current_user.get('role') not in ['agent', 'admin', 'partner']:
            # Get client record for this user
            client_response = supabase.table('clients').select('id').eq('user_id', current_user['id']).single().execute()

            if not client_response.data:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Client record not found"
                )

            if conversation.data.get('client_id') != client_response.data['id']:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied to this conversation"
                )

        # Get messages
        response = supabase.table('messages')\
            .select('*')\
            .eq('conversation_id', str(conversation_id))\
            .order('created_at', desc=False)\
            .range(offset, offset + limit - 1)\
            .execute()

        messages = response.data
        logger.info(f"Retrieved {len(messages)} messages for conversation {conversation_id}")

        return messages

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get messages error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve messages: {str(e)}"
        )
