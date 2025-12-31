"""
User Management Service Module

This module provides comprehensive user management functionality including:
- Permission checking and enforcement
- Role management (system and custom)
- User CRUD operations
- Access assignment (clients, products, knowledge bases)
- User invitations with token-based verification
- Audit logging for compliance
"""

import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Dict, Any, Tuple
from uuid import UUID

from supabase import Client

from app.models.schemas import (
    UserResponse,
    UserUpdate,
    RoleResponse,
    PermissionResponse,
    InvitationCreate,
    InvitationResponse,
    AuditLogResponse,
)


# ============================================================================
# PERMISSION ENGINE
# ============================================================================

class PermissionEngine:
    """
    Permission checking and evaluation engine.

    Handles:
    - Permission checks for users
    - Access control for clients, products, and knowledge bases
    - Permission inheritance rules
    - Wildcard permission support
    """

    def __init__(self, supabase: Client):
        self.supabase = supabase

    async def user_has_permission(
        self,
        user_id: UUID,
        permission: str,
        resource_id: Optional[UUID] = None,
        resource_type: Optional[str] = None
    ) -> bool:
        """
        Check if user has a specific permission.

        Args:
            user_id: User ID
            permission: Permission string (e.g., "users.create", "issues.read")
            resource_id: Optional resource ID for scoped permissions
            resource_type: Optional resource type (users, clients, products, kb, issues)

        Returns:
            True if user has permission, False otherwise
        """
        # Use database function for permission checking
        result = self.supabase.rpc(
            'user_has_permission',
            {'user_id': str(user_id), 'permission': permission}
        ).execute()

        return result.data if result.data else False

    async def user_has_client_access(
        self,
        user_id: UUID,
        client_id: UUID
    ) -> bool:
        """
        Check if user has access to a specific client.

        Args:
            user_id: User ID
            client_id: Client ID

        Returns:
            True if user has access, False otherwise
        """
        # Check direct client access
        direct_access = self.supabase.table('user_clients')\
            .select('*')\
            .eq('user_id', str(user_id))\
            .eq('client_id', str(client_id))\
            .execute()

        if direct_access.data:
            return True

        # Check wildcard permissions via roles
        roles = self.supabase.table('user_roles')\
            .select('roles(permissions)')\
            .eq('user_id', str(user_id))\
            .execute()

        for role in roles.data:
            if role.get('roles'):
                permissions = role['roles'].get('permissions', [])
                if '*' in permissions or 'clients.read:*' in permissions:
                    return True

        return False

    async def user_has_product_access(
        self,
        user_id: UUID,
        product_id: UUID
    ) -> bool:
        """
        Check if user has access to a specific product.

        Args:
            user_id: User ID
            product_id: Product ID

        Returns:
            True if user has access, False otherwise
        """
        # Check direct product access
        direct_access = self.supabase.table('user_products')\
            .select('*')\
            .eq('user_id', str(user_id))\
            .eq('product_id', str(product_id))\
            .execute()

        if direct_access.data:
            return True

        # Check wildcard permissions via roles
        roles = self.supabase.table('user_roles')\
            .select('roles(permissions)')\
            .eq('user_id', str(user_id))\
            .execute()

        for role in roles.data:
            if role.get('roles'):
                permissions = role['roles'].get('permissions', [])
                if '*' in permissions or 'products.read:*' in permissions:
                    return True

        return False

    async def user_has_kb_access(
        self,
        user_id: UUID,
        kb_id: UUID
    ) -> bool:
        """
        Check if user has access to a specific knowledge base.

        Includes access through:
        - Direct KB access
        - Client access (client KB)
        - Product access (product KB)

        Args:
            user_id: User ID
            kb_id: Knowledge base ID

        Returns:
            True if user has access, False otherwise
        """
        # Check direct KB access
        direct_kb = self.supabase.table('user_kb_access')\
            .select('*')\
            .eq('user_id', str(user_id))\
            .eq('kb_id', str(kb_id))\
            .execute()

        if direct_kb.data:
            return True

        # Get KB details to check type
        kb = self.supabase.table('knowledge_bases')\
            .select('kb_type, client_id, product_id')\
            .eq('id', str(kb_id))\
            .execute()

        if not kb.data:
            return False

        kb_data = kb.data[0]

        # Check access through client KB
        if kb_data['kb_type'] == 'client_kb' and kb_data.get('client_id'):
            client_access = self.supabase.table('user_clients')\
                .select('*')\
                .eq('user_id', str(user_id))\
                .eq('client_id', kb_data['client_id'])\
                .execute()
            if client_access.data:
                return True

        # Check access through product KB
        if kb_data['kb_type'] == 'product_kb' and kb_data.get('product_id'):
            product_access = self.supabase.table('user_products')\
                .select('*')\
                .eq('user_id', str(user_id))\
                .eq('product_id', kb_data['product_id'])\
                .execute()
            if product_access.data:
                return True

        # Check wildcard permissions
        roles = self.supabase.table('user_roles')\
            .select('roles(permissions)')\
            .eq('user_id', str(user_id))\
            .execute()

        for role in roles.data:
            if role.get('roles'):
                permissions = role['roles'].get('permissions', [])
                if '*' in permissions or 'kb.read:*' in permissions:
                    return True

        return False

    async def evaluate_permission_matrix(
        self,
        user_id: UUID
    ) -> Dict[str, List[str]]:
        """
        Get all permissions for a user based on their roles.

        Args:
            user_id: User ID

        Returns:
            Dictionary mapping resource types to lists of permissions
        """
        # Get all roles for the user with their permissions
        roles = self.supabase.table('user_roles')\
            .select('roles(permissions)')\
            .eq('user_id', str(user_id))\
            .execute()

        # Collect all unique permissions
        all_permissions = set()
        for role in roles.data:
            if role.get('roles'):
                permissions = role['roles'].get('permissions', [])
                all_permissions.update(permissions)

        # Group permissions by resource type
        matrix = {}
        for perm in all_permissions:
            if perm == "*":
                return {"all": ["*"]}

            parts = perm.split(".")
            resource = parts[0] if parts else "unknown"

            if resource not in matrix:
                matrix[resource] = []
            matrix[resource].append(perm)

        return matrix

    async def compare_roles(
        self,
        role_ids: List[UUID]
    ) -> Dict[UUID, Dict[str, List[str]]]:
        """
        Compare permissions across multiple roles.

        Args:
            role_ids: List of role IDs

        Returns:
            Dictionary mapping role IDs to their permission matrices
        """
        result = {}

        for role_id in role_ids:
            role = self.supabase.table('roles')\
                .select('permissions')\
                .eq('id', str(role_id))\
                .single()\
                .execute()

            permissions = role.data.get('permissions', []) if role.data else []

            matrix = {}
            for perm in permissions:
                parts = perm.split(".")
                resource = parts[0] if parts else "unknown"

                if resource not in matrix:
                    matrix[resource] = []
                matrix[resource].append(perm)

            result[role_id] = matrix

        return result


