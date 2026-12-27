-- =============================================================================
-- HealthcareAI Phase 2: Medicine Reminders & Medication Dose Logs
-- Run this script in the Supabase SQL Editor after phase1_roles_and_relationships.sql.
-- =============================================================================

-- 1. Add granular reminder permission flag to caregiver_relationships
ALTER TABLE public.caregiver_relationships
    ADD COLUMN IF NOT EXISTS can_manage_reminders BOOLEAN NOT NULL DEFAULT TRUE;

-- 2. Medicine Reminders Table
CREATE TABLE IF NOT EXISTS public.medicine_reminders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    prescription_id UUID REFERENCES public.prescriptions(id) ON DELETE SET NULL,
    medicine_name TEXT NOT NULL,
    active_ingredient TEXT,
    strength TEXT,
    dosage_form TEXT,
    prescribed_dose TEXT,
    instructions TEXT,
    frequency TEXT NOT NULL CHECK (
        frequency IN ('once_daily', 'twice_daily', 'three_times_daily', 'custom')
    ),
    scheduled_times JSONB NOT NULL DEFAULT '[]'::jsonb,
    start_date DATE NOT NULL,
    end_date DATE,
    timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata',
    status TEXT NOT NULL DEFAULT 'active' CHECK (
        status IN ('active', 'paused', 'completed', 'deleted')
    ),
    created_by UUID NOT NULL REFERENCES public.profiles(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT medicine_reminders_date_range CHECK (end_date IS NULL OR end_date >= start_date)
);

CREATE INDEX IF NOT EXISTS idx_medicine_reminders_patient_status
    ON public.medicine_reminders (patient_id, status);

CREATE INDEX IF NOT EXISTS idx_medicine_reminders_dates
    ON public.medicine_reminders (patient_id, start_date, end_date);

DROP TRIGGER IF EXISTS set_medicine_reminders_updated_at ON public.medicine_reminders;
CREATE TRIGGER set_medicine_reminders_updated_at
    BEFORE UPDATE ON public.medicine_reminders
    FOR EACH ROW
    EXECUTE FUNCTION public.handle_updated_at();

ALTER TABLE public.medicine_reminders ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Patients can manage their own reminders" ON public.medicine_reminders;
CREATE POLICY "Patients can manage their own reminders"
    ON public.medicine_reminders
    FOR ALL
    TO authenticated
    USING (auth.uid() = patient_id)
    WITH CHECK (auth.uid() = patient_id);

DROP POLICY IF EXISTS "Authorized caregivers can view patient reminders" ON public.medicine_reminders;
CREATE POLICY "Authorized caregivers can view patient reminders"
    ON public.medicine_reminders
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.caregiver_relationships cr
            WHERE cr.patient_id = medicine_reminders.patient_id
              AND cr.caregiver_id = auth.uid()
              AND cr.permission_status = 'approved'
              AND cr.can_manage_reminders = TRUE
        )
    );

DROP POLICY IF EXISTS "Authorized caregivers can create patient reminders" ON public.medicine_reminders;
CREATE POLICY "Authorized caregivers can create patient reminders"
    ON public.medicine_reminders
    FOR INSERT
    TO authenticated
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.caregiver_relationships cr
            WHERE cr.patient_id = medicine_reminders.patient_id
              AND cr.caregiver_id = auth.uid()
              AND cr.permission_status = 'approved'
              AND cr.can_manage_reminders = TRUE
        )
    );

DROP POLICY IF EXISTS "Authorized caregivers can update patient reminders" ON public.medicine_reminders;
CREATE POLICY "Authorized caregivers can update patient reminders"
    ON public.medicine_reminders
    FOR UPDATE
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.caregiver_relationships cr
            WHERE cr.patient_id = medicine_reminders.patient_id
              AND cr.caregiver_id = auth.uid()
              AND cr.permission_status = 'approved'
              AND cr.can_manage_reminders = TRUE
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.caregiver_relationships cr
            WHERE cr.patient_id = medicine_reminders.patient_id
              AND cr.caregiver_id = auth.uid()
              AND cr.permission_status = 'approved'
              AND cr.can_manage_reminders = TRUE
        )
    );

-- 3. Medication Dose Logs Table
CREATE TABLE IF NOT EXISTS public.medication_dose_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    reminder_id UUID REFERENCES public.medicine_reminders(id) ON DELETE SET NULL,
    patient_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    medicine_name_snapshot TEXT NOT NULL DEFAULT '',
    scheduled_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'taken', 'skipped', 'missed')),
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    recorded_by UUID NOT NULL REFERENCES public.profiles(id),
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_dose_log_reminder_scheduled UNIQUE (reminder_id, scheduled_at)
);

CREATE INDEX IF NOT EXISTS idx_dose_logs_patient_scheduled
    ON public.medication_dose_logs (patient_id, scheduled_at DESC);

CREATE INDEX IF NOT EXISTS idx_dose_logs_reminder_scheduled
    ON public.medication_dose_logs (reminder_id, scheduled_at);

ALTER TABLE public.medication_dose_logs ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Patients can manage their own dose logs" ON public.medication_dose_logs;
CREATE POLICY "Patients can manage their own dose logs"
    ON public.medication_dose_logs
    FOR ALL
    TO authenticated
    USING (auth.uid() = patient_id)
    WITH CHECK (auth.uid() = patient_id);

DROP POLICY IF EXISTS "Authorized caregivers can view patient dose logs" ON public.medication_dose_logs;
CREATE POLICY "Authorized caregivers can view patient dose logs"
    ON public.medication_dose_logs
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.caregiver_relationships cr
            WHERE cr.patient_id = medication_dose_logs.patient_id
              AND cr.caregiver_id = auth.uid()
              AND cr.permission_status = 'approved'
              AND cr.can_manage_reminders = TRUE
        )
    );

DROP POLICY IF EXISTS "Authorized caregivers can record patient dose logs" ON public.medication_dose_logs;
CREATE POLICY "Authorized caregivers can record patient dose logs"
    ON public.medication_dose_logs
    FOR INSERT
    TO authenticated
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.caregiver_relationships cr
            WHERE cr.patient_id = medication_dose_logs.patient_id
              AND cr.caregiver_id = auth.uid()
              AND cr.permission_status = 'approved'
              AND cr.can_manage_reminders = TRUE
        )
    );

DROP POLICY IF EXISTS "Authorized caregivers can update patient dose logs" ON public.medication_dose_logs;
CREATE POLICY "Authorized caregivers can update patient dose logs"
    ON public.medication_dose_logs
    FOR UPDATE
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.caregiver_relationships cr
            WHERE cr.patient_id = medication_dose_logs.patient_id
              AND cr.caregiver_id = auth.uid()
              AND cr.permission_status = 'approved'
              AND cr.can_manage_reminders = TRUE
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.caregiver_relationships cr
            WHERE cr.patient_id = medication_dose_logs.patient_id
              AND cr.caregiver_id = auth.uid()
              AND cr.permission_status = 'approved'
              AND cr.can_manage_reminders = TRUE
        )
    );
