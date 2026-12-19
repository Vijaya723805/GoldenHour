import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

backend_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(backend_dir))

from app.schemas.dashboard import CreateCaseRequest, ConfirmCaseDetailsRequest
from app.services.dashboard_service import DashboardService
from app.db.supabase_client import db_manager


class FakeSupabaseQuery:
    def __init__(self, client, table_name):
        self.client = client
        self.table_name = table_name
        self.action = "select"
        self.payload = None
        self.filters = {}
        self.row_limit = None
        self.order_field = None
        self.descending = False

    def select(self, *_args, **_kwargs):
        self.action = "select"
        return self

    def insert(self, payload):
        self.action = "insert"
        self.payload = payload
        return self

    def upsert(self, payload, **_kwargs):
        self.action = "upsert"
        self.payload = payload
        return self

    def update(self, payload):
        self.action = "update"
        self.payload = payload
        return self

    def delete(self):
        self.action = "delete"
        return self

    def eq(self, field, value):
        self.filters[field] = value
        return self

    def order(self, field, desc=False):
        self.order_field = field
        self.descending = desc
        return self

    def limit(self, value):
        self.row_limit = value
        return self

    def execute(self):
        rows = self.client.rows.setdefault(self.table_name, [])
        if self.action in ("insert", "upsert"):
            payloads = self.payload if isinstance(self.payload, list) else [self.payload]
            for payload in payloads:
                existing = next(
                    (row for row in rows if row.get("id") == payload.get("id")),
                    None,
                )
                if existing:
                    existing.update(payload)
                else:
                    rows.append(dict(payload))
            return SimpleNamespace(data=[dict(row) for row in payloads])

        matched = [
            row for row in rows
            if all(row.get(field) == value for field, value in self.filters.items())
        ]
        if self.action == "update":
            for row in matched:
                row.update(self.payload)
            return SimpleNamespace(data=[dict(row) for row in matched])
        if self.action == "delete":
            self.client.rows[self.table_name] = [
                row for row in rows if row not in matched
            ]
            return SimpleNamespace(data=matched)
        if self.order_field:
            matched.sort(
                key=lambda row: row.get(self.order_field) or "",
                reverse=self.descending,
            )
        if self.row_limit is not None:
            matched = matched[:self.row_limit]
        return SimpleNamespace(data=[dict(row) for row in matched])


class FakeSupabase:
    def __init__(self):
        self.rows = {"fraud_cases": [], "evidence_files": []}

    def table(self, table_name):
        return FakeSupabaseQuery(self, table_name)


class SupabaseCasePersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.cases_path = Path(self.temp_dir.name) / "cases_store.json"
        self.fake_database = FakeSupabase()
        self.database_patch = patch.object(
            db_manager, "admin_client", self.fake_database
        )
        self.connected_patch = patch.object(db_manager, "is_connected", True)
        self.database_patch.start()
        self.connected_patch.start()
        self.addCleanup(self.database_patch.stop)
        self.addCleanup(self.connected_patch.stop)
        self.addCleanup(self.temp_dir.cleanup)
        self.path_patch = patch(
            "app.services.dashboard_service.CASES_STORE_FILE", self.cases_path
        )
        self.path_patch.start()
        self.addCleanup(self.path_patch.stop)
        self.service = DashboardService()

    def create_request(self):
        return CreateCaseRequest(
            title="UPI payment fraud",
            fraud_category="UNAUTHORIZED_UPI_DEBIT",
            fraud_description="An unauthorized UPI debit was made from my account.",
            amount_lost=1250.0,
            transaction_id_utr="123456789012",
        )

    def test_create_and_read_case_uses_supabase_as_source_of_truth(self):
        created = self.service.create_case("user-uuid", self.create_request())
        self.assertEqual(len(self.fake_database.rows["fraud_cases"]), 1)

        self.service._cases.clear()
        detail = self.service.get_case_detail(created.id, "user-uuid")
        cases = self.service.get_recent_cases("user-uuid")

        self.assertIsNotNone(detail)
        self.assertEqual(detail.id, created.id)
        self.assertEqual(detail.amount_lost, 1250.0)
        self.assertEqual([case.id for case in cases], [created.id])

    def test_confirmed_details_are_updated_in_supabase(self):
        created = self.service.create_case("user-uuid", self.create_request())

        updated = self.service.confirm_case_details(
            created.id,
            "user-uuid",
            ConfirmCaseDetailsRequest(transaction_id_utr="999999999999"),
        )

        self.assertEqual(updated.transaction_id_utr, "999999999999")
        stored = self.fake_database.rows["fraud_cases"][0]
        self.assertEqual(stored["transaction_id_utr"], "999999999999")

    def test_case_evidence_metadata_is_persisted_and_reloaded(self):
        evidence_id = "evidence-1"
        evidence_metadata = {
            "category": "UPI_RECEIPT",
            "original_filename": "receipt.png",
            "sanitized_filename": "receipt.png",
            "file_size": 1024,
            "content_type": "image/png",
            "storage_location": "supabase_private_bucket",
            "local_path": "C:\\uploads\\receipt.png",
            "storage_path": "intake/receipt.png",
        }
        with patch(
            "app.services.dashboard_service.storage_service.get_evidence_meta",
            return_value=evidence_metadata,
        ):
            request = self.create_request()
            request.evidence_ids = [evidence_id]
            created = self.service.create_case("user-uuid", request)

        stored_evidence = self.fake_database.rows["evidence_files"][0]
        self.assertEqual(stored_evidence["case_id"], created.id)
        self.assertEqual(stored_evidence["storage_path"], "intake/receipt.png")

        self.service._cases.clear()
        detail = self.service.get_case_detail(created.id, "user-uuid")
        self.assertEqual(detail.evidence_items[0].id, evidence_id)
        self.assertEqual(detail.evidence_items[0].storage_path, "intake/receipt.png")

    def test_supabase_without_service_role_does_not_report_local_success(self):
        with patch.object(db_manager, "admin_client", None):
            with self.assertRaisesRegex(
                RuntimeError, "SUPABASE_SERVICE_ROLE_KEY is required"
            ):
                self.service.create_case("user-uuid", self.create_request())


if __name__ == "__main__":
    unittest.main()
