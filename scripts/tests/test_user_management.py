"""
Comprehensive Unit Tests for User Management Feature
Following TDD principles - these tests define expected behavior

Run with:
    pytest backend/scripts/tests/test_user_management.py -v
    pytest backend/scripts/tests/test_user_management.py::TestUserCRUD -v
    pytest backend/scripts/tests/test_user_management.py -v -s  # with print output

Requirements:
    - FastAPI TestClient for endpoint testing
    - pytest and pytest-asyncio
    - Mock Supabase client for database operations
    - Mock email service for invitation tests
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime, timedelta
from uuid import uuid4, UUID
from fastapi import HTTPException, status
from fastapi.testclient import TestClient
from typing import List, Dict, Any, Optional

# These will be the actual imports when implementation is done
# from app.main import app
# from app.routers.users import router as users_router
# from app.services.user_service import UserService
# from app.services.role_service import RoleService
# from app.services.permission_service import PermissionEngine
# from app.services.invitation_service import InvitationService
# from app.models.schemas import UserRole


# ============================================================================
# FIXTURES - Test Data Factories
# ============================================================================

@pytest.fixture
def test_organization_id():
    """Standard test organization ID."""
    return uuid4()


@pytest.fixture
def admin_user(test_organization_id):
    """Factory for admin user data."""
    return {
        "id": uuid4(),
        "auth_user_id": uuid4(),
        "email": "admin@example.com",
        "full_name": "Admin User",
        "organization_id": test_organization_id,
        "role": "admin",
        "is_active": True,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "metadata": {}
    }


@pytest.fixture
def team_lead_user(test_organization_id):
    """Factory for team lead user data."""
    return {
        "id": uuid4(),
        "auth_user_id": uuid4(),
        "email": "teamlead@example.com",
        "full_name": "Team Lead",
        "organization_id": test_organization_id,
        "role": "team_lead",
        "is_active": True,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "metadata": {}
    }


@pytest.fixture
def agent_user(test_organization_id):
    """Factory for agent user data."""
    return {
        "id": uuid4(),
        "auth_user_id": uuid4(),
        "email": "agent@example.com",
        "full_name": "Support Agent",
        "organization_id": test_organization_id,
        "role": "agent",
        "is_active": True,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "metadata": {}
    }


@pytest.fixture
def client_user(test_organization_id):
    """Factory for client user data."""
    client_id = uuid4()
    return {
        "id": uuid4(),
        "auth_user_id": uuid4(),
        "email": "client@example.com",
        "full_name": "Client User",
        "organization_id": test_organization_id,
        "role": "client",
        "client_id": client_id,
        "is_active": True,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "metadata": {}
    }


@pytest.fixture
def mock_supabase():
    """Mock Supabase client with common methods."""
    mock = MagicMock()

    # Mock table() chain
    mock.table.return_value = mock
    mock.select.return_value = mock
    mock.insert.return_value = mock
    mock.update.return_value = mock
    mock.delete.return_value = mock
    mock.eq.return_value = mock
    mock.neq.return_value = mock
    mock.in_.return_value = mock
    mock.order.return_value = mock
    mock.limit.return_value = mock
    mock.single.return_value = mock
    mock.range.return_value = mock

    # Mock execute with default response
    mock.execute.return_value = MagicMock(data=[], count=0)

    return mock


@pytest.fixture
def mock_auth_service():
    """Mock Supabase Auth service."""
    mock = MagicMock()
    mock.sign_up = AsyncMock()
    mock.sign_in_with_password = AsyncMock()
    mock.get_user = AsyncMock()
    mock.update_user = AsyncMock()
    return mock


@pytest.fixture
def system_roles():
    """Predefined system roles."""
    return [
        {
            "id": uuid4(),
            "name": "ADMIN",
            "display_name": "Administrator",
            "is_system": True,
            "permissions": ["*"],  # Wildcard = all permissions
            "created_at": datetime.utcnow()
        },
        {
            "id": uuid4(),
            "name": "TEAM_LEAD",
            "display_name": "Team Lead",
            "is_system": True,
            "permissions": [
                "users.read",
                "users.update_limited",
                "issues.manage",
                "clients.read",
                "clients.update"
            ],
            "created_at": datetime.utcnow()
        },
        {
            "id": uuid4(),
            "name": "AGENT",
            "display_name": "Support Agent",
            "is_system": True,
            "permissions": [
                "issues.read",
                "issues.update",
                "clients.read",
                "conversations.manage",
                "kb.read"
            ],
            "created_at": datetime.utcnow()
        },
        {
            "id": uuid4(),
            "name": "CLIENT",
            "display_name": "Client",
            "is_system": True,
            "permissions": [
                "issues.read_own",
                "issues.create_own",
                "conversations.read_own",
                "kb.read_assigned"
            ],
            "created_at": datetime.utcnow()
        }
    ]


@pytest.fixture
def sample_permissions():
    """Sample permission definitions."""
    return [
        {"action": "users.create", "resource": "users", "description": "Create new users"},
        {"action": "users.read", "resource": "users", "description": "Read user data"},
        {"action": "users.update", "resource": "users", "description": "Update user data"},
        {"action": "users.delete", "resource": "users", "description": "Delete users"},
        {"action": "clients.read", "resource": "clients", "description": "Read client data"},
        {"action": "clients.update", "resource": "clients", "description": "Update client data"},
        {"action": "kb.read", "resource": "knowledge_base", "description": "Read knowledge base"},
        {"action": "kb.write", "resource": "knowledge_base", "description": "Write to knowledge base"},
    ]


# ============================================================================
# TEST CLASS 1: User CRUD Operations
# ============================================================================

class TestUserCRUD:
    """Test user creation, read, update, and deletion operations."""

    def test_create_user_as_admin_success(self, mock_supabase, admin_user, test_organization_id):
        """
        Test: Admin can create a new user with valid data
        Expected: User created successfully, returns user data with generated ID
        """
        # Arrange
        new_user_data = {
            "email": "newuser@example.com",
            "full_name": "New User",
            "role": "agent",
            "organization_id": test_organization_id
        }

        expected_user = {
            "id": uuid4(),
            "auth_user_id": uuid4(),
            **new_user_data,
            "is_active": True,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        }

        mock_supabase.table.return_value.insert.return_value.execute.return_value = \
            MagicMock(data=[expected_user])

        # Act
        # result = UserService.create_user(mock_supabase, new_user_data, current_user=admin_user)

        # Assert
        # assert result["email"] == new_user_data["email"]
        # assert result["role"] == new_user_data["role"]
        # assert "id" in result
        # assert "auth_user_id" in result
        # mock_supabase.table.assert_called_with("users")

    def test_create_user_as_non_admin_fails(self, mock_supabase, agent_user):
        """
        Test: Non-admin users cannot create new users
        Expected: HTTPException with 403 Forbidden
        """
        # Arrange
        new_user_data = {
            "email": "newuser@example.com",
            "full_name": "New User",
            "role": "agent"
        }

        # Act & Assert
        # with pytest.raises(HTTPException) as exc_info:
        #     UserService.create_user(mock_supabase, new_user_data, current_user=agent_user)

        # assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN
        # assert "admin" in exc_info.value.detail.lower()

    def test_create_user_duplicate_email_fails(self, mock_supabase, admin_user, test_organization_id):
        """
        Test: Cannot create user with duplicate email in same organization
        Expected: HTTPException with 409 Conflict
        """
        # Arrange
        existing_email = "existing@example.com"

        # Mock existing user check
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[{"email": existing_email}])

        new_user_data = {
            "email": existing_email,
            "full_name": "Duplicate User",
            "role": "agent",
            "organization_id": test_organization_id
        }

        # Act & Assert
        # with pytest.raises(HTTPException) as exc_info:
        #     UserService.create_user(mock_supabase, new_user_data, current_user=admin_user)

        # assert exc_info.value.status_code == status.HTTP_409_CONFLICT
        # assert "email" in exc_info.value.detail.lower()

    def test_create_user_with_invalid_role_fails(self, mock_supabase, admin_user):
        """
        Test: Cannot create user with invalid role
        Expected: Validation error
        """
        # Arrange
        new_user_data = {
            "email": "newuser@example.com",
            "full_name": "New User",
            "role": "invalid_role"  # Invalid role
        }

        # Act & Assert - Should fail validation
        # This would be caught at Pydantic schema level
        pass

    def test_get_user_by_id_success(self, mock_supabase, agent_user, admin_user):
        """
        Test: Admin can retrieve user by ID
        Expected: Returns user data
        """
        # Arrange
        user_id = agent_user["id"]
        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[agent_user])

        # Act
        # result = UserService.get_user_by_id(mock_supabase, user_id, current_user=admin_user)

        # Assert
        # assert result["id"] == user_id
        # assert result["email"] == agent_user["email"]

    def test_get_user_wrong_organization_fails(self, mock_supabase, admin_user):
        """
        Test: Cannot access user from different organization
        Expected: HTTPException with 404 Not Found or 403 Forbidden
        """
        # Arrange
        other_org_user = {
            "id": uuid4(),
            "organization_id": uuid4(),  # Different org
            "email": "other@example.com"
        }

        # Mock returns no data (filtered by organization_id)
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[])

        # Act & Assert
        # with pytest.raises(HTTPException) as exc_info:
        #     UserService.get_user_by_id(
        #         mock_supabase,
        #         other_org_user["id"],
        #         current_user=admin_user
        #     )

        # assert exc_info.value.status_code in [status.HTTP_404_NOT_FOUND, status.HTTP_403_FORBIDDEN]

    def test_update_user_self_success(self, mock_supabase, agent_user):
        """
        Test: User can update their own profile
        Expected: Profile updated successfully
        """
        # Arrange
        update_data = {
            "full_name": "Updated Name",
            "metadata": {"timezone": "UTC"}
        }

        updated_user = {**agent_user, **update_data}
        mock_supabase.table.return_value.update.return_value.eq.return_value.execute.return_value = \
            MagicMock(data=[updated_user])

        # Act
        # result = UserService.update_user(
        #     mock_supabase,
        #     agent_user["id"],
        #     update_data,
        #     current_user=agent_user
        # )

        # Assert
        # assert result["full_name"] == update_data["full_name"]
        # assert result["metadata"]["timezone"] == "UTC"

    def test_update_user_role_requires_admin(self, mock_supabase, agent_user):
        """
        Test: Non-admin cannot change their own role
        Expected: HTTPException with 403 Forbidden
        """
        # Arrange
        update_data = {"role": "admin"}  # Trying to elevate privileges

        # Act & Assert
        # with pytest.raises(HTTPException) as exc_info:
        #     UserService.update_user(
        #         mock_supabase,
        #         agent_user["id"],
        #         update_data,
        #         current_user=agent_user
        #     )

        # assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN

    def test_admin_can_update_other_users(self, mock_supabase, admin_user, agent_user):
        """
        Test: Admin can update other users' data
        Expected: User updated successfully
        """
        # Arrange
        update_data = {
            "role": "team_lead",
            "is_active": True
        }

        updated_user = {**agent_user, **update_data}
        mock_supabase.table.return_value.update.return_value.eq.return_value.execute.return_value = \
            MagicMock(data=[updated_user])

        # Act
        # result = UserService.update_user(
        #     mock_supabase,
        #     agent_user["id"],
        #     update_data,
        #     current_user=admin_user
        # )

        # Assert
        # assert result["role"] == "team_lead"

    def test_list_users_with_pagination(self, mock_supabase, admin_user, test_organization_id):
        """
        Test: List users with pagination support
        Expected: Returns paginated user list with total count
        """
        # Arrange
        users_list = [
            {"id": uuid4(), "email": f"user{i}@example.com", "organization_id": test_organization_id}
            for i in range(25)
        ]

        # Mock paginated response (first page, 10 items)
        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .order.return_value.range.return_value.execute.return_value = \
            MagicMock(data=users_list[:10], count=25)

        # Act
        # result = UserService.list_users(
        #     mock_supabase,
        #     current_user=admin_user,
        #     page=1,
        #     page_size=10
        # )

        # Assert
        # assert len(result["users"]) == 10
        # assert result["total"] == 25
        # assert result["page"] == 1
        # assert result["page_size"] == 10

    def test_list_users_filter_by_role(self, mock_supabase, admin_user):
        """
        Test: Filter user list by role
        Expected: Returns only users with specified role
        """
        # Arrange
        agents = [
            {"id": uuid4(), "email": f"agent{i}@example.com", "role": "agent"}
            for i in range(5)
        ]

        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=agents)

        # Act
        # result = UserService.list_users(
        #     mock_supabase,
        #     current_user=admin_user,
        #     role_filter="agent"
        # )

        # Assert
        # assert all(user["role"] == "agent" for user in result["users"])

    def test_deactivate_user_soft_delete(self, mock_supabase, admin_user, agent_user):
        """
        Test: Deactivate user (soft delete) - sets is_active to False
        Expected: User deactivated, not removed from database
        """
        # Arrange
        deactivated_user = {**agent_user, "is_active": False}
        mock_supabase.table.return_value.update.return_value.eq.return_value.execute.return_value = \
            MagicMock(data=[deactivated_user])

        # Act
        # result = UserService.deactivate_user(
        #     mock_supabase,
        #     agent_user["id"],
        #     current_user=admin_user
        # )

        # Assert
        # assert result["is_active"] is False
        # User should still exist in database

    def test_cannot_deactivate_self(self, mock_supabase, admin_user):
        """
        Test: User cannot deactivate their own account
        Expected: HTTPException with 400 Bad Request
        """
        # Act & Assert
        # with pytest.raises(HTTPException) as exc_info:
        #     UserService.deactivate_user(
        #         mock_supabase,
        #         admin_user["id"],
        #         current_user=admin_user
        #     )

        # assert exc_info.value.status_code == status.HTTP_400_BAD_REQUEST

    def test_get_user_roles_list(self, mock_supabase, agent_user):
        """
        Test: Get list of roles assigned to a user
        Expected: Returns list of role objects
        """
        # Arrange
        user_roles = [
            {"role_id": uuid4(), "role_name": "AGENT"},
            {"role_id": uuid4(), "role_name": "CUSTOM_ROLE"}
        ]

        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=user_roles)

        # Act
        # result = UserService.get_user_roles(mock_supabase, agent_user["id"])

        # Assert
        # assert len(result) == 2
        # assert any(role["role_name"] == "AGENT" for role in result)

    def test_get_user_access_list(self, mock_supabase, agent_user):
        """
        Test: Get user's access list (clients, products, knowledge bases)
        Expected: Returns comprehensive access data structure
        """
        # Arrange
        access_data = {
            "clients": [
                {"client_id": uuid4(), "client_name": "ABBA Technologies"}
            ],
            "products": [
                {"product_id": uuid4(), "product_name": "Support Portal"}
            ],
            "knowledge_bases": [
                {"kb_id": uuid4(), "kb_name": "Product Documentation", "kb_type": "product_kb"}
            ]
        }

        # Act
        # result = UserService.get_user_access(mock_supabase, agent_user["id"])

        # Assert
        # assert "clients" in result
        # assert "products" in result
        # assert "knowledge_bases" in result


# ============================================================================
# TEST CLASS 2: Role Management
# ============================================================================

class TestRoleManagement:
    """Test role creation, assignment, and management."""

    def test_create_custom_role_with_permissions(self, mock_supabase, admin_user, test_organization_id):
        """
        Test: Admin can create custom role with specific permissions
        Expected: Role created successfully with assigned permissions
        """
        # Arrange
        role_data = {
            "name": "CUSTOM_SUPPORT",
            "display_name": "Custom Support Role",
            "organization_id": test_organization_id,
            "is_system": False,
            "permissions": ["clients.read", "issues.manage", "kb.read"]
        }

        created_role = {
            "id": uuid4(),
            **role_data,
            "created_at": datetime.utcnow()
        }

        mock_supabase.table.return_value.insert.return_value.execute.return_value = \
            MagicMock(data=[created_role])

        # Act
        # result = RoleService.create_role(mock_supabase, role_data, current_user=admin_user)

        # Assert
        # assert result["name"] == role_data["name"]
        # assert result["is_system"] is False
        # assert len(result["permissions"]) == 3

    def test_assign_role_to_user(self, mock_supabase, admin_user, agent_user):
        """
        Test: Admin can assign role to user
        Expected: Role assigned successfully, user_roles junction created
        """
        # Arrange
        role_id = uuid4()
        user_role_data = {
            "user_id": agent_user["id"],
            "role_id": role_id,
            "assigned_by": admin_user["id"],
            "assigned_at": datetime.utcnow()
        }

        mock_supabase.table.return_value.insert.return_value.execute.return_value = \
            MagicMock(data=[user_role_data])

        # Act
        # result = RoleService.assign_role_to_user(
        #     mock_supabase,
        #     agent_user["id"],
        #     role_id,
        #     current_user=admin_user
        # )

        # Assert
        # assert result["user_id"] == agent_user["id"]
        # assert result["role_id"] == role_id

    def test_assign_multiple_roles_to_user(self, mock_supabase, admin_user, agent_user):
        """
        Test: User can have multiple roles assigned
        Expected: All roles assigned successfully
        """
        # Arrange
        role_ids = [uuid4(), uuid4(), uuid4()]

        # Act
        # for role_id in role_ids:
        #     RoleService.assign_role_to_user(
        #         mock_supabase,
        #         agent_user["id"],
        #         role_id,
        #         current_user=admin_user
        #     )

        # Verify
        # user_roles = RoleService.get_user_roles(mock_supabase, agent_user["id"])
        # assert len(user_roles) == 3

    def test_remove_role_from_user(self, mock_supabase, admin_user, agent_user):
        """
        Test: Admin can remove role from user
        Expected: Role removed, user_roles junction deleted
        """
        # Arrange
        role_id = uuid4()

        mock_supabase.table.return_value.delete.return_value.eq.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[])

        # Act
        # result = RoleService.remove_role_from_user(
        #     mock_supabase,
        #     agent_user["id"],
        #     role_id,
        #     current_user=admin_user
        # )

        # Assert
        # assert result["success"] is True

    def test_list_available_roles_in_organization(self, mock_supabase, admin_user, system_roles):
        """
        Test: List all roles available in organization (system + custom)
        Expected: Returns both system roles and organization-specific custom roles
        """
        # Arrange
        custom_roles = [
            {"id": uuid4(), "name": "CUSTOM_ROLE_1", "is_system": False},
            {"id": uuid4(), "name": "CUSTOM_ROLE_2", "is_system": False}
        ]

        all_roles = system_roles + custom_roles
        mock_supabase.table.return_value.select.return_value.execute.return_value = \
            MagicMock(data=all_roles)

        # Act
        # result = RoleService.list_roles(mock_supabase, current_user=admin_user)

        # Assert
        # assert len(result) == len(system_roles) + len(custom_roles)
        # assert any(role["is_system"] for role in result)
        # assert any(not role["is_system"] for role in result)

    def test_get_permissions_for_role(self, mock_supabase, system_roles):
        """
        Test: Get all permissions assigned to a role
        Expected: Returns list of permission actions
        """
        # Arrange
        admin_role = system_roles[0]  # ADMIN role

        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[admin_role])

        # Act
        # result = RoleService.get_role_permissions(mock_supabase, admin_role["id"])

        # Assert
        # assert "*" in result["permissions"]  # Admin has wildcard

    def test_update_role_permissions_admin_only(self, mock_supabase, admin_user):
        """
        Test: Admin can update role permissions
        Expected: Role permissions updated successfully
        """
        # Arrange
        role_id = uuid4()
        new_permissions = ["clients.read", "clients.update", "issues.read"]

        updated_role = {
            "id": role_id,
            "permissions": new_permissions
        }

        mock_supabase.table.return_value.update.return_value.eq.return_value.execute.return_value = \
            MagicMock(data=[updated_role])

        # Act
        # result = RoleService.update_role_permissions(
        #     mock_supabase,
        #     role_id,
        #     new_permissions,
        #     current_user=admin_user
        # )

        # Assert
        # assert result["permissions"] == new_permissions

    def test_delete_custom_role_if_not_in_use(self, mock_supabase, admin_user):
        """
        Test: Admin can delete custom role if not assigned to any users
        Expected: Role deleted successfully
        """
        # Arrange
        role_id = uuid4()

        # Mock: No users have this role
        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[])

        # Mock: Delete succeeds
        mock_supabase.table.return_value.delete.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[])

        # Act
        # result = RoleService.delete_role(mock_supabase, role_id, current_user=admin_user)

        # Assert
        # assert result["success"] is True

    def test_cannot_delete_role_in_use(self, mock_supabase, admin_user):
        """
        Test: Cannot delete role that is assigned to users
        Expected: HTTPException with 400 Bad Request
        """
        # Arrange
        role_id = uuid4()

        # Mock: Users have this role
        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[{"user_id": uuid4()}])

        # Act & Assert
        # with pytest.raises(HTTPException) as exc_info:
        #     RoleService.delete_role(mock_supabase, role_id, current_user=admin_user)

        # assert exc_info.value.status_code == status.HTTP_400_BAD_REQUEST
        # assert "in use" in exc_info.value.detail.lower()

    def test_system_roles_cannot_be_modified(self, mock_supabase, admin_user, system_roles):
        """
        Test: System roles (ADMIN, AGENT, etc.) cannot be modified or deleted
        Expected: HTTPException with 400 Bad Request
        """
        # Arrange
        admin_role = system_roles[0]  # ADMIN role (is_system=True)

        # Act & Assert - Update
        # with pytest.raises(HTTPException) as exc_info:
        #     RoleService.update_role_permissions(
        #         mock_supabase,
        #         admin_role["id"],
        #         ["limited.permission"],
        #         current_user=admin_user
        #     )

        # assert exc_info.value.status_code == status.HTTP_400_BAD_REQUEST
        # assert "system role" in exc_info.value.detail.lower()

        # Act & Assert - Delete
        # with pytest.raises(HTTPException) as exc_info:
        #     RoleService.delete_role(mock_supabase, admin_role["id"], current_user=admin_user)

        # assert exc_info.value.status_code == status.HTTP_400_BAD_REQUEST

    def test_system_roles_cannot_be_deleted(self, mock_supabase, admin_user, system_roles):
        """
        Test: System roles cannot be deleted
        Expected: HTTPException with 400 Bad Request
        """
        # Arrange
        agent_role = system_roles[2]  # AGENT role

        # Act & Assert
        # with pytest.raises(HTTPException) as exc_info:
        #     RoleService.delete_role(mock_supabase, agent_role["id"], current_user=admin_user)

        # assert "system role" in exc_info.value.detail.lower()


# ============================================================================
# TEST CLASS 3: Permission Engine
# ============================================================================

class TestPermissionEngine:
    """Test permission checking and evaluation logic."""

    def test_check_user_has_permission(self, mock_supabase, agent_user):
        """
        Test: Check if user has specific permission
        Expected: Returns True if user's roles grant the permission
        """
        # Arrange
        # User has AGENT role with "issues.read" permission
        user_roles = [
            {
                "role_id": uuid4(),
                "role_name": "AGENT",
                "permissions": ["issues.read", "issues.update", "clients.read"]
            }
        ]

        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=user_roles)

        # Act
        # result = PermissionEngine.check_permission(
        #     mock_supabase,
        #     agent_user["id"],
        #     "issues.read"
        # )

        # Assert
        # assert result is True

    def test_check_user_lacks_permission(self, mock_supabase, agent_user):
        """
        Test: Check permission user doesn't have
        Expected: Returns False
        """
        # Arrange
        user_roles = [
            {
                "role_id": uuid4(),
                "role_name": "AGENT",
                "permissions": ["issues.read", "clients.read"]
            }
        ]

        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=user_roles)

        # Act
        # result = PermissionEngine.check_permission(
        #     mock_supabase,
        #     agent_user["id"],
        #     "users.delete"  # Agent doesn't have this
        # )

        # Assert
        # assert result is False

    def test_admin_wildcard_permission(self, mock_supabase, admin_user):
        """
        Test: Admin with wildcard permission (*) has all permissions
        Expected: Returns True for any permission check
        """
        # Arrange
        admin_roles = [
            {
                "role_id": uuid4(),
                "role_name": "ADMIN",
                "permissions": ["*"]  # Wildcard
            }
        ]

        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=admin_roles)

        # Act & Assert
        # assert PermissionEngine.check_permission(mock_supabase, admin_user["id"], "users.delete") is True
        # assert PermissionEngine.check_permission(mock_supabase, admin_user["id"], "any.permission") is True
        # assert PermissionEngine.check_permission(mock_supabase, admin_user["id"], "kb.write") is True

    def test_check_client_access_permission(self, mock_supabase, agent_user):
        """
        Test: Check if user has access to specific client
        Expected: Returns True if user has client access assigned
        """
        # Arrange
        client_id = uuid4()

        # Mock user_clients junction table
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[{"client_id": client_id}])

        # Act
        # result = PermissionEngine.check_client_access(
        #     mock_supabase,
        #     agent_user["id"],
        #     client_id
        # )

        # Assert
        # assert result is True

    def test_check_product_access_permission(self, mock_supabase, agent_user):
        """
        Test: Check if user has access to specific product
        Expected: Returns True if user has product access assigned
        """
        # Arrange
        product_id = uuid4()

        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[{"product_id": product_id}])

        # Act
        # result = PermissionEngine.check_product_access(
        #     mock_supabase,
        #     agent_user["id"],
        #     product_id
        # )

        # Assert
        # assert result is True

    def test_check_knowledge_base_access(self, mock_supabase, agent_user):
        """
        Test: Check if user has access to knowledge base
        Expected: Returns True if user has direct KB access or via client/product
        """
        # Arrange
        kb_id = uuid4()

        # User has direct KB access
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[{"kb_id": kb_id}])

        # Act
        # result = PermissionEngine.check_kb_access(
        #     mock_supabase,
        #     agent_user["id"],
        #     kb_id
        # )

        # Assert
        # assert result is True

    def test_permission_inheritance_client_to_kb(self, mock_supabase, agent_user):
        """
        Test: User with client access inherits access to client's knowledge bases
        Expected: Returns True for KB access via client relationship
        """
        # Arrange
        client_id = uuid4()
        kb_id = uuid4()

        # User has client access
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value\
            .single.return_value.execute.return_value = MagicMock(
                data={"client_id": client_id}
            )

        # KB belongs to client
        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(
                data=[{"client_id": client_id, "kb_id": kb_id}]
            )

        # Act
        # result = PermissionEngine.check_kb_access_via_inheritance(
        #     mock_supabase,
        #     agent_user["id"],
        #     kb_id
        # )

        # Assert
        # assert result is True

    def test_permission_inheritance_product_to_kb(self, mock_supabase, agent_user):
        """
        Test: User with product access inherits access to product's knowledge bases
        Expected: Returns True for KB access via product relationship
        """
        # Arrange
        product_id = uuid4()
        kb_id = uuid4()

        # User has product access
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[{"product_id": product_id}])

        # KB belongs to product
        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(
                data=[{"product_id": product_id, "kb_id": kb_id}]
            )

        # Act
        # result = PermissionEngine.check_kb_access_via_product(
        #     mock_supabase,
        #     agent_user["id"],
        #     kb_id
        # )

        # Assert
        # assert result is True

    def test_wildcard_resource_access_all_clients(self, mock_supabase, admin_user):
        """
        Test: Wildcard access grants access to all resources of a type
        Expected: Admin with "*" has access to all clients
        """
        # Arrange
        admin_roles = [{"role_name": "ADMIN", "permissions": ["*"]}]

        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=admin_roles)

        # Act
        # result = PermissionEngine.check_client_access(
        #     mock_supabase,
        #     admin_user["id"],
        #     uuid4()  # Any client ID
        # )

        # Assert
        # assert result is True

    def test_evaluate_complex_permission_requirements(self, mock_supabase, agent_user):
        """
        Test: Evaluate complex permission requirements (AND/OR logic)
        Expected: Correctly evaluates compound permission expressions
        """
        # Arrange
        user_roles = [
            {
                "role_name": "AGENT",
                "permissions": ["issues.read", "clients.read", "kb.read"]
            }
        ]

        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=user_roles)

        # Act
        # Test AND requirement (needs all permissions)
        # result_and = PermissionEngine.check_permissions_all(
        #     mock_supabase,
        #     agent_user["id"],
        #     ["issues.read", "clients.read"]  # Has both
        # )

        # Test OR requirement (needs at least one)
        # result_or = PermissionEngine.check_permissions_any(
        #     mock_supabase,
        #     agent_user["id"],
        #     ["issues.delete", "issues.read"]  # Has issues.read
        # )

        # Assert
        # assert result_and is True
        # assert result_or is True


# ============================================================================
# TEST CLASS 4: Access Assignment
# ============================================================================

class TestAccessAssignment:
    """Test assigning and removing access to clients, products, and KBs."""

    def test_assign_client_access_to_user(self, mock_supabase, admin_user, agent_user):
        """
        Test: Admin can assign client access to user
        Expected: user_clients junction record created
        """
        # Arrange
        client_id = uuid4()

        access_data = {
            "user_id": agent_user["id"],
            "client_id": client_id,
            "assigned_by": admin_user["id"],
            "assigned_at": datetime.utcnow()
        }

        mock_supabase.table.return_value.insert.return_value.execute.return_value = \
            MagicMock(data=[access_data])

        # Act
        # result = UserService.assign_client_access(
        #     mock_supabase,
        #     agent_user["id"],
        #     client_id,
        #     current_user=admin_user
        # )

        # Assert
        # assert result["client_id"] == client_id
        # assert result["user_id"] == agent_user["id"]

    def test_remove_client_access_from_user(self, mock_supabase, admin_user, agent_user):
        """
        Test: Admin can remove client access from user
        Expected: user_clients junction record deleted
        """
        # Arrange
        client_id = uuid4()

        mock_supabase.table.return_value.delete.return_value.eq.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[])

        # Act
        # result = UserService.remove_client_access(
        #     mock_supabase,
        #     agent_user["id"],
        #     client_id,
        #     current_user=admin_user
        # )

        # Assert
        # assert result["success"] is True

    def test_assign_product_access_to_user(self, mock_supabase, admin_user, agent_user):
        """
        Test: Admin can assign product access to user
        Expected: user_products junction record created
        """
        # Arrange
        product_id = uuid4()

        access_data = {
            "user_id": agent_user["id"],
            "product_id": product_id,
            "assigned_by": admin_user["id"]
        }

        mock_supabase.table.return_value.insert.return_value.execute.return_value = \
            MagicMock(data=[access_data])

        # Act
        # result = UserService.assign_product_access(
        #     mock_supabase,
        #     agent_user["id"],
        #     product_id,
        #     current_user=admin_user
        # )

        # Assert
        # assert result["product_id"] == product_id

    def test_remove_product_access_from_user(self, mock_supabase, admin_user, agent_user):
        """
        Test: Admin can remove product access from user
        Expected: user_products junction record deleted
        """
        # Arrange
        product_id = uuid4()

        mock_supabase.table.return_value.delete.return_value.eq.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[])

        # Act
        # result = UserService.remove_product_access(
        #     mock_supabase,
        #     agent_user["id"],
        #     product_id,
        #     current_user=admin_user
        # )

        # Assert
        # assert result["success"] is True

    def test_assign_knowledge_base_access(self, mock_supabase, admin_user, agent_user):
        """
        Test: Admin can assign KB access directly to user
        Expected: user_kb_access junction record created
        """
        # Arrange
        kb_id = uuid4()

        access_data = {
            "user_id": agent_user["id"],
            "kb_id": kb_id,
            "access_level": "read"
        }

        mock_supabase.table.return_value.insert.return_value.execute.return_value = \
            MagicMock(data=[access_data])

        # Act
        # result = UserService.assign_kb_access(
        #     mock_supabase,
        #     agent_user["id"],
        #     kb_id,
        #     access_level="read",
        #     current_user=admin_user
        # )

        # Assert
        # assert result["kb_id"] == kb_id
        # assert result["access_level"] == "read"

    def test_bulk_assign_access_to_multiple_users(self, mock_supabase, admin_user):
        """
        Test: Bulk assign client access to multiple users at once
        Expected: All access records created successfully
        """
        # Arrange
        user_ids = [uuid4(), uuid4(), uuid4()]
        client_id = uuid4()

        # Act
        # result = UserService.bulk_assign_client_access(
        #     mock_supabase,
        #     user_ids,
        #     client_id,
        #     current_user=admin_user
        # )

        # Assert
        # assert result["assigned_count"] == 3
        # assert result["success"] is True

    def test_validate_access_before_assignment(self, mock_supabase, admin_user, agent_user):
        """
        Test: Validate that resource exists before assigning access
        Expected: Raises error if client/product/KB doesn't exist
        """
        # Arrange
        non_existent_client_id = uuid4()

        # Mock: Client not found
        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[])

        # Act & Assert
        # with pytest.raises(HTTPException) as exc_info:
        #     UserService.assign_client_access(
        #         mock_supabase,
        #         agent_user["id"],
        #         non_existent_client_id,
        #         current_user=admin_user
        #     )

        # assert exc_info.value.status_code == status.HTTP_404_NOT_FOUND

    def test_prevent_duplicate_access_assignment(self, mock_supabase, admin_user, agent_user):
        """
        Test: Prevent assigning duplicate access (idempotent operation)
        Expected: Returns success but doesn't create duplicate record
        """
        # Arrange
        client_id = uuid4()

        # Mock: Access already exists
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value\
            .execute.return_value = MagicMock(
                data=[{"user_id": agent_user["id"], "client_id": client_id}]
            )

        # Act
        # result = UserService.assign_client_access(
        #     mock_supabase,
        #     agent_user["id"],
        #     client_id,
        #     current_user=admin_user
        # )

        # Assert
        # assert result["success"] is True
        # assert "already exists" in result.get("message", "").lower() or result["success"]


# ============================================================================
# TEST CLASS 5: Invitation System
# ============================================================================

class TestInvitations:
    """Test user invitation workflow."""

    def test_create_user_invitation_with_roles_and_access(
        self, mock_supabase, admin_user, test_organization_id
    ):
        """
        Test: Admin creates invitation with pre-configured roles and access
        Expected: Invitation created with token, email sent
        """
        # Arrange
        invitation_data = {
            "email": "newuser@example.com",
            "organization_id": test_organization_id,
            "role_ids": [uuid4(), uuid4()],
            "client_access": [uuid4()],
            "product_access": [uuid4()],
            "invited_by": admin_user["id"]
        }

        created_invitation = {
            "id": uuid4(),
            "token": "secure_random_token_" + str(uuid4()),
            "expires_at": datetime.utcnow() + timedelta(days=7),
            **invitation_data,
            "status": "pending"
        }

        mock_supabase.table.return_value.insert.return_value.execute.return_value = \
            MagicMock(data=[created_invitation])

        # Act
        # with patch("app.services.email_service.send_invitation_email") as mock_email:
        #     mock_email.return_value = {"success": True}
        #
        #     result = InvitationService.create_invitation(
        #         mock_supabase,
        #         invitation_data,
        #         current_user=admin_user
        #     )

        # Assert
        # assert "token" in result
        # assert result["status"] == "pending"
        # assert result["expires_at"] > datetime.utcnow()
        # mock_email.assert_called_once()

    @patch("app.services.email_service.send_invitation_email")
    def test_send_invitation_email_mock(self, mock_send_email, mock_supabase, admin_user):
        """
        Test: Invitation email is sent (mocked)
        Expected: Email service called with correct parameters
        """
        # Arrange
        invitation = {
            "email": "newuser@example.com",
            "token": "invitation_token_123",
            "invited_by_name": admin_user["full_name"]
        }

        mock_send_email.return_value = {"success": True, "message_id": "msg_123"}

        # Act
        # result = InvitationService.send_invitation_email(invitation)

        # Assert
        # mock_send_email.assert_called_once_with(invitation)
        # assert result["success"] is True

    def test_verify_invitation_token_valid(self, mock_supabase):
        """
        Test: Verify valid invitation token
        Expected: Returns invitation data
        """
        # Arrange
        token = "valid_token_123"
        invitation = {
            "id": uuid4(),
            "token": token,
            "email": "newuser@example.com",
            "status": "pending",
            "expires_at": datetime.utcnow() + timedelta(days=5)
        }

        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[invitation])

        # Act
        # result = InvitationService.verify_token(mock_supabase, token)

        # Assert
        # assert result["token"] == token
        # assert result["status"] == "pending"

    def test_verify_invitation_token_expired(self, mock_supabase):
        """
        Test: Verify expired invitation token (>7 days old)
        Expected: HTTPException with 400 Bad Request
        """
        # Arrange
        token = "expired_token_123"
        invitation = {
            "id": uuid4(),
            "token": token,
            "email": "newuser@example.com",
            "status": "pending",
            "expires_at": datetime.utcnow() - timedelta(days=1)  # Expired
        }

        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[invitation])

        # Act & Assert
        # with pytest.raises(HTTPException) as exc_info:
        #     InvitationService.verify_token(mock_supabase, token)

        # assert exc_info.value.status_code == status.HTTP_400_BAD_REQUEST
        # assert "expired" in exc_info.value.detail.lower()

    def test_accept_invitation_creates_user_account(
        self, mock_supabase, mock_auth_service, test_organization_id
    ):
        """
        Test: Accepting invitation creates user account with pre-configured access
        Expected: User created, roles assigned, access assigned, invitation marked accepted
        """
        # Arrange
        token = "valid_token_123"
        role_ids = [uuid4(), uuid4()]
        client_ids = [uuid4()]

        invitation = {
            "id": uuid4(),
            "token": token,
            "email": "newuser@example.com",
            "organization_id": test_organization_id,
            "role_ids": role_ids,
            "client_access": client_ids,
            "status": "pending",
            "expires_at": datetime.utcnow() + timedelta(days=5)
        }

        accept_data = {
            "full_name": "New User",
            "password": "securepassword123"
        }

        # Mock invitation lookup
        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[invitation])

        # Mock user creation
        created_user = {
            "id": uuid4(),
            "auth_user_id": uuid4(),
            "email": invitation["email"],
            "full_name": accept_data["full_name"],
            "organization_id": test_organization_id
        }

        mock_auth_service.sign_up.return_value = MagicMock(user=MagicMock(id=created_user["auth_user_id"]))

        # Act
        # result = InvitationService.accept_invitation(
        #     mock_supabase,
        #     mock_auth_service,
        #     token,
        #     accept_data
        # )

        # Assert
        # assert result["user"]["email"] == invitation["email"]
        # assert result["invitation_status"] == "accepted"
        # Verify roles were assigned
        # Verify client access was assigned

    def test_reject_invitation(self, mock_supabase):
        """
        Test: User can reject/decline invitation
        Expected: Invitation marked as rejected
        """
        # Arrange
        token = "valid_token_123"
        invitation = {
            "id": uuid4(),
            "token": token,
            "status": "pending"
        }

        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[invitation])

        # Mock update
        mock_supabase.table.return_value.update.return_value.eq.return_value\
            .execute.return_value = MagicMock(
                data=[{**invitation, "status": "rejected"}]
            )

        # Act
        # result = InvitationService.reject_invitation(mock_supabase, token)

        # Assert
        # assert result["status"] == "rejected"

    def test_list_pending_invitations(self, mock_supabase, admin_user, test_organization_id):
        """
        Test: Admin can list all pending invitations for organization
        Expected: Returns list of pending invitations
        """
        # Arrange
        pending_invitations = [
            {
                "id": uuid4(),
                "email": f"user{i}@example.com",
                "status": "pending",
                "organization_id": test_organization_id
            }
            for i in range(3)
        ]

        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=pending_invitations)

        # Act
        # result = InvitationService.list_pending_invitations(
        #     mock_supabase,
        #     current_user=admin_user
        # )

        # Assert
        # assert len(result) == 3
        # assert all(inv["status"] == "pending" for inv in result)

    def test_resend_invitation(self, mock_supabase, admin_user):
        """
        Test: Admin can resend invitation email
        Expected: New token generated, expiry extended, email sent again
        """
        # Arrange
        invitation_id = uuid4()

        # Act
        # with patch("app.services.email_service.send_invitation_email") as mock_email:
        #     mock_email.return_value = {"success": True}
        #
        #     result = InvitationService.resend_invitation(
        #         mock_supabase,
        #         invitation_id,
        #         current_user=admin_user
        #     )

        # Assert
        # assert "token" in result  # New token generated
        # assert result["expires_at"] > datetime.utcnow()  # New expiry
        # mock_email.assert_called_once()

    def test_invitation_token_seven_day_expiration(self, mock_supabase, admin_user):
        """
        Test: Invitation tokens expire after 7 days
        Expected: expires_at is set to 7 days from creation
        """
        # Arrange
        invitation_data = {
            "email": "newuser@example.com",
            "organization_id": uuid4()
        }

        # Act
        # with patch("datetime.datetime") as mock_datetime:
        #     now = datetime.utcnow()
        #     mock_datetime.utcnow.return_value = now
        #
        #     result = InvitationService.create_invitation(
        #         mock_supabase,
        #         invitation_data,
        #         current_user=admin_user
        #     )

        # Assert
        # expected_expiry = now + timedelta(days=7)
        # assert result["expires_at"] == expected_expiry


# ============================================================================
# TEST CLASS 6: Audit & Compliance
# ============================================================================

class TestAuditLogs:
    """Test audit logging for permission and access changes."""

    def test_log_permission_change_before_after_state(self, mock_supabase, admin_user, agent_user):
        """
        Test: Audit log captures before/after state of permission changes
        Expected: Audit log entry created with both states
        """
        # Arrange
        before_state = {"role": "agent", "permissions": ["issues.read"]}
        after_state = {"role": "agent", "permissions": ["issues.read", "issues.update"]}

        audit_entry = {
            "id": uuid4(),
            "action": "permission_change",
            "resource_type": "user",
            "resource_id": agent_user["id"],
            "before_state": before_state,
            "after_state": after_state,
            "changed_by": admin_user["id"],
            "timestamp": datetime.utcnow()
        }

        mock_supabase.table.return_value.insert.return_value.execute.return_value = \
            MagicMock(data=[audit_entry])

        # Act
        # result = AuditService.log_permission_change(
        #     mock_supabase,
        #     resource_id=agent_user["id"],
        #     before=before_state,
        #     after=after_state,
        #     changed_by=admin_user["id"]
        # )

        # Assert
        # assert result["before_state"] == before_state
        # assert result["after_state"] == after_state
        # assert result["action"] == "permission_change"

    def test_audit_log_includes_who_made_change(self, mock_supabase, admin_user):
        """
        Test: Audit log records who made the change
        Expected: changed_by field populated with admin user ID
        """
        # Arrange
        audit_entry = {
            "id": uuid4(),
            "action": "role_assigned",
            "changed_by": admin_user["id"],
            "changed_by_email": admin_user["email"],
            "timestamp": datetime.utcnow()
        }

        mock_supabase.table.return_value.insert.return_value.execute.return_value = \
            MagicMock(data=[audit_entry])

        # Act
        # result = AuditService.log_change(
        #     mock_supabase,
        #     action="role_assigned",
        #     changed_by=admin_user["id"]
        # )

        # Assert
        # assert result["changed_by"] == admin_user["id"]

    def test_audit_log_timestamp_accurate(self, mock_supabase, admin_user):
        """
        Test: Audit log entries have accurate timestamps
        Expected: Timestamp is set to current UTC time
        """
        # Arrange & Act
        # with patch("datetime.datetime") as mock_datetime:
        #     now = datetime.utcnow()
        #     mock_datetime.utcnow.return_value = now
        #
        #     result = AuditService.log_change(
        #         mock_supabase,
        #         action="user_created",
        #         changed_by=admin_user["id"]
        #     )

        # Assert
        # assert result["timestamp"] == now

    def test_query_audit_logs_with_filtering(self, mock_supabase, admin_user):
        """
        Test: Query audit logs with filters (user, action, date range)
        Expected: Returns filtered audit log entries
        """
        # Arrange
        audit_logs = [
            {
                "id": uuid4(),
                "action": "role_assigned",
                "resource_id": uuid4(),
                "changed_by": admin_user["id"],
                "timestamp": datetime.utcnow() - timedelta(hours=i)
            }
            for i in range(10)
        ]

        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .gte.return_value.lte.return_value.order.return_value.execute.return_value = \
            MagicMock(data=audit_logs[:5])

        # Act
        # result = AuditService.query_logs(
        #     mock_supabase,
        #     action="role_assigned",
        #     start_date=datetime.utcnow() - timedelta(days=1),
        #     end_date=datetime.utcnow()
        # )

        # Assert
        # assert len(result) == 5
        # assert all(log["action"] == "role_assigned" for log in result)

    def test_audit_logs_are_immutable(self, mock_supabase):
        """
        Test: Audit logs cannot be modified or deleted
        Expected: Update/delete operations are not allowed
        """
        # This would be enforced at database level with RLS policies
        # and application level by not providing update/delete methods

        # Act & Assert - No update method should exist
        # with pytest.raises(AttributeError):
        #     AuditService.update_log(mock_supabase, log_id=uuid4(), data={})

        # with pytest.raises(AttributeError):
        #     AuditService.delete_log(mock_supabase, log_id=uuid4())

    def test_audit_all_permission_changes(self, mock_supabase, admin_user, agent_user):
        """
        Test: All permission-related changes are audited
        Expected: Audit log entry for role assignment, access changes, etc.
        """
        # Test different audit scenarios
        scenarios = [
            ("role_assigned", {"role_id": uuid4()}),
            ("role_removed", {"role_id": uuid4()}),
            ("client_access_granted", {"client_id": uuid4()}),
            ("client_access_revoked", {"client_id": uuid4()}),
            ("permission_updated", {"permission": "issues.read"})
        ]

        for action, metadata in scenarios:
            # Act
            # result = AuditService.log_change(
            #     mock_supabase,
            #     action=action,
            #     resource_id=agent_user["id"],
            #     metadata=metadata,
            #     changed_by=admin_user["id"]
            # )

            # Assert
            # assert result["action"] == action
            # assert result["metadata"] == metadata
            pass


# ============================================================================
# TEST CLASS 7: Authorization & Access Control
# ============================================================================

class TestAuthorizationRules:
    """Test authorization rules and access control enforcement."""

    def test_only_admins_can_manage_users(self, mock_supabase, agent_user):
        """
        Test: Only admins can create/update/delete users
        Expected: Non-admins get 403 Forbidden
        """
        # Act & Assert - Create
        # with pytest.raises(HTTPException) as exc_info:
        #     UserService.create_user(
        #         mock_supabase,
        #         {"email": "new@example.com"},
        #         current_user=agent_user
        #     )
        # assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN

    def test_only_organization_members_can_view_users(self, mock_supabase, admin_user):
        """
        Test: Users can only view users in their own organization
        Expected: Cross-organization access denied
        """
        # Arrange
        other_org_user_id = uuid4()

        # Mock returns empty (filtered by organization_id)
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[])

        # Act & Assert
        # with pytest.raises(HTTPException) as exc_info:
        #     UserService.get_user_by_id(
        #         mock_supabase,
        #         other_org_user_id,
        #         current_user=admin_user
        #     )
        # assert exc_info.value.status_code == status.HTTP_404_NOT_FOUND

    def test_users_cannot_modify_others_roles(self, mock_supabase, agent_user):
        """
        Test: Users cannot modify other users' roles (even admins in some cases)
        Expected: Only super admin or specific permissions allow this
        """
        # Arrange
        other_user_id = uuid4()

        # Act & Assert
        # with pytest.raises(HTTPException) as exc_info:
        #     RoleService.assign_role_to_user(
        #         mock_supabase,
        #         other_user_id,
        #         role_id=uuid4(),
        #         current_user=agent_user
        #     )
        # assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN

    def test_users_cannot_assign_access_they_dont_have(self, mock_supabase, agent_user):
        """
        Test: Users cannot assign access to resources they don't have access to
        Expected: 403 Forbidden or validation error
        """
        # Arrange
        client_id = uuid4()
        target_user_id = uuid4()

        # Mock: agent_user doesn't have access to this client
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[])

        # Act & Assert
        # with pytest.raises(HTTPException) as exc_info:
        #     UserService.assign_client_access(
        #         mock_supabase,
        #         target_user_id,
        #         client_id,
        #         current_user=agent_user
        #     )
        # assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN

    def test_rls_row_level_security_enforced(self, mock_supabase, admin_user, test_organization_id):
        """
        Test: Row Level Security policies filter by organization_id
        Expected: Queries automatically filtered to user's organization
        """
        # This is tested by ensuring all queries include organization_id filter
        # RLS is enforced at Supabase database level

        # Act
        # UserService.list_users(mock_supabase, current_user=admin_user)

        # Assert - Verify organization_id filter was applied
        # mock_supabase.table.assert_called()
        # Verify .eq('organization_id', admin_user['organization_id']) was called

    def test_organization_isolation(self, mock_supabase, admin_user):
        """
        Test: Organizations are completely isolated from each other
        Expected: Cannot access any data from other organizations
        """
        # Arrange
        other_org_id = uuid4()

        # Try to access user from different org
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=[])  # RLS filters it out

        # Act
        # result = UserService.list_users(
        #     mock_supabase,
        #     current_user=admin_user,
        #     organization_id=other_org_id  # Should be ignored/filtered
        # )

        # Assert
        # assert len(result["users"]) == 0  # No cross-org access


# ============================================================================
# TEST CLASS 8: Permission Matrix
# ============================================================================

class TestPermissionMatrix:
    """Test complete permission matrix for all roles."""

    def test_admin_full_access_to_everything(self, mock_supabase, admin_user):
        """
        Test: ADMIN role has access to all operations
        Expected: All permission checks return True
        """
        # Arrange
        admin_roles = [{"role_name": "ADMIN", "permissions": ["*"]}]
        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=admin_roles)

        # Test various permissions
        permissions_to_test = [
            "users.create",
            "users.update",
            "users.delete",
            "clients.read",
            "clients.update",
            "kb.write",
            "issues.delete",
            "roles.manage"
        ]

        # Act & Assert
        for permission in permissions_to_test:
            # result = PermissionEngine.check_permission(
            #     mock_supabase,
            #     admin_user["id"],
            #     permission
            # )
            # assert result is True, f"Admin should have {permission}"
            pass

    def test_team_lead_limited_user_management(self, mock_supabase, team_lead_user):
        """
        Test: TEAM_LEAD can manage limited set of users
        Expected: Can read/update users, manage issues, but not delete users
        """
        # Arrange
        team_lead_roles = [{
            "role_name": "TEAM_LEAD",
            "permissions": [
                "users.read",
                "users.update_limited",
                "issues.manage",
                "clients.read",
                "clients.update"
            ]
        }]

        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=team_lead_roles)

        # Act & Assert
        # assert PermissionEngine.check_permission(mock_supabase, team_lead_user["id"], "users.read") is True
        # assert PermissionEngine.check_permission(mock_supabase, team_lead_user["id"], "issues.manage") is True
        # assert PermissionEngine.check_permission(mock_supabase, team_lead_user["id"], "users.delete") is False
        # assert PermissionEngine.check_permission(mock_supabase, team_lead_user["id"], "kb.write") is False

    def test_agent_client_and_issue_access(self, mock_supabase, agent_user):
        """
        Test: AGENT can view clients and manage issues, limited KB access
        Expected: Specific permissions granted, others denied
        """
        # Arrange
        agent_roles = [{
            "role_name": "AGENT",
            "permissions": [
                "issues.read",
                "issues.update",
                "clients.read",
                "conversations.manage",
                "kb.read"
            ]
        }]

        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=agent_roles)

        # Act & Assert
        # assert PermissionEngine.check_permission(mock_supabase, agent_user["id"], "clients.read") is True
        # assert PermissionEngine.check_permission(mock_supabase, agent_user["id"], "issues.update") is True
        # assert PermissionEngine.check_permission(mock_supabase, agent_user["id"], "kb.read") is True
        # assert PermissionEngine.check_permission(mock_supabase, agent_user["id"], "kb.write") is False
        # assert PermissionEngine.check_permission(mock_supabase, agent_user["id"], "users.read") is False

    def test_client_only_own_data_access(self, mock_supabase, client_user):
        """
        Test: CLIENT can only view their own data
        Expected: Can read own issues/conversations, cannot access others' data
        """
        # Arrange
        client_roles = [{
            "role_name": "CLIENT",
            "permissions": [
                "issues.read_own",
                "issues.create_own",
                "conversations.read_own",
                "kb.read_assigned"
            ]
        }]

        mock_supabase.table.return_value.select.return_value.eq.return_value\
            .execute.return_value = MagicMock(data=client_roles)

        # Act & Assert
        # assert PermissionEngine.check_permission(mock_supabase, client_user["id"], "issues.read_own") is True
        # assert PermissionEngine.check_permission(mock_supabase, client_user["id"], "issues.create_own") is True
        # assert PermissionEngine.check_permission(mock_supabase, client_user["id"], "issues.read") is False
        # assert PermissionEngine.check_permission(mock_supabase, client_user["id"], "users.read") is False
        # assert PermissionEngine.check_permission(mock_supabase, client_user["id"], "clients.read") is False

    def test_permission_matrix_complete_coverage(self, mock_supabase, system_roles):
        """
        Test: Verify complete permission matrix for all roles
        Expected: All role-permission combinations are correctly defined
        """
        # This is a comprehensive test of the permission matrix
        permission_matrix = {
            "ADMIN": {
                "should_have": ["*"],  # Wildcard
                "should_not_have": []  # Admin has everything
            },
            "TEAM_LEAD": {
                "should_have": [
                    "users.read", "users.update_limited",
                    "issues.manage", "clients.read", "clients.update"
                ],
                "should_not_have": [
                    "users.delete", "users.create", "kb.write"
                ]
            },
            "AGENT": {
                "should_have": [
                    "issues.read", "issues.update",
                    "clients.read", "conversations.manage", "kb.read"
                ],
                "should_not_have": [
                    "users.read", "clients.update", "kb.write"
                ]
            },
            "CLIENT": {
                "should_have": [
                    "issues.read_own", "issues.create_own",
                    "conversations.read_own", "kb.read_assigned"
                ],
                "should_not_have": [
                    "issues.read", "users.read", "clients.read", "kb.write"
                ]
            }
        }

        # Test each role's permissions
        for role in system_roles:
            role_name = role["name"]
            if role_name in permission_matrix:
                expected = permission_matrix[role_name]

                # Verify should_have permissions
                for permission in expected["should_have"]:
                    # assert permission in role["permissions"] or "*" in role["permissions"]
                    pass

                # Verify should_not_have permissions (if not wildcard)
                if "*" not in role["permissions"]:
                    for permission in expected["should_not_have"]:
                        # assert permission not in role["permissions"]
                        pass


# ============================================================================
# INTEGRATION TESTS (Optional - commented for now)
# ============================================================================

# @pytest.mark.integration
# class TestUserManagementIntegration:
#     """Integration tests using FastAPI TestClient (requires actual endpoints)."""
#
#     def test_complete_user_lifecycle(self):
#         """
#         Test complete user lifecycle:
#         1. Create invitation
#         2. Accept invitation
#         3. Assign roles
#         4. Assign access
#         5. Verify permissions
#         6. Deactivate user
#         """
#         pass


