-- Clear all conversation summaries (for testing)
-- Run this if you want to regenerate summaries

DELETE FROM embeddings
WHERE metadata->>'type' = 'conversation_summary';

-- Verify deletion
SELECT COUNT(*) as remaining_summaries
FROM embeddings
WHERE metadata->>'type' = 'conversation_summary';
