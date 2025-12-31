# User Management Tests - TDD Guide

This document explains the comprehensive test suite for the User Management feature in the ABBA Support Portal backend.

## Overview

The test file `test_user_management.py` contains **70 tests** organized into **8 test classes** that define the expected behavior for the entire user management system. This follows **Test-Driven Development (TDD)** principles - the tests are written first to define requirements, then implementation follows.

## Test Structure

### 1. TestUserCRUD (15 tests)
Tests basic user CRUD operations:
- Creating users (admin only)
- Reading user details
- Updating user profiles (self and admin)
- Listing users with pagination and filters
- Deactivating users (soft delete)
- Getting user roles and access lists

**Key Requirements:**
- Only admins can create/delete users
- Users can update their own profile but not their role
- Cross-organization access is prevented
- Soft delete pattern (is_active flag)

### 2. TestRoleManagement (11 tests)
Tests role creation and assignment:
- Creating custom roles with permissions
- Assigning/removing roles to/from users
- Listing available roles
- Managing role permissions
- Deleting roles (only if not in use)
- System roles cannot be modified

**Key Requirements:**
- Multi-role support (users can have multiple roles)
- System roles (ADMIN, AGENT, etc.) are immutable
- Custom roles are organization-specific
- Cannot delete roles that are in use

### 3. TestPermissionEngine (10 tests)
Tests permission checking logic:
- Checking specific permissions
- Wildcard permissions (*) for admins
- Client/product/KB access checks
- Permission inheritance (client → KB, product → KB)
- Complex permission evaluation (AND/OR)

**Key Requirements:**
- Wildcard (*) grants all permissions
- Inheritance allows KB access via client/product
- Efficient permission checking
- Support for resource-level permissions

### 4. TestAccessAssignment (8 tests)
Tests access assignment to resources:
- Assigning client access to users
- Assigning product access to users
- Assigning KB access to users
- Bulk access assignment
- Validation before assignment
- Preventing duplicate assignments

**Key Requirements:**
- Users can be assigned to multiple clients/products/KBs
- Access must be explicitly granted
- Validation ensures resources exist
- Idempotent operations (no duplicate errors)

### 5. TestInvitations (9 tests)
Tests user invitation workflow:
- Creating invitations with pre-configured roles/access
- Sending invitation emails (mocked)
- Verifying invitation tokens
- Token expiration (7 days)
- Accepting invitations (creates user account)
- Rejecting invitations
- Listing pending invitations
- Resending invitations

**Key Requirements:**
- Invitations expire after 7 days
- Invitation includes pre-configured roles and access
- Email service is mockable for testing
- Accepting invitation creates fully-configured user

### 6. TestAuditLogs (6 tests)
Tests audit logging:
- Logging permission changes with before/after state
- Recording who made changes
- Accurate timestamps
- Querying logs with filters
- Audit logs are immutable
- All permission changes are logged

**Key Requirements:**
- Complete audit trail for compliance
- Before/after state capture
- Cannot modify or delete audit logs
- Support filtering and querying

### 7. TestAuthorizationRules (6 tests)
Tests authorization enforcement:
- Admin-only operations
- Organization isolation
- Users cannot modify others' roles
- Users cannot grant access they don't have
- Row Level Security (RLS) enforcement

**Key Requirements:**
- Strict authorization checks
- Organization data isolation
- RLS policies at database level
- Principle of least privilege

### 8. TestPermissionMatrix (5 tests)
Tests complete permission matrix for all roles:
- ADMIN: Full access to everything
- TEAM_LEAD: Limited user management
- AGENT: Client and issue access, read-only KB
- CLIENT: Own data only

**Key Requirements:**
- Well-defined permission matrix
- Role-based access control (RBAC)
- Clear permission boundaries
- No privilege escalation

## Running the Tests

### Run all tests:
```bash
cd backend
pytest scripts/tests/test_user_management.py -v
```

### Run specific test class:
```bash
pytest scripts/tests/test_user_management.py::TestUserCRUD -v
pytest scripts/tests/test_user_management.py::TestPermissionEngine -v
```