# ============================================================================
# ROLE SERVICE
# ============================================================================

class RoleService:
    """
    Role management service.

    Handles:
    - Create, read, update, delete roles
    - Manage role permissions
    - Handle system roles (immutable)
    - Prevent deletion of roles in use
    """

    def __init__(self, supabase: Client):
        self.supabase = supabase

    async def create_role(
        self,
        name: str,
        display_name: str,
        description: str,
        permissions: List[str],
        organization_id: UUID,
        is_system: bool = False
    ) -> UUID:
        """
        Create a new role.

        Args:
            name: Role name (e.g., "AGENT", "TEAM_LEAD")
            display_name: Display name
            description: Role description
            permissions: List of permissions
            organization_id: Organization ID
            is_system: Whether this is a system role

        Returns:
            Created role ID
        """
        if is_system:
            raise ValueError("Cannot create system roles via API")

        result = self.supabase.table('roles').insert({
            'name': name,
            'display_name': display_name,
            'organization_id': str(organization_id),
            'is_system': False,
            'description': description,
            'permissions': permissions
        }).execute()

        return UUID(result.data[0]['id'])

    async def get_role(self, role_id: UUID) -> Optional[Dict[str, Any]]:
        """Get a role by ID."""
        result = self.supabase.table('roles')\
            .select('id, name, display_name, description, permissions, is_system, created_at, updated_at')\
            .eq('id', str(role_id))\
            .single()\
            .execute()

        return result.data if result.data else None

    async def list_roles(
        self,
        organization_id: UUID,
        include_system: bool = True
    ) -> List[Dict[str, Any]]:
        """
        List all roles in an organization.

        Args:
            organization_id: Organization ID
            include_system: Whether to include system roles

        Returns:
            List of roles
        """
        query = self.supabase.table('roles')\
            .select('id, name, display_name, description, permissions, is_system, created_at, updated_at')

        if include_system:
            query = query.or_(f'organization_id.eq.{str(organization_id)},is_system.eq.true')
        else:
            query = query.eq('organization_id', str(organization_id))

        result = query.order('is_system', desc=True).order('name').execute()

        return result.data if result.data else []

    async def update_role(
        self,
        role_id: UUID,
        permissions: List[str],
        description: Optional[str] = None
    ) -> bool:
        """
        Update a role's permissions.

        System roles cannot be modified.

        Args:
            role_id: Role ID
            permissions: New permissions list
            description: Optional new description

        Returns:
            True if updated, False if role is system role
        """
        # Check if system role
        role = await self.get_role(role_id)
        if role and role['is_system']:
            raise ValueError("Cannot modify system roles")

        update_data = {'permissions': permissions}
        if description is not None:
            update_data['description'] = description

        self.supabase.table('roles')\
            .update(update_data)\
            .eq('id', str(role_id))\
            .eq('is_system', False)\
            .execute()

        return True

    async def delete_role(self, role_id: UUID) -> bool:
        """
        Delete a role if not in use.

        Args:
            role_id: Role ID

        Returns:
            True if deleted

        Raises:
            ValueError: If role is system role or in use
        """
        # Check if system role
        role = await self.get_role(role_id)
        if role and role['is_system']:
            raise ValueError("Cannot delete system roles")

        # Check if role is in use
        in_use = self.supabase.table('user_roles')\
            .select('*')\
            .eq('role_id', str(role_id))\
            .limit(1)\
            .execute()

        if in_use.data:
            raise ValueError("Cannot delete role that is assigned to users")

        self.supabase.table('roles')\
            .delete()\
            .eq('id', str(role_id))\
            .eq('is_system', False)\
            .execute()

        return True


