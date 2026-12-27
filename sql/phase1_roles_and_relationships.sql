-- =============================================================================
-- HealthcareAI Phase 1: Role-Based Accounts, Relationships, Emergency Contacts & RLS
-- Run this script in the Supabase SQL Editor (safe to run on existing database).
-- =============================================================================

-- 1. Extend public.profiles with email and role, and allow Caregiver/Doctor profiles
ALTER TABLE public.profiles
    ADD COLUMN IF NOT EXISTS email TEXT NOT NULL DEFAULT '';

ALTER TABLE public.profiles
    ADD COLUMN IF NOT EXISTS role TEXT NOT NULL DEFAULT 'patient';

ALTER TABLE public.profiles
    DROP CONSTRAINT IF EXISTS profiles_role_check;

ALTER TABLE public.profiles
    ADD CONSTRAINT profiles_role_check CHECK (role IN ('patient', 'caregiver', 'doctor'));

ALTER TABLE public.profiles
    ALTER COLUMN full_name SET DEFAULT '',
    ALTER COLUMN age DROP NOT NULL,
    ALTER COLUMN gender SET DEFAULT '',
    ALTER COLUMN phone SET DEFAULT '',
    ALTER COLUMN address SET DEFAULT '';

-- Prevent users from escalating or changing their role via ordinary profile updates
DROP POLICY IF EXISTS "Patients can update their own profile" ON public.profiles;
DROP POLICY IF EXISTS "Users can update their own profile without changing role" ON public.profiles;
CREATE POLICY "Users can update their own profile without changing role"
    ON public.profiles
    FOR UPDATE
    TO authenticated
    USING (auth.uid() = id)
    WITH CHECK (
        auth.uid() = id
        AND role = (SELECT p.role FROM public.profiles p WHERE p.id = auth.uid())
    );

-- Allow authenticated users to look up a user's basic profile by email when granting consent/requesting access
DROP POLICY IF EXISTS "Users can view their own profile" ON public.profiles;
CREATE POLICY "Users can view their own profile"
    ON public.profiles
    FOR SELECT
    TO authenticated
    USING (auth.uid() = id);

-- 2. Caregiver Relationships Table
CREATE TABLE IF NOT EXISTS public.caregiver_relationships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    caregiver_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    relationship TEXT NOT NULL DEFAULT 'Family',
    permission_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (permission_status IN ('pending', 'approved', 'revoked')),
    consent_granted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT caregiver_relationships_unique UNIQUE (patient_id, caregiver_id),
    CONSTRAINT caregiver_not_self CHECK (patient_id <> caregiver_id)
);

CREATE INDEX IF NOT EXISTS idx_caregiver_rel_patient
    ON public.caregiver_relationships (patient_id, permission_status);

CREATE INDEX IF NOT EXISTS idx_caregiver_rel_caregiver
    ON public.caregiver_relationships (caregiver_id, permission_status);

ALTER TABLE public.caregiver_relationships ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Patients can view their caregiver relationships" ON public.caregiver_relationships;
CREATE POLICY "Patients can view their caregiver relationships"
    ON public.caregiver_relationships
    FOR SELECT
    TO authenticated
    USING (auth.uid() = patient_id);

DROP POLICY IF EXISTS "Caregivers can view their linked relationships" ON public.caregiver_relationships;
CREATE POLICY "Caregivers can view their linked relationships"
    ON public.caregiver_relationships
    FOR SELECT
    TO authenticated
    USING (auth.uid() = caregiver_id);

DROP POLICY IF EXISTS "Patients can grant caregiver relationships" ON public.caregiver_relationships;
CREATE POLICY "Patients can grant caregiver relationships"
    ON public.caregiver_relationships
    FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = patient_id);

DROP POLICY IF EXISTS "Caregivers can request patient access" ON public.caregiver_relationships;
CREATE POLICY "Caregivers can request patient access"
    ON public.caregiver_relationships
    FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = caregiver_id AND permission_status = 'pending');

DROP POLICY IF EXISTS "Patients can update caregiver consent" ON public.caregiver_relationships;
CREATE POLICY "Patients can update caregiver consent"
    ON public.caregiver_relationships
    FOR UPDATE
    TO authenticated
    USING (auth.uid() = patient_id)
    WITH CHECK (auth.uid() = patient_id);

DROP POLICY IF EXISTS "Patients can delete caregiver relationships" ON public.caregiver_relationships;
CREATE POLICY "Patients can delete caregiver relationships"
    ON public.caregiver_relationships
    FOR DELETE
    TO authenticated
    USING (auth.uid() = patient_id);

-- 3. Doctor-Patient Relationships Table
CREATE TABLE IF NOT EXISTS public.doctor_patient_relationships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    doctor_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    access_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (access_status IN ('pending', 'approved', 'revoked')),
    consent_granted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT doctor_patient_unique UNIQUE (patient_id, doctor_id),
    CONSTRAINT doctor_not_self CHECK (patient_id <> doctor_id)
);

CREATE INDEX IF NOT EXISTS idx_doctor_rel_patient
    ON public.doctor_patient_relationships (patient_id, access_status);

CREATE INDEX IF NOT EXISTS idx_doctor_rel_doctor
    ON public.doctor_patient_relationships (doctor_id, access_status);

ALTER TABLE public.doctor_patient_relationships ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Patients can view their doctor relationships" ON public.doctor_patient_relationships;
CREATE POLICY "Patients can view their doctor relationships"
    ON public.doctor_patient_relationships
    FOR SELECT
    TO authenticated
    USING (auth.uid() = patient_id);

