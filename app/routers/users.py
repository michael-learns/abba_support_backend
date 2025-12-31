"""
User Management API Endpoints

This module provides REST API endpoints for user management including:
- User CRUD operations
- Role management
- Permission checking
- Access assignment
- User invitations
- Audit logging
"""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query
from supabase import Client

from app.models.schemas import (
    UserResponse,
    UserUpdate,
    UserCreate,
    RoleResponse,
    InvitationCreate,
    InvitationResponse,
    AuditLogResponse,
)
from app.utils.auth import get_current_user, get_current_admin
from app.utils.supabase import get_supabase
from app.services.user_management_service import (
    PermissionEngine,
    RoleService,
    UserService,
    AccessAssignmentService,
    InvitationService,
    AuditService,
)

router = APIRouter()


# ============================================================================
# DEPENDENCIES
# ============================================================================

async def get_permission_engine(supabase: Client = Depends(get_supabase)) -> PermissionEngine:
    """Get permission engine instance."""
    return PermissionEngine(supabase)


async def get_role_service(supabase: Client = Depends(get_supabase)) -> RoleService:
    """Get role service instance."""
    return RoleService(supabase)


async def get_user_service(supabase: Client = Depends(get_supabase)) -> UserService:
    """Get user service instance."""
    return UserService(supabase)


async def get_access_service(supabase: Client = Depends(get_supabase)) -> AccessAssignmentService:
    """Get access assignment service instance."""
    return AccessAssignmentService(supabase)


async def get_invitation_service(supabase: Client = Depends(get_supabase)) -> InvitationService:
    """Get invitation service instance."""
    return InvitationService(supabase)


async def get_audit_service(supabase: Client = Depends(get_supabase)) -> AuditService:
    """Get audit service instance."""
    return AuditService(supabase)


# ============================================================================
# USER ENDPOINTS
# ============================================================================

@router.get("/users", response_model=dict)
async def list_users(
    current_user = Depends(get_current_admin),
    user_service: UserService = Depends(get_user_service),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    search: Optional[str] = Query(None),
    role: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
):
    """
    List users in the organization.

    Query parameters:
    - skip: Number of users to skip (pagination)
    - limit: Number of users to return (max 100)
    - search: Search by name or email
    - role: Filter by role
    - status: Filter by status (active, inactive)
    """
    users, total = await user_service.list_users(
        organization_id=current_user["organization_id"],
        skip=skip,
        limit=limit,
        search=search,
        role_filter=role,
        status_filter=status
    )

    return {
        "items": users,
        "total": total,
        "skip": skip,
        "limit": limit
    }


@router.get("/users/{user_id}", response_model=dict)
async def get_user(
    user_id: UUID,
    current_user = Depends(get_current_admin),
    user_service: UserService = Depends(get_user_service),
):
    """Get user details."""
    user = await user_service.get_user(user_id)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    if user["organization_id"] != current_user["organization_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

    return user


@router.post("/users", response_model=dict)
async def create_user(
    user_create: UserCreate,
    current_user = Depends(get_current_admin),
    user_service: UserService = Depends(get_user_service),
    audit_service: AuditService = Depends(get_audit_service),
):
    """Create a new user (admin only)."""
    # Check if user already exists
    existing = await user_service.get_user_by_email(
        user_create.email,
        current_user["organization_id"]
    )

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User already exists"
        )

    # Create user
    user_id = await user_service.create_user(
        email=user_create.email,
        full_name=user_create.full_name,
        organization_id=current_user["organization_id"]
    )

    # Log action
    await audit_service.log_action(
        action="user_created",
        resource_type="user",
        resource_id=user_id,
        before_state=None,
        after_state={
            "email": user_create.email,
            "full_name": user_create.full_name
        },
        changed_by=current_user["id"],
        organization_id=current_user["organization_id"]
    )

    user = await user_service.get_user(user_id)
    return user