# ============================================================================
# USER SERVICE
# ============================================================================

class UserService:
    """
    User management service.

    Handles:
    - Create, read, update, delete users
    - Assign/remove roles
    - List users with pagination and filtering
    - Deactivate users (soft delete)
    """

    def __init__(self, supabase: Client):
        self.supabase = supabase

    async def create_user(
        self,
        email: str,
        full_name: str,
        organization_id: UUID,
        auth_user_id: Optional[UUID] = None
    ) -> UUID:
        """
        Create a new user.

        Args:
            email: User email
            full_name: Full name
            organization_id: Organization ID
            auth_user_id: Supabase auth user ID (optional)

        Returns:
            Created user ID
        """
        user_data = {
            'email': email,
            'full_name': full_name,
            'organization_id': str(organization_id)
        }

        if auth_user_id:
            user_data['auth_user_id'] = str(auth_user_id)

        result = self.supabase.table('users').insert(user_data).execute()

        return UUID(result.data[0]['id'])

    async def get_user(self, user_id: UUID) -> Optional[Dict[str, Any]]:
        """Get a user by ID."""
        result = self.supabase.table('users')\
            .select('id, email, full_name, organization_id, role, is_active, created_at, updated_at')\
            .eq('id', str(user_id))\
            .single()\
            .execute()

        return result.data if result.data else None

    async def get_user_by_email(
        self,
        email: str,
        organization_id: UUID
    ) -> Optional[Dict[str, Any]]:
        """Get a user by email in an organization."""
        result = self.supabase.table('users')\
            .select('id, email, full_name, organization_id, role, is_active, created_at, updated_at')\
            .eq('email', email)\
            .eq('organization_id', str(organization_id))\
            .single()\
            .execute()

        return result.data if result.data else None

    async def list_users(
        self,
        organization_id: UUID,
        skip: int = 0,
        limit: int = 50,
        search: Optional[str] = None,
        role_filter: Optional[str] = None,
        status_filter: Optional[str] = None
    ) -> Tuple[List[Dict[str, Any]], int]:
        """
        List users in an organization with filtering and pagination.

        Args:
            organization_id: Organization ID
            skip: Number to skip (pagination)
            limit: Number to return (pagination)
            search: Search by name or email
            role_filter: Filter by role
            status_filter: Filter by status (active, inactive)

        Returns:
            Tuple of (users list, total count)
        """
        # Build query for counting
        count_query = self.supabase.table('users')\
            .select('*', count='exact', head=True)\
            .eq('organization_id', str(organization_id))

        # Build query for data
        data_query = self.supabase.table('users')\
            .select('id, email, full_name, organization_id, role, is_active, created_at, updated_at')\
            .eq('organization_id', str(organization_id))

        # Apply search filter
        if search:
            search_filter = f'email.ilike.%{search}%,full_name.ilike.%{search}%'
            count_query = count_query.or_(search_filter)
            data_query = data_query.or_(search_filter)

        # Apply role filter
        if role_filter:
            count_query = count_query.eq('role', role_filter)
            data_query = data_query.eq('role', role_filter)

        # Apply status filter
        if status_filter:
            if status_filter == "active":
                count_query = count_query.eq('is_active', True)
                data_query = data_query.eq('is_active', True)
            elif status_filter == "inactive":
                count_query = count_query.eq('is_active', False)
                data_query = data_query.eq('is_active', False)

        # Get total count
        count_result = count_query.execute()
        total = count_result.count if count_result.count is not None else 0

        # Get users with pagination
        data_query = data_query.order('created_at', desc=True)\
            .range(skip, skip + limit - 1)

        result = data_query.execute()
        users = result.data if result.data else []

        return users, total

    async def update_user(
        self,
        user_id: UUID,
        **updates
    ) -> bool:
        """
        Update user data.

        Args:
            user_id: User ID
            **updates: Fields to update

        Returns:
            True if updated
        """
        allowed_fields = ["email", "full_name", "role", "is_active"]

        # Filter to only allowed fields
        update_data = {k: v for k, v in updates.items() if k in allowed_fields}

        if not update_data:
            return False

        self.supabase.table('users')\
            .update(update_data)\
            .eq('id', str(user_id))\
            .execute()

        return True

    async def deactivate_user(self, user_id: UUID) -> bool:
        """
        Deactivate a user (soft delete).

        Args:
            user_id: User ID

        Returns:
            True if deactivated
        """
        return await self.update_user(user_id, is_active=False)

    async def reactivate_user(self, user_id: UUID) -> bool:
        """
        Reactivate a deactivated user.

        Args:
            user_id: User ID

        Returns:
            True if reactivated
        """
        return await self.update_user(user_id, is_active=True)

    async def get_user_roles(self, user_id: UUID) -> List[Dict[str, Any]]:
        """Get all roles assigned to a user."""
        result = self.supabase.table('user_roles')\
            .select('roles(id, name, display_name, description, permissions, is_system), assigned_at')\
            .eq('user_id', str(user_id))\
            .execute()

        # Flatten the nested structure
        roles = []
        for item in result.data:
            if item.get('roles'):
                role_data = item['roles'].copy()
                role_data['assigned_at'] = item['assigned_at']
                roles.append(role_data)

        # Sort by is_system DESC, then name
        roles.sort(key=lambda x: (not x.get('is_system', False), x.get('name', '')))

        return roles

    async def assign_role(
        self,
        user_id: UUID,
        role_id: UUID,
        assigned_by: UUID
    ) -> bool:
        """
        Assign a role to a user.

        Args:
            user_id: User ID
            role_id: Role ID
            assigned_by: User assigning the role

        Returns:
            True if assigned
        """
        # Supabase doesn't have native ON CONFLICT DO NOTHING, so check first
        existing = self.supabase.table('user_roles')\
            .select('*')\
            .eq('user_id', str(user_id))\
            .eq('role_id', str(role_id))\
            .execute()

        if not existing.data:
            self.supabase.table('user_roles').insert({
                'user_id': str(user_id),
                'role_id': str(role_id),
                'assigned_by': str(assigned_by)
            }).execute()

        return True

    async def remove_role(self, user_id: UUID, role_id: UUID) -> bool:
        """
        Remove a role from a user.

        Args:
            user_id: User ID
            role_id: Role ID

        Returns:
            True if removed
        """
        self.supabase.table('user_roles')\
            .delete()\
            .eq('user_id', str(user_id))\
            .eq('role_id', str(role_id))\
            .execute()

        return True


