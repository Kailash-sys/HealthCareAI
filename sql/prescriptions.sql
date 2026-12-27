-- =============================================================================
-- Prescriptions Table & Row Level Security (RLS) Policies
-- Run this script in the Supabase SQL Editor.
-- =============================================================================

CREATE TABLE IF NOT EXISTS public.prescriptions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    patient_name TEXT NOT NULL DEFAULT '',
    doctor_name TEXT NOT NULL DEFAULT '',
    extracted_text TEXT NOT NULL DEFAULT '',
    medicines JSONB NOT NULL DEFAULT '[]'::jsonb,
    other_instructions JSONB NOT NULL DEFAULT '[]'::jsonb,
    requires_professional_confirmation BOOLEAN NOT NULL DEFAULT TRUE,
    disclaimer TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_prescriptions_user_created
    ON public.prescriptions (user_id, created_at DESC);

ALTER TABLE public.prescriptions ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Patients can view their own prescriptions" ON public.prescriptions;
CREATE POLICY "Patients can view their own prescriptions"
    ON public.prescriptions
    FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Patients can create their own prescriptions" ON public.prescriptions;
CREATE POLICY "Patients can create their own prescriptions"
    ON public.prescriptions
    FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Patients can delete their own prescriptions" ON public.prescriptions;
CREATE POLICY "Patients can delete their own prescriptions"
    ON public.prescriptions
    FOR DELETE
    TO authenticated
    USING (auth.uid() = user_id);
