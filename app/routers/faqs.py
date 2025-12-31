"""
FAQ routes
Handles CRUD operations for FAQs (Frequently Asked Questions)
"""
from fastapi import APIRouter, HTTPException, status, Depends, Query
from app.models.schemas import FAQCreate, FAQUpdate, FAQResponse
from app.utils.supabase import get_supabase
from app.utils.auth import get_current_user, get_current_agent
from typing import List, Optional
from uuid import UUID
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("", response_model=List[FAQResponse])
async def list_faqs(
    current_user: dict = Depends(get_current_user),
    client_id: Optional[UUID] = Query(None),
    category: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """
    List FAQs

    Args:
        current_user: Authenticated user from JWT token
        client_id: Filter by client ID
        category: Filter by category
        limit: Maximum number of FAQs to return (1-100, default 50)
        offset: Number of FAQs to skip (for pagination)

    Returns:
        List of FAQs (general + client-specific)

    Notes:
        - Returns general FAQs (client_id = null) for everyone
        - Returns client-specific FAQs only if user is that client or an agent
    """
    supabase = get_supabase()

    try:
        # Build query - get general FAQs
        query = supabase.table('faqs').select('*').eq('organization_id', current_user['organization_id'])

        # Clients see general FAQs + their own FAQs
        if current_user.get('role') not in ['agent', 'admin', 'partner']:
            # Get client record
            client_response = supabase.table('clients').select('id').eq('user_id', current_user['id']).execute()

            if client_response.data:
                client_id_filter = client_response.data[0]['id']
                # Get general FAQs OR client-specific FAQs
                query = supabase.table('faqs').select('*')\
                    .eq('organization_id', current_user['organization_id'])\
                    .or_(f'client_id.is.null,client_id.eq.{client_id_filter}')
        else:
            # Agents/admins see all FAQs
            if client_id:
                query = query.eq('client_id', str(client_id))

        # Apply category filter
        if category:
            query = query.eq('category', category)

        # Execute query with pagination
        response = query.order('order_index', desc=False)\
            .range(offset, offset + limit - 1)\
            .execute()

        result = [FAQResponse(**faq) for faq in response.data]
        logger.info(f"Retrieved {len(result)} FAQs for user {current_user['id']}")

        return result

    except Exception as e:
        logger.error(f"List FAQs error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve FAQs: {str(e)}"
        )


@router.get("/{faq_id}", response_model=FAQResponse)
async def get_faq(
    faq_id: UUID,
    current_user: dict = Depends(get_current_user)
):
    """
    Get a specific FAQ by ID

    Args:
        faq_id: UUID of the FAQ
        current_user: Authenticated user from JWT token

    Returns:
        FAQ data

    Raises:
        HTTPException: If FAQ not found or user lacks permission
    """
    supabase = get_supabase()

    try:
        response = supabase.table('faqs').select('*').eq('id', str(faq_id)).single().execute()

        if not response.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="FAQ not found"
            )

        faq = response.data

        # Check access permissions
        if current_user.get('role') in ['agent', 'admin', 'partner']:
            # Must be same organization
            if faq['organization_id'] != current_user['organization_id']:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied to this FAQ"
                )
        else:
            # Clients can view general FAQs or their own
            if faq['organization_id'] != current_user['organization_id']:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied to this FAQ"
                )

            if faq['client_id']:
                # Client-specific FAQ - verify it's theirs
                client_response = supabase.table('clients').select('id').eq('user_id', current_user['id']).single().execute()

                if not client_response.data or faq['client_id'] != client_response.data['id']:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Access denied to this FAQ"
                    )

        return FAQResponse(**faq)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get FAQ error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve FAQ: {str(e)}"
        )


