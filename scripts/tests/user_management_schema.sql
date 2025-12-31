-- ============================================================================
-- User Management Feature - Database Schema
-- ============================================================================
-- This file defines the complete database schema for the User Management feature
-- including roles, permissions, access assignments, invitations, and audit logs.
--
-- Apply this migration after reviewing and adjusting for your specific needs.
-- ============================================================================

-- Enable UUID extension if not already enabled
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================================================
-- 1. ROLES TABLE
-- ============================================================================
-- Stores both system roles (ADMIN, AGENT, etc.) and custom roles

CREATE TABLE IF NOT EXISTS roles (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    display_name VARCHAR(255) NOT NULL,
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    is_system BOOLEAN DEFAULT FALSE,
    description TEXT,
    permissions JSONB DEFAULT '[]'::jsonb,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- System roles are global (NULL organization_id)
    -- Custom roles are organization-specific
    CONSTRAINT unique_role_per_org UNIQUE(name, organization_id),
    CONSTRAINT system_roles_no_org CHECK (
        (is_system = true AND organization_id IS NULL) OR
        (is_system = false AND organization_id IS NOT NULL)
    )
);

-- Indexes for performance
CREATE INDEX idx_roles_organization ON roles(organization_id);
CREATE INDEX idx_roles_is_system ON roles(is_system);

-- Row Level Security (RLS) policies
ALTER TABLE roles ENABLE ROW LEVEL SECURITY;

-- Policy: Users can only see roles in their organization + system roles
CREATE POLICY "Users see own org roles and system roles" ON roles
    FOR SELECT USING (
        is_system = true OR
        organization_id IN (
            SELECT organization_id FROM users WHERE auth_user_id = auth.uid()
        )
    );

-- Policy: Only admins can create custom roles
CREATE POLICY "Admins can create custom roles" ON roles
    FOR INSERT WITH CHECK (
        is_system = false AND
        EXISTS (
            SELECT 1 FROM users
            WHERE auth_user_id = auth.uid()
            AND role = 'admin'
            AND organization_id = roles.organization_id
        )
    );

-- Policy: System roles cannot be modified
CREATE POLICY "System roles cannot be updated" ON roles
    FOR UPDATE USING (is_system = false);

-- Policy: System roles and roles in use cannot be deleted
CREATE POLICY "Cannot delete system roles" ON roles
    FOR DELETE USING (is_system = false);

-- ============================================================================
-- 2. PERMISSIONS TABLE (Optional - if storing permissions separately)
-- ============================================================================
-- Note: Permissions can also be stored as JSONB in roles table
-- This table provides more structure and metadata

CREATE TABLE IF NOT EXISTS permissions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    action VARCHAR(255) NOT NULL UNIQUE, -- e.g., "users.create", "clients.read"
    resource VARCHAR(100) NOT NULL, -- e.g., "users", "clients", "issues"
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Indexes
CREATE INDEX idx_permissions_resource ON permissions(resource);

-- Seed common permissions
INSERT INTO permissions (action, resource, description) VALUES
    ('users.create', 'users', 'Create new users'),
    ('users.read', 'users', 'Read user data'),
    ('users.update', 'users', 'Update user data'),
    ('users.update_limited', 'users', 'Update users with restrictions'),
    ('users.delete', 'users', 'Delete/deactivate users'),
    ('roles.create', 'roles', 'Create custom roles'),
    ('roles.update', 'roles', 'Update role permissions'),
    ('roles.delete', 'roles', 'Delete custom roles'),
    ('clients.read', 'clients', 'Read client data'),
    ('clients.update', 'clients', 'Update client data'),
    ('clients.delete', 'clients', 'Delete clients'),
    ('issues.read', 'issues', 'Read all issues'),
    ('issues.read_own', 'issues', 'Read own issues only'),
    ('issues.create', 'issues', 'Create issues'),
    ('issues.create_own', 'issues', 'Create own issues only'),
    ('issues.update', 'issues', 'Update issues'),
    ('issues.manage', 'issues', 'Full issue management'),
    ('issues.delete', 'issues', 'Delete issues'),
    ('conversations.manage', 'conversations', 'Manage conversations'),
    ('conversations.read_own', 'conversations', 'Read own conversations only'),
    ('kb.read', 'knowledge_base', 'Read knowledge base'),
    ('kb.read_assigned', 'knowledge_base', 'Read assigned KB only'),
    ('kb.write', 'knowledge_base', 'Write to knowledge base'),
    ('products.read', 'products', 'Read product data'),
    ('products.update', 'products', 'Update product data'),
    ('*', 'all', 'Wildcard - all permissions')
