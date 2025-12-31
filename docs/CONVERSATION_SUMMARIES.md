# Conversation Summaries & Embeddings

This document explains how conversation summaries are generated and embedded for semantic search in the ABBA Support Portal.

## Overview

Instead of embedding every individual message, we generate structured summaries of resolved conversations and embed those. This provides:

- **Better search quality**: Summaries capture the full context (problem → solution)
- **Reduced noise**: No need to embed "Thanks!", "Ok", and other pleasantries
- **Session-aware**: Only includes messages from the current resolution session
- **Efficiency**: One summary replaces 10-50 individual messages

## How It Works

### 1. Conversation Lifecycle

Conversations follow this status flow:

```
open → in_progress → resolved → closed
  ↑                      ↓
  └──────────────────────┘
   (client can reopen)
```

### 2. Status Change Tracking

We track every status change in the `conversation_status_history` table:

```sql
CREATE TABLE conversation_status_history (
    id UUID PRIMARY KEY,
    conversation_id UUID NOT NULL,
    old_status conversation_status,
    new_status conversation_status NOT NULL,
    changed_by UUID,
    changed_at TIMESTAMPTZ DEFAULT NOW()
);
```

This allows us to know WHEN a conversation was opened and resolved.

### 3. Session-Based Message Filtering

When a conversation is resolved, we only include messages from the **current session**:

**Timeline Example:**
```
Session 1:
├─ Jan 1: Status → "open"
├─ Jan 2: Messages 1-10 (login issue)
└─ Jan 3: Status → "resolved" ✅ Summary #1 (messages 1-10)

Session 2 (client reopens):
├─ Jan 5: Status → "open"
├─ Jan 6: Messages 11-18 (billing issue)
└─ Jan 7: Status → "resolved" ✅ Summary #2 (messages 11-18 ONLY)
```

The `get_session_messages()` database function handles this logic:

```sql
CREATE FUNCTION get_session_messages(
    p_conversation_id UUID,
    p_end_time TIMESTAMPTZ DEFAULT NOW()
)
RETURNS TABLE (...messages...)
```

It finds when the conversation was last opened and returns all messages from that point until resolved.

### 4. Summary Generation

When status changes to `resolved` or `closed`:

1. **Trigger**: `update_conversation` endpoint detects status change
2. **Background Task**: Summarization runs asynchronously (non-blocking)
3. **Fetch Messages**: Get session messages using `get_session_messages()`
4. **Generate Summary**: Claude generates structured summary:

```
**Problem**: Client's main issue (1-2 sentences)
**Solution**: How it was resolved (2-3 sentences)
**Key Details**: Important technical details (bullet points)
**Outcome**: Final result (resolved/unresolved)
```

5. **Create Embedding**: Summary text → 384D vector (using `all-MiniLM-L6-v2`)
6. **Store**: Save to `embeddings` table with metadata

### 5. Embedding Metadata

```json
{
  "type": "conversation_summary",
  "conversation_id": "uuid",
  "client_id": "uuid",
  "status": "resolved",
  "message_count": 15,
  "session_start": "2024-01-01T10:00:00Z",
  "session_end": "2024-01-03T14:30:00Z",
  "subject": "Login issues with 2FA",
  "assigned_agent_id": "uuid",
  "summarized_at": "2024-01-03T14:30:05Z"
}
```

## Architecture

### Files Created

1. **Database Migration**: `supabase/migrations/004_conversation_status_history.sql`
   - Creates status history tracking table
   - Adds automatic status change trigger
   - Adds `get_session_messages()` helper function

2. **Summarization Service**: `backend/app/utils/conversation_summarizer.py`
   - Generates summaries using Claude API
   - Builds conversation transcripts
   - Handles edge cases (no messages, API failures)

3. **Embedding Service**: `backend/app/services/conversation_embedding.py`
   - Orchestrates summary → embedding flow
   - Checks for existing summaries (deduplication)
   - Provides backfill functionality

4. **API Integration**: `backend/app/routers/conversations.py`
   - Automatic trigger on status update
   - Background task execution (non-blocking)
   - Logs success/failure

