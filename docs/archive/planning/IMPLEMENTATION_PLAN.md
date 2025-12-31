# ABBA Support Portal - Complete Implementation Plan
## Solo Developer | Conservative Stack | Production-Ready

**Version**: 1.0 - Conservative Approach
**Updated**: 2025-12-28
**Timeline**: 12 weeks to production
**Developer**: 1 solo developer with AI assistance

---

## Executive Summary

This plan uses **proven, stable technologies** that a solo developer can manage:

- ✅ **Nuxt 3**: Single codebase for frontend + backend
- ✅ **Supabase**: All-in-one backend (DB + Auth + Realtime + Storage)
- ✅ **Cloudflare R2**: Zero-egress media storage
- ✅ **Anthropic SDK**: Direct Claude API (no abstraction layer)
- ✅ **Custom MCPs**: Modular data access for AI
- ✅ **Supabase pgvector**: Vector search (migrate to Pinecone if needed)

**Philosophy**: Start simple, ship fast, scale when necessary.

---

## Tech Stack (Final Decision)

### Core Framework
| Component | Technology | Why | Risk Level |
|-----------|-----------|-----|------------|
| **Full-Stack Framework** | **Nuxt 3** | One codebase, SSR, API routes, file-based routing | ⭐ Low |
| **Language** | **TypeScript** | Type safety everywhere | ⭐ Low |
| **UI Components** | **Vue 3 + shadcn-vue** (already set) | Modern, composable | ⭐ Low |
| **Styling** | **Tailwind CSS v4** (already set) | Utility-first | ⭐ Low |

### Backend Services (All Managed)
| Component | Technology | Cost (MVP) | Cost (100K users) | Risk |
|-----------|-----------|------------|------------------|------|
| **Database** | **Supabase PostgreSQL** | $25/mo | $599/mo | ⭐ Low |
| **Auth** | **Supabase Auth** | Included | Included | ⭐ Low |
| **Realtime** | **Supabase Realtime** | Included | Included | ⭐ Low |
| **Vector DB** | **Supabase pgvector** | Included | Included | ⭐ Low |
| **Media Storage** | **Cloudflare R2** | $15/TB | $500/30TB | ⭐ Low |
| **AI Provider** | **Anthropic Claude** | ~$50/mo | ~$1,500/mo | ⭐ Low |
| **Hosting** | **Vercel** | Free | $20/mo | ⭐ Low |

**Total Services**: 4 (Supabase, R2, Anthropic, Vercel)
**Total Monthly Cost**:
- MVP: ~$90/mo
- 10K users: ~$200/mo
- 100K users: ~$2,600/mo