# ============================================================================
# ACCESS ASSIGNMENT SERVICE
# ============================================================================

class AccessAssignmentService:
    """
    Service for managing user access to clients, products, and knowledge bases.

    Handles:
    - Assign/revoke client access
    - Assign/revoke product access
    - Assign/revoke KB access
    - Bulk operations
    """

    def __init__(self, supabase: Client):
        self.supabase = supabase

    async def assign_client_access(
        self,
        user_id: UUID,
        client_id: UUID,
        assigned_by: UUID
    ) -> bool:
        """Assign a client to a user."""
        # Check if already exists
        existing = self.supabase.table('user_clients')\
            .select('*')\
            .eq('user_id', str(user_id))\
            .eq('client_id', str(client_id))\
            .execute()

        if not existing.data:
            self.supabase.table('user_clients').insert({
                'user_id': str(user_id),
                'client_id': str(client_id),
                'assigned_by': str(assigned_by)
            }).execute()

        return True

    async def revoke_client_access(self, user_id: UUID, client_id: UUID) -> bool:
        """Revoke a client from a user."""
        self.supabase.table('user_clients')\
            .delete()\
            .eq('user_id', str(user_id))\
            .eq('client_id', str(client_id))\
            .execute()

        return True

    async def assign_product_access(
        self,
        user_id: UUID,
        product_id: UUID,
        assigned_by: UUID
    ) -> bool:
        """Assign a product to a user."""
        # Check if already exists
        existing = self.supabase.table('user_products')\
            .select('*')\
            .eq('user_id', str(user_id))\
            .eq('product_id', str(product_id))\
            .execute()

        if not existing.data:
            self.supabase.table('user_products').insert({
                'user_id': str(user_id),
                'product_id': str(product_id),
                'assigned_by': str(assigned_by)
            }).execute()

        return True

    async def revoke_product_access(self, user_id: UUID, product_id: UUID) -> bool:
        """Revoke a product from a user."""
        self.supabase.table('user_products')\
            .delete()\
            .eq('user_id', str(user_id))\
            .eq('product_id', str(product_id))\
            .execute()

        return True

    async def assign_kb_access(
        self,
        user_id: UUID,
        kb_id: UUID,
        access_level: str,
        assigned_by: UUID
    ) -> bool:
        """Assign KB access to a user."""
        # Check if already exists
        existing = self.supabase.table('user_kb_access')\
            .select('*')\
            .eq('user_id', str(user_id))\
            .eq('kb_id', str(kb_id))\
            .execute()

        if existing.data:
            # Update access level
            self.supabase.table('user_kb_access')\
                .update({'access_level': access_level})\
                .eq('user_id', str(user_id))\
                .eq('kb_id', str(kb_id))\
                .execute()
        else:
            # Insert new
            self.supabase.table('user_kb_access').insert({
                'user_id': str(user_id),
                'kb_id': str(kb_id),
                'access_level': access_level,
                'assigned_by': str(assigned_by)
            }).execute()

        return True

    async def revoke_kb_access(self, user_id: UUID, kb_id: UUID) -> bool:
        """Revoke KB access from a user."""
        self.supabase.table('user_kb_access')\
            .delete()\
            .eq('user_id', str(user_id))\
            .eq('kb_id', str(kb_id))\
            .execute()

        return True

    async def get_user_access(self, user_id: UUID) -> Dict[str, List[UUID]]:
        """
        Get all access assignments for a user.

        Returns:
            Dictionary with clients, products, and kbs lists
        """
        # Get clients
        clients_result = self.supabase.table('user_clients')\
            .select('client_id')\
            .eq('user_id', str(user_id))\
            .execute()
        clients = [UUID(row['client_id']) for row in clients_result.data]

        # Get products
        products_result = self.supabase.table('user_products')\
            .select('product_id')\
            .eq('user_id', str(user_id))\
            .execute()
        products = [UUID(row['product_id']) for row in products_result.data]

        # Get KBs
        kbs_result = self.supabase.table('user_kb_access')\
            .select('kb_id')\
            .eq('user_id', str(user_id))\
            .execute()
        kbs = [UUID(row['kb_id']) for row in kbs_result.data]

        return {
            "clients": clients,
            "products": products,
            "kbs": kbs
        }


