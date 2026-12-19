-- ==============================================================================
-- Migration 004 (R4): Security Audit Trail & Least-Privilege Storage/RLS Hardening
-- Idempotent and non-destructive: preserves all existing data and tables.
-- ==============================================================================

-- 1. Append-Only Security Audit Log Table
CREATE TABLE IF NOT EXISTS public.audit_logs (
    id TEXT DEFAULT gen_random_uuid()::text PRIMARY KEY,
    actor_user_id TEXT NOT NULL,
    actor_role TEXT NOT NULL CHECK (actor_role IN ('VICTIM', 'HELPER', 'ADMIN', 'ANONYMOUS', 'SYSTEM')),
    action TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    resource_id TEXT,
    result TEXT NOT NULL CHECK (result IN ('SUCCESS', 'DENIED', 'RATE_LIMITED', 'FAILED', 'ERROR')),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at ON public.audit_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_logs_actor_user_id ON public.audit_logs(actor_user_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_action ON public.audit_logs(action);
CREATE INDEX IF NOT EXISTS idx_audit_logs_result ON public.audit_logs(result);

ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;

-- Admins may inspect audit logs; normal users cannot read, insert, update, or delete.
-- Only backend service_role inserts rows, and explicit trigger blocks UPDATE/DELETE even for privileged sessions unless disabled.
DROP POLICY IF EXISTS "Admins can view audit logs" ON public.audit_logs;
CREATE POLICY "Admins can view audit logs"
    ON public.audit_logs FOR SELECT
    USING (public.current_user_role() = 'ADMIN');

CREATE OR REPLACE FUNCTION public.prevent_audit_log_mutation()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'Audit logs are immutable and cannot be updated or deleted' USING ERRCODE = '42501';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_logs_immutable_update ON public.audit_logs;
CREATE TRIGGER trg_audit_logs_immutable_update
    BEFORE UPDATE ON public.audit_logs
    FOR EACH ROW EXECUTE FUNCTION public.prevent_audit_log_mutation();

DROP TRIGGER IF EXISTS trg_audit_logs_immutable_delete ON public.audit_logs;
CREATE TRIGGER trg_audit_logs_immutable_delete
    BEFORE DELETE ON public.audit_logs
    FOR EACH ROW EXECUTE FUNCTION public.prevent_audit_log_mutation();

-- 2. Enforce private bucket setting on evidence-vault
UPDATE storage.buckets
SET public = false
WHERE id = 'evidence-vault' AND public = true;

-- Ensure approved helpers can read authorised evidence objects via Storage policies when needed
DROP POLICY IF EXISTS "Helpers can read authorised evidence objects" ON storage.objects;
CREATE POLICY "Helpers can read authorised evidence objects"
    ON storage.objects FOR SELECT
    USING (
        bucket_id = 'evidence-vault'
        AND public.is_approved_helper()
        AND EXISTS (
            SELECT 1 FROM public.assistance_requests ar
            WHERE ar.case_id = split_part(name, '/', 1)
              AND (ar.status = 'PENDING' OR ar.assigned_helper_id = auth.uid())
        )
    );