### Run specific test:
```bash
pytest scripts/tests/test_user_management.py::TestUserCRUD::test_create_user_as_admin_success -v
```

### Run with output (see print statements):
```bash
pytest scripts/tests/test_user_management.py -v -s
```

### Run with coverage:
```bash
pytest scripts/tests/test_user_management.py --cov=app.services --cov=app.routers -v
```

## Test Fixtures

The test file includes comprehensive fixtures for test data:

- **test_organization_id**: Standard organization UUID
- **admin_user**: Admin user with full permissions
- **team_lead_user**: Team lead with limited permissions
- **agent_user**: Support agent
- **client_user**: Client user (customer)
- **mock_supabase**: Mocked Supabase client
- **mock_auth_service**: Mocked authentication service
- **system_roles**: Predefined system roles (ADMIN, TEAM_LEAD, AGENT, CLIENT)
- **sample_permissions**: Sample permission definitions

## Implementation Checklist

When implementing the user management feature, follow this order:

### Phase 1: Database Schema
- [ ] Create `roles` table
- [ ] Create `permissions` table
- [ ] Create `role_permissions` junction table
- [ ] Create `user_roles` junction table
- [ ] Create `user_clients` junction table
- [ ] Create `user_products` junction table
- [ ] Create `user_kb_access` junction table
- [ ] Create `invitations` table
- [ ] Create `audit_logs` table
- [ ] Set up RLS (Row Level Security) policies
- [ ] Seed system roles (ADMIN, TEAM_LEAD, AGENT, CLIENT)

### Phase 2: Core Services
- [ ] Implement `PermissionEngine` service
- [ ] Implement `RoleService` service
- [ ] Implement `UserService` service
- [ ] Implement `AuditService` service
- [ ] Implement `InvitationService` service

### Phase 3: API Endpoints
- [ ] User CRUD endpoints
- [ ] Role management endpoints
- [ ] Access assignment endpoints
- [ ] Invitation endpoints
- [ ] Audit log query endpoints

### Phase 4: Email Integration
- [ ] Set up email service (SendGrid, AWS SES, etc.)
- [ ] Create invitation email templates
- [ ] Implement email sending with retry logic

### Phase 5: Testing & Validation
- [ ] Uncomment test assertions
- [ ] Run all tests and fix failures
- [ ] Add integration tests
- [ ] Test with real Supabase instance
- [ ] Performance testing for permission checks

## Database Schema Reference

### roles
```sql
CREATE TABLE roles (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    display_name VARCHAR(255) NOT NULL,
    organization_id UUID REFERENCES organizations(id),
    is_system BOOLEAN DEFAULT FALSE,
    permissions JSONB DEFAULT '[]',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(name, organization_id)
);
```

### user_roles (junction)
```sql
CREATE TABLE user_roles (
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    role_id UUID REFERENCES roles(id) ON DELETE CASCADE,
    assigned_by UUID REFERENCES users(id),
    assigned_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (user_id, role_id)
);
```

### user_clients (junction)
```sql
CREATE TABLE user_clients (
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    client_id UUID REFERENCES clients(id) ON DELETE CASCADE,
    assigned_by UUID REFERENCES users(id),
    assigned_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (user_id, client_id)
);
```

### invitations
```sql
CREATE TABLE invitations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email VARCHAR(255) NOT NULL,
    token VARCHAR(255) UNIQUE NOT NULL,
    organization_id UUID REFERENCES organizations(id),
    role_ids JSONB DEFAULT '[]',
    client_access JSONB DEFAULT '[]',
    product_access JSONB DEFAULT '[]',
    invited_by UUID REFERENCES users(id),
    status VARCHAR(50) DEFAULT 'pending', -- pending, accepted, rejected, expired
    expires_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    accepted_at TIMESTAMP
);
```