# ============================================================================
# INVITATION SERVICE
# ============================================================================

class InvitationService:
    """
    User invitation management service.

    Handles:
    - Create invitations with pre-configured roles and access
    - Send invitation emails
    - Token-based verification
    - Accept/reject invitations
    - Automatic expiration (7 days)
    """

    def __init__(self, supabase: Client):
        self.supabase = supabase

    async def create_invitation(
        self,
        email: str,
        organization_id: UUID,
        invited_by: UUID,
        role_ids: List[UUID],
        client_ids: Optional[List[UUID]] = None,
        product_ids: Optional[List[UUID]] = None,
        kb_access: Optional[Dict[str, str]] = None
    ) -> UUID:
        """
        Create a user invitation.

        Args:
            email: Email to invite
            organization_id: Organization ID
            invited_by: User creating the invitation
            role_ids: Roles to pre-assign
            client_ids: Clients to pre-assign
            product_ids: Products to pre-assign
            kb_access: Knowledge bases to pre-assign {kb_id: access_level}

        Returns:
            Invitation ID
        """
        token = secrets.token_urlsafe(32)
        expires_at = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()

        result = self.supabase.table('invitations').insert({
            'email': email,
            'token': token,
            'organization_id': str(organization_id),
            'invited_by': str(invited_by),
            'role_ids': [str(rid) for rid in role_ids],
            'client_access': [str(cid) for cid in (client_ids or [])],
            'product_access': [str(pid) for pid in (product_ids or [])],
            'kb_access': kb_access or {},
            'status': 'pending',
            'expires_at': expires_at
        }).execute()

        return UUID(result.data[0]['id'])

    async def get_invitation(self, token: str) -> Optional[Dict[str, Any]]:
        """Get invitation by token."""
        result = self.supabase.table('invitations')\
            .select('id, email, token, organization_id, role_ids, client_access, product_access, kb_access, invited_by, status, expires_at, created_at, accepted_at')\
            .eq('token', token)\
            .single()\
            .execute()

        return result.data if result.data else None

    async def accept_invitation(
        self,
        token: str,
        user_id: UUID
    ) -> bool:
        """
        Accept an invitation and assign roles/access.

        Args:
            token: Invitation token
            user_id: User accepting the invitation

        Returns:
            True if accepted
        """
        invitation = await self.get_invitation(token)

        if not invitation:
            raise ValueError("Invalid invitation")

        if invitation['status'] != 'pending':
            raise ValueError(f"Invitation already {invitation['status']}")

        # Parse expires_at string to datetime for comparison
        expires_at = datetime.fromisoformat(invitation['expires_at'].replace('Z', '+00:00'))
        if expires_at < datetime.now(timezone.utc):
            raise ValueError("Invitation expired")

        # Assign roles
        user_service = UserService(self.supabase)
        for role_id in invitation['role_ids']:
            await user_service.assign_role(user_id, UUID(role_id), user_id)

        # Assign clients
        access_service = AccessAssignmentService(self.supabase)
        for client_id in invitation['client_access']:
            await access_service.assign_client_access(user_id, UUID(client_id), user_id)

        # Assign products
        for product_id in invitation['product_access']:
            await access_service.assign_product_access(user_id, UUID(product_id), user_id)

        # Assign KB access
        for kb_id, access_level in invitation['kb_access'].items():
            await access_service.assign_kb_access(user_id, UUID(kb_id), access_level, user_id)

        # Update invitation status
        self.supabase.table('invitations')\
            .update({'status': 'accepted', 'accepted_at': datetime.now(timezone.utc).isoformat()})\
            .eq('token', token)\
            .execute()

        return True