@router.put("/users/{user_id}", response_model=dict)
async def update_user(
    user_id: UUID,
    user_update: UserUpdate,
    current_user = Depends(get_current_admin),
    user_service: UserService = Depends(get_user_service),
    audit_service: AuditService = Depends(get_audit_service),
):
    """Update user data (admin only)."""
    user = await user_service.get_user(user_id)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    if user["organization_id"] != current_user["organization_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

    # Prepare updates
    updates = user_update.dict(exclude_unset=True)

    if not updates:
        return user

    # Update user
    await user_service.update_user(user_id, **updates)

    # Log action
    await audit_service.log_action(
        action="user_updated",
        resource_type="user",
        resource_id=user_id,
        before_state=user,
        after_state=updates,
        changed_by=current_user["id"],
        organization_id=current_user["organization_id"]
    )

    updated_user = await user_service.get_user(user_id)
    return updated_user


@router.delete("/users/{user_id}")
async def deactivate_user(
    user_id: UUID,
    current_user = Depends(get_current_admin),
    user_service: UserService = Depends(get_user_service),
    audit_service: AuditService = Depends(get_audit_service),
):
    """Deactivate a user (soft delete)."""
    user = await user_service.get_user(user_id)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    if user["organization_id"] != current_user["organization_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

    # Deactivate
    await user_service.deactivate_user(user_id)

    # Log action
    await audit_service.log_action(
        action="user_deactivated",
        resource_type="user",
        resource_id=user_id,
        before_state={"is_active": True},
        after_state={"is_active": False},
        changed_by=current_user["id"],
        organization_id=current_user["organization_id"]
    )

    return {"message": "User deactivated successfully"}


# ============================================================================
# ROLE ENDPOINTS
# ============================================================================

@router.get("/roles", response_model=list)
async def list_roles(
    current_user = Depends(get_current_user),
    role_service: RoleService = Depends(get_role_service),
):
    """List roles in the organization."""
    return await role_service.list_roles(
        organization_id=current_user["organization_id"],
        include_system=True
    )


@router.get("/roles/{role_id}", response_model=dict)
async def get_role(
    role_id: UUID,
    current_user = Depends(get_current_user),
    role_service: RoleService = Depends(get_role_service),
):
    """Get role details."""
    role = await role_service.get_role(role_id)

    if not role:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Role not found"
        )

    return role


@router.post("/roles", response_model=dict)
async def create_role(
    role_create: dict,
    current_user = Depends(get_current_admin),
    role_service: RoleService = Depends(get_role_service),
    audit_service: AuditService = Depends(get_audit_service),
):
    """Create a custom role (admin only)."""
    role_id = await role_service.create_role(
        name=role_create.get("name"),
        display_name=role_create.get("display_name"),
        description=role_create.get("description"),
        permissions=role_create.get("permissions", []),
        organization_id=current_user["organization_id"],
        is_system=False
    )

    # Log action
    await audit_service.log_action(
        action="role_created",
        resource_type="role",
        resource_id=role_id,
        before_state=None,
        after_state=role_create,
        changed_by=current_user["id"],
        organization_id=current_user["organization_id"]
    )

    return await role_service.get_role(role_id)


# ============================================================================
# PERMISSION ENDPOINTS
# ============================================================================

@router.get("/permissions/check")
async def check_permission(
    current_user = Depends(get_current_user),
    permission: str = Query(...),
    permission_engine: PermissionEngine = Depends(get_permission_engine),
):
    """Check if current user has a specific permission."""
    has_perm = await permission_engine.user_has_permission(
        user_id=current_user["id"],
        permission=permission
    )

    return {"has_permission": has_perm}


@router.get("/users/{user_id}/permissions/matrix")
async def get_user_permission_matrix(
    user_id: UUID,
    current_user = Depends(get_current_user),
    permission_engine: PermissionEngine = Depends(get_permission_engine),
):
    """Get permission matrix for a user."""
    if user_id != current_user["id"] and current_user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

    return await permission_engine.evaluate_permission_matrix(user_id)


# ============================================================================
# USER ROLE ENDPOINTS
# ============================================================================

@router.get("/users/{user_id}/roles", response_model=list)
async def get_user_roles(
    user_id: UUID,
    current_user = Depends(get_current_user),
    user_service: UserService = Depends(get_user_service),
):
    """Get all roles assigned to a user."""
    if user_id != current_user["id"] and current_user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

    return await user_service.get_user_roles(user_id)


@router.post("/users/{user_id}/roles/{role_id}")
async def assign_role(
    user_id: UUID,
    role_id: UUID,
    current_user = Depends(get_current_admin),
    user_service: UserService = Depends(get_user_service),
    audit_service: AuditService = Depends(get_audit_service),
):
    """Assign a role to a user (admin only)."""
    await user_service.assign_role(user_id, role_id, current_user["id"])

    # Log action
    await audit_service.log_action(
        action="role_assigned",
        resource_type="user_roles",
        resource_id=user_id,
        before_state=None,
        after_state={"role_id": str(role_id)},
        changed_by=current_user["id"],
        organization_id=current_user["organization_id"]
    )

    return {"message": "Role assigned successfully"}


@router.delete("/users/{user_id}/roles/{role_id}")
async def remove_role(
    user_id: UUID,
    role_id: UUID,
    current_user = Depends(get_current_admin),
    user_service: UserService = Depends(get_user_service),
    audit_service: AuditService = Depends(get_audit_service),
):
    """Remove a role from a user (admin only)."""
    await user_service.remove_role(user_id, role_id)

    # Log action
    await audit_service.log_action(
        action="role_removed",
        resource_type="user_roles",
        resource_id=user_id,
        before_state={"role_id": str(role_id)},
        after_state=None,
        changed_by=current_user["id"],
        organization_id=current_user["organization_id"]
    )

    return {"message": "Role removed successfully"}


# ============================================================================
# ACCESS ASSIGNMENT ENDPOINTS
# ============================================================================

@router.get("/users/{user_id}/access")
async def get_user_access(
    user_id: UUID,
    current_user = Depends(get_current_user),
    access_service: AccessAssignmentService = Depends(get_access_service),
):
    """Get all access assignments for a user."""
    if user_id != current_user["id"] and current_user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

    return await access_service.get_user_access(user_id)


@router.post("/users/{user_id}/access/clients/{client_id}")
async def assign_client_access(
    user_id: UUID,
    client_id: UUID,
    current_user = Depends(get_current_admin),
    access_service: AccessAssignmentService = Depends(get_access_service),
    audit_service: AuditService = Depends(get_audit_service),
):
    """Assign client access to a user (admin only)."""
    await access_service.assign_client_access(user_id, client_id, current_user["id"])

    # Log action
    await audit_service.log_action(
        action="client_access_granted",
        resource_type="user_clients",
        resource_id=user_id,
        before_state=None,
        after_state={"client_id": str(client_id)},
        changed_by=current_user["id"],
        organization_id=current_user["organization_id"]
    )

    return {"message": "Client access granted"}


@router.delete("/users/{user_id}/access/clients/{client_id}")
async def revoke_client_access(
    user_id: UUID,
    client_id: UUID,
    current_user = Depends(get_current_admin),
    access_service: AccessAssignmentService = Depends(get_access_service),
    audit_service: AuditService = Depends(get_audit_service),
):
    """Revoke client access from a user (admin only)."""
    await access_service.revoke_client_access(user_id, client_id)

    # Log action
    await audit_service.log_action(
        action="client_access_revoked",
        resource_type="user_clients",
        resource_id=user_id,
        before_state={"client_id": str(client_id)},
        after_state=None,
        changed_by=current_user["id"],
        organization_id=current_user["organization_id"]
    )

    return {"message": "Client access revoked"}


@router.post("/users/{user_id}/access/products/{product_id}")
async def assign_product_access(
    user_id: UUID,
    product_id: UUID,
    current_user = Depends(get_current_admin),
    access_service: AccessAssignmentService = Depends(get_access_service),
    audit_service: AuditService = Depends(get_audit_service),
):
    """Assign product access to a user (admin only)."""
    await access_service.assign_product_access(user_id, product_id, current_user["id"])

    # Log action
    await audit_service.log_action(
        action="product_access_granted",
        resource_type="user_products",
        resource_id=user_id,
        before_state=None,
        after_state={"product_id": str(product_id)},
        changed_by=current_user["id"],
        organization_id=current_user["organization_id"]
    )

    return {"message": "Product access granted"}


@router.delete("/users/{user_id}/access/products/{product_id}")
async def revoke_product_access(
    user_id: UUID,
    product_id: UUID,
    current_user = Depends(get_current_admin),
    access_service: AccessAssignmentService = Depends(get_access_service),
    audit_service: AuditService = Depends(get_audit_service),
):
    """Revoke product access from a user (admin only)."""
    await access_service.revoke_product_access(user_id, product_id)

    # Log action
    await audit_service.log_action(
        action="product_access_revoked",
        resource_type="user_products",
        resource_id=user_id,
        before_state={"product_id": str(product_id)},
        after_state=None,
        changed_by=current_user["id"],
        organization_id=current_user["organization_id"]
    )

    return {"message": "Product access revoked"}


# ============================================================================
# INVITATION ENDPOINTS
# ============================================================================

@router.post("/invitations", response_model=dict)
async def create_invitation(
    invitation: InvitationCreate,
    current_user = Depends(get_current_admin),
    invitation_service: InvitationService = Depends(get_invitation_service),
    audit_service: AuditService = Depends(get_audit_service),
):
    """Create a user invitation (admin only)."""
    invitation_id = await invitation_service.create_invitation(
        email=invitation.email,
        organization_id=current_user["organization_id"],
        invited_by=current_user["id"],
        role_ids=invitation.role_ids or [],
        client_ids=invitation.client_ids,
        product_ids=invitation.product_ids,
        kb_access=invitation.kb_access
    )

    # Log action
    await audit_service.log_action(
        action="invitation_created",
        resource_type="invitations",
        resource_id=invitation_id,
        before_state=None,
        after_state={"email": invitation.email},
        changed_by=current_user["id"],
        organization_id=current_user["organization_id"]
    )

    return {"invitation_id": str(invitation_id), "message": "Invitation sent"}


@router.get("/invitations/{token}", response_model=dict)
async def get_invitation(
    token: str,
    invitation_service: InvitationService = Depends(get_invitation_service),
):
    """Get invitation details by token (public)."""
    invitation = await invitation_service.get_invitation(token)

    if not invitation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invitation not found or expired"
        )

    return invitation


@router.post("/invitations/{token}/accept")
async def accept_invitation(
    token: str,
    current_user = Depends(get_current_user),
    invitation_service: InvitationService = Depends(get_invitation_service),
):
    """Accept an invitation."""
    try:
        await invitation_service.accept_invitation(token, current_user["id"])
        return {"message": "Invitation accepted"}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ============================================================================
# AUDIT LOG ENDPOINTS
# ============================================================================

@router.get("/audit-logs", response_model=dict)
async def get_audit_logs(
    current_user = Depends(get_current_admin),
    audit_service: AuditService = Depends(get_audit_service),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    action: Optional[str] = Query(None),
    resource_type: Optional[str] = Query(None),
    changed_by: Optional[UUID] = Query(None),
):
    """Get audit logs (admin only)."""
    logs, total = await audit_service.get_audit_logs(
        organization_id=current_user["organization_id"],
        skip=skip,
        limit=limit,
        action_filter=action,
        resource_type_filter=resource_type,
        changed_by_filter=changed_by
    )

    return {
        "items": logs,
        "total": total,
        "skip": skip,
        "limit": limit
    }
