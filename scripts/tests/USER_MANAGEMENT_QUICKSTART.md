# User Management Tests - Quick Start Guide

## Files Created

This TDD package includes the following files:

### 1. Test Suite
**File**: `/backend/scripts/tests/test_user_management.py` (1,400+ lines)

Comprehensive test suite with **70 tests** organized into 8 test classes:
- TestUserCRUD (15 tests)
- TestRoleManagement (11 tests)
- TestPermissionEngine (10 tests)
- TestAccessAssignment (8 tests)
- TestInvitations (9 tests)
- TestAuditLogs (6 tests)
- TestAuthorizationRules (6 tests)
- TestPermissionMatrix (5 tests)

### 2. Documentation
**File**: `/backend/scripts/tests/USER_MANAGEMENT_TESTS_README.md`

Complete documentation including:
- Test structure and organization
- Running instructions
- Implementation checklist
- Database schema reference
- Security best practices
- Common patterns and examples

### 3. Database Schema
**File**: `/backend/scripts/tests/user_management_schema.sql`

Complete PostgreSQL schema including:
- All required tables (roles, permissions, junctions, etc.)
- RLS policies for security
- Indexes for performance
- Helper functions
- Audit triggers
- System role seeds

### 4. Pytest Configuration
**File**: `/backend/pytest.ini`

Pytest configuration with:
- Test discovery settings
- Async test support
- Test markers
- Output formatting

## Quick Commands

### Verify Installation
```bash
cd backend
python -m pytest scripts/tests/test_user_management.py --collect-only
```

**Expected output**: `collected 70 items`

### Run All Tests (will pass/skip until implementation)
```bash
pytest scripts/tests/test_user_management.py -v
```

### Run Specific Test Class
```bash
# User CRUD tests
pytest scripts/tests/test_user_management.py::TestUserCRUD -v

# Permission engine tests
pytest scripts/tests/test_user_management.py::TestPermissionEngine -v

# Invitation tests
pytest scripts/tests/test_user_management.py::TestInvitations -v
```

### Run With Coverage (after implementation)
```bash
pytest scripts/tests/test_user_management.py --cov=app.services --cov=app.routers --cov-report=html
```

## Implementation Order

### Phase 1: Database (1-2 days)
1. Review and customize `user_management_schema.sql`
2. Apply schema to Supabase database
3. Verify tables and RLS policies
4. Seed system roles

### Phase 2: Core Services (3-5 days)
1. **PermissionEngine** (`app/services/permission_engine.py`)
   - Implement `check_permission()`
   - Implement `check_client_access()`
   - Implement permission inheritance logic

2. **RoleService** (`app/services/role_service.py`)
   - Implement role CRUD operations
   - Implement role assignment/removal

3. **UserService** (`app/services/user_service.py`)
   - Implement user CRUD operations
   - Integrate with PermissionEngine

4. **AuditService** (`app/services/audit_service.py`)
   - Implement audit logging
   - Implement query methods

5. **InvitationService** (`app/services/invitation_service.py`)
   - Implement invitation creation
   - Implement token verification
   - Implement acceptance workflow

### Phase 3: API Endpoints (2-3 days)
1. Create `app/routers/users.py`
2. Create `app/routers/roles.py`
3. Create `app/routers/invitations.py`
4. Add audit log query endpoints

### Phase 4: Testing (2-3 days)
1. Uncomment test assertions
2. Fix failing tests iteratively
3. Add integration tests
4. Test with real Supabase

## Test Status Tracking

Use pytest markers to track implementation progress:

```bash
# Mark completed tests
pytest -m "not slow" scripts/tests/test_user_management.py

# Mark integration tests (need real DB)
pytest -m integration scripts/tests/test_user_management.py
```

## Common Issues & Solutions

### Issue: Import errors
**Solution**: Ensure you're running from `backend/` directory
```bash
cd /path/to/backend
pytest scripts/tests/test_user_management.py
```

### Issue: Mock assertions commented out
**Solution**: This is intentional for TDD. Uncomment as you implement:
```python
# Before implementation:
# assert result["email"] == new_user_data["email"]

# After implementation:
assert result["email"] == new_user_data["email"]  # Uncommented!
```

### Issue: Supabase connection errors
**Solution**: Tests use mocks by default. For integration tests:
```python
# Use mock (default)
mock_supabase = ...

# Use real Supabase (integration tests)
from app.utils.supabase import get_supabase
real_supabase = get_supabase()
```

## Implementation Checklist

Copy this to your project management tool:

### Database
- [ ] Review schema SQL
- [ ] Customize for your needs
- [ ] Apply to Supabase
- [ ] Verify RLS policies
- [ ] Seed system roles
- [ ] Test helper functions

### Services
- [ ] PermissionEngine service
- [ ] RoleService service
- [ ] UserService service
- [ ] AuditService service
- [ ] InvitationService service
- [ ] EmailService integration

### API Endpoints
- [ ] User CRUD endpoints
- [ ] Role management endpoints
- [ ] Access assignment endpoints
- [ ] Invitation endpoints
- [ ] Audit log endpoints

### Testing
- [ ] Uncomment test assertions
- [ ] Fix TestUserCRUD
- [ ] Fix TestRoleManagement
- [ ] Fix TestPermissionEngine
- [ ] Fix TestAccessAssignment
- [ ] Fix TestInvitations
- [ ] Fix TestAuditLogs
- [ ] Fix TestAuthorizationRules
- [ ] Fix TestPermissionMatrix
- [ ] Add integration tests
- [ ] Achieve 80%+ code coverage

### Documentation
- [ ] API documentation (Swagger)
- [ ] User guide for admin features
- [ ] Migration guide
- [ ] Security audit

## Next Steps

1. **Review all files** - Read through the test suite and understand requirements
2. **Customize schema** - Adjust database schema for your specific needs
3. **Apply migrations** - Create and apply Supabase migrations
4. **Start coding** - Begin with PermissionEngine (most fundamental)
5. **Test iteratively** - Uncomment and fix one test at a time
6. **Document as you go** - Update API docs and user guides

## Questions & Support

- Review `USER_MANAGEMENT_TESTS_README.md` for detailed documentation
- Check existing backend code for patterns (auth.py, supabase.py)
- Reference PRD for business requirements
- Tests themselves are the best documentation!

## Success Metrics

You'll know you're done when:
- All 70 tests pass
- Code coverage > 80%
- All API endpoints documented
- RLS policies verified
- Audit logs working
- Invitation emails sending
- Frontend integration complete

---

**Remember**: These tests define the requirements. If a test doesn't match your needs, update the test first, then implement. That's the TDD way!