### AI Architecture
| Component | Technology | Why | Alternative |
|-----------|-----------|-----|-------------|
| **AI Framework** | **Anthropic SDK (direct)** | Simple, no abstraction bugs | Vercel AI SDK (later) |
| **MCP Servers** | **Custom TypeScript** | Full control, modular | - |
| **Vector Search** | **Supabase pgvector** | Included, good for <1M vectors | Pinecone (if needed) |
| **Embeddings** | **OpenAI text-embedding-3-small** | Cheap ($0.02/1M tokens) | - |

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    NUXT 3 APPLICATION                           │
│                  (Single Full-Stack App)                        │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │                 FRONTEND (Vue 3 SPA)                     │ │
│  │                                                          │ │
│  │  Agent Dashboard        Client Portal      Partner View │ │
│  │  ├─ Client List         ├─ Chat UI         ├─ Readonly │ │
│  │  ├─ Conversation        ├─ Issue List      │   Client  │ │
│  │  ├─ Client Details      ├─ AI Chat         │   List    │ │
│  │  ├─ Issue Manager       └─ History         └─ Issue    │ │
│  │  └─ FAQ Editor                                 Viewer   │ │
│  └──────────────────────────────────────────────────────────┘ │
│                             │                                  │
│  ┌──────────────────────────▼──────────────────────────────┐ │
│  │           API ROUTES (/server/api/*)                    │ │
│  │                                                          │ │
│  │  /api/messages          /api/ai/chat      /api/issues   │ │
│  │  /api/clients           /api/upload       /api/faqs     │ │
│  │                                                          │ │
│  │  • REST endpoints for CRUD                              │ │
│  │  • AI chat with MCP integration                         │ │
│  │  • File upload to R2                                    │ │
│  └──────────────────────────────────────────────────────────┘ │
└─────────────────────────┬───────────────────────────────────────┘
                          │
          ┌───────────────┼────────────────────────┐
          │               │                        │
  ┌───────▼──────┐ ┌─────▼──────┐      ┌─────────▼────────┐
  │   Supabase   │ │Cloudflare  │      │  Anthropic API   │
  │              │ │    R2      │      │                  │
  │ PostgreSQL   │ │            │      │ Claude 3.5       │
  │ + pgvector   │ │  Images    │      │ Sonnet           │
  │              │ │  Videos    │      │                  │
  │ Auth         │ │  Files     │      │ + MCPs           │
  │ Realtime     │ └────────────┘      │   ├─ Product KB  │
  │ Storage      │                     │   ├─ Client KB   │
  │              │                     │   └─ DB Tools    │
  │ RLS Policies │                     └──────────────────┘
  └──────────────┘
```

**Key Principle**: Everything in one Nuxt app until you have real scaling needs.

---

## Database Schema (Complete)

```sql
-- ============================================================
-- ORGANIZATIONS & USERS
-- ============================================================

create table organizations (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  slug text unique not null,
  settings jsonb default '{}'::jsonb,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

create table users (
  id uuid references auth.users primary key,
  organization_id uuid references organizations,
  role text not null check (role in ('agent', 'client', 'partner')),
  email text unique not null,
  full_name text,
  avatar_url text,
  metadata jsonb default '{}'::jsonb,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

-- Trigger to create user profile on signup
create function handle_new_user()
returns trigger as $$
begin
  insert into public.users (id, email)
  values (new.id, new.email);
  return new;
end;
$$ language plpgsql security definer;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function handle_new_user();

-- ============================================================
-- CLIENTS & CONVERSATIONS
-- ============================================================

create table clients (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid references organizations not null,
  name text not null,
  email text,
  phone text,
  company text,
  metadata jsonb default '{}'::jsonb,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

create table conversations (
  id uuid primary key default gen_random_uuid(),
  client_id uuid references clients not null,
  organization_id uuid references organizations not null,
  status text default 'active' check (status in ('active', 'archived', 'closed')),
  assigned_agent_id uuid references users,
  last_message_at timestamptz,
  metadata jsonb default '{}'::jsonb,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

-- ============================================================
-- MESSAGES
-- ============================================================

create table messages (
  id uuid primary key default gen_random_uuid(),
  conversation_id uuid references conversations not null,
  user_id uuid references users,
  role text not null check (role in ('user', 'agent', 'ai', 'system')),
  content text,
  content_type text default 'text' check (content_type in ('text', 'image', 'video', 'file')),
  attachments jsonb default '[]'::jsonb,
  metadata jsonb default '{}'::jsonb,
  read_at timestamptz,
  created_at timestamptz default now()
);

-- Index for fast message retrieval
create index messages_conversation_created_idx
  on messages(conversation_id, created_at desc);

-- ============================================================
-- ISSUES (SUPPORT TICKETS)
-- ============================================================

create table issues (
  id uuid primary key default gen_random_uuid(),
  client_id uuid references clients not null,
  conversation_id uuid references conversations,
  organization_id uuid references organizations not null,
  title text not null,
  description text,
  status text default 'open' check (status in ('open', 'in_progress', 'resolved', 'closed')),
  priority text default 'medium' check (priority in ('low', 'medium', 'high', 'urgent')),
  assigned_to uuid references users,
  resolved_at timestamptz,
  metadata jsonb default '{}'::jsonb,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

create index issues_client_status_idx
  on issues(client_id, status);

-- ============================================================
-- FAQs (PER-CLIENT KNOWLEDGE BASE)
-- ============================================================

create table faqs (
  id uuid primary key default gen_random_uuid(),
  client_id uuid references clients,
  organization_id uuid references organizations not null,
  question text not null,
  answer text not null,
  category text,
  is_global boolean default false, -- true = product FAQ, false = client-specific
  metadata jsonb default '{}'::jsonb,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

create index faqs_client_idx on faqs(client_id) where client_id is not null;
create index faqs_global_idx on faqs(is_global) where is_global = true;

-- ============================================================
-- VECTOR EMBEDDINGS (PGVECTOR)
-- ============================================================

-- Enable pgvector extension
create extension if not exists vector;

create table embeddings (
  id uuid primary key default gen_random_uuid(),
  content text not null,
  embedding vector(1536), -- OpenAI text-embedding-3-small dimension
  metadata jsonb default '{}'::jsonb,
  -- Metadata fields:
  -- {
  --   "type": "product_doc" | "chat_history" | "faq",
  --   "client_id": "uuid" (if type = chat_history),
  --   "source": "filename or URL",
  --   "chunk_index": 0
  -- }
  created_at timestamptz default now()
);

-- HNSW index for fast vector similarity search
create index embeddings_embedding_idx
  on embeddings using hnsw (embedding vector_cosine_ops);

-- Metadata index for filtering
create index embeddings_metadata_idx
  on embeddings using gin (metadata);

-- ============================================================
-- VECTOR SEARCH FUNCTIONS
-- ============================================================

-- Search product documentation
create or replace function match_product_docs(
  query_embedding vector(1536),
  match_threshold float default 0.78,
  match_count int default 5
)
returns table (
  id uuid,
  content text,
  metadata jsonb,
  similarity float
)
language sql stable
as $$
  select
    e.id,
    e.content,
    e.metadata,
    1 - (e.embedding <=> query_embedding) as similarity
  from embeddings e
  where
    e.metadata->>'type' = 'product_doc'
    and 1 - (e.embedding <=> query_embedding) > match_threshold
  order by similarity desc
  limit match_count;
$$;

-- Search client-specific chat history
create or replace function match_client_history(
  query_embedding vector(1536),
  client_id_filter uuid,
  match_threshold float default 0.75,
  match_count int default 5
)
returns table (
  id uuid,
  content text,
  metadata jsonb,
  similarity float
)
language sql stable
as $$
  select
    e.id,
    e.content,
    e.metadata,
    1 - (e.embedding <=> query_embedding) as similarity
  from embeddings e
  where
    e.metadata->>'type' = 'chat_history'
    and (e.metadata->>'client_id')::uuid = client_id_filter
    and 1 - (e.embedding <=> query_embedding) > match_threshold
  order by similarity desc
  limit match_count;
$$;

-- ============================================================
-- ROW LEVEL SECURITY (RLS)
-- ============================================================

-- Enable RLS on all tables
alter table organizations enable row level security;
alter table users enable row level security;
alter table clients enable row level security;
alter table conversations enable row level security;
alter table messages enable row level security;
alter table issues enable row level security;
alter table faqs enable row level security;
alter table embeddings enable row level security;

-- Helper function to get current user's role
create or replace function get_user_role()
returns text as $$
  select role from users where id = auth.uid();
$$ language sql stable security definer;

-- Helper function to get current user's org
create or replace function get_user_org()
returns uuid as $$
  select organization_id from users where id = auth.uid();
$$ language sql stable security definer;

-- ============================================================
-- RLS POLICIES: CLIENTS
-- ============================================================

-- Agents can see all clients in their org
create policy "Agents can view org clients"
  on clients for select
  using (
    organization_id = get_user_org()
    and get_user_role() = 'agent'
  );

-- Partners can see all clients in their org (read-only)
create policy "Partners can view org clients"
  on clients for select
  using (
    organization_id = get_user_org()
    and get_user_role() = 'partner'
  );

-- Clients can only see their own record
create policy "Clients can view self"
  on clients for select
  using (
    id = (select client_id from users where id = auth.uid())
    and get_user_role() = 'client'
  );

-- Only agents can create/update clients
create policy "Agents can manage clients"
  on clients for all
  using (
    organization_id = get_user_org()
    and get_user_role() = 'agent'
  );

-- ============================================================
-- RLS POLICIES: MESSAGES
-- ============================================================

-- Agents can see all messages in their org
create policy "Agents can view org messages"
  on messages for select
  using (
    exists (
      select 1 from conversations c
      where c.id = messages.conversation_id
      and c.organization_id = get_user_org()
    )
    and get_user_role() = 'agent'
  );

-- Partners can see all messages in their org (read-only)
create policy "Partners can view org messages"
  on messages for select
  using (
    exists (
      select 1 from conversations c
      where c.id = messages.conversation_id
      and c.organization_id = get_user_org()
    )
    and get_user_role() = 'partner'
  );

-- Clients can see messages in their conversations
create policy "Clients can view own messages"
  on messages for select
  using (
    exists (
      select 1 from conversations c
      join clients cl on c.client_id = cl.id
      join users u on u.id = auth.uid()
      where c.id = messages.conversation_id
      and cl.id = u.client_id
    )
    and get_user_role() = 'client'
  );

-- Agents and clients can insert messages
create policy "Users can insert messages"
  on messages for insert
  with check (
    get_user_role() in ('agent', 'client')
  );

-- Similar policies for issues, faqs, etc...
-- (Add remaining RLS policies following same pattern)

-- ============================================================
-- UPDATED_AT TRIGGERS
-- ============================================================

create or replace function update_updated_at()
returns trigger as $$
begin
  new.updated_at = now();
  return new;
end;
$$ language plpgsql;

create trigger update_organizations_updated_at
  before update on organizations
  for each row execute function update_updated_at();

create trigger update_users_updated_at
  before update on users
  for each row execute function update_updated_at();

create trigger update_clients_updated_at
  before update on clients
  for each row execute function update_updated_at();

create trigger update_conversations_updated_at
  before update on conversations
  for each row execute function update_updated_at();

create trigger update_issues_updated_at
  before update on issues
  for each row execute function update_updated_at();

create trigger update_faqs_updated_at
  before update on faqs
  for each row execute function update_updated_at();
```

---

## Project Structure

```
abba_support_portal/
├── nuxt-app/                          # Main Nuxt 3 application
│   ├── .env                           # Environment variables
│   ├── nuxt.config.ts                 # Nuxt configuration
│   ├── package.json
│   │
│   ├── pages/                         # Frontend routes (auto-routing)
│   │   ├── index.vue                  # Landing page
│   │   ├── login.vue                  # Login page
│   │   │
│   │   ├── agent/                     # Agent dashboard
│   │   │   ├── index.vue             # Client list
│   │   │   ├── clients/
│   │   │   │   └── [id].vue          # Client details + conversation
│   │   │   └── issues/
│   │   │       └── index.vue         # All issues
│   │   │
│   │   ├── client/                    # Client portal
│   │   │   ├── index.vue             # Chat interface
│   │   │   ├── issues.vue            # My issues
│   │   │   └── history.vue           # Chat history
│   │   │
│   │   └── partner/                   # Partner view (read-only)
│   │       ├── clients.vue           # Client list
│   │       └── [clientId]/
│   │           └── index.vue         # Client conversations
│   │
│   ├── components/                    # Vue components
│   │   ├── ui/                       # shadcn-vue components (already set)
│   │   ├── chat/
│   │   │   ├── MessageList.vue
│   │   │   ├── MessageInput.vue
│   │   │   ├── AIToggle.vue
│   │   │   └── TypingIndicator.vue
│   │   ├── client/
│   │   │   ├── ClientCard.vue
│   │   │   ├── ClientProfile.vue
│   │   │   └── ClientList.vue
│   │   └── issue/
│   │       ├── IssueCard.vue
│   │       ├── IssueForm.vue
│   │       └── IssueStatus.vue
│   │
│   ├── composables/                   # Vue composables
│   │   ├── useSupabase.ts            # Supabase client
│   │   ├── useAuth.ts                # Authentication
│   │   ├── useRealtime.ts            # Realtime subscriptions
│   │   ├── useMessages.ts            # Message operations
│   │   ├── useAI.ts                  # AI chat interface
│   │   └── useUpload.ts              # File uploads
│   │
│   ├── server/                        # Backend code
│   │   ├── api/                      # API endpoints
│   │   │   ├── auth/
│   │   │   │   ├── login.post.ts
│   │   │   │   └── logout.post.ts
│   │   │   │
│   │   │   ├── clients/
│   │   │   │   ├── index.get.ts     # List clients
│   │   │   │   ├── index.post.ts    # Create client
│   │   │   │   └── [id].get.ts      # Get client details
│   │   │   │
│   │   │   ├── conversations/
│   │   │   │   ├── [id]/
│   │   │   │   │   ├── messages.get.ts
│   │   │   │   │   └── messages.post.ts
│   │   │   │
│   │   │   ├── messages/
│   │   │   │   └── index.post.ts    # Send message
│   │   │   │
│   │   │   ├── issues/
│   │   │   │   ├── index.get.ts
│   │   │   │   ├── index.post.ts
│   │   │   │   └── [id].patch.ts
│   │   │   │
│   │   │   ├── faqs/
│   │   │   │   ├── index.get.ts
│   │   │   │   └── index.post.ts
│   │   │   │
│   │   │   ├── ai/
│   │   │   │   └── chat.post.ts     # AI chat endpoint with MCPs
│   │   │   │
│   │   │   └── upload/
│   │   │       └── index.post.ts    # File upload to R2
│   │   │
│   │   ├── utils/                    # Server utilities
│   │   │   ├── supabase.ts          # Supabase admin client
│   │   │   ├── r2.ts                # Cloudflare R2 client
│   │   │   ├── mcp-clients.ts       # MCP client initialization
│   │   │   └── auth.ts              # Auth middleware
│   │   │
│   │   └── mcp/                     # MCP server handlers
│   │       ├── product-kb.ts        # Product knowledge base MCP
│   │       ├── client-kb.ts         # Client-specific KB MCP
│   │       └── db-tools.ts          # Database read-only tools MCP
│   │
│   └── types/                        # TypeScript types
│       ├── database.ts               # Generated from Supabase
│       ├── models.ts                 # App models
│       └── mcp.ts                    # MCP types
│
├── supabase/                         # Supabase migrations
│   ├── migrations/
│   │   ├── 001_initial_schema.sql
│   │   ├── 002_enable_pgvector.sql
│   │   ├── 003_rls_policies.sql
│   │   └── 004_vector_functions.sql
│   └── config.toml
│
└── docs/
    ├── IMPLEMENTATION_PLAN.md        # This file
    ├── SOLO_DEV_ARCHITECTURE.md      # Architecture overview
    └── API_DOCUMENTATION.md          # API reference
```

---

## Implementation Phases

### **Phase 1: Foundation (Weeks 1-2)**

#### Week 1: Setup & Authentication

**Goals**:
- Project scaffolding
- Database setup
- Basic authentication

**Tasks**:
- [ ] Initialize Nuxt 3 project with TypeScript
- [ ] Install dependencies (Supabase, Tailwind, shadcn-vue)
- [ ] Create Supabase project
- [ ] Run database migrations (schema)
- [ ] Set up Supabase Auth (email/password)
- [ ] Create login/signup pages
- [ ] Build user profile creation flow
- [ ] Add role selection (agent/client/partner)

**Code Example** - Supabase composable:
```typescript
// composables/useSupabase.ts
import { createClient } from '@supabase/supabase-js'
import type { Database } from '~/types/database'

export const useSupabase = () => {
  const config = useRuntimeConfig()

  const supabase = createClient<Database>(
    config.public.supabaseUrl,
    config.public.supabaseAnonKey
  )

  return supabase
}

export const useSupabaseServer = () => {
  const config = useRuntimeConfig()

  // Server-side client with service role key
  const supabase = createClient<Database>(
    config.supabaseUrl,
    config.supabaseServiceKey
  )

  return supabase
}
```

**Deliverable**: Users can sign up, log in, select role

---

#### Week 2: Core Data Models & Basic UI

**Goals**:
- Create organizations, clients, conversations
- Build basic UI components

**Tasks**:
- [ ] Implement organization creation (first user = admin)
- [ ] Build client management (CRUD)
- [ ] Create conversation structure
- [ ] Design client list component
- [ ] Build conversation view layout
- [ ] Add basic message display
- [ ] Set up route guards (auth middleware)

**Code Example** - Client list API:
```typescript
// server/api/clients/index.get.ts
import { serverSupabaseClient } from '#supabase/server'

export default defineEventHandler(async (event) => {
  const supabase = await serverSupabaseClient(event)

  // Get current user
  const { data: { user } } = await supabase.auth.getUser()
  if (!user) throw createError({ statusCode: 401 })

  // Get user's role and org
  const { data: userProfile } = await supabase
    .from('users')
    .select('role, organization_id')
    .eq('id', user.id)
    .single()

  if (!userProfile) throw createError({ statusCode: 403 })

  // Query clients (RLS automatically filters by org/role)
  const { data: clients, error } = await supabase
    .from('clients')
    .select(`
      id,
      name,
      email,
      company,
      created_at,
      conversations (
        id,
        last_message_at,
        status
      )
    `)
    .order('created_at', { ascending: false })

  if (error) throw createError({ statusCode: 500, message: error.message })

  return clients
})
```

**Deliverable**: Agents can create clients, see client list

---

### **Phase 2: Real-time Chat (Weeks 3-4)**

#### Week 3: Message System

**Goals**:
- Real-time messaging
- Message persistence
- Typing indicators

**Tasks**:
- [ ] Build message input component
- [ ] Create message sending API
- [ ] Implement message display component
- [ ] Add Supabase Realtime subscriptions
- [ ] Build typing indicator
- [ ] Add read receipts
- [ ] Handle message loading states

**Code Example** - Realtime messages:
```typescript
// composables/useMessages.ts
export const useMessages = (conversationId: string) => {
  const supabase = useSupabase()
  const messages = ref<Message[]>([])
  const isLoading = ref(true)

  // Load initial messages
  const loadMessages = async () => {
    const { data, error } = await supabase
      .from('messages')
      .select('*')
      .eq('conversation_id', conversationId)
      .order('created_at', { ascending: true })

    if (data) messages.value = data
    isLoading.value = false
  }

  // Subscribe to new messages
  const channel = supabase
    .channel(`conversation:${conversationId}`)
    .on(
      'postgres_changes',
      {
        event: 'INSERT',
        schema: 'public',
        table: 'messages',
        filter: `conversation_id=eq.${conversationId}`
      },
      (payload) => {
        messages.value.push(payload.new as Message)
      }
    )
    .subscribe()

  // Send message
  const sendMessage = async (content: string) => {
    const { data, error } = await supabase
      .from('messages')
      .insert({
        conversation_id: conversationId,
        content,
        role: 'user'
      })
      .select()
      .single()

    if (error) throw error
    return data
  }

  // Cleanup on unmount
  onUnmounted(() => {
    channel.unsubscribe()
  })

  loadMessages()

  return {
    messages,
    isLoading,
    sendMessage
  }
}
```

**Deliverable**: Real-time chat between agents and clients

---

#### Week 4: Media Upload & File Handling

**Goals**:
- Upload images/videos to Cloudflare R2
- Display media in chat
- Handle file attachments

**Tasks**:
- [ ] Set up Cloudflare R2 bucket
- [ ] Create upload API endpoint
- [ ] Build file upload component (drag-drop)
- [ ] Add image preview in messages
- [ ] Implement video player
- [ ] Add file type validation
- [ ] Generate signed URLs for private media

**Code Example** - R2 Upload:
```typescript
// server/api/upload/index.post.ts
import { S3Client, PutObjectCommand } from '@aws-sdk/client-s3'
import { getSignedUrl } from '@aws-sdk/s3-request-presigner'

const r2 = new S3Client({
  region: 'auto',
  endpoint: `https://${process.env.R2_ACCOUNT_ID}.r2.cloudflarestorage.com`,
  credentials: {
    accessKeyId: process.env.R2_ACCESS_KEY_ID!,
    secretAccessKey: process.env.R2_SECRET_ACCESS_KEY!
  }
})

export default defineEventHandler(async (event) => {
  const form = await readMultipartFormData(event)
  if (!form) throw createError({ statusCode: 400 })

  const file = form.find(f => f.name === 'file')
  if (!file) throw createError({ statusCode: 400 })

  // Generate unique filename
  const ext = file.filename?.split('.').pop()
  const filename = `${Date.now()}-${crypto.randomUUID()}.${ext}`
  const key = `uploads/${filename}`

  // Upload to R2
  await r2.send(new PutObjectCommand({
    Bucket: process.env.R2_BUCKET_NAME,
    Key: key,
    Body: file.data,
    ContentType: file.type
  }))

  // Generate public URL
  const url = `https://your-r2-domain.com/${key}`

  return { url, filename, contentType: file.type }
})
```

**Deliverable**: Users can send images/videos in chat

---

### **Phase 3: AI Integration (Weeks 5-8)**

#### Week 5: Vector Database & Embeddings

**Goals**:
- Set up pgvector
- Create embedding pipeline
- Index product docs

**Tasks**:
- [ ] Enable pgvector extension in Supabase
- [ ] Create embeddings table and indexes
- [ ] Build document ingestion script
- [ ] Create embedding generation utility (OpenAI API)
- [ ] Index sample product documentation
- [ ] Test vector similarity search
- [ ] Build admin UI for uploading docs

**Code Example** - Generate embeddings:
```typescript
// server/utils/embeddings.ts
export async function generateEmbedding(text: string): Promise<number[]> {
  const response = await fetch('https://api.openai.com/v1/embeddings', {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${process.env.OPENAI_API_KEY}`,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      input: text,
      model: 'text-embedding-3-small'
    })
  })

  const data = await response.json()
  return data.data[0].embedding
}

export async function indexDocument(
  content: string,
  metadata: {
    type: 'product_doc' | 'chat_history' | 'faq'
    client_id?: string
    source?: string
  }
) {
  const supabase = useSupabaseServer()
  const embedding = await generateEmbedding(content)

  const { data, error } = await supabase
    .from('embeddings')
    .insert({
      content,
      embedding,
      metadata
    })
    .select()
    .single()

  if (error) throw error
  return data
}
```

**Deliverable**: Product docs indexed and searchable

---

#### Week 6-7: MCP Servers

**Goals**:
- Build custom MCP servers
- Integrate with Anthropic SDK
- Test tool calling

**Tasks**:
- [ ] Create Product KB MCP server
- [ ] Create Client KB MCP server
- [ ] Create DB Tools MCP server
- [ ] Write MCP client initialization logic
- [ ] Test each MCP independently
- [ ] Integrate MCPs with Claude API
- [ ] Add error handling and retries

**Code Example** - Product KB MCP (inline):
```typescript
// server/mcp/product-kb.ts
import type { Tool } from '@anthropic-ai/sdk/resources/index.mjs'

export const productKBTools: Tool[] = [
  {
    name: 'search_product_docs',
    description: 'Search the product documentation knowledge base using semantic search. Returns relevant documentation snippets.',
    input_schema: {
      type: 'object',
      properties: {
        query: {
          type: 'string',
          description: 'The search query'
        },
        limit: {
          type: 'number',
          description: 'Number of results to return (default: 5)',
          default: 5
        }
      },
      required: ['query']
    }
  }
]

export async function handleProductKBTool(
  toolName: string,
  toolInput: any
) {
  if (toolName === 'search_product_docs') {
    const supabase = useSupabaseServer()
    const embedding = await generateEmbedding(toolInput.query)

    const { data, error } = await supabase.rpc('match_product_docs', {
      query_embedding: embedding,
      match_count: toolInput.limit || 5
    })

    if (error) throw error

    return {
      type: 'tool_result',
      tool_use_id: toolInput.id,
      content: JSON.stringify(data, null, 2)
    }
  }

  throw new Error(`Unknown tool: ${toolName}`)
}
```

**Code Example** - Client KB MCP:
```typescript
// server/mcp/client-kb.ts
export const clientKBTools: Tool[] = [
  {
    name: 'search_client_history',
    description: 'Search this specific client\'s chat history to find previous conversations on similar topics.',
    input_schema: {
      type: 'object',
      properties: {
        client_id: {
          type: 'string',
          description: 'The client ID to search history for'
        },
        query: {
          type: 'string',
          description: 'The search query'
        },
        limit: {
          type: 'number',
          description: 'Number of results (default: 3)',
          default: 3
        }
      },
      required: ['client_id', 'query']
    }
  }
]

export async function handleClientKBTool(
  toolName: string,
  toolInput: any
) {
  if (toolName === 'search_client_history') {
    const supabase = useSupabaseServer()
    const embedding = await generateEmbedding(toolInput.query)

    const { data, error } = await supabase.rpc('match_client_history', {
      query_embedding: embedding,
      client_id_filter: toolInput.client_id,
      match_count: toolInput.limit || 3
    })

    if (error) throw error

    return {
      type: 'tool_result',
      tool_use_id: toolInput.id,
      content: JSON.stringify(data, null, 2)
    }
  }

  throw new Error(`Unknown tool: ${toolName}`)
}
```

**Code Example** - DB Tools MCP:
```typescript
// server/mcp/db-tools.ts
export const dbTools: Tool[] = [
  {
    name: 'get_client_issues',
    description: 'Get all support issues for a specific client. Shows status, priority, and description.',
    input_schema: {
      type: 'object',
      properties: {
        client_id: {
          type: 'string',
          description: 'The client ID'
        },
        status: {
          type: 'string',
          enum: ['open', 'in_progress', 'resolved', 'closed', 'all'],
          description: 'Filter by status (default: all)',
          default: 'all'
        }
      },
      required: ['client_id']
    }
  }
]

export async function handleDBTool(
  toolName: string,
  toolInput: any
) {
  if (toolName === 'get_client_issues') {
    const supabase = useSupabaseServer()

    let query = supabase
      .from('issues')
      .select('id, title, description, status, priority, created_at')
      .eq('client_id', toolInput.client_id)

    if (toolInput.status !== 'all') {
      query = query.eq('status', toolInput.status)
    }

    const { data, error } = await query.order('created_at', { ascending: false })

    if (error) throw error

    return {
      type: 'tool_result',
      tool_use_id: toolInput.id,
      content: JSON.stringify(data, null, 2)
    }
  }

  throw new Error(`Unknown tool: ${toolName}`)
}
```

**Deliverable**: Working MCP servers for all data sources

---

#### Week 8: AI Chat Interface

**Goals**:
- Connect AI to frontend
- Streaming responses
- Role-based AI access

**Tasks**:
- [ ] Build AI chat API endpoint
- [ ] Integrate all MCP tools
- [ ] Add role-based tool filtering
- [ ] Implement streaming responses
- [ ] Build AI toggle UI component
- [ ] Add "AI is thinking" indicator
- [ ] Test with real conversations

**Code Example** - Complete AI chat endpoint:
```typescript
// server/api/ai/chat.post.ts
import Anthropic from '@anthropic-ai/sdk'
import { productKBTools, handleProductKBTool } from '~/server/mcp/product-kb'
import { clientKBTools, handleClientKBTool } from '~/server/mcp/client-kb'
import { dbTools, handleDBTool } from '~/server/mcp/db-tools'

const anthropic = new Anthropic({
  apiKey: process.env.ANTHROPIC_API_KEY
})

export default defineEventHandler(async (event) => {
  const { messages, clientId } = await readBody(event)

  // Get authenticated user
  const supabase = await serverSupabaseClient(event)
  const { data: { user } } = await supabase.auth.getUser()
  if (!user) throw createError({ statusCode: 401 })

  // Get user role
  const { data: userProfile } = await supabase
    .from('users')
    .select('role, organization_id')
    .eq('id', user.id)
    .single()

  // Combine tools based on role
  const allTools = [
    ...productKBTools,
    ...clientKBTools,
    ...(userProfile.role === 'agent' ? dbTools : [])
  ]

  // System prompt based on role
  const systemPrompt = userProfile.role === 'agent'
    ? `You are a helpful customer support AI assistant helping a support agent.

Current client ID: ${clientId}

You have access to:
1. Product documentation - search using search_product_docs
2. This client's chat history - search using search_client_history
3. Live database access - get client issues using get_client_issues

When answering:
- First check if this client asked similar questions before
- Then search product documentation
- Get live issue data if needed
- Cite your sources
- Be concise and helpful`
    : `You are a helpful AI assistant for customer support.

You have access to:
1. Product documentation
2. Your previous chat history

I'll help you find answers quickly!`

  // Call Claude with streaming
  const stream = await anthropic.messages.stream({
    model: 'claude-sonnet-4-5-20250929',
    max_tokens: 4096,
    system: systemPrompt,
    messages: messages,
    tools: allTools
  })

  // Handle tool calls
  stream.on('message', async (message) => {
    if (message.stop_reason === 'tool_use') {
      const toolUses = message.content.filter(c => c.type === 'tool_use')

      for (const toolUse of toolUses) {
        let toolResult

        // Route to correct MCP handler
        if (productKBTools.some(t => t.name === toolUse.name)) {
          toolResult = await handleProductKBTool(toolUse.name, toolUse)
        } else if (clientKBTools.some(t => t.name === toolUse.name)) {
          toolResult = await handleClientKBTool(toolUse.name, toolUse)
        } else if (dbTools.some(t => t.name === toolUse.name)) {
          toolResult = await handleDBTool(toolUse.name, toolUse)
        }

        // Continue conversation with tool result
        // (Anthropic SDK handles this automatically in streaming mode)
      }
    }
  })

  // Return stream as response
  setResponseHeaders(event, {
    'Content-Type': 'text/event-stream',
    'Cache-Control': 'no-cache',
    'Connection': 'keep-alive'
  })

  return sendStream(event, stream.toReadableStream())
})
```

**Client-side usage**:
```vue
<script setup lang="ts">
const { messages, input, isLoading, sendMessage } = useAI()

async function handleSubmit() {
  await sendMessage(input.value)
  input.value = ''
}
</script>

<template>
  <div class="chat-container">
    <div v-for="msg in messages" :key="msg.id" class="message">
      <div :class="msg.role">{{ msg.content }}</div>
    </div>

    <form @submit.prevent="handleSubmit">
      <input v-model="input" :disabled="isLoading" />
      <button type="submit" :disabled="isLoading">
        {{ isLoading ? 'AI is thinking...' : 'Send' }}
      </button>
    </form>
  </div>
</template>
```

**Deliverable**: Working AI chat with knowledge base access

---

### **Phase 4: Features & Polish (Weeks 9-10)**

#### Week 9: Issue Management & FAQs

**Goals**:
- Issue CRUD operations
- FAQ management
- Client details page

**Tasks**:
- [ ] Build issue creation form
- [ ] Add issue list view
- [ ] Implement issue status updates
- [ ] Create FAQ editor (agents only)
- [ ] Build client details sidebar
- [ ] Add client metadata display
- [ ] Implement issue assignment to agents

**Code Example** - Create issue API:
```typescript
// server/api/issues/index.post.ts
export default defineEventHandler(async (event) => {
  const supabase = await serverSupabaseClient(event)
  const { title, description, client_id, priority } = await readBody(event)

  // Verify user is agent
  const { data: { user } } = await supabase.auth.getUser()
  const { data: userProfile } = await supabase
    .from('users')
    .select('role, organization_id')
    .eq('id', user.id)
    .single()

  if (userProfile.role !== 'agent') {
    throw createError({ statusCode: 403, message: 'Only agents can create issues' })
  }

  // Create issue
  const { data, error } = await supabase
    .from('issues')
    .insert({
      title,
      description,
      client_id,
      priority,
      status: 'open',
      organization_id: userProfile.organization_id,
      assigned_to: user.id
    })
    .select()
    .single()

  if (error) throw createError({ statusCode: 500, message: error.message })

  return data
})
```

**Deliverable**: Full issue management system

---

#### Week 10: Partner Access & Search

**Goals**:
- Partner read-only views
- Search functionality
- Message search

**Tasks**:
- [ ] Build partner dashboard
- [ ] Add read-only enforcement (UI level)
- [ ] Implement client search
- [ ] Add conversation search
- [ ] Build message full-text search
- [ ] Add filters (date, status, etc.)

**Code Example** - Search API:
```typescript
// server/api/search/messages.get.ts
export default defineEventHandler(async (event) => {
  const query = getQuery(event)
  const supabase = await serverSupabaseClient(event)

  const { data, error } = await supabase
    .from('messages')
    .select(`
      *,
      conversation:conversations (
        id,
        client:clients (
          name
        )
      )
    `)
    .textSearch('content', query.q as string)
    .limit(20)

  if (error) throw createError({ statusCode: 500, message: error.message })

  return data
})
```

**Deliverable**: Partner portal + search functionality

---

### **Phase 5: Testing & Deployment (Weeks 11-12)**

#### Week 11: Testing & Bug Fixes

**Goals**:
- Unit tests
- E2E tests
- Bug fixes

**Tasks**:
- [ ] Write Vitest unit tests for utils
- [ ] Add Playwright E2E tests for critical flows
- [ ] Test RLS policies thoroughly
- [ ] Load test API endpoints
- [ ] Fix bugs found in testing
- [ ] Optimize slow queries
- [ ] Add database indexes where needed

**Example test**:
```typescript
// tests/api/messages.test.ts
import { describe, it, expect } from 'vitest'

describe('/api/messages', () => {
  it('should create message with auth', async () => {
    const response = await $fetch('/api/messages', {
      method: 'POST',
      body: {
        conversation_id: 'test-id',
        content: 'Test message'
      },
      headers: {
        Authorization: `Bearer ${testToken}`
      }
    })

    expect(response).toHaveProperty('id')
  })

  it('should reject without auth', async () => {
    await expect(
      $fetch('/api/messages', {
        method: 'POST',
        body: { content: 'Test' }
      })
    ).rejects.toThrow()
  })
})
```

**Deliverable**: Tested, bug-free application

---

#### Week 12: Production Deployment

**Goals**:
- Deploy to production
- Set up monitoring
- Performance optimization

**Tasks**:
- [ ] Deploy Nuxt app to Vercel
- [ ] Configure environment variables
- [ ] Set up custom domain
- [ ] Enable Vercel Analytics
- [ ] Add Sentry error tracking
- [ ] Configure Supabase production instance
- [ ] Set up automated backups
- [ ] Create runbook for incidents
- [ ] Load test with realistic traffic
- [ ] Optimize bundle size

**Deployment**:
```bash
# Vercel deployment
vercel --prod

# Environment variables (set in Vercel dashboard)
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_ANON_KEY=eyJ...
SUPABASE_SERVICE_KEY=eyJ...
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
R2_ACCOUNT_ID=xxx
R2_ACCESS_KEY_ID=xxx
R2_SECRET_ACCESS_KEY=xxx
R2_BUCKET_NAME=abba-media
```

**Deliverable**: Live production application!

---

## Migration Paths (When You Outgrow This)

### Trigger Point 1: Vector Search Performance

**When**: Search latency > 200ms consistently, or > 1M vectors

**Migrate to**: Pinecone or Qdrant Cloud

**Effort**: 4-8 hours

```typescript
// Migration script
import { Pinecone } from '@pinecone-database/pinecone'

const pinecone = new Pinecone({ apiKey: process.env.PINECONE_API_KEY })
const index = pinecone.index('knowledge-base')

// Migrate embeddings from Supabase to Pinecone
const { data: embeddings } = await supabase.from('embeddings').select('*')

for (const embed of embeddings) {
  await index.namespace(embed.metadata.type).upsert([{
    id: embed.id,
    values: embed.embedding,
    metadata: embed.metadata
  }])
}
```

---

### Trigger Point 2: Need Complex AI Workflows

**When**: Simple tool calling isn't enough, need multi-step planning

**Migrate to**: LangGraph

**Effort**: 1-2 weeks

```typescript
// Example LangGraph workflow
import { StateGraph } from '@langchain/langgraph'

const workflow = new StateGraph({
  channels: { messages: [], context: {} }
})

workflow.addNode('classify', classifyQuery)
workflow.addNode('search_product', searchProductDocs)
workflow.addNode('search_history', searchClientHistory)
workflow.addNode('generate', generateResponse)

workflow.addConditionalEdges('classify', routeQuery)
workflow.addEdge('search_product', 'generate')
workflow.addEdge('search_history', 'generate')

const app = workflow.compile()
```

---

### Trigger Point 3: Scaling Beyond 100K Users

**When**: Database struggling, API slow, Supabase hitting limits

**Migrate to**: Dedicated infrastructure

**Changes**:
- Move to dedicated PostgreSQL (AWS RDS, Google Cloud SQL)
- Add Redis for caching
- Separate API servers from frontend
- Use message queue (Kafka) for async processing
- Self-host vector database

**Effort**: 4-6 weeks with a small team

---

## Cost Projections (Updated)

### MVP (0-1,000 users)
| Service | Cost | Notes |
|---------|------|-------|
| Supabase Free | $0 | 500MB DB, 1GB storage, 2GB bandwidth |
| Vercel Hobby | $0 | Free tier |
| Cloudflare R2 Free | $0 | 10GB storage |
| Anthropic API | ~$50/mo | ~500 AI chats/day |
| OpenAI Embeddings | ~$5/mo | Indexing docs |
| **Total** | **~$55/mo** | |

### Growth (10,000 users)
| Service | Cost | Notes |
|---------|------|-------|
| Supabase Pro | $25/mo | 8GB DB, 100GB storage |
| Vercel Pro | $20/mo | Better performance |
| Cloudflare R2 | $15/mo | 1TB storage, unlimited egress |
| Anthropic API | $300/mo | ~5K AI chats/day |
| OpenAI Embeddings | $10/mo | More indexing |
| Sentry | $26/mo | Error tracking |
| **Total** | **~$400/mo** | **$0.04/user** |

### Scale (100,000 users)
| Service | Cost | Notes |
|---------|------|-------|
| Supabase Team | $599/mo | Better support, higher limits |
| Vercel Pro | $20/mo | Still sufficient |
| Cloudflare R2 | $500/mo | 30TB storage |
| Anthropic API | $10,000/mo | ~50K AI chats/day |
| OpenAI Embeddings | $100/mo | Continuous indexing |
| Sentry Business | $89/mo | Higher limits |
| **Total** | **~$11,300/mo** | **$0.11/user** |

**Revenue needed to be profitable**:
- At $0.11/user cost → Charge $1-5/user/mo = **9-45x profit margin**
- 100K users × $5/mo = **$500K/mo revenue** vs $11K cost = **44x margin**

---

## Success Metrics

### Phase 1-2 (Weeks 1-4)
- ✅ 100% uptime on auth
- ✅ < 100ms message latency
- ✅ Real-time updates < 1s delay

### Phase 3 (Weeks 5-8)
- ✅ AI response time < 5s (average)
- ✅ Vector search < 200ms
- ✅ Tool calling success rate > 95%

### Phase 4-5 (Weeks 9-12)
- ✅ E2E test coverage > 80%
- ✅ API p95 latency < 500ms
- ✅ Zero critical bugs in production

### Post-Launch
- ✅ Monthly Active Users (MAU) growth
- ✅ < 0.1% error rate
- ✅ User satisfaction > 4.5/5

---

## Risk Mitigation

| Risk | Impact | Mitigation |
|------|--------|------------|
| **Supabase outage** | High | Use read replicas, local caching, graceful degradation |
| **pgvector performance** | Medium | Monitor query times, migrate to Pinecone if > 200ms |
| **AI costs spike** | High | Rate limiting, caching responses, user quotas |
| **Solo dev burnout** | High | Stick to timeline, cut scope if needed, use AI assistants |
| **Feature creep** | Medium | Follow phases strictly, defer non-essential features |

---

## Next Steps

**To start implementation**:

1. **Initialize Nuxt project**:
```bash
npx nuxi@latest init nuxt-app
cd nuxt-app
npm install
```

2. **Install dependencies**:
```bash
npm install @supabase/supabase-js
npm install @anthropic-ai/sdk
npm install @aws-sdk/client-s3
npm install zod
```

3. **Set up Supabase**:
- Create project at supabase.com
- Copy URL and anon key
- Run migrations from `supabase/migrations/`

4. **Configure environment**:
```bash
# .env
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_ANON_KEY=eyJ...
SUPABASE_SERVICE_KEY=eyJ...
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
```

5. **Start building**:
```bash
npm run dev
```

---

**Ready to start? Let me know which phase you'd like help with first!**

I can provide:
- A) Detailed code for authentication system (Week 1)
- B) Complete database migration files
- C) Real-time chat implementation (Week 3)
- D) AI chat with MCPs (Week 6-8)
- E) All of the above in sequence

What would you like to tackle first?
