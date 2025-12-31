# Quick Start: Conversation Summaries

## ✅ System is Ready!

Your conversation summarization system is **fully automatic** and ready to use.

---

## How It Works

### Automatic (For New Conversations)

When an agent marks a conversation as **"resolved"** or **"closed"**:

1. ✅ Backend automatically detects status change
2. ✅ Fetches messages from current session only
3. ✅ Generates summary using Claude Haiku
4. ✅ Creates 384D embedding vector
5. ✅ Stores in database for semantic search

**No manual work required!**

---

## Quick Commands

### Backfill Existing Conversations (One-Time)

```bash
cd backend

# Process all resolved conversations
python -m scripts.backfill_conversation_summaries

# Or limit to first 50
python -m scripts.backfill_conversation_summaries --limit 50
```

### Verify Summaries

```bash
# Check summaries in database
python -m scripts.verify_summaries
```

### Regenerate All Summaries

```bash
# Delete old and regenerate (useful after config changes)
python -m scripts.regenerate_summaries
```

### Test Automatic Flow

```bash
# Get instructions for testing
python -m scripts.test_auto_summarization
```

---

## Viewing Summary Content

**In Supabase SQL Editor:**

```sql
-- View all summaries
SELECT
    metadata->>'conversation_id' as conversation_id,
    metadata->>'message_count' as messages,
    metadata->>'status' as status,
    LEFT(content, 200) as summary_preview,
    created_at
FROM embeddings
WHERE metadata->>'type' = 'conversation_summary'
ORDER BY created_at DESC;
```

---

## How Agents Use This

When an AI agent helps a client, it can search past conversations:

```python
# MCP Tool: search_client_history
result = await search_client_history(
    client_id="uuid",
    query="previous salary issues"
)

# Returns relevant conversation summaries:
# - Problem: What the issue was
# - Solution: How it was resolved
# - Key Details: Important context
```

The AI uses this to provide personalized help based on past interactions.

---

## Troubleshooting

### Summaries using fallback template?

**Check:** Is `ANTHROPIC_API_KEY` in your `.env` file?

```bash
grep ANTHROPIC_API_KEY .env
```

If missing, add it:
```bash
echo "ANTHROPIC_API_KEY=sk-ant-..." >> .env
```

Then regenerate:
```bash
python -m scripts.regenerate_summaries
```

### No summaries being created?

**Check backend logs** when marking conversation as resolved:

```bash
tail -f logs/app.log | grep -E "Status changed|Background task|Successfully summarized"
```

You should see:
```
INFO: Status changed to resolved, triggering conversation summary
INFO: Background task: Summarizing conversation
INFO: ✅ Successfully summarized conversation
```

### Database trigger not working?

**Verify migration ran:**

```sql
-- In Supabase SQL Editor
SELECT COUNT(*) FROM conversation_status_history;
```

Should return a number (not an error).

---

## Configuration

### Change AI Model

Edit `backend/app/utils/conversation_summarizer.py` line 273:

```python
model="claude-3-haiku-20240307",  # Fast and cheap
# or
model="claude-3-5-sonnet-20241022",  # More accurate, costs more
```

### Adjust Summary Format

Edit the prompt in `conversation_summarizer.py` line 235-254.

---

## What Gets Summarized?

### ✅ Included:
- Messages since conversation last opened (current session only)
- All sender types: client, agent, AI
- Metadata: conversation ID, client ID, message count, timestamps

### ❌ Excluded:
- Messages from previous resolution sessions (if conversation was reopened)
- System messages (optional, can be included)
- Very short messages (< 20 chars, optional filtering)

---

## Performance

**Before:**
- 1,000 conversations × 15 messages = 15,000 embeddings
- Storage: ~6 MB
- Search time: O(15,000)

**After:**
- 1,000 conversations × 1 summary = 1,000 embeddings
- Storage: ~400 KB
- Search time: O(1,000)

**Result:** 93% reduction in storage and 15× faster search! 🚀

---

## Files Reference

| File | Purpose |
|------|---------|
| `migrations/004_conversation_status_history.sql` | Status tracking table + trigger |
| `migrations/004b_fix_get_session_messages.sql` | Session message filter fix |
| `app/utils/conversation_summarizer.py` | Summary generation with Claude |
| `app/services/conversation_embedding.py` | Orchestrates summary → embedding |
| `app/routers/conversations.py` | Auto-trigger on status change |
| `scripts/backfill_conversation_summaries.py` | One-time backfill script |
| `scripts/regenerate_summaries.py` | Delete and regenerate all |
| `scripts/verify_summaries.py` | Check database summaries |

---

## Next Steps

1. ✅ Test automatic flow: Mark a conversation as resolved in your app
2. ✅ Verify summary created: Run `python -m scripts.verify_summaries`
3. ✅ Backfill old data: Run `python -m scripts.backfill_conversation_summaries`
4. ✅ Monitor logs: Watch for successful summarization

---

**Questions?** Check `docs/CONVERSATION_SUMMARIES.md` for detailed documentation.
