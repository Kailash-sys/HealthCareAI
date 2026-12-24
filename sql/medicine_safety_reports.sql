-- =============================================================================
-- Medicine Safety Reports Table & Row Level Security (RLS) Policies
-- Run this script in the Supabase SQL Editor.
-- =============================================================================

CREATE TABLE IF NOT EXISTS public.medicine_safety_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    input_mode TEXT NOT NULL CHECK (input_mode IN ('image_confirmed', 'manual')),
    medicines JSONB NOT NULL,
    fda_details JSONB NOT NULL,
    interactions JSONB NOT NULL,
    disclaimer TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_medicine_safety_reports_user_created
    ON public.medicine_safety_reports (user_id, created_at DESC);

ALTER TABLE public.medicine_safety_reports ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Patients can view their own safety reports" ON public.medicine_safety_reports;
CREATE POLICY "Patients can view their own safety reports"
    ON public.medicine_safety_reports
    FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Patients can create their own safety reports" ON public.medicine_safety_reports;
CREATE POLICY "Patients can create their own safety reports"
    ON public.medicine_safety_reports
    FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Patients can delete their own safety reports" ON public.medicine_safety_reports;
CREATE POLICY "Patients can delete their own safety reports"
    ON public.medicine_safety_reports
    FOR DELETE
    TO authenticated
    USING (auth.uid() = user_id);
