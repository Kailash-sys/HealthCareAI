-- =============================================================================
-- HealthcareAI Phase 4: Patient Medicine Verification in Prescriptions
-- Run this script in the Supabase SQL Editor.
-- =============================================================================

-- 1. Add updated_at column and trigger to public.prescriptions
ALTER TABLE public.prescriptions
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

DROP TRIGGER IF EXISTS set_prescriptions_updated_at ON public.prescriptions;
CREATE TRIGGER set_prescriptions_updated_at
    BEFORE UPDATE ON public.prescriptions
    FOR EACH ROW
    EXECUTE FUNCTION public.handle_updated_at();

-- 2. Add UPDATE RLS policy so patients can verify/correct ONLY their own prescriptions
DROP POLICY IF EXISTS "Patients can update their own prescriptions" ON public.prescriptions;
CREATE POLICY "Patients can update their own prescriptions"
    ON public.prescriptions
    FOR UPDATE
    TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);
