-- ============================================================
-- Voting System - RLS FIX
-- Run this in Supabase Dashboard -> SQL Editor -> RUN
-- Tables created in the Table Editor have Row Level Security
-- enabled, which blocks the app's anon key from writing.
-- For this demo app we simply disable RLS on all tables.
-- ============================================================

ALTER TABLE public.admins DISABLE ROW LEVEL SECURITY;
ALTER TABLE public.students DISABLE ROW LEVEL SECURITY;
ALTER TABLE public.candidates DISABLE ROW LEVEL SECURITY;
ALTER TABLE public.elections DISABLE ROW LEVEL SECURITY;
ALTER TABLE public.votes DISABLE ROW LEVEL SECURITY;

-- Just in case grants are missing too:
GRANT ALL ON ALL TABLES IN SCHEMA public TO anon;
