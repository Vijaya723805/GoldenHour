-- ==============================================================================
-- Migration 002: Multi-Role RBAC, Helper Assistance Workflow & R3 Pattern Insights
-- Idempotent and non-destructive: safe to re-run without dropping existing data.
-- ==============================================================================

-- 1. Extend profiles with server-verified roles and helper approval workflow
ALTER TABLE public.profiles ADD COLUMN IF NOT EXISTS role TEXT NOT NULL DEFAULT 'VICTIM' CHECK (role IN ('VICTIM', 'HELPER', 'ADMIN'));
ALTER TABLE public.profiles ADD COLUMN IF NOT EXISTS helper_status TEXT NOT NULL DEFAULT 'NONE' CHECK (helper_status IN ('NONE', 'PENDING', 'APPROVED', 'REJECTED', 'DEACTIVATED'));
ALTER TABLE public.profiles ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE;
ALTER TABLE public.profiles ADD COLUMN IF NOT EXISTS helper_organization TEXT;
ALTER TABLE public.profiles ADD COLUMN IF NOT EXISTS helper_specialization TEXT;
ALTER TABLE public.profiles ADD COLUMN IF NOT EXISTS helper_bio TEXT;
ALTER TABLE public.profiles ADD COLUMN IF NOT EXISTS approved_at TIMESTAMPTZ;
ALTER TABLE public.profiles ADD COLUMN IF NOT EXISTS approved_by UUID;

ALTER TABLE public.fraud_cases ADD COLUMN IF NOT EXISTS is_sample_data BOOLEAN NOT NULL DEFAULT FALSE;

-- 2. Trusted role-checking functions (server-controlled app_metadata first, then profiles.role)
CREATE OR REPLACE FUNCTION public.current_user_role()
RETURNS TEXT AS $$
    SELECT COALESCE(
        NULLIF(auth.jwt() -> 'app_metadata' ->> 'role', ''),
        (SELECT role FROM public.profiles WHERE id = auth.uid() LIMIT 1),
        'VICTIM'
    );
$$ LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public;

CREATE OR REPLACE FUNCTION public.is_approved_helper()
RETURNS BOOLEAN AS $$
    SELECT EXISTS (
        SELECT 1 FROM public.profiles
        WHERE id = auth.uid()
          AND role = 'HELPER'
          AND helper_status = 'APPROVED'
          AND is_active = TRUE
    );
$$ LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public;

-- Generic updated_at trigger function
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Prevent non-admin users from escalating their own role or helper_status on profiles
CREATE OR REPLACE FUNCTION public.prevent_self_privilege_escalation()
RETURNS TRIGGER AS $$
BEGIN
    IF auth.uid() IS NOT NULL AND public.current_user_role() <> 'ADMIN' THEN
        IF NEW.role IS DISTINCT FROM OLD.role
           OR NEW.helper_status IS DISTINCT FROM OLD.helper_status
           OR NEW.is_active IS DISTINCT FROM OLD.is_active
           OR NEW.approved_at IS DISTINCT FROM OLD.approved_at
           OR NEW.approved_by IS DISTINCT FROM OLD.approved_by THEN
            RAISE EXCEPTION 'Forbidden: privilege fields (role, helper_status, is_active) cannot be modified by non-admin users.';
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public;

DROP TRIGGER IF EXISTS trg_profiles_prevent_escalation ON public.profiles;
CREATE TRIGGER trg_profiles_prevent_escalation
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW EXECUTE FUNCTION public.prevent_self_privilege_escalation();

-- Admin RLS extensions on profiles & fraud_cases
DROP POLICY IF EXISTS "Admins can view all profiles" ON public.profiles;
CREATE POLICY "Admins can view all profiles"
    ON public.profiles FOR SELECT
    USING (public.current_user_role() = 'ADMIN');

DROP POLICY IF EXISTS "Admins can update helper approval and status" ON public.profiles;
CREATE POLICY "Admins can update helper approval and status"
    ON public.profiles FOR UPDATE
    USING (public.current_user_role() = 'ADMIN');

DROP POLICY IF EXISTS "Admins can view all fraud cases" ON public.fraud_cases;
CREATE POLICY "Admins can view all fraud cases"
    ON public.fraud_cases FOR SELECT
    USING (public.current_user_role() = 'ADMIN');

