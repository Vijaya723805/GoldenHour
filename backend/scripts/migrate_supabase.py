"""Automated, idempotent Supabase database migration runner for GoldenHour.

Usage:
    python scripts/migrate_supabase.py status [--strict] [--json]
    python scripts/migrate_supabase.py apply [--dry-run] [--json]

Authorisation & Security:
    - Reads credentials exclusively from server-side environment variables / backend/.env.
    - Never silently skips failed migrations or missing DDL credentials.
    - Preserves all existing users, fraud_cases, evidence_files, and case records.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.db.migration_status import (  # noqa: E402
    MIGRATIONS_DIR,
    clear_migration_status_cache,
    extract_supabase_project_ref,
    get_migration_status,
    list_local_migrations,
)

BOOTSTRAP_TRACKING_SQL = """
CREATE TABLE IF NOT EXISTS public.schema_migrations (
    version TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    checksum TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
ALTER TABLE public.schema_migrations ENABLE ROW LEVEL SECURITY;
"""


def _sql_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _build_transactional_sql(sql_body: str, version: str, filename: str, checksum: str) -> str:
    return (
        "BEGIN;\n"
        f"{BOOTSTRAP_TRACKING_SQL}\n"
        f"{sql_body.rstrip()}\n\n"
        "INSERT INTO public.schema_migrations (version, filename, checksum, applied_at)\n"
        f"VALUES ({_sql_literal(version)}, {_sql_literal(filename)}, {_sql_literal(checksum)}, NOW())\n"
        "ON CONFLICT (version) DO UPDATE SET\n"
        "    filename = EXCLUDED.filename,\n"
        "    checksum = EXCLUDED.checksum,\n"
        "    applied_at = NOW();\n"
        "COMMIT;\n"
    )


def _execute_sql_via_management_api(
    project_ref: str, access_token: str, sql: str
) -> None:
    url = f"https://api.supabase.com/v1/projects/{project_ref}/database/query"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
    with httpx.Client(timeout=60.0) as client:
        response = client.post(url, headers=headers, json={"query": sql})

    if response.status_code >= 400:
        raise RuntimeError(
            f"Supabase Management API returned HTTP {response.status_code}: {response.text}"
        )

    try:
        payload = response.json()
        if isinstance(payload, dict) and payload.get("error"):
            raise RuntimeError(f"SQL execution error: {payload['error']}")
    except ValueError:
        pass


def _execute_sql_via_psql(db_url: str, sql: str, label: str) -> None:
    psql_bin = shutil.which("psql")
    if not psql_bin:
        raise RuntimeError(
            "`psql` executable not found on PATH while SUPABASE_DB_URL/DATABASE_URL is configured."
        )
    proc = subprocess.run(
        [psql_bin, db_url, "-v", "ON_ERROR_STOP=1", "-X", "-q"],
        input=sql,
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        stderr = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(f"psql failed applying {label} (exit {proc.returncode}): {stderr}")


def _resolve_ddl_runner() -> Optional[Dict[str, str]]:
    access_token = (
        os.getenv("SUPABASE_ACCESS_TOKEN") or settings.SUPABASE_ACCESS_TOKEN or ""
    ).strip()
    project_ref = extract_supabase_project_ref()
    if access_token and project_ref:
        return {
            "kind": "management_api",
            "project_ref": project_ref,
            "access_token": access_token,
        }

    db_url = (
        os.getenv("SUPABASE_DB_URL")
        or os.getenv("DATABASE_URL")
        or settings.SUPABASE_DB_URL
        or settings.DATABASE_URL
        or ""
    ).strip()
    if db_url:
        return {"kind": "psql", "db_url": db_url}

    return None


def _print_status_report(status: Dict[str, Any]) -> None:
    print("=== GoldenHour Supabase Migration Status ===")
    print(f"Overall Status      : {status['status']}")
    print(f"Connected           : {status['connected']}")
    print(f"Project Ref         : {status.get('project_ref') or 'unknown'}")
    print(f"Migrations Dir      : {status['migrations_dir']}")
    print(f"DDL Credentials Set : {status['ddl_credentials_configured']}")
    print(f"Local Migrations    : {len(status['local_migrations'])} -> {status['local_migrations']}")
    print(
        f"Applied Migrations  : {len(status['applied_migrations'])} -> "
        f"{[m['filename'] for m in status['applied_migrations']]}"
    )
    print(f"Pending Migrations  : {status['pending_migrations']}")
    print(f"Existing Tables ({len(status['existing_tables'])}) : {status['existing_tables']}")
    if status["missing_tables"]:
        print(f"Missing Tables      : {status['missing_tables']}")
    if status["missing_columns"]:
        print(f"Missing Columns     : {status['missing_columns']}")
    if status["missing_rpcs"]:
        print(f"Missing RPCs        : {status['missing_rpcs']}")
    if status["checksum_mismatches"]:
        print(f"Checksum Mismatches : {status['checksum_mismatches']}")
    if status["errors"]:
        print(f"Errors              : {status['errors']}")


def _print_setup_instructions(status: Dict[str, Any]) -> None:
    print("\n[ACTION REQUIRED] Cannot apply pending DDL migrations automatically.")
    print(
        "Reason: SUPABASE_SERVICE_ROLE_KEY only authorizes PostgREST data/RPC/Storage calls; "
        "it cannot execute raw CREATE TABLE / ALTER TABLE / CREATE FUNCTION / CREATE POLICY DDL."
    )
    print("\nOne-time server-side setup (choose ONE option):")
    print("  Option A (Recommended — zero extra CLI binaries required):")
    print("    1. Generate a Supabase Personal Access Token at https://supabase.com/dashboard/account/tokens")
    print("    2. Add it to server-side `backend/.env`:")
    print("         SUPABASE_ACCESS_TOKEN=sbp_your_token_here")
    print("    3. Run: `.\\venv\\Scripts\\python.exe scripts\\migrate_supabase.py apply`")
    print("  Option B (Direct Postgres connection via psql):")
    print("    1. Install PostgreSQL `psql` client and copy the Postgres connection URI from Supabase Settings -> Database.")
    print("    2. Add to server-side `backend/.env`:")
    print("         SUPABASE_DB_URL=postgresql://postgres:<password>@db.<project-ref>.supabase.co:5432/postgres")
    print("    3. Run: `.\\venv\\Scripts\\python.exe scripts\\migrate_supabase.py apply`")
    print(f"\nPending files in `{MIGRATIONS_DIR}`:")
    for name in status["pending_migrations"]:
        print(f"  - {name}")


def cmd_status(strict: bool, as_json: bool) -> int:
    status = get_migration_status(force_refresh=True)
    if as_json:
        print(json.dumps(status, indent=2))
    else:
        _print_status_report(status)

    if strict and status["status"] != "up_to_date":
        return 2
    if status["status"] in ("error", "checksum_mismatch"):
        return 1
    return 0


def cmd_apply(dry_run: bool, as_json: bool) -> int:
    status = get_migration_status(force_refresh=True)

    if not status["connected"]:
        if as_json:
            print(json.dumps(status, indent=2))
        else:
            _print_status_report(status)
        return 1

    if status["checksum_mismatches"]:
        if as_json:
            print(json.dumps(status, indent=2))
        else:
            _print_status_report(status)
            print("\n[ERROR] Migration checksum mismatch detected. Refusing to continue.")
        return 1

    if status["errors"]:
        if as_json:
            print(json.dumps(status, indent=2))
        else:
            _print_status_report(status)
        return 1

    if status["status"] == "up_to_date":
        if as_json:
            print(json.dumps({"applied": [], "status": status}, indent=2))
        else:
            print("Database schema is already up to date. No pending migrations.")
        return 0

    local_by_name = {m["filename"]: m for m in list_local_migrations()}
    pending_files = [
        local_by_name[name]
        for name in status["pending_migrations"]
        if name in local_by_name
    ]

    if dry_run:
        output = {
            "dry_run": True,
            "would_apply": [m["filename"] for m in pending_files],
            "status": status,
        }
        if as_json:
            print(json.dumps(output, indent=2))
        else:
            _print_status_report(status)
            print(f"\n[DRY RUN] Would apply in order: {[m['filename'] for m in pending_files]}")
        return 0

    runner = _resolve_ddl_runner()
    if runner is None:
        if as_json:
            print(
                json.dumps(
                    {
                        "applied": [],
                        "error": "missing_ddl_credentials",
                        "status": status,
                    },
                    indent=2,
                )
            )
        else:
            _print_status_report(status)
            _print_setup_instructions(status)
        return 1

    applied_now: List[str] = []
    for mig in pending_files:
        sql_body = Path(mig["path"]).read_text(encoding="utf-8")
        wrapped_sql = _build_transactional_sql(
            sql_body=sql_body,
            version=mig["version"],
            filename=mig["filename"],
            checksum=mig["checksum"],
        )
        print(f"Applying migration {mig['filename']} via {runner['kind']}...")
        try:
            if runner["kind"] == "management_api":
                _execute_sql_via_management_api(
                    runner["project_ref"], runner["access_token"], wrapped_sql
                )
            else:
                _execute_sql_via_psql(runner["db_url"], wrapped_sql, mig["filename"])
            applied_now.append(mig["filename"])
        except Exception as exc:
            print(f"[ERROR] Migration {mig['filename']} failed: {exc}", file=sys.stderr)
            return 1

    # Ask PostgREST to reload schema cache so newly created tables/RPCs are immediately visible
    try:
        reload_sql = "NOTIFY pgrst, 'reload schema';"
        if runner["kind"] == "management_api":
            _execute_sql_via_management_api(
                runner["project_ref"], runner["access_token"], reload_sql
            )
        else:
            _execute_sql_via_psql(runner["db_url"], reload_sql, "pgrst_reload")
    except Exception as exc:
        print(f"[WARN] Schema cache reload notification failed: {exc}", file=sys.stderr)

    clear_migration_status_cache()
    final_status = get_migration_status(force_refresh=True)
    if as_json:
        print(json.dumps({"applied": applied_now, "status": final_status}, indent=2))
    else:
        print(f"Successfully applied {len(applied_now)} migration(s): {applied_now}")
        _print_status_report(final_status)

    if final_status["status"] != "up_to_date":
        print(
            "[ERROR] Migrations ran, but schema verification still reports incomplete objects.",
            file=sys.stderr,
        )
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="GoldenHour Supabase Migration Manager")
    subparsers = parser.add_subparsers(dest="command", required=True)

    status_parser = subparsers.add_parser("status", help="Inspect live database migration status")
    status_parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero if migrations or schema objects are pending or offline",
    )
    status_parser.add_argument("--json", action="store_true", help="Output JSON")

    apply_parser = subparsers.add_parser("apply", help="Apply pending SQL migrations safely")
    apply_parser.add_argument(
        "--dry-run", action="store_true", help="Show pending migrations without executing DDL"
    )
    apply_parser.add_argument("--json", action="store_true", help="Output JSON")

    args = parser.parse_args()
    if args.command == "status":
        return cmd_status(strict=args.strict, as_json=args.json)
    if args.command == "apply":
        return cmd_apply(dry_run=args.dry_run, as_json=args.json)
    return 1


if __name__ == "__main__":
    sys.exit(main())