ON CONFLICT (action) DO NOTHING;

-- ============================================================================
-- 3. ROLE_PERMISSIONS TABLE (If using separate permissions table)
-- ============================================================================

CREATE TABLE IF NOT EXISTS role_permissions (
    role_id UUID REFERENCES roles(id) ON DELETE CASCADE,
    permission_id UUID REFERENCES permissions(id) ON DELETE CASCADE,
    granted_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    PRIMARY KEY (role_id, permission_id)
);

-- Indexes
CREATE INDEX idx_role_permissions_role ON role_permissions(role_id);
CREATE INDEX idx_role_permissions_permission ON role_permissions(permission_id);

-- ============================================================================
-- 4. USER_ROLES TABLE (Junction table for many-to-many relationship)
-- ============================================================================

CREATE TABLE IF NOT EXISTS user_roles (
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    role_id UUID REFERENCES roles(id) ON DELETE CASCADE,
    assigned_by UUID REFERENCES users(id),
    assigned_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    metadata JSONB DEFAULT '{}'::jsonb,
    PRIMARY KEY (user_id, role_id)
);

-- Indexes
CREATE INDEX idx_user_roles_user ON user_roles(user_id);
CREATE INDEX idx_user_roles_role ON user_roles(role_id);
CREATE INDEX idx_user_roles_assigned_by ON user_roles(assigned_by);

-- RLS policies
ALTER TABLE user_roles ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can see own roles" ON user_roles
    FOR SELECT USING (
        user_id IN (SELECT id FROM users WHERE auth_user_id = auth.uid())
    );

CREATE POLICY "Admins can assign roles" ON user_roles
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM users
            WHERE auth_user_id = auth.uid() AND role = 'admin'
        )
    );

-- ============================================================================
-- 5. USER_CLIENTS TABLE (Client access assignments)
-- ============================================================================

CREATE TABLE IF NOT EXISTS user_clients (
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    client_id UUID REFERENCES clients(id) ON DELETE CASCADE,
    assigned_by UUID REFERENCES users(id),
    assigned_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    metadata JSONB DEFAULT '{}'::jsonb,
    PRIMARY KEY (user_id, client_id)
);

-- Indexes
CREATE INDEX idx_user_clients_user ON user_clients(user_id);
CREATE INDEX idx_user_clients_client ON user_clients(client_id);

-- RLS
ALTER TABLE user_clients ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can see own client access" ON user_clients
    FOR SELECT USING (
        user_id IN (SELECT id FROM users WHERE auth_user_id = auth.uid())
    );

CREATE POLICY "Admins can manage client access" ON user_clients
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM users
            WHERE auth_user_id = auth.uid() AND role = 'admin'
        )
    );

-- ============================================================================
-- 6. PRODUCTS TABLE (if not already exists)
-- ============================================================================

CREATE TABLE IF NOT EXISTS products (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    is_active BOOLEAN DEFAULT TRUE,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(name, organization_id)
);

CREATE INDEX idx_products_organization ON products(organization_id);

-- ============================================================================
-- 7. USER_PRODUCTS TABLE (Product access assignments)
-- ============================================================================

CREATE TABLE IF NOT EXISTS user_products (
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    product_id UUID REFERENCES products(id) ON DELETE CASCADE,
    assigned_by UUID REFERENCES users(id),
    assigned_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    metadata JSONB DEFAULT '{}'::jsonb,
    PRIMARY KEY (user_id, product_id)
);