-- 3. Victim-Helper Assistance Requests
CREATE TABLE IF NOT EXISTS public.assistance_requests (
    id TEXT DEFAULT gen_random_uuid()::text PRIMARY KEY,
    case_id TEXT REFERENCES public.fraud_cases(id) ON DELETE CASCADE NOT NULL,
    victim_id UUID REFERENCES public.profiles(id) ON DELETE CASCADE NOT NULL,
    assigned_helper_id UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'ACCEPTED', 'REJECTED', 'IN_PROGRESS', 'COMPLETED')),
    victim_message TEXT NOT NULL DEFAULT '',
    urgency_level TEXT NOT NULL DEFAULT 'HIGH' CHECK (urgency_level IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    progress_summary TEXT,
    support_notes JSONB NOT NULL DEFAULT '[]'::jsonb,
    rejected_by_helper_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    accepted_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE public.assistance_requests ADD COLUMN IF NOT EXISTS rejected_by_helper_ids JSONB NOT NULL DEFAULT '[]'::jsonb;

CREATE INDEX IF NOT EXISTS idx_assistance_requests_case_id ON public.assistance_requests(case_id);
CREATE INDEX IF NOT EXISTS idx_assistance_requests_victim_id ON public.assistance_requests(victim_id);
CREATE INDEX IF NOT EXISTS idx_assistance_requests_helper_id ON public.assistance_requests(assigned_helper_id);
CREATE INDEX IF NOT EXISTS idx_assistance_requests_status ON public.assistance_requests(status);

DROP TRIGGER IF EXISTS trg_assistance_requests_updated_at ON public.assistance_requests;
CREATE TRIGGER trg_assistance_requests_updated_at
    BEFORE UPDATE ON public.assistance_requests
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.assistance_requests ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Victims can manage their own assistance requests" ON public.assistance_requests;
CREATE POLICY "Victims can manage their own assistance requests"
    ON public.assistance_requests FOR ALL
    USING (auth.uid() = victim_id)
    WITH CHECK (auth.uid() = victim_id AND public.current_user_role() = 'VICTIM');

DROP POLICY IF EXISTS "Approved helpers can view pending or assigned requests" ON public.assistance_requests;
CREATE POLICY "Approved helpers can view pending or assigned requests"
    ON public.assistance_requests FOR SELECT
    USING (
        public.is_approved_helper()
        AND (status = 'PENDING' OR assigned_helper_id = auth.uid())
    );

DROP POLICY IF EXISTS "Approved helpers can update their assigned requests" ON public.assistance_requests;
CREATE POLICY "Approved helpers can update their assigned requests"
    ON public.assistance_requests FOR UPDATE
    USING (public.is_approved_helper() AND assigned_helper_id = auth.uid())
    WITH CHECK (public.is_approved_helper() AND assigned_helper_id = auth.uid());

DROP POLICY IF EXISTS "Admins can view all assistance requests" ON public.assistance_requests;
CREATE POLICY "Admins can view all assistance requests"
    ON public.assistance_requests FOR SELECT
    USING (public.current_user_role() = 'ADMIN');

-- Approved helpers can view fraud case & evidence ONLY for pending or assigned assistance requests
DROP POLICY IF EXISTS "Helpers can view authorised fraud cases" ON public.fraud_cases;
CREATE POLICY "Helpers can view authorised fraud cases"
    ON public.fraud_cases FOR SELECT
    USING (
        public.is_approved_helper()
        AND EXISTS (
            SELECT 1 FROM public.assistance_requests ar
            WHERE ar.case_id = fraud_cases.id
              AND (ar.status = 'PENDING' OR ar.assigned_helper_id = auth.uid())
        )
    );

DROP POLICY IF EXISTS "Helpers can view authorised evidence files" ON public.evidence_files;
CREATE POLICY "Helpers can view authorised evidence files"
    ON public.evidence_files FOR SELECT
    USING (
        public.is_approved_helper()
        AND EXISTS (
            SELECT 1 FROM public.assistance_requests ar
            WHERE ar.case_id = evidence_files.case_id
              AND (ar.status = 'PENDING' OR ar.assigned_helper_id = auth.uid())
        )
    );

-- 4. Helper Proposals
CREATE TABLE IF NOT EXISTS public.assistance_proposals (
    id TEXT DEFAULT gen_random_uuid()::text PRIMARY KEY,
    request_id TEXT REFERENCES public.assistance_requests(id) ON DELETE CASCADE NOT NULL,
    case_id TEXT REFERENCES public.fraud_cases(id) ON DELETE CASCADE NOT NULL,
    helper_id UUID REFERENCES public.profiles(id) ON DELETE CASCADE NOT NULL,
    proposed_actions TEXT NOT NULL,
    guidance_notes TEXT NOT NULL DEFAULT '',
    estimated_timeline TEXT NOT NULL DEFAULT 'Within 2 hours',
    status TEXT NOT NULL DEFAULT 'SUBMITTED' CHECK (status IN ('SUBMITTED', 'ACKNOWLEDGED', 'IN_PROGRESS', 'COMPLETED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_assistance_proposals_request_id ON public.assistance_proposals(request_id);
CREATE INDEX IF NOT EXISTS idx_assistance_proposals_helper_id ON public.assistance_proposals(helper_id);

DROP TRIGGER IF EXISTS trg_assistance_proposals_updated_at ON public.assistance_proposals;
CREATE TRIGGER trg_assistance_proposals_updated_at
    BEFORE UPDATE ON public.assistance_proposals
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.assistance_proposals ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Helpers can manage their own proposals" ON public.assistance_proposals;
CREATE POLICY "Helpers can manage their own proposals"
    ON public.assistance_proposals FOR ALL
    USING (public.is_approved_helper() AND auth.uid() = helper_id)
    WITH CHECK (public.is_approved_helper() AND auth.uid() = helper_id);

DROP POLICY IF EXISTS "Victims can view proposals for their requests" ON public.assistance_proposals;
CREATE POLICY "Victims can view proposals for their requests"
    ON public.assistance_proposals FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.assistance_requests ar
            WHERE ar.id = assistance_proposals.request_id
              AND ar.victim_id = auth.uid()
        )
    );

DROP POLICY IF EXISTS "Admins can view all proposals" ON public.assistance_proposals;
CREATE POLICY "Admins can view all proposals"
    ON public.assistance_proposals FOR SELECT
    USING (public.current_user_role() = 'ADMIN');

-- 5. Victim-Helper Communication Messages
CREATE TABLE IF NOT EXISTS public.assistance_messages (
    id TEXT DEFAULT gen_random_uuid()::text PRIMARY KEY,
    request_id TEXT REFERENCES public.assistance_requests(id) ON DELETE CASCADE NOT NULL,
    sender_id UUID REFERENCES public.profiles(id) ON DELETE CASCADE NOT NULL,
    sender_role TEXT NOT NULL CHECK (sender_role IN ('VICTIM', 'HELPER', 'ADMIN')),
    sender_name TEXT NOT NULL,
    message_text TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_assistance_messages_request_id ON public.assistance_messages(request_id);
CREATE INDEX IF NOT EXISTS idx_assistance_messages_sender_id ON public.assistance_messages(sender_id);

ALTER TABLE public.assistance_messages ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Participants can read and send assistance messages" ON public.assistance_messages;
CREATE POLICY "Participants can read and send assistance messages"
    ON public.assistance_messages FOR ALL
    USING (
        public.current_user_role() = 'ADMIN'
        OR EXISTS (
            SELECT 1 FROM public.assistance_requests ar
            WHERE ar.id = assistance_messages.request_id
              AND (ar.victim_id = auth.uid() OR ar.assigned_helper_id = auth.uid())
        )
    )
    WITH CHECK (
        auth.uid() = sender_id
        AND EXISTS (
            SELECT 1 FROM public.assistance_requests ar
            WHERE ar.id = assistance_messages.request_id
              AND (ar.victim_id = auth.uid() OR ar.assigned_helper_id = auth.uid())
        )
    );

-- 6. Atomic Acceptance RPC (prevents concurrent duplicate helper assignment)
CREATE OR REPLACE FUNCTION public.accept_assistance_request(
    p_request_id TEXT,
    p_helper_id UUID,
    p_proposal_id TEXT DEFAULT NULL
)
RETURNS SETOF public.assistance_requests AS $$
DECLARE
    v_req public.assistance_requests%ROWTYPE;
    v_helper_ok BOOLEAN;
    v_prop_exists BOOLEAN;
BEGIN
    IF auth.uid() IS NOT NULL AND auth.uid() <> p_helper_id THEN
        RAISE EXCEPTION 'Unauthorized: caller identity does not match helper_id' USING ERRCODE = '42501';
    END IF;

    SELECT EXISTS (
        SELECT 1 FROM public.profiles
        WHERE id = p_helper_id
          AND role = 'HELPER'
          AND helper_status = 'APPROVED'
          AND is_active = TRUE
    ) INTO v_helper_ok;

    IF NOT v_helper_ok THEN
        RAISE EXCEPTION 'Forbidden: helper account is not approved or is inactive' USING ERRCODE = '42501';
    END IF;

    SELECT * INTO v_req
    FROM public.assistance_requests
    WHERE id = p_request_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Assistance request not found' USING ERRCODE = 'P0002';
    END IF;

    IF v_req.status <> 'PENDING' OR v_req.assigned_helper_id IS NOT NULL THEN
        RAISE EXCEPTION 'Conflict: assistance request is already % and cannot be accepted', v_req.status USING ERRCODE = '23505';
    END IF;

    IF p_proposal_id IS NOT NULL THEN
        SELECT EXISTS (
            SELECT 1 FROM public.assistance_proposals
            WHERE id = p_proposal_id AND request_id = p_request_id
        ) INTO v_prop_exists;

        IF NOT v_prop_exists THEN
            RAISE EXCEPTION 'Selected proposal does not belong to this assistance request' USING ERRCODE = '22023';
        END IF;

        UPDATE public.assistance_proposals
        SET status = 'ACKNOWLEDGED', updated_at = NOW()
        WHERE id = p_proposal_id;
    END IF;

    RETURN QUERY
    UPDATE public.assistance_requests
    SET assigned_helper_id = p_helper_id,
        status = 'ACCEPTED',
        accepted_at = NOW(),
        updated_at = NOW()
    WHERE id = p_request_id
      AND status = 'PENDING'
      AND assigned_helper_id IS NULL
    RETURNING *;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public;

REVOKE ALL ON FUNCTION public.accept_assistance_request(TEXT, UUID, TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.accept_assistance_request(TEXT, UUID, TEXT) TO authenticated, service_role;

-- 7. R3 Fraud Pattern Clusters & Awareness Alerts
CREATE TABLE IF NOT EXISTS public.r3_pattern_clusters (
    id TEXT PRIMARY KEY,
    cluster_name TEXT NOT NULL,
    pattern_type TEXT NOT NULL,
    shared_characteristics JSONB NOT NULL DEFAULT '[]'::jsonb,
    upi_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    case_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    case_numbers JSONB NOT NULL DEFAULT '[]'::jsonb,
    cluster_size INT NOT NULL DEFAULT 0,
    total_amount NUMERIC(14, 2) NOT NULL DEFAULT 0.0,
    severity TEXT NOT NULL DEFAULT 'HIGH',
    is_new_pattern BOOLEAN NOT NULL DEFAULT FALSE,
    detected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE public.r3_pattern_clusters ADD COLUMN IF NOT EXISTS case_numbers JSONB NOT NULL DEFAULT '[]'::jsonb;

CREATE INDEX IF NOT EXISTS idx_r3_pattern_clusters_type ON public.r3_pattern_clusters(pattern_type);
CREATE INDEX IF NOT EXISTS idx_fraud_cases_beneficiary_upi ON public.fraud_cases(beneficiary_upi_id);

DROP TRIGGER IF EXISTS trg_r3_clusters_updated_at ON public.r3_pattern_clusters;
CREATE TRIGGER trg_r3_clusters_updated_at
    BEFORE UPDATE ON public.r3_pattern_clusters
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.r3_pattern_clusters ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Admins can manage r3 clusters" ON public.r3_pattern_clusters;
CREATE POLICY "Admins can manage r3 clusters"
    ON public.r3_pattern_clusters FOR ALL
    USING (public.current_user_role() = 'ADMIN')
    WITH CHECK (public.current_user_role() = 'ADMIN');

CREATE TABLE IF NOT EXISTS public.r3_awareness_alerts (
    id TEXT PRIMARY KEY,
    pattern_signature TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    recommended_action TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'HIGH' CHECK (severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    cluster_id TEXT REFERENCES public.r3_pattern_clusters(id) ON DELETE SET NULL,
    related_upi_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    related_case_count INT NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_r3_awareness_alerts_active ON public.r3_awareness_alerts(is_active);
CREATE INDEX IF NOT EXISTS idx_r3_awareness_alerts_signature ON public.r3_awareness_alerts(pattern_signature);

DROP TRIGGER IF EXISTS trg_r3_alerts_updated_at ON public.r3_awareness_alerts;
CREATE TRIGGER trg_r3_alerts_updated_at
    BEFORE UPDATE ON public.r3_awareness_alerts
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.r3_awareness_alerts ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Authenticated users can view active awareness alerts" ON public.r3_awareness_alerts;
CREATE POLICY "Authenticated users can view active awareness alerts"
    ON public.r3_awareness_alerts FOR SELECT
    USING (auth.role() = 'authenticated' AND (is_active = TRUE OR public.current_user_role() = 'ADMIN'));

DROP POLICY IF EXISTS "Admins can manage awareness alerts" ON public.r3_awareness_alerts;
CREATE POLICY "Admins can manage awareness alerts"
    ON public.r3_awareness_alerts FOR ALL
    USING (public.current_user_role() = 'ADMIN')
    WITH CHECK (public.current_user_role() = 'ADMIN');
