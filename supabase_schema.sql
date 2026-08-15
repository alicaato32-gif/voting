-- ============================================================
-- Voting System - Supabase Schema
-- HOW TO RUN: Open your Supabase Dashboard -> SQL Editor ->
-- paste this whole file -> click RUN.
-- After running, restart the Flask app. Demo data is added
-- automatically on the first startup.
-- ============================================================

CREATE TABLE IF NOT EXISTS public.admins (
    id BIGSERIAL PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS public.students (
    id BIGSERIAL PRIMARY KEY,
    student_id TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    password TEXT NOT NULL,
    course TEXT,
    year INTEGER
);

CREATE TABLE IF NOT EXISTS public.candidates (
    id BIGSERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    position TEXT NOT NULL,
    party TEXT,
    motto TEXT,
    photo TEXT
);

CREATE TABLE IF NOT EXISTS public.elections (
    id BIGSERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT,
    is_open BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS public.votes (
    id BIGSERIAL PRIMARY KEY,
    election_id BIGINT NOT NULL REFERENCES public.elections(id) ON DELETE CASCADE,
    student_id BIGINT NOT NULL REFERENCES public.students(id) ON DELETE CASCADE,
    candidate_id BIGINT NOT NULL REFERENCES public.candidates(id) ON DELETE CASCADE,
    voted_at TEXT,
    UNIQUE (election_id, student_id)
);

-- Allow the anon (public) key to read and write these tables.
-- This is a demo setup. For production, use Supabase Auth + RLS policies.
GRANT ALL ON ALL TABLES IN SCHEMA public TO anon;
GRANT ALL ON ALL TABLES IN SCHEMA public TO authenticated;