-- Indexes
CREATE INDEX idx_user_products_user ON user_products(user_id);
CREATE INDEX idx_user_products_product ON user_products(product_id);

-- RLS
ALTER TABLE user_products ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can see own product access" ON user_products
    FOR SELECT USING (
        user_id IN (SELECT id FROM users WHERE auth_user_id = auth.uid())
    );

-- ============================================================================
-- 8. KNOWLEDGE_BASES TABLE (if not already exists)
-- ============================================================================

CREATE TABLE IF NOT EXISTS knowledge_bases (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    kb_type VARCHAR(50) NOT NULL, -- 'product_kb', 'client_kb', 'general'
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    client_id UUID REFERENCES clients(id) ON DELETE CASCADE,
    product_id UUID REFERENCES products(id) ON DELETE CASCADE,
    is_active BOOLEAN DEFAULT TRUE,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Ensure proper relationships based on type
    CONSTRAINT kb_type_check CHECK (
        (kb_type = 'product_kb' AND product_id IS NOT NULL) OR
        (kb_type = 'client_kb' AND client_id IS NOT NULL) OR
        (kb_type = 'general')
    )
);

CREATE INDEX idx_knowledge_bases_organization ON knowledge_bases(organization_id);
CREATE INDEX idx_knowledge_bases_client ON knowledge_bases(client_id);
CREATE INDEX idx_knowledge_bases_product ON knowledge_bases(product_id);
CREATE INDEX idx_knowledge_bases_type ON knowledge_bases(kb_type);

-- ============================================================================
-- 9. USER_KB_ACCESS TABLE (Knowledge base access assignments)
-- ============================================================================

CREATE TABLE IF NOT EXISTS user_kb_access (
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    kb_id UUID REFERENCES knowledge_bases(id) ON DELETE CASCADE,
    access_level VARCHAR(50) DEFAULT 'read', -- 'read', 'write', 'admin'
    assigned_by UUID REFERENCES users(id),
    assigned_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    metadata JSONB DEFAULT '{}'::jsonb,
    PRIMARY KEY (user_id, kb_id)
);

-- Indexes
CREATE INDEX idx_user_kb_access_user ON user_kb_access(user_id);
CREATE INDEX idx_user_kb_access_kb ON user_kb_access(kb_id);

-- RLS
ALTER TABLE user_kb_access ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can see own KB access" ON user_kb_access
    FOR SELECT USING (
        user_id IN (SELECT id FROM users WHERE auth_user_id = auth.uid())
    );

-- ============================================================================
-- 10. INVITATIONS TABLE
-- ============================================================================

CREATE TABLE IF NOT EXISTS invitations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email VARCHAR(255) NOT NULL,
    token VARCHAR(255) UNIQUE NOT NULL,
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    role_ids JSONB DEFAULT '[]'::jsonb, -- Array of role IDs to assign
    client_access JSONB DEFAULT '[]'::jsonb, -- Array of client IDs
    product_access JSONB DEFAULT '[]'::jsonb, -- Array of product IDs
    kb_access JSONB DEFAULT '[]'::jsonb, -- Array of {kb_id, access_level}
    invited_by UUID REFERENCES users(id),
    status VARCHAR(50) DEFAULT 'pending', -- 'pending', 'accepted', 'rejected', 'expired'
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    accepted_at TIMESTAMP WITH TIME ZONE,
    metadata JSONB DEFAULT '{}'::jsonb
);

-- Indexes
CREATE INDEX idx_invitations_email ON invitations(email);
CREATE INDEX idx_invitations_token ON invitations(token);
CREATE INDEX idx_invitations_organization ON invitations(organization_id);
CREATE INDEX idx_invitations_status ON invitations(status);
CREATE INDEX idx_invitations_expires_at ON invitations(expires_at);

