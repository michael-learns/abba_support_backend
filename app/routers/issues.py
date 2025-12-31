"""
Issue routes
Handles CRUD operations for issues/tickets
"""
from fastapi import APIRouter, HTTPException, status, Depends, Query
from app.models.schemas import IssueCreate, IssueUpdate, IssueResponse, IssueStatus, IssuePriority
from app.utils.supabase import get_supabase
from app.utils.auth import get_current_user, get_current_agent
from typing import List, Optional
from uuid import UUID
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("", response_model=List[IssueResponse])
async def list_issues(
    current_user: dict = Depends(get_current_user),
    status_filter: Optional[IssueStatus] = Query(None, alias="status"),
    priority: Optional[IssuePriority] = Query(None),
    client_id: Optional[UUID] = Query(None),
    assigned_agent_id: Optional[UUID] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """
    List issues

    Args:
        current_user: Authenticated user from JWT token
        status_filter: Filter by issue status
        priority: Filter by priority
        client_id: Filter by client ID
        assigned_agent_id: Filter by assigned agent
        limit: Maximum number of issues to return (1-100, default 50)
        offset: Number of issues to skip (for pagination)

    Returns:
        List of issues

    Notes:
        - Agents/admins see all issues in their organization
        - Clients see only their own issues
    """
    supabase = get_supabase()

    try:
        # Build query
        query = supabase.table('issues').select('*')

        # Filter by role
        if current_user.get('role') in ['agent', 'admin', 'partner']:
            # Agents see all issues in their organization
            query = query.eq('organization_id', current_user['organization_id'])

            # Apply optional filters
            if client_id:
                query = query.eq('client_id', str(client_id))
            if assigned_agent_id:
                query = query.eq('assigned_agent_id', str(assigned_agent_id))
        else:
            # Regular clients see only their own issues
            # First get client record
            client_response = supabase.table('clients').select('id').eq('user_id', current_user['id']).execute()

            if not client_response.data:
                return []  # No client record = no issues

            query = query.eq('client_id', client_response.data[0]['id'])

        # Apply filters
        if status_filter:
            query = query.eq('status', status_filter.value)
        if priority:
            query = query.eq('priority', priority.value)

        # Execute query with pagination
        response = query.order('created_at', desc=True)\
            .range(offset, offset + limit - 1)\
            .execute()

        result = [IssueResponse(**issue) for issue in response.data]
        logger.info(f"Retrieved {len(result)} issues for user {current_user['id']}")

        return result

    except Exception as e:
        logger.error(f"List issues error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve issues: {str(e)}"
        )


@router.get("/{issue_id}", response_model=IssueResponse)
async def get_issue(
    issue_id: UUID,
    current_user: dict = Depends(get_current_user)
):
    """
    Get a specific issue by ID

    Args:
        issue_id: UUID of the issue
        current_user: Authenticated user from JWT token

    Returns:
        Issue data

    Raises:
        HTTPException: If issue not found or user lacks permission
    """
    supabase = get_supabase()

    try:
        response = supabase.table('issues').select('*').eq('id', str(issue_id)).single().execute()

        if not response.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Issue not found"
            )

        issue = response.data

        # Check access permissions
        if current_user.get('role') in ['agent', 'admin', 'partner']:
            # Must be same organization
            if issue['organization_id'] != current_user['organization_id']:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied to this issue"
                )
        else:
            # Regular clients can only view their own issues
            client_response = supabase.table('clients').select('id').eq('user_id', current_user['id']).single().execute()

            if not client_response.data or issue['client_id'] != client_response.data['id']:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied to this issue"
                )

        return IssueResponse(**issue)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get issue error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve issue: {str(e)}"
        )


@router.post("", response_model=IssueResponse, status_code=status.HTTP_201_CREATED)
async def create_issue(
    issue: IssueCreate,
    current_user: dict = Depends(get_current_agent)  # Only agents/admins can create
):
    """
    Create a new issue

    Args:
        issue: Issue data
        current_user: Authenticated agent/admin user

    Returns:
        Created issue data

    Notes:
        - Only agents and admins can create issues
        - Issue is automatically associated with agent's organization
    """
    supabase = get_supabase()

    try:
        # Verify client exists and belongs to same organization
        client_response = supabase.table('clients').select('*').eq('id', str(issue.client_id)).single().execute()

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

        # Prepare issue data
        issue_data = {
            'organization_id': current_user['organization_id'],
            'client_id': str(issue.client_id),
            'conversation_id': str(issue.conversation_id) if issue.conversation_id else None,
            'assigned_agent_id': str(issue.assigned_agent_id) if issue.assigned_agent_id else None,
            'title': issue.title,
            'description': issue.description,
            'status': issue.status.value,
            'priority': issue.priority.value,
            'metadata': {}
        }

        # Create issue
        response = supabase.table('issues').insert(issue_data).execute()

        if not response.data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create issue"
            )

        logger.info(f"Issue created: {response.data[0]['id']} by user {current_user['id']}")
        return IssueResponse(**response.data[0])

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Create issue error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create issue: {str(e)}"
        )


@router.put("/{issue_id}", response_model=IssueResponse)
async def update_issue(
    issue_id: UUID,
    issue_update: IssueUpdate,
    current_user: dict = Depends(get_current_agent)  # Only agents/admins can update
):
    """
    Update an issue

    Args:
        issue_id: UUID of the issue to update
        issue_update: Updated issue data
        current_user: Authenticated agent/admin user

    Returns:
        Updated issue data

    Raises:
        HTTPException: If issue not found or user lacks permission

    Notes:
        - Only agents and admins can update issues
        - Can only update issues in their organization
    """
    supabase = get_supabase()

    try:
        # Verify issue exists and user has access
        existing = supabase.table('issues').select('*').eq('id', str(issue_id)).single().execute()

        if not existing.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Issue not found"
            )

        if existing.data['organization_id'] != current_user['organization_id']:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this issue"
            )

        # Prepare update data (only include provided fields)
        update_data = {}
        if issue_update.title is not None:
            update_data['title'] = issue_update.title
        if issue_update.description is not None:
            update_data['description'] = issue_update.description
        if issue_update.status is not None:
            update_data['status'] = issue_update.status.value
            # Set resolved_at if marking as resolved
            if issue_update.status.value == 'resolved' and not existing.data.get('resolved_at'):
                from datetime import datetime
                update_data['resolved_at'] = datetime.utcnow().isoformat()
        if issue_update.priority is not None:
            update_data['priority'] = issue_update.priority.value
        if issue_update.assigned_agent_id is not None:
            update_data['assigned_agent_id'] = str(issue_update.assigned_agent_id)

        # Update issue
        response = supabase.table('issues').update(update_data).eq('id', str(issue_id)).execute()

        if not response.data:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to update issue"
            )

        logger.info(f"Issue updated: {issue_id} by user {current_user['id']}")
        return IssueResponse(**response.data[0])

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Update issue error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update issue: {str(e)}"
        )
