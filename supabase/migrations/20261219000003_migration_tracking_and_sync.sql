-- ==============================================================================
-- Migration 003: Migration Tracking & Safe Role Backfill from Supabase Auth
-- Preserves all existing profiles, cases, and evidence; only syncs role metadata.
-- ==============================================================================

CREATE TABLE IF NOT EXISTS public.schema_migrations (
    version TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    checksum TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE public.schema_migrations ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Admins can view schema migrations" ON public.schema_migrations;
CREATE POLICY "Admins can view schema migrations"
    ON public.schema_migrations FOR SELECT
    USING (public.current_user_role() = 'ADMIN');

-- Safely backfill role, helper_status, and helper profile fields on existing profiles
-- from server-controlled auth.users.raw_app_meta_data without altering Victim data.
UPDATE public.profiles p
SET
    role = COALESCE(NULLIF(u.raw_app_meta_data ->> 'role', ''), p.role),
    helper_status = COALESCE(NULLIF(u.raw_app_meta_data ->> 'helper_status', ''), p.helper_status),
    is_active = COALESCE((u.raw_app_meta_data ->> 'is_active')::boolean, p.is_active),
    helper_organization = COALESCE(
        NULLIF(u.raw_app_meta_data ->> 'helper_organization', ''),
        NULLIF(u.raw_user_meta_data ->> 'helper_organization', ''),
        p.helper_organization
    ),
    helper_specialization = COALESCE(
        NULLIF(u.raw_app_meta_data ->> 'helper_specialization', ''),
        NULLIF(u.raw_user_meta_data ->> 'helper_specialization', ''),
        p.helper_specialization
    ),
    helper_bio = COALESCE(
        NULLIF(u.raw_app_meta_data ->> 'helper_bio', ''),
        NULLIF(u.raw_user_meta_data ->> 'helper_bio', ''),
        p.helper_bio
    ),
    approved_at = COALESCE(
        NULLIF(u.raw_app_meta_data ->> 'approved_at', '')::timestamptz,
        p.approved_at
    ),
    approved_by = COALESCE(
        NULLIF(u.raw_app_meta_data ->> 'approved_by', '')::uuid,
        p.approved_by
    )
FROM auth.users u
WHERE u.id = p.id
  AND (
      NULLIF(u.raw_app_meta_data ->> 'role', '') IS NOT NULL
      OR NULLIF(u.raw_app_meta_data ->> 'helper_status', '') IS NOT NULL
  );

-- Tag pre-existing GH-R3-* sample cases without affecting real victim reports
UPDATE public.fraud_cases
SET is_sample_data = TRUE
WHERE case_number LIKE 'GH-R3-%'
  AND is_sample_data = FALSE;
