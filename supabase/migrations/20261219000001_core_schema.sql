-- ==============================================================================
-- Migration 001: Core GoldenHour Schema, Evidence Vault & Case Tracking
-- Idempotent and non-destructive: preserves all existing rows and objects.
-- ==============================================================================

-- 1. User Profiles Table linked to Supabase auth.users
CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID REFERENCES auth.users(id) ON DELETE CASCADE PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    phone_number TEXT NOT NULL,
    bank_name TEXT NOT NULL,
    preferred_language TEXT DEFAULT 'en' CHECK (preferred_language IN ('en', 'te', 'hi')),
    email_notifications BOOLEAN DEFAULT TRUE,
    sms_notifications BOOLEAN DEFAULT TRUE,
    legacy_user_id TEXT,
    needs_password_reset BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

ALTER TABLE public.profiles ADD COLUMN IF NOT EXISTS legacy_user_id TEXT;
ALTER TABLE public.profiles ADD COLUMN IF NOT EXISTS needs_password_reset BOOLEAN DEFAULT FALSE;

ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can view their own profile" ON public.profiles;
CREATE POLICY "Users can view their own profile"
    ON public.profiles FOR SELECT
    USING (auth.uid() = id);

DROP POLICY IF EXISTS "Users can insert their own profile" ON public.profiles;
CREATE POLICY "Users can insert their own profile"
    ON public.profiles FOR INSERT
    WITH CHECK (auth.uid() = id);

DROP POLICY IF EXISTS "Users can update their own profile" ON public.profiles;
CREATE POLICY "Users can update their own profile"
    ON public.profiles FOR UPDATE
    USING (auth.uid() = id)
    WITH CHECK (auth.uid() = id);

