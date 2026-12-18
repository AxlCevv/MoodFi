CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS moodify_threads (
    thread_id TEXT PRIMARY KEY,
    user_id UUID NOT NULL,
    title TEXT NOT NULL DEFAULT 'Nueva conversación',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_moodify_threads_user_updated
    ON moodify_threads (user_id, updated_at DESC);