# ============================================================================
# AUDIT SERVICE
# ============================================================================

class AuditService:
    """
    Audit logging service for compliance and tracking.

    Handles:
    - Log permission changes
    - Log user modifications
    - Query audit logs
    - Filter and export
    """

    def __init__(self, supabase: Client):
        self.supabase = supabase

    async def log_action(
        self,
        action: str,
        resource_type: str,
        resource_id: Optional[UUID],
        before_state: Optional[Dict],
        after_state: Optional[Dict],
        changed_by: UUID,
        organization_id: UUID,
        metadata: Optional[Dict] = None
    ) -> UUID:
        """
        Log an action.

        Args:
            action: Action name (e.g., "user_created", "role_assigned")
            resource_type: Resource type (e.g., "user", "role")
            resource_id: ID of affected resource
            before_state: State before change
            after_state: State after change
            changed_by: User who made the change
            organization_id: Organization ID
            metadata: Additional metadata

        Returns:
            Audit log ID
        """
        # Get user email
        user_result = self.supabase.table('users')\
            .select('email')\
            .eq('id', str(changed_by))\
            .single()\
            .execute()

        user_email = user_result.data['email'] if user_result.data else None

        # Insert audit log
        result = self.supabase.table('audit_logs').insert({
            'action': action,
            'resource_type': resource_type,
            'resource_id': str(resource_id) if resource_id else None,
            'before_state': before_state,
            'after_state': after_state,
            'changed_by': str(changed_by),
            'changed_by_email': user_email,
            'organization_id': str(organization_id),
            'metadata': metadata or {}
        }).execute()

        return UUID(result.data[0]['id'])

    async def get_audit_logs(
        self,
        organization_id: UUID,
        skip: int = 0,
        limit: int = 50,
        action_filter: Optional[str] = None,
        resource_type_filter: Optional[str] = None,
        changed_by_filter: Optional[UUID] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None
    ) -> Tuple[List[Dict[str, Any]], int]:
        """
        Query audit logs.

        Args:
            organization_id: Organization ID
            skip: Pagination skip
            limit: Pagination limit
            action_filter: Filter by action
            resource_type_filter: Filter by resource type
            changed_by_filter: Filter by user
            date_from: Filter by start date
            date_to: Filter by end date

        Returns:
            Tuple of (audit logs, total count)
        """
        # Build count query
        count_query = self.supabase.table('audit_logs')\
            .select('*', count='exact', head=True)\
            .eq('organization_id', str(organization_id))

        # Build data query
        data_query = self.supabase.table('audit_logs')\
            .select('id, action, resource_type, resource_id, before_state, after_state, changed_by, changed_by_email, organization_id, metadata, timestamp')\
            .eq('organization_id', str(organization_id))

        # Apply filters
        if action_filter:
            count_query = count_query.eq('action', action_filter)
            data_query = data_query.eq('action', action_filter)

        if resource_type_filter:
            count_query = count_query.eq('resource_type', resource_type_filter)
            data_query = data_query.eq('resource_type', resource_type_filter)

        if changed_by_filter:
            count_query = count_query.eq('changed_by', str(changed_by_filter))
            data_query = data_query.eq('changed_by', str(changed_by_filter))

        if date_from:
            date_from_iso = date_from.isoformat()
            count_query = count_query.gte('timestamp', date_from_iso)
            data_query = data_query.gte('timestamp', date_from_iso)

        if date_to:
            date_to_iso = date_to.isoformat()
            count_query = count_query.lte('timestamp', date_to_iso)
            data_query = data_query.lte('timestamp', date_to_iso)

        # Get total count
        count_result = count_query.execute()
        total = count_result.count if count_result.count is not None else 0

        # Get logs with pagination
        data_query = data_query.order('timestamp', desc=True)\
            .range(skip, skip + limit - 1)

        result = data_query.execute()
        logs = result.data if result.data else []

        return logs, total