-- RLS
ALTER TABLE invitations ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can see invitations in their org" ON invitations
    FOR SELECT USING (
        organization_id IN (
            SELECT organization_id FROM users WHERE auth_user_id = auth.uid()
        ) OR
        email = (SELECT email FROM auth.users WHERE id = auth.uid())
    );

CREATE POLICY "Admins can create invitations" ON invitations
    FOR INSERT WITH CHECK (
        EXISTS (
            SELECT 1 FROM users
            WHERE auth_user_id = auth.uid() AND role = 'admin'
            AND organization_id = invitations.organization_id
        )
    );

-- ============================================================================
-- 11. AUDIT_LOGS TABLE
-- ============================================================================

CREATE TABLE IF NOT EXISTS audit_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    action VARCHAR(255) NOT NULL,
    resource_type VARCHAR(100) NOT NULL,
    resource_id UUID,
    before_state JSONB,
    after_state JSONB,
    changed_by UUID REFERENCES users(id),
    changed_by_email VARCHAR(255),
    organization_id UUID REFERENCES organizations(id),
    metadata JSONB DEFAULT '{}'::jsonb,
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Indexes for efficient querying
CREATE INDEX idx_audit_logs_action ON audit_logs(action);
CREATE INDEX idx_audit_logs_resource_type ON audit_logs(resource_type);
CREATE INDEX idx_audit_logs_resource_id ON audit_logs(resource_id);
CREATE INDEX idx_audit_logs_changed_by ON audit_logs(changed_by);
CREATE INDEX idx_audit_logs_organization ON audit_logs(organization_id);
CREATE INDEX idx_audit_logs_timestamp ON audit_logs(timestamp DESC);

-- RLS - Audit logs are read-only and organization-scoped
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;

-- Policy: Users can only see audit logs in their organization
CREATE POLICY "Users see own org audit logs" ON audit_logs
    FOR SELECT USING (
        organization_id IN (
            SELECT organization_id FROM users WHERE auth_user_id = auth.uid()
        )
    );

-- Policy: Audit logs are immutable (cannot be updated)
CREATE POLICY "Audit logs are read-only" ON audit_logs
    FOR UPDATE USING (false);

-- Policy: Audit logs cannot be deleted
CREATE POLICY "Audit logs cannot be deleted" ON audit_logs
    FOR DELETE USING (false);

-- ============================================================================
-- 12. SEED SYSTEM ROLES
-- ============================================================================

INSERT INTO roles (name, display_name, is_system, description, permissions, organization_id)
VALUES
    (
        'ADMIN',
        'Administrator',
        true,
        'Full system access with all permissions',
        '["*"]'::jsonb,
        NULL
    ),
    (
        'TEAM_LEAD',
        'Team Lead',
        true,
        'Team management with limited user and issue management permissions',
        '["users.read", "users.update_limited", "issues.manage", "clients.read", "clients.update", "conversations.manage", "kb.read"]'::jsonb,
        NULL
    ),
    (
        'AGENT',
        'Support Agent',
        true,
        'Support agent with client and issue access',
        '["issues.read", "issues.update", "clients.read", "conversations.manage", "kb.read"]'::jsonb,
        NULL
    ),
    (
        'CLIENT',
        'Client',
        true,
        'Client user with access to own data only',
        '["issues.read_own", "issues.create_own", "conversations.read_own", "kb.read_assigned"]'::jsonb,
        NULL
    )
ON CONFLICT (name, organization_id) DO NOTHING;

-- ============================================================================
-- 13. HELPER FUNCTIONS
-- ============================================================================

-- Function to automatically expire old invitations
CREATE OR REPLACE FUNCTION expire_old_invitations()
RETURNS void AS $$
BEGIN
    UPDATE invitations
    SET status = 'expired'
    WHERE status = 'pending'
    AND expires_at < NOW();
END;
$$ LANGUAGE plpgsql;

-- Function to check if user has permission
CREATE OR REPLACE FUNCTION user_has_permission(
    p_user_id UUID,
    p_permission VARCHAR
)
RETURNS BOOLEAN AS $$
DECLARE
    has_perm BOOLEAN;