# ============================================================================
# NOTES FOR IMPLEMENTATION
# ============================================================================

"""
IMPLEMENTATION CHECKLIST:

Database Tables Needed:
[ ] roles (id, name, display_name, organization_id, is_system, created_at)
[ ] permissions (id, action, resource, description)
[ ] role_permissions (role_id, permission_id)
[ ] user_roles (user_id, role_id, assigned_by, assigned_at)
[ ] user_clients (user_id, client_id, assigned_by, assigned_at)
[ ] user_products (user_id, product_id, assigned_by, assigned_at)
[ ] products (id, name, organization_id, ...)
[ ] knowledge_bases (id, name, type, client_id, product_id, ...)
[ ] user_kb_access (user_id, kb_id, access_level)
[ ] invitations (id, email, token, organization_id, role_ids, expires_at, status)
[ ] audit_logs (id, action, resource_type, resource_id, before_state, after_state, changed_by, timestamp)

Services Needed:
[ ] UserService (CRUD operations)
[ ] RoleService (role management)
[ ] PermissionEngine (permission checking)
[ ] InvitationService (invitation workflow)
[ ] AuditService (audit logging)
[ ] EmailService (send invitation emails)

API Endpoints Needed:
[ ] POST   /api/users - Create user (admin only)
[ ] GET    /api/users - List users (paginated, filtered)
[ ] GET    /api/users/{id} - Get user details
[ ] PATCH  /api/users/{id} - Update user
[ ] DELETE /api/users/{id} - Deactivate user
[ ] GET    /api/users/{id}/roles - Get user roles
[ ] POST   /api/users/{id}/roles - Assign role to user
[ ] DELETE /api/users/{id}/roles/{role_id} - Remove role
[ ] GET    /api/users/{id}/access - Get user access list
[ ] POST   /api/users/{id}/access/clients - Assign client access
[ ] DELETE /api/users/{id}/access/clients/{client_id} - Remove access
[ ] GET    /api/roles - List roles
[ ] POST   /api/roles - Create custom role
[ ] PATCH  /api/roles/{id} - Update role
[ ] DELETE /api/roles/{id} - Delete role
[ ] POST   /api/invitations - Create invitation
[ ] GET    /api/invitations - List pending invitations
[ ] POST   /api/invitations/{token}/accept - Accept invitation
[ ] POST   /api/invitations/{id}/resend - Resend invitation
[ ] GET    /api/audit-logs - Query audit logs

Key Implementation Notes:
1. Use Supabase RLS for organization isolation
2. All permission checks should go through PermissionEngine
3. Audit all permission/access changes automatically
4. Use JWT tokens with proper expiration
5. Email service should be mockable for testing
6. Implement proper pagination for list endpoints
7. Use transaction patterns for multi-step operations (accept invitation)
8. Wildcard (*) permission grants all access
9. System roles cannot be modified or deleted
10. Invitation tokens expire after 7 days
"""