-- 2. Fraud Cases Table
CREATE TABLE IF NOT EXISTS public.fraud_cases (
    id TEXT DEFAULT gen_random_uuid()::text PRIMARY KEY,
    case_number TEXT UNIQUE NOT NULL,
    victim_id UUID REFERENCES public.profiles(id) ON DELETE CASCADE NOT NULL,
    title TEXT NOT NULL,
    fraud_category TEXT NOT NULL,
    fraud_description TEXT NOT NULL DEFAULT '',
    incident_date TIMESTAMPTZ DEFAULT NOW(),
    transaction_id_utr TEXT,
    amount_lost NUMERIC(12, 2) NOT NULL DEFAULT 0.0,
    beneficiary_upi_id TEXT,
    beneficiary_bank TEXT,
    fraudster_phone TEXT,
    preferred_language TEXT DEFAULT 'en',
    contact_phone TEXT,
    contact_email TEXT,
    transaction_date TEXT,
    transaction_time TEXT,
    incident_timestamp_utc TIMESTAMPTZ,
    incident_timestamp_confirmed BOOLEAN DEFAULT FALSE,
    extraction_confirmed BOOLEAN DEFAULT FALSE,
    sender_upi_id TEXT,
    beneficiary_name TEXT,
    app_used TEXT,
    complaint_pack_generation_ms INT,
    complaint_pack_generated_at TIMESTAMPTZ,
    status TEXT DEFAULT 'REVIEW_PENDING' CHECK (status IN (
        'DRAFT', 'IN_PREPARATION', 'REVIEW_PENDING', 'APPROVED',
        'LIEN_REQUESTED', 'SUBMITTED_TO_CYBER_CELL', 'RECOVERED', 'CLOSED'
    )),
    golden_hour_active BOOLEAN DEFAULT TRUE,
    evidence_count INT DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

ALTER TABLE public.fraud_cases ADD COLUMN IF NOT EXISTS extraction_confirmed BOOLEAN DEFAULT FALSE;
ALTER TABLE public.fraud_cases ADD COLUMN IF NOT EXISTS sender_upi_id TEXT;
ALTER TABLE public.fraud_cases ADD COLUMN IF NOT EXISTS beneficiary_name TEXT;
ALTER TABLE public.fraud_cases ADD COLUMN IF NOT EXISTS app_used TEXT;

ALTER TABLE public.fraud_cases ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can view only their own fraud cases" ON public.fraud_cases;
CREATE POLICY "Users can view only their own fraud cases"
    ON public.fraud_cases FOR SELECT
    USING (auth.uid() = victim_id);

DROP POLICY IF EXISTS "Users can create their own fraud cases" ON public.fraud_cases;
CREATE POLICY "Users can create their own fraud cases"
    ON public.fraud_cases FOR INSERT
    WITH CHECK (auth.uid() = victim_id);

DROP POLICY IF EXISTS "Users can update their own fraud cases" ON public.fraud_cases;
CREATE POLICY "Users can update their own fraud cases"
    ON public.fraud_cases FOR UPDATE
    USING (auth.uid() = victim_id)
    WITH CHECK (auth.uid() = victim_id);

DROP POLICY IF EXISTS "Users can delete their own fraud cases" ON public.fraud_cases;
CREATE POLICY "Users can delete their own fraud cases"
    ON public.fraud_cases FOR DELETE
    USING (auth.uid() = victim_id);

-- 3. Evidence Files Table
CREATE TABLE IF NOT EXISTS public.evidence_files (
    id TEXT DEFAULT gen_random_uuid()::text PRIMARY KEY,
    case_id TEXT REFERENCES public.fraud_cases(id) ON DELETE CASCADE NOT NULL,
    victim_id UUID REFERENCES public.profiles(id) ON DELETE CASCADE NOT NULL,
    file_name TEXT NOT NULL,
    sanitized_file_name TEXT NOT NULL,
    file_size_bytes INT NOT NULL,
    content_type TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN (
        'UPI_RECEIPT', 'BANK_STATEMENT', 'SMS_ALERT', 'WHATSAPP_CHAT', 'OTHER'
    )),
    description TEXT,
    storage_location TEXT DEFAULT 'supabase_private_bucket',
    storage_path TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

ALTER TABLE public.evidence_files ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can view only evidence belonging to their cases" ON public.evidence_files;
CREATE POLICY "Users can view only evidence belonging to their cases"
    ON public.evidence_files FOR SELECT
    USING (auth.uid() = victim_id);

DROP POLICY IF EXISTS "Users can insert evidence for their cases" ON public.evidence_files;
CREATE POLICY "Users can insert evidence for their cases"
    ON public.evidence_files FOR INSERT
    WITH CHECK (auth.uid() = victim_id);

DROP POLICY IF EXISTS "Users can delete evidence from their cases" ON public.evidence_files;
CREATE POLICY "Users can delete evidence from their cases"
    ON public.evidence_files FOR DELETE
    USING (auth.uid() = victim_id);

-- 4. Extracted Evidence & Verification Metadata
CREATE TABLE IF NOT EXISTS public.evidence_extractions (
    id TEXT DEFAULT gen_random_uuid()::text PRIMARY KEY,
    case_id TEXT REFERENCES public.fraud_cases(id) ON DELETE CASCADE NOT NULL,
    evidence_id TEXT REFERENCES public.evidence_files(id) ON DELETE CASCADE NOT NULL,
    victim_id UUID REFERENCES public.profiles(id) ON DELETE CASCADE NOT NULL,
    extraction_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    overall_confidence NUMERIC(4, 3) DEFAULT 0.0,
    user_verified BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(evidence_id)
);

ALTER TABLE public.evidence_extractions ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can manage their own evidence extractions" ON public.evidence_extractions;
CREATE POLICY "Users can manage their own evidence extractions"
    ON public.evidence_extractions FOR ALL
    USING (auth.uid() = victim_id)
    WITH CHECK (auth.uid() = victim_id);

-- 5. Complaint Bundles Table
CREATE TABLE IF NOT EXISTS public.complaint_bundles (
    id TEXT PRIMARY KEY,
    case_id TEXT REFERENCES public.fraud_cases(id) ON DELETE CASCADE NOT NULL,
    victim_id UUID REFERENCES public.profiles(id) ON DELETE CASCADE NOT NULL,
    language TEXT DEFAULT 'en',
    documents JSONB NOT NULL DEFAULT '{}'::jsonb,
    missing_information_summary JSONB NOT NULL DEFAULT '[]'::jsonb,
    overall_verified_score NUMERIC(5, 2) DEFAULT 0.0,
    citizen_approved BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

ALTER TABLE public.complaint_bundles ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can manage their own complaint bundles" ON public.complaint_bundles;
CREATE POLICY "Users can manage their own complaint bundles"
    ON public.complaint_bundles FOR ALL
    USING (auth.uid() = victim_id)
    WITH CHECK (auth.uid() = victim_id);

-- 6. Automatic Trigger to Create Profile on Auth Signup
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO public.profiles (id, email, full_name, phone_number, bank_name, preferred_language)
    VALUES (
        NEW.id,
        LOWER(NEW.email),
        COALESCE(NEW.raw_user_meta_data->>'full_name', 'Citizen User'),
        COALESCE(NEW.raw_user_meta_data->>'phone_number', '+910000000000'),
        COALESCE(NEW.raw_user_meta_data->>'bank_name', 'Primary Bank'),
        COALESCE(NEW.raw_user_meta_data->>'preferred_language', 'en')
    )
    ON CONFLICT (id) DO NOTHING;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- 7. Evidence Vault Private Storage Bucket & RLS Policies
INSERT INTO storage.buckets (id, name, public)
VALUES ('evidence-vault', 'evidence-vault', false)
ON CONFLICT (id) DO UPDATE SET public = false;

DROP POLICY IF EXISTS "Users can view own case evidence objects" ON storage.objects;
CREATE POLICY "Users can view own case evidence objects"
    ON storage.objects FOR SELECT
    USING (
        bucket_id = 'evidence-vault'
        AND auth.role() = 'authenticated'
        AND EXISTS (
            SELECT 1 FROM public.fraud_cases fc
            WHERE fc.id = (storage.foldername(name))[1]
              AND fc.victim_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS "Users can upload own case evidence objects" ON storage.objects;
CREATE POLICY "Users can upload own case evidence objects"
    ON storage.objects FOR INSERT
    WITH CHECK (
        bucket_id = 'evidence-vault'
        AND auth.role() = 'authenticated'
        AND (
            (storage.foldername(name))[1] = 'intake'
            OR EXISTS (
                SELECT 1 FROM public.fraud_cases fc
                WHERE fc.id = (storage.foldername(name))[1]
                  AND fc.victim_id = auth.uid()
            )
        )
    );

DROP POLICY IF EXISTS "Users can delete own case evidence objects" ON storage.objects;
CREATE POLICY "Users can delete own case evidence objects"
    ON storage.objects FOR DELETE
    USING (
        bucket_id = 'evidence-vault'
        AND auth.role() = 'authenticated'
        AND EXISTS (
            SELECT 1 FROM public.fraud_cases fc
            WHERE fc.id = (storage.foldername(name))[1]
              AND fc.victim_id = auth.uid()
        )
    );

-- 8. Module 7: Emergency Response & Case Tracking
CREATE TABLE IF NOT EXISTS public.case_tracking (
    case_id TEXT REFERENCES public.fraud_cases(id) ON DELETE CASCADE PRIMARY KEY,
    victim_id UUID REFERENCES public.profiles(id) ON DELETE CASCADE NOT NULL,
    current_status TEXT NOT NULL DEFAULT 'CASE_INITIALIZED' CHECK (current_status IN (
        'CASE_INITIALIZED', 'EVIDENCE_VERIFIED', 'REPORTED_TO_1930',
        'BANK_DISPUTE_SUBMITTED', 'PORTAL_COMPLAINT_FILED',
        'UNDER_BANK_INVESTIGATION', 'LIEN_INQUIRY_ACTIVE',
        'FOLLOW_UP_COMPLETED', 'RESOLVED', 'CLOSED'
    )),
    complaint_status TEXT DEFAULT 'NOT_SUBMITTED',
    ncrp_acknowledgement_token TEXT,
    ncrp_submission_confirmed BOOLEAN DEFAULT FALSE,
    bank_dispute_sr_number TEXT,
    bank_submission_confirmed BOOLEAN DEFAULT FALSE,
    police_station_ref TEXT,
    submission_confirmed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

ALTER TABLE public.case_tracking ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can view their case tracking" ON public.case_tracking;
CREATE POLICY "Users can view their case tracking"
    ON public.case_tracking FOR SELECT
    USING (auth.uid() = victim_id);

DROP POLICY IF EXISTS "Users can update their case tracking" ON public.case_tracking;
CREATE POLICY "Users can update their case tracking"
    ON public.case_tracking FOR UPDATE
    USING (auth.uid() = victim_id)
    WITH CHECK (auth.uid() = victim_id);

DROP POLICY IF EXISTS "Users can insert their case tracking" ON public.case_tracking;
CREATE POLICY "Users can insert their case tracking"
    ON public.case_tracking FOR INSERT
    WITH CHECK (auth.uid() = victim_id);

CREATE TABLE IF NOT EXISTS public.case_checklist_items (
    id TEXT DEFAULT gen_random_uuid()::text PRIMARY KEY,
    case_id TEXT REFERENCES public.fraud_cases(id) ON DELETE CASCADE NOT NULL,
    victim_id UUID REFERENCES public.profiles(id) ON DELETE CASCADE NOT NULL,
    item_key TEXT NOT NULL,
    stage TEXT NOT NULL CHECK (stage IN ('WITHIN_10_MINUTES', 'WITHIN_1_HOUR', 'WITHIN_24_HOURS')),
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    is_completed BOOLEAN DEFAULT FALSE,
    completed_at TIMESTAMPTZ,
    action_url TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(case_id, item_key)
);

ALTER TABLE public.case_checklist_items ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can manage their case checklist items" ON public.case_checklist_items;
CREATE POLICY "Users can manage their case checklist items"
    ON public.case_checklist_items FOR ALL
    USING (auth.uid() = victim_id)
    WITH CHECK (auth.uid() = victim_id);

CREATE TABLE IF NOT EXISTS public.case_timeline_events (
    id TEXT DEFAULT gen_random_uuid()::text PRIMARY KEY,
    case_id TEXT REFERENCES public.fraud_cases(id) ON DELETE CASCADE NOT NULL,
    victim_id UUID REFERENCES public.profiles(id) ON DELETE CASCADE NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    event_type TEXT NOT NULL,
    badge_variant TEXT DEFAULT 'default',
    timestamp TIMESTAMPTZ DEFAULT NOW()
);

ALTER TABLE public.case_timeline_events ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can view their case timeline events" ON public.case_timeline_events;
CREATE POLICY "Users can view their case timeline events"
    ON public.case_timeline_events FOR SELECT
    USING (auth.uid() = victim_id);

DROP POLICY IF EXISTS "Users can insert their case timeline events" ON public.case_timeline_events;
CREATE POLICY "Users can insert their case timeline events"
    ON public.case_timeline_events FOR INSERT
    WITH CHECK (auth.uid() = victim_id);

CREATE TABLE IF NOT EXISTS public.case_follow_up_notes (
    id TEXT DEFAULT gen_random_uuid()::text PRIMARY KEY,
    case_id TEXT REFERENCES public.fraud_cases(id) ON DELETE CASCADE NOT NULL,
    victim_id UUID REFERENCES public.profiles(id) ON DELETE CASCADE NOT NULL,
    note_text TEXT NOT NULL,
    author TEXT DEFAULT 'Citizen Complainant',
    category TEXT DEFAULT 'General Follow-up',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

ALTER TABLE public.case_follow_up_notes ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can manage their case follow-up notes" ON public.case_follow_up_notes;
CREATE POLICY "Users can manage their case follow-up notes"
    ON public.case_follow_up_notes FOR ALL
    USING (auth.uid() = victim_id)
    WITH CHECK (auth.uid() = victim_id);