### audit_logs
```sql
CREATE TABLE audit_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    action VARCHAR(255) NOT NULL,
    resource_type VARCHAR(100) NOT NULL,
    resource_id UUID,
    before_state JSONB,
    after_state JSONB,
    changed_by UUID REFERENCES users(id),
    changed_by_email VARCHAR(255),
    metadata JSONB,
    timestamp TIMESTAMP DEFAULT NOW()
);

-- Make audit logs immutable
CREATE POLICY "Audit logs are read-only" ON audit_logs
    FOR UPDATE USING (false);

CREATE POLICY "Audit logs cannot be deleted" ON audit_logs
    FOR DELETE USING (false);
```

## Permission Naming Convention

Permissions follow the format: `{resource}.{action}`

Examples:
- `users.create` - Create new users
- `users.read` - Read user data
- `users.update` - Update user data
- `users.delete` - Delete users
- `clients.read` - Read client data
- `clients.update` - Update client data
- `issues.manage` - Full issue management
- `kb.read` - Read knowledge base
- `kb.write` - Write to knowledge base
- `*` - Wildcard (all permissions)

Special permissions:
- `issues.read_own` - Read only own issues (for clients)
- `users.update_limited` - Update users with restrictions (for team leads)

## Role Hierarchy

```
ADMIN
├── Full access (wildcard *)
└── Can manage all users, roles, and access

TEAM_LEAD
├── users.read, users.update_limited
├── issues.manage
├── clients.read, clients.update
└── Cannot delete users or modify roles

AGENT
├── issues.read, issues.update
├── clients.read
├── conversations.manage
├── kb.read
└── Cannot manage users or modify access

CLIENT
├── issues.read_own, issues.create_own
├── conversations.read_own
├── kb.read_assigned
└── Cannot access other users' data
```

## Security Best Practices

1. **Always use RLS** - Row Level Security at database level
2. **Audit everything** - Log all permission and access changes
3. **Principle of least privilege** - Users get minimum required permissions
4. **Organization isolation** - Complete data separation between organizations
5. **Immutable audit logs** - Cannot be modified or deleted
6. **Secure tokens** - Invitation tokens use cryptographically secure random generation
7. **Time-limited tokens** - Invitations expire after 7 days
8. **Permission inheritance** - Clear and documented inheritance rules

## Common Patterns

### Checking Permissions
```python
# Check single permission
has_permission = PermissionEngine.check_permission(
    supabase, user_id, "users.create"
)

# Check multiple permissions (AND)
has_all = PermissionEngine.check_permissions_all(
    supabase, user_id, ["users.read", "users.update"]
)

# Check multiple permissions (OR)
has_any = PermissionEngine.check_permissions_any(
    supabase, user_id, ["users.read", "clients.read"]
)
```

### Auditing Changes
```python
# Log permission change
AuditService.log_permission_change(
    supabase,
    resource_id=user_id,
    before={"role": "agent"},
    after={"role": "team_lead"},
    changed_by=admin_id
)
```

### Creating Invitations
```python
# Create invitation with pre-configured access
invitation = InvitationService.create_invitation(
    supabase,
    {
        "email": "newuser@example.com",
        "organization_id": org_id,
        "role_ids": [agent_role_id],
        "client_access": [client_id_1, client_id_2]
    },
    current_user=admin_user
)
```

## Troubleshooting

### Tests fail with "Module not found"
- Make sure you're running from the `backend/` directory
- Check that all service modules are created in `app/services/`

### Mock assertions fail
- Uncomment the assertion lines in tests
- Check that mock setup matches actual implementation

### RLS policy errors
- Ensure organization_id is included in all queries
- Verify RLS policies are enabled in Supabase
- Check that service role key is used for backend operations

## Next Steps

1. **Implement database migrations** - Create all required tables
2. **Build core services** - Start with PermissionEngine and RoleService
3. **Create API endpoints** - Follow FastAPI patterns from existing routers
4. **Uncomment test assertions** - Enable actual test validation
5. **Run tests iteratively** - Fix one test class at a time
6. **Add integration tests** - Test with real database
7. **Deploy and monitor** - Use audit logs for monitoring

## Questions?

Refer to:
- Main backend CLAUDE.md for project structure
- Existing routers for API patterns
- Existing tests for testing patterns
- PRD for business requirements