DROP POLICY IF EXISTS "Doctors can view their linked relationships" ON public.doctor_patient_relationships;
CREATE POLICY "Doctors can view their linked relationships"
    ON public.doctor_patient_relationships
    FOR SELECT
    TO authenticated
    USING (auth.uid() = doctor_id);

DROP POLICY IF EXISTS "Patients can grant doctor relationships" ON public.doctor_patient_relationships;
CREATE POLICY "Patients can grant doctor relationships"
    ON public.doctor_patient_relationships
    FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = patient_id);

DROP POLICY IF EXISTS "Doctors can request patient access" ON public.doctor_patient_relationships;
CREATE POLICY "Doctors can request patient access"
    ON public.doctor_patient_relationships
    FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = doctor_id AND access_status = 'pending');

DROP POLICY IF EXISTS "Patients can update doctor consent" ON public.doctor_patient_relationships;
CREATE POLICY "Patients can update doctor consent"
    ON public.doctor_patient_relationships
    FOR UPDATE
    TO authenticated
    USING (auth.uid() = patient_id)
    WITH CHECK (auth.uid() = patient_id);

DROP POLICY IF EXISTS "Patients can delete doctor relationships" ON public.doctor_patient_relationships;
CREATE POLICY "Patients can delete doctor relationships"
    ON public.doctor_patient_relationships
    FOR DELETE
    TO authenticated
    USING (auth.uid() = patient_id);

-- 4. Emergency Contacts Table
CREATE TABLE IF NOT EXISTS public.emergency_contacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    contact_name TEXT NOT NULL,
    phone TEXT NOT NULL,
    relationship TEXT NOT NULL DEFAULT 'Family',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_emergency_contacts_patient
    ON public.emergency_contacts (patient_id);

ALTER TABLE public.emergency_contacts ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Patients can manage their emergency contacts" ON public.emergency_contacts;
CREATE POLICY "Patients can manage their emergency contacts"
    ON public.emergency_contacts
    FOR ALL
    TO authenticated
    USING (auth.uid() = patient_id)
    WITH CHECK (auth.uid() = patient_id);

DROP POLICY IF EXISTS "Authorized caregivers can view emergency contacts" ON public.emergency_contacts;
CREATE POLICY "Authorized caregivers can view emergency contacts"
    ON public.emergency_contacts
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.caregiver_relationships cr
            WHERE cr.patient_id = emergency_contacts.patient_id
              AND cr.caregiver_id = auth.uid()
              AND cr.permission_status = 'approved'
        )
    );

DROP POLICY IF EXISTS "Authorized doctors can view emergency contacts" ON public.emergency_contacts;
CREATE POLICY "Authorized doctors can view emergency contacts"
    ON public.emergency_contacts
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.doctor_patient_relationships dpr
            WHERE dpr.patient_id = emergency_contacts.patient_id
              AND dpr.doctor_id = auth.uid()
              AND dpr.access_status = 'approved'
        )
    );

-- 5. Cross-role Read Policies on Profiles, Prescriptions, and Safety Reports (Consent-Gated)
DROP POLICY IF EXISTS "Authorized caregivers can view patient profiles" ON public.profiles;
CREATE POLICY "Authorized caregivers can view patient profiles"
    ON public.profiles
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.caregiver_relationships cr
            WHERE cr.patient_id = profiles.id
              AND cr.caregiver_id = auth.uid()
              AND cr.permission_status = 'approved'
        )
    );

DROP POLICY IF EXISTS "Authorized doctors can view patient profiles" ON public.profiles;
CREATE POLICY "Authorized doctors can view patient profiles"
    ON public.profiles
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.doctor_patient_relationships dpr
            WHERE dpr.patient_id = profiles.id
              AND dpr.doctor_id = auth.uid()
              AND dpr.access_status = 'approved'
        )
    );

DROP POLICY IF EXISTS "Authorized caregivers can view patient prescriptions" ON public.prescriptions;
CREATE POLICY "Authorized caregivers can view patient prescriptions"
    ON public.prescriptions
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.caregiver_relationships cr
            WHERE cr.patient_id = prescriptions.user_id
              AND cr.caregiver_id = auth.uid()
              AND cr.permission_status = 'approved'
        )
    );

DROP POLICY IF EXISTS "Authorized doctors can view patient prescriptions" ON public.prescriptions;
CREATE POLICY "Authorized doctors can view patient prescriptions"
    ON public.prescriptions
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.doctor_patient_relationships dpr
            WHERE dpr.patient_id = prescriptions.user_id
              AND dpr.doctor_id = auth.uid()
              AND dpr.access_status = 'approved'
        )
    );

DROP POLICY IF EXISTS "Authorized doctors can view patient safety reports" ON public.medicine_safety_reports;
CREATE POLICY "Authorized doctors can view patient safety reports"
    ON public.medicine_safety_reports
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.doctor_patient_relationships dpr
            WHERE dpr.patient_id = medicine_safety_reports.user_id
              AND dpr.doctor_id = auth.uid()
              AND dpr.access_status = 'approved'
        )
    );

-- 6. Secure RPC to look up an exact account by email for consent/request linking
-- Returns minimal identity fields only for an exact case-insensitive email match.
CREATE OR REPLACE FUNCTION public.lookup_account_by_email(target_email TEXT)
RETURNS TABLE (
    id UUID,
    full_name TEXT,
    email TEXT,
    role TEXT
)
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT p.id, p.full_name, p.email, p.role
    FROM public.profiles p
    WHERE LOWER(p.email) = LOWER(TRIM(target_email))
    LIMIT 1;
$$;

REVOKE ALL ON FUNCTION public.lookup_account_by_email(TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.lookup_account_by_email(TEXT) TO authenticated;