5. **Backfill Script**: `backend/scripts/backfill_conversation_summaries.py`
   - Processes existing resolved conversations
   - Skips conversations already summarized
   - Reports progress and errors

## Usage

### Automatic Summarization

Summaries are created automatically when an agent marks a conversation as resolved:

```python
# Agent updates conversation status
PUT /api/conversations/{id}
{
  "status": "resolved"
}

# Background task automatically:
# 1. Detects status change
# 2. Fetches session messages
# 3. Generates summary
# 4. Creates embedding
# 5. Stores in database
```

### Backfill Existing Conversations

To summarize existing resolved conversations:

```bash
cd backend
python -m scripts.backfill_conversation_summaries

# Or limit to first 100:
python -m scripts.backfill_conversation_summaries --limit 100
```

### Searching Summaries

Summaries are automatically included in client history searches:

```python
# Client KB MCP tool
result = await client_kb.search_client_history(
    client_id="...",
    query="previous login issues"
)

# Returns:
# - Conversation summaries (type: "conversation_summary")
# - Individual messages (type: "client_history") if backfilled
```

## Database Functions

### get_session_messages()

Returns messages for the current conversation session:

```sql
-- Get all messages since conversation was last opened
SELECT * FROM get_session_messages(
    p_conversation_id := 'uuid',
    p_end_time := NOW()
);
```

**How it works:**
1. Finds last "open" status change before `p_end_time`
2. If no "open" found, uses conversation `created_at`
3. Returns messages between that time and `p_end_time`

This ensures we only get messages from the current resolution session.

## Migration Path

### Before (Individual Messages)

```
Conversation #1 (15 messages):
- Embed message 1: "How do I reset password?"
- Embed message 2: "Thanks!"
- Embed message 3: "Ok"
- ... (12 more messages)
Total: 15 embeddings
```

### After (Summaries)

```
Conversation #1:
- Embed summary: "Client needed password reset. Agent guided through Settings → Security. Successfully resolved."
Total: 1 embedding (captures full context)
```

## Performance

**Before:**
- 1,000 conversations × 15 messages avg = 15,000 embeddings
- Storage: ~6 MB (15K × 400 bytes)
- Search time: O(15,000) comparisons

**After:**
- 1,000 conversations × 1 summary = 1,000 embeddings
- Storage: ~400 KB (1K × 400 bytes)
- Search time: O(1,000) comparisons

**Result:** 93% reduction in storage and search time

## Monitoring

Check summarization logs:

```bash
# Watch background task execution
tail -f backend/logs/app.log | grep "Background task: Summarizing"

# Check for errors
grep "Failed to summarize" backend/logs/app.log
```

## Troubleshooting

### Summary not generated?

1. Check conversation status changed to `resolved` or `closed`
2. Check logs for errors: `grep "Failed to summarize" logs/app.log`
3. Verify `ANTHROPIC_API_KEY` is set
4. Run manually: `python -m scripts.backfill_conversation_summaries --limit 1`

### Duplicate summaries?

The system checks for existing summaries based on `session_end` timestamp. If you see duplicates:
- Manually delete from `embeddings` table: `DELETE FROM embeddings WHERE metadata->>'type' = 'conversation_summary' AND metadata->>'conversation_id' = 'uuid'`
- Re-run backfill

### No messages in summary?

- Check `conversation_status_history` exists
- Verify messages exist: `SELECT COUNT(*) FROM messages WHERE conversation_id = 'uuid'`
- Check `get_session_messages()` function: `SELECT * FROM get_session_messages('uuid', NOW())`

## Future Enhancements

1. **Real-time updates**: Use Supabase database triggers instead of background tasks
2. **Summary refinement**: Allow agents to edit auto-generated summaries
3. **Multi-language**: Detect language and summarize accordingly
4. **Topic extraction**: Auto-tag summaries with topics (billing, technical, etc.)
5. **Sentiment analysis**: Track client satisfaction in metadata

## Related Documentation

- [Embeddings Guide](./EMBEDDINGS_GUIDE.md) - Overall embedding architecture
- [MCP Tools](./MCP_TOOLS.md) - Client KB search tools
- [Database Schema](../supabase/migrations/) - Database structure