@router.post("", response_model=FAQResponse, status_code=status.HTTP_201_CREATED)
async def create_faq(
    faq: FAQCreate,
    current_user: dict = Depends(get_current_agent)  # Only agents/admins can create
):
    """
    Create a new FAQ

    Args:
        faq: FAQ data
        current_user: Authenticated agent/admin user

    Returns:
        Created FAQ data

    Notes:
        - Only agents and admins can create FAQs
        - FAQ is automatically associated with agent's organization
        - Can be general (client_id = null) or client-specific
    """
    supabase = get_supabase()

    try:
        # If client_id provided, verify client exists
        if faq.client_id:
            client_response = supabase.table('clients').select('*').eq('id', str(faq.client_id)).single().execute()

            if not client_response.data:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Client not found"
                )

            if client_response.data['organization_id'] != current_user['organization_id']:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Client belongs to a different organization"
                )

        # Prepare FAQ data
        faq_data = {
            'organization_id': current_user['organization_id'],
            'client_id': str(faq.client_id) if faq.client_id else None,
            'question': faq.question,
            'answer': faq.answer,
            'category': faq.category,
            'order_index': faq.order_index,
            'metadata': {}
        }

        # Create FAQ
        response = supabase.table('faqs').insert(faq_data).execute()

        if not response.data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create FAQ"
            )

        logger.info(f"FAQ created: {response.data[0]['id']} by user {current_user['id']}")
        return FAQResponse(**response.data[0])

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Create FAQ error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create FAQ: {str(e)}"
        )


@router.put("/{faq_id}", response_model=FAQResponse)
async def update_faq(
    faq_id: UUID,
    faq_update: FAQUpdate,
    current_user: dict = Depends(get_current_agent)  # Only agents/admins can update
):
    """
    Update a FAQ

    Args:
        faq_id: UUID of the FAQ to update
        faq_update: Updated FAQ data
        current_user: Authenticated agent/admin user

    Returns:
        Updated FAQ data

    Raises:
        HTTPException: If FAQ not found or user lacks permission
    """
    supabase = get_supabase()

    try:
        # Verify FAQ exists and user has access
        existing = supabase.table('faqs').select('*').eq('id', str(faq_id)).single().execute()

        if not existing.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="FAQ not found"
            )

        if existing.data['organization_id'] != current_user['organization_id']:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this FAQ"
            )

        # Prepare update data (only include provided fields)
        update_data = {}
        if faq_update.question is not None:
            update_data['question'] = faq_update.question
        if faq_update.answer is not None:
            update_data['answer'] = faq_update.answer
        if faq_update.category is not None:
            update_data['category'] = faq_update.category
        if faq_update.order_index is not None:
            update_data['order_index'] = faq_update.order_index

        # Update FAQ
        response = supabase.table('faqs').update(update_data).eq('id', str(faq_id)).execute()

        if not response.data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to update FAQ"
            )

        logger.info(f"FAQ updated: {faq_id} by user {current_user['id']}")
        return FAQResponse(**response.data[0])

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Update FAQ error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update FAQ: {str(e)}"
        )


@router.delete("/{faq_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_faq(
    faq_id: UUID,
    current_user: dict = Depends(get_current_agent)  # Only agents/admins can delete
):
    """
    Delete a FAQ

    Args:
        faq_id: UUID of the FAQ to delete
        current_user: Authenticated agent/admin user

    Returns:
        204 No Content on success

    Raises:
        HTTPException: If FAQ not found or user lacks permission
    """
    supabase = get_supabase()

    try:
        # Verify FAQ exists and user has access
        existing = supabase.table('faqs').select('*').eq('id', str(faq_id)).single().execute()

        if not existing.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="FAQ not found"
            )

        if existing.data['organization_id'] != current_user['organization_id']:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this FAQ"
            )

        # Delete FAQ
        supabase.table('faqs').delete().eq('id', str(faq_id)).execute()

        logger.info(f"FAQ deleted: {faq_id} by user {current_user['id']}")

        # Return no content
        return None

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Delete FAQ error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete FAQ: {str(e)}"
        )
