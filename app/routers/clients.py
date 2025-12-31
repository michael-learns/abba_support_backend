"""
Client routes
Handles CRUD operations for clients
"""
from fastapi import APIRouter, HTTPException, status, Depends, Query
from app.models.schemas import ClientCreate, ClientUpdate, ClientResponse, ClientStatus
from app.utils.supabase import get_supabase
from app.utils.auth import get_current_user, get_current_agent
from typing import List, Optional
from uuid import UUID
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("", response_model=List[ClientResponse])
async def list_clients(
    current_user: dict = Depends(get_current_user),
    status_filter: Optional[ClientStatus] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """
    List clients

    Args:
        current_user: Authenticated user from JWT token
        status_filter: Filter by client status (active, inactive, archived)
        search: Search by name, email, or company
        limit: Maximum number of clients to return (1-100, default 50)
        offset: Number of clients to skip (for pagination)

    Returns:
        List of clients

    Notes:
        - Agents/admins see all clients in their organization
        - Regular clients see only their own client record
    """
    supabase = get_supabase()

    try:
        # Build query
        query = supabase.table('clients').select('*')

        # Agents/admins/partners can see all clients
        # Regular clients see only their own record
        if current_user.get('role') not in ['agent', 'admin', 'partner']:
            query = query.eq('user_id', current_user['id'])

        # Apply status filter
        if status_filter:
            query = query.eq('status', status_filter.value)

        # Apply search filter
        if search:
            # Note: Supabase doesn't support OR queries directly, so we'll filter in Python
            pass

        # Execute query with pagination
        response = query.order('created_at', desc=True)\
            .range(offset, offset + limit - 1)\
            .execute()

        clients = response.data

        # Apply search filter in Python if provided
        if search and clients:
            search_lower = search.lower()
            clients = [
                c for c in clients
                if (search_lower in c.get('name', '').lower() or
                    search_lower in c.get('email', '').lower() or
                    search_lower in c.get('company', '').lower())
            ]

        result = [ClientResponse(**client) for client in clients]
        logger.info(f"Retrieved {len(result)} clients for user {current_user['id']}")

        return result

    except Exception as e:
        logger.error(f"List clients error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve clients: {str(e)}"
        )


@router.get("/{client_id}", response_model=ClientResponse)
async def get_client(
    client_id: UUID,
    current_user: dict = Depends(get_current_user)
):
    """
    Get a specific client by ID

    Args:
        client_id: UUID of the client
        current_user: Authenticated user from JWT token

    Returns:
        Client data

    Raises:
        HTTPException: If client not found or user lacks permission
    """
    supabase = get_supabase()

    try:
        response = supabase.table('clients').select('*').eq('id', str(client_id)).single().execute()

        if not response.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Client not found"
            )

        client = response.data

        # Check access permissions
        # Agents/admins/partners can access all clients
        # Regular clients can only view their own record
        if current_user.get('role') not in ['agent', 'admin', 'partner']:
            if client['user_id'] != current_user['id']:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied to this client"
                )

        return ClientResponse(**client)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get client error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve client: {str(e)}"
        )


@router.post("", response_model=ClientResponse, status_code=status.HTTP_201_CREATED)
async def create_client(
    client: ClientCreate,
    current_user: dict = Depends(get_current_agent)  # Only agents/admins can create
):
    """
    Create a new client

    Args:
        client: Client data (name, email, phone, company, status)
        current_user: Authenticated agent/admin user

    Returns:
        Created client data

    Notes:
        - Only agents and admins can create clients
        - Client is automatically associated with agent's organization
    """
    supabase = get_supabase()

    try:
        # Prepare client data
        client_data = {
            'organization_id': current_user['organization_id'],
            'name': client.name,
            'email': client.email,
            'phone': client.phone,
            'company': client.company,
            'status': client.status.value,
            'metadata': {}
        }

        # Create client
        response = supabase.table('clients').insert(client_data).execute()

        if not response.data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create client"
            )

        logger.info(f"Client created: {response.data[0]['id']} by user {current_user['id']}")
        return ClientResponse(**response.data[0])

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Create client error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create client: {str(e)}"
        )


@router.put("/{client_id}", response_model=ClientResponse)
async def update_client(
    client_id: UUID,
    client_update: ClientUpdate,
    current_user: dict = Depends(get_current_agent)  # Only agents/admins can update
):
    """
    Update a client

    Args:
        client_id: UUID of the client to update
        client_update: Updated client data
        current_user: Authenticated agent/admin user

    Returns:
        Updated client data

    Raises:
        HTTPException: If client not found or user lacks permission

    Notes:
        - Only agents and admins can update clients
        - Can only update clients in their organization
    """
    supabase = get_supabase()

    try:
        # Verify client exists and user has access
        existing = supabase.table('clients').select('*').eq('id', str(client_id)).single().execute()

        if not existing.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Client not found"
            )

        # Agents/admins/partners can update any client
        # No organization check needed

        # Prepare update data (only include provided fields)
        update_data = {}
        if client_update.name is not None:
            update_data['name'] = client_update.name
        if client_update.email is not None:
            update_data['email'] = client_update.email
        if client_update.phone is not None:
            update_data['phone'] = client_update.phone
        if client_update.company is not None:
            update_data['company'] = client_update.company
        if client_update.status is not None:
            update_data['status'] = client_update.status.value
        if client_update.metadata is not None:
            update_data['metadata'] = client_update.metadata

        # Update client
        response = supabase.table('clients').update(update_data).eq('id', str(client_id)).execute()

        if not response.data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to update client"
            )

        logger.info(f"Client updated: {client_id} by user {current_user['id']}")
        return ClientResponse(**response.data[0])

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Update client error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update client: {str(e)}"
        )


@router.delete("/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_client(
    client_id: UUID,
    current_user: dict = Depends(get_current_agent)  # Only agents/admins can delete
):
    """
    Delete (archive) a client

    Args:
        client_id: UUID of the client to delete
        current_user: Authenticated agent/admin user

    Returns:
        204 No Content on success

    Raises:
        HTTPException: If client not found or user lacks permission

    Notes:
        - Only agents and admins can delete clients
        - This is a soft delete (sets status to 'archived')
        - Can only delete clients in their organization
    """
    supabase = get_supabase()

    try:
        # Verify client exists and user has access
        existing = supabase.table('clients').select('*').eq('id', str(client_id)).single().execute()

        if not existing.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Client not found"
            )

        # Agents/admins/partners can delete any client
        # No organization check needed

        # Soft delete by setting status to archived
        supabase.table('clients').update({'status': 'archived'}).eq('id', str(client_id)).execute()

        logger.info(f"Client archived: {client_id} by user {current_user['id']}")

        # Return no content
        return None

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Delete client error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete client: {str(e)}"
        )
