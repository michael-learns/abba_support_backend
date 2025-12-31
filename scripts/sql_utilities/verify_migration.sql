-- Verify Migration 004: Conversation Status History

-- 1. Check if conversation_status_history table exists
SELECT
    'conversation_status_history table' AS check_name,
    CASE WHEN EXISTS (
        SELECT FROM information_schema.tables
        WHERE table_name = 'conversation_status_history'
    ) THEN '✅ EXISTS' ELSE '❌ MISSING' END AS status;

-- 2. Check if get_session_messages function exists
SELECT
    'get_session_messages function' AS check_name,
    CASE WHEN EXISTS (
        SELECT FROM pg_proc WHERE proname = 'get_session_messages'
    ) THEN '✅ EXISTS' ELSE '❌ MISSING' END AS status;

-- 3. Check if trigger exists
SELECT
    'conversation_status_change_trigger' AS check_name,
    CASE WHEN EXISTS (
        SELECT FROM pg_trigger WHERE tgname = 'conversation_status_change_trigger'
    ) THEN '✅ EXISTS' ELSE '❌ MISSING' END AS status;

-- 4. Count rows in status history (should be 0 if new)
SELECT
    'Status history records' AS info,
    COUNT(*) AS count
FROM conversation_status_history;