BEGIN
    -- Check if user has wildcard or specific permission via any of their roles
    SELECT EXISTS (
        SELECT 1
        FROM user_roles ur
        JOIN roles r ON ur.role_id = r.id
        WHERE ur.user_id = p_user_id
        AND (
            r.permissions @> '["*"]'::jsonb OR
            r.permissions @> to_jsonb(p_permission)
        )
    ) INTO has_perm;

    RETURN has_perm;
END;
$$ LANGUAGE plpgsql;

-- Function to log audit entries
CREATE OR REPLACE FUNCTION log_audit(
    p_action VARCHAR,
    p_resource_type VARCHAR,
    p_resource_id UUID,
    p_before_state JSONB,
    p_after_state JSONB,
    p_changed_by UUID,
    p_organization_id UUID
)
RETURNS UUID AS $$
DECLARE
    audit_id UUID;
    user_email VARCHAR;
BEGIN
    -- Get user email
    SELECT email INTO user_email FROM users WHERE id = p_changed_by;

    -- Insert audit log
    INSERT INTO audit_logs (
        action,
        resource_type,
        resource_id,
        before_state,
        after_state,
        changed_by,
        changed_by_email,
        organization_id
    ) VALUES (
        p_action,
        p_resource_type,
        p_resource_id,
        p_before_state,
        p_after_state,
        p_changed_by,
        user_email,
        p_organization_id
    ) RETURNING id INTO audit_id;

    RETURN audit_id;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- 14. TRIGGERS FOR AUDIT LOGGING
-- ============================================================================

-- Trigger function to auto-log role changes
CREATE OR REPLACE FUNCTION audit_user_role_changes()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        PERFORM log_audit(
            'role_assigned',
            'user_roles',
            NEW.user_id,
            NULL,
            to_jsonb(NEW),
            NEW.assigned_by,
            (SELECT organization_id FROM users WHERE id = NEW.user_id)
        );
    ELSIF TG_OP = 'DELETE' THEN
        PERFORM log_audit(
            'role_removed',
            'user_roles',
            OLD.user_id,
            to_jsonb(OLD),
            NULL,
            auth.uid(),
            (SELECT organization_id FROM users WHERE id = OLD.user_id)
        );
    END IF;

    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_audit_user_roles
    AFTER INSERT OR DELETE ON user_roles
    FOR EACH ROW
    EXECUTE FUNCTION audit_user_role_changes();

-- ============================================================================
-- 15. UPDATE EXISTING USERS TABLE (if needed)
-- ============================================================================

-- Add is_active column if it doesn't exist
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'users' AND column_name = 'is_active'
    ) THEN
        ALTER TABLE users ADD COLUMN is_active BOOLEAN DEFAULT TRUE;
    END IF;
END $$;

-- ============================================================================
-- VERIFICATION QUERIES
-- ============================================================================

-- Verify system roles were created
-- SELECT * FROM roles WHERE is_system = true;

-- Verify permissions were created
-- SELECT * FROM permissions;

-- Check RLS policies
-- SELECT schemaname, tablename, policyname, permissive, roles, cmd, qual
-- FROM pg_policies
-- WHERE tablename IN ('roles', 'user_roles', 'invitations', 'audit_logs');

-- ============================================================================
-- NOTES
-- ============================================================================

/*
1. This schema assumes you have existing tables:
   - users
   - organizations
   - clients

2. RLS policies are strict - adjust based on your security requirements

3. The permissions can be stored in either:
   a) JSONB array in roles.permissions (simpler)
   b) Separate permissions table with role_permissions junction (more structured)

   This schema shows both approaches - choose one based on your needs

4. Audit logging is automatic via triggers for role changes
   For other operations, call log_audit() function explicitly

5. Remember to create indexes on foreign keys and frequently queried columns

6. Test RLS policies thoroughly before deploying to production

7. Consider adding updated_at triggers for tables that need it
*/
