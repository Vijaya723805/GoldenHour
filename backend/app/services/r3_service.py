import json
import re
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from app.db.supabase_client import db_manager
from app.schemas.r3 import (
    AwarenessAlert,
    PatternCluster,
    R3InsightsResponse,
    UnclusteredCaseSummary,
    UpiCheckResponse,
    UpiMatchCaseRef,
)
from app.services.auth_service import auth_service
from app.services.dashboard_service import dashboard_service

R3_STORE_FILE = Path(__file__).resolve().parent.parent.parent / "uploads" / "r3_store.json"

# Pattern definitions used to detect genuine shared fraud characteristics without forcing unrelated cases
PATTERN_FAMILIES: List[Dict[str, Any]] = [
    {
        "key": "CASHBACK_LOTTERY_SCAM",
        "cluster_name": "Fake Cashback & Lottery Reward Ring",
        "pattern_type": "LOTTERY_REWARD_SCAM",
        "upi_tokens": {"reward", "rewards", "cashback", "bonus", "prize", "lottery", "win", "claim"},
        "text_tokens": {"cashback", "reward", "lottery", "prize", "scratch", "won", "claim", "bonus"},
        "categories": {"LOTTERY_REWARD_SCAM", "CASHBACK_SCAM", "REWARD_SCAM"},
        "recommended_action": "Never click reward/cashback links or approve collect requests to receive money. Verify offers only inside official bank/UPI apps.",
        "severity": "HIGH",
    },
    {
        "key": "OLX_MARKETPLACE_QR_SCAM",
        "cluster_name": "OLX & Marketplace QR Collect Scam Network",
        "pattern_type": "QR_CODE_SCAM",
        "upi_tokens": {"olx", "army", "qr", "seller", "buyer", "market", "deal"},
        "text_tokens": {"olx", "qr", "scan", "receive", "army", "marketplace", "quikr", "buyer", "advance"},
        "categories": {"QR_CODE_SCAM", "OLX_QR_SCAM", "MARKETPLACE_SCAM", "IMPERSONATION_SCAM"},
        "recommended_action": "Scanning a QR code or entering your UPI PIN ONLY sends money—it is never required to receive payment.",
        "severity": "CRITICAL",
    },
    {
        "key": "KYC_BANK_PHISHING",
        "cluster_name": "Fake Bank KYC & Account Freeze Phishing",
        "pattern_type": "KYC_PHISHING",
        "upi_tokens": {"kyc", "verify", "compliance", "rbi", "sbi", "hdfc", "icici", "axis", "desk", "support", "helpline"},
        "text_tokens": {"kyc", "blocked", "freeze", "suspend", "pan", "anydesk", "teamviewer", "verification", "expired"},
        "categories": {"KYC_PHISHING", "PHISHING", "REMOTE_ACCESS_SCAM", "BANK_IMPERSONATION"},
        "recommended_action": "Banks and RBI never ask for KYC updates via UPI transfers or screen-sharing apps like AnyDesk/TeamViewer.",
        "severity": "CRITICAL",
    },
]


class R3Service:
    def __init__(self):
        self._clusters: Dict[str, PatternCluster] = {}
        self._alerts: Dict[str, AwarenessAlert] = {}
        self._load_store()

    def _load_store(self) -> None:
        if R3_STORE_FILE.exists():
            try:
                data = json.loads(R3_STORE_FILE.read_text(encoding="utf-8"))
                for cid, raw in data.get("clusters", {}).items():
                    self._clusters[cid] = PatternCluster(**raw)
                for aid, raw in data.get("alerts", {}).items():
                    self._alerts[aid] = AwarenessAlert(**raw)
            except Exception as e:
                print(f"[R3Service] Could not load r3_store.json: {e}")

    def _save_store(self) -> None:
        try:
            R3_STORE_FILE.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "clusters": {
                    k: (v.model_dump() if hasattr(v, "model_dump") else v.dict())
                    for k, v in self._clusters.items()
                },
                "alerts": {
                    k: (v.model_dump() if hasattr(v, "model_dump") else v.dict())
                    for k, v in self._alerts.items()
                },
            }
            R3_STORE_FILE.write_text(json.dumps(payload, default=str, indent=2), encoding="utf-8")
        except Exception as e:
            print(f"[R3Service] Could not save r3_store.json: {e}")

    def _load_all_cases(self) -> List[Dict[str, Any]]:
        """Loads all fraud cases from Supabase (when connected) merged with local store."""
        by_id: Dict[str, Dict[str, Any]] = {}

        client = db_manager.admin_client or db_manager.client
        if db_manager.is_connected and client:
            try:
                rows = (
                    client.table("fraud_cases")
                    .select("*")
                    .order("created_at", desc=True)
                    .execute()
                    .data
                    or []
                )
                for r in rows:
                    cid = str(r.get("id"))
                    local_case = dashboard_service._cases.get(cid)
                    by_id[cid] = {
                        "id": cid,
                        "case_number": r.get("case_number") or cid,
                        "victim_id": str(r.get("victim_id") or ""),
                        "title": r.get("title") or "Untitled Case",
                        "fraud_category": r.get("fraud_category") or "OTHER",
                        "fraud_description": r.get("fraud_description") or "",
                        "incident_date": r.get("incident_date") or r.get("created_at"),
                        "transaction_id_utr": r.get("transaction_id_utr"),
                        "amount_lost": float(r.get("amount_lost") or 0.0),
                        "beneficiary_upi_id": (r.get("beneficiary_upi_id") or "").strip() or None,
                        "beneficiary_bank": r.get("beneficiary_bank"),
                        "app_used": r.get("app_used") or (getattr(local_case, "app_used", None) if local_case else None),
                        "status": r.get("status") or "REVIEW_PENDING",
                        "is_sample_data": bool(r.get("is_sample_data", False))
                        or str(r.get("case_number") or "").startswith("GH-R3-"),
                        "created_at": r.get("created_at"),
                        "updated_at": r.get("updated_at"),
                    }
            except Exception as e:
                print(f"[R3Service] Supabase fraud_cases read warning: {e}")

        # Merge local cases (preserving any local-only or offline cases)
        for cid, c in dashboard_service._cases.items():
            if cid not in by_id:
                inc_dt = getattr(c, "incident_date", None) or c.created_at
                inc_str = inc_dt.isoformat() if hasattr(inc_dt, "isoformat") else str(inc_dt or "")
                cr_str = c.created_at.isoformat() if hasattr(c.created_at, "isoformat") else str(c.created_at or "")
                up_str = c.updated_at.isoformat() if hasattr(c.updated_at, "isoformat") else str(c.updated_at or "")
                by_id[cid] = {
                    "id": c.id,
                    "case_number": c.case_number,
                    "victim_id": c.victim_id,
                    "title": c.title,
                    "fraud_category": c.fraud_category,
                    "fraud_description": getattr(c, "fraud_description", "") or "",
                    "incident_date": inc_str,
                    "transaction_id_utr": c.transaction_id_utr,
                    "amount_lost": float(c.amount_lost or 0.0),
                    "beneficiary_upi_id": (c.beneficiary_upi_id or "").strip() or None,
                    "beneficiary_bank": c.beneficiary_bank,
                    "app_used": getattr(c, "app_used", None),
                    "status": c.status.value if hasattr(c.status, "value") else str(c.status),
                    "is_sample_data": bool(getattr(c, "is_sample_data", False))
                    or str(c.case_number or "").startswith("GH-R3-"),
                    "created_at": cr_str,
                    "updated_at": up_str,
                }

        return list(by_id.values())

    @staticmethod
    def _tokenize(text: str) -> Set[str]:
        return set(re.findall(r"[a-z0-9]+", (text or "").lower()))

    # ------------------------------------------------------------------
    # R3.1: Check Payee UPI ID Against Previous Fraud Reports
    # ------------------------------------------------------------------
    def check_payee_upi(
        self, upi_id: str, exclude_case_id: Optional[str] = None
    ) -> UpiCheckResponse:
        normalized = (upi_id or "").strip().lower()
        if not normalized or "@" not in normalized:
            return UpiCheckResponse(
                upi_id=normalized,
                match_count=0,
                total_amount_reported=0.0,
                risk_level="CLEAR",
                summary_message="Enter a valid UPI ID (e.g. name@bank) to check prior fraud reports.",
                matching_cases=[],
            )

        cases = self._load_all_cases()
        matches: List[UpiMatchCaseRef] = []
        total_amt = 0.0

        for c in cases:
            if exclude_case_id and c["id"] == exclude_case_id:
                continue
            cand_upi = (c.get("beneficiary_upi_id") or "").strip().lower()
            if cand_upi == normalized:
                amt = float(c.get("amount_lost") or 0.0)
                total_amt += amt
                matches.append(
                    UpiMatchCaseRef(
                        case_id=c["id"],
                        case_number=c["case_number"],
                        title=c["title"],
                        fraud_category=c["fraud_category"],
                        amount_lost=amt,
                        status=c["status"],
                        incident_date=str(c.get("incident_date") or c.get("created_at") or ""),
                        is_sample_data=bool(c.get("is_sample_data", False)),
                    )
                )

        count = len(matches)
        if count >= 3:
            risk = "CRITICAL"
            summary = f"CRITICAL ALERT: '{normalized}' has been reported in {count} prior fraud cases totaling ₹{total_amt:,.2f}."
        elif count == 2:
            risk = "HIGH"
            summary = f"HIGH RISK: '{normalized}' matches {count} prior fraud reports totaling ₹{total_amt:,.2f}."
        elif count == 1:
            risk = "WARNING"
            summary = f"WARNING: '{normalized}' was previously reported in 1 fraud case (₹{total_amt:,.2f})."
        else:
            risk = "CLEAR"
            summary = f"No prior fraud reports found for '{normalized}' in GoldenHour records."

        return UpiCheckResponse(
            upi_id=normalized,
            match_count=count,
            total_amount_reported=round(total_amt, 2),
            risk_level=risk,
            summary_message=summary,
            matching_cases=matches,
        )

    # ------------------------------------------------------------------
    # R3.2 & R3.3: Genuine Pattern Clustering & Awareness Alerts
    # ------------------------------------------------------------------
    def _classify_case_pattern(
        self, case: Dict[str, Any], upi_counts: Dict[str, int]
    ) -> Optional[Tuple[Dict[str, Any], List[str]]]:
        """
        Determines if a case genuinely belongs to a known fraud pattern family.
        Requires at least 2 independent matching signals (e.g., category + UPI token,
        or UPI token + text keyword, or category + text keyword) so unrelated cases
        are NEVER forced into clusters.
        """
        upi = (case.get("beneficiary_upi_id") or "").strip().lower()
        upi_user = upi.split("@")[0] if "@" in upi else upi
        upi_tokens = self._tokenize(upi_user)
        text_tokens = self._tokenize(f"{case.get('title', '')} {case.get('fraud_description', '')}")
        cat = (case.get("fraud_category") or "").strip().upper()

        best_family = None
        best_signals: List[str] = []
        best_score = 0

        for fam in PATTERN_FAMILIES:
            signals: List[str] = []
            score = 0

            if cat in fam["categories"]:
                score += 1
                signals.append(f"Category: {cat}")

            matched_upi = sorted(upi_tokens & fam["upi_tokens"])
            if matched_upi:
                score += 1
                signals.append(f"UPI handle keywords: {', '.join(matched_upi)}")

            matched_text = sorted(text_tokens & fam["text_tokens"])
            if matched_text:
                score += 1
                signals.append(f"Modus operandi keywords: {', '.join(matched_text[:4])}")

            if score >= 2 and score > best_score:
                best_score = score
                best_family = fam
                best_signals = signals

        if best_family:
            return best_family, best_signals

        # Fallback: exact repeated UPI ID across >= 2 cases forms its own genuine UPI-reuse cluster
        if upi and upi_counts.get(upi, 0) >= 2:
            dyn_fam = {
                "key": f"REPEATED_UPI_{upi}",
                "cluster_name": f"Repeated Payee UPI Ring ({upi})",
                "pattern_type": "REPEATED_PAYEE_UPI",
                "recommended_action": f"Block and report transactions to {upi}; multiple independent victims reported this exact payee.",
                "severity": "HIGH",
            }
            return dyn_fam, [f"Identical Payee UPI ID reported {upi_counts[upi]} times: {upi}"]

        return None

    def analyze_patterns_and_alerts(self, persist: bool = True) -> R3InsightsResponse:
        cases = self._load_all_cases()
        sample_count = sum(1 for c in cases if c.get("is_sample_data"))

        upi_counts: Dict[str, int] = defaultdict(int)
        for c in cases:
            u = (c.get("beneficiary_upi_id") or "").strip().lower()
            if u:
                upi_counts[u] += 1

        grouped: Dict[str, Dict[str, Any]] = {}
        unclustered: List[UnclusteredCaseSummary] = []

        for c in cases:
            res = self._classify_case_pattern(c, upi_counts)
            if not res:
                unclustered.append(
                    UnclusteredCaseSummary(
                        case_id=c["id"],
                        case_number=c["case_number"],
                        title=c["title"],
                        fraud_category=c["fraud_category"],
                        beneficiary_upi_id=c.get("beneficiary_upi_id"),
                        amount_lost=float(c.get("amount_lost") or 0.0),
                        reason="Distinct one-off pattern with insufficient shared traits to cluster reliably.",
                    )
                )
                continue

            fam, signals = res
            key = fam["key"]
            if key not in grouped:
                grouped[key] = {
                    "family": fam,
                    "cases": [],
                    "signals": set(),
                    "upi_ids": set(),
                    "handles": defaultdict(int),
                    "total_amount": 0.0,
                }
            g = grouped[key]
            g["cases"].append(c)
            g["signals"].update(signals)
            u = (c.get("beneficiary_upi_id") or "").strip().lower()
            if u:
                g["upi_ids"].add(u)
                if "@" in u:
                    g["handles"]["@" + u.split("@", 1)[1]] += 1
            g["total_amount"] += float(c.get("amount_lost") or 0.0)

        now = datetime.now(timezone.utc)
        clusters: List[PatternCluster] = []
        new_clusters: List[PatternCluster] = []

        for key, g in grouped.items():
            grp_cases = g["cases"]
            # Do not force small/unrelated pairs unless exact UPI reuse
            min_size = 2 if key.startswith("REPEATED_UPI_") else 3
            if len(grp_cases) < min_size:
                for c in grp_cases:
                    unclustered.append(
                        UnclusteredCaseSummary(
                            case_id=c["id"],
                            case_number=c["case_number"],
                            title=c["title"],
                            fraud_category=c["fraud_category"],
                            beneficiary_upi_id=c.get("beneficiary_upi_id"),
                            amount_lost=float(c.get("amount_lost") or 0.0),
                            reason=f"Below minimum cluster size ({len(grp_cases)}/{min_size}) for reliable grouping.",
                        )
                    )
                continue

            fam = g["family"]
            cluster_id = f"cluster_{key.lower()}"
            existing_cluster = self._clusters.get(cluster_id)
            is_new = existing_cluster is None or existing_cluster.cluster_size < len(grp_cases)

            top_handles = [h for h, _ in sorted(g["handles"].items(), key=lambda x: -x[1])[:3]]
            characteristics = sorted(g["signals"])[:5]
            if top_handles:
                characteristics.append(f"Common UPI handles: {', '.join(top_handles)}")

            cluster_obj = PatternCluster(
                id=cluster_id,
                cluster_name=fam["cluster_name"],
                pattern_type=fam["pattern_type"],
                shared_characteristics=characteristics,
                upi_ids=sorted(g["upi_ids"]),
                case_ids=[c["id"] for c in grp_cases],
                case_numbers=[c["case_number"] for c in grp_cases],
                cluster_size=len(grp_cases),
                total_amount=round(g["total_amount"], 2),
                severity=fam["severity"],
                is_new_pattern=existing_cluster is None,
                detected_at=existing_cluster.detected_at if existing_cluster else now,
                updated_at=now,
            )
            clusters.append(cluster_obj)
            if cluster_obj.is_new_pattern or is_new:
                new_clusters.append(cluster_obj)

            if persist:
                self._clusters[cluster_id] = cluster_obj
                self._upsert_awareness_alert_for_cluster(cluster_obj, fam["recommended_action"], now)

        # Also check for repeated UPI IDs (>= 2 cases) across any cluster to emit deduplicated UPI alerts
        if persist:
            for upi_id, cnt in upi_counts.items():
                if cnt >= 2:
                    sig = f"UPI_REPEAT:{upi_id}"
                    if sig not in self._alerts:
                        amt_sum = sum(
                            float(c.get("amount_lost") or 0.0)
                            for c in cases
                            if (c.get("beneficiary_upi_id") or "").strip().lower() == upi_id
                        )
                        alert = AwarenessAlert(
                            id=f"alert_{uuid.uuid4().hex[:10]}",
                            pattern_signature=sig,
                            title=f"Repeated Fraud Payee Detected: {upi_id}",
                            summary=f"Payee UPI ID '{upi_id}' has been reported in {cnt} fraud cases totaling ₹{amt_sum:,.2f}.",
                            recommended_action=f"Do NOT send funds or approve collect requests from '{upi_id}'. Report immediately on 1930.",
                            severity="CRITICAL" if cnt >= 3 else "HIGH",
                            cluster_id=None,
                            related_upi_ids=[upi_id],
                            related_case_count=cnt,
                            is_active=True,
                            created_at=now,
                            updated_at=now,
                        )
                        self._alerts[sig] = alert
                    else:
                        self._alerts[sig].related_case_count = cnt
                        self._alerts[sig].updated_at = now

            self._sync_r3_to_supabase(clusters, list(self._alerts.values()))
            self._save_store()

        clusters.sort(key=lambda cl: cl.cluster_size, reverse=True)
        alerts_list = sorted(self._alerts.values(), key=lambda a: a.created_at, reverse=True)

        return R3InsightsResponse(
            total_cases_analyzed=len(cases),
            sample_case_count=sample_count,
            has_sample_data=sample_count > 0,
            clusters=clusters,
            unclustered_cases=unclustered,
            unclustered_count=len(unclustered),
            newly_detected_patterns=new_clusters,
            alerts=alerts_list,
        )

    def _upsert_awareness_alert_for_cluster(
        self, cluster: PatternCluster, recommended_action: str, now: datetime
    ) -> None:
        sig = f"CLUSTER:{cluster.id}"
        existing = self._alerts.get(sig)
        if existing:
            # Deduplicate: update counts/UPIs without creating a second alert
            existing.related_case_count = cluster.cluster_size
            existing.related_upi_ids = cluster.upi_ids
            existing.summary = (
                f"{cluster.cluster_size} fraud cases (₹{cluster.total_amount:,.2f} total) share this pattern "
                f"across {len(cluster.upi_ids)} reported UPI IDs."
            )
            existing.updated_at = now
            return

        self._alerts[sig] = AwarenessAlert(
            id=f"alert_{uuid.uuid4().hex[:10]}",
            pattern_signature=sig,
            title=f"Emerging Pattern Alert: {cluster.cluster_name}",
            summary=(
                f"{cluster.cluster_size} fraud cases (₹{cluster.total_amount:,.2f} total) share this pattern "
                f"across {len(cluster.upi_ids)} reported UPI IDs."
            ),
            recommended_action=recommended_action,
            severity=cluster.severity,
            cluster_id=cluster.id,
            related_upi_ids=cluster.upi_ids,
            related_case_count=cluster.cluster_size,
            is_active=True,
            created_at=now,
            updated_at=now,
        )

    def _sync_r3_to_supabase(
        self, clusters: List[PatternCluster], alerts: List[AwarenessAlert]
    ) -> None:
        client = db_manager.admin_client
        if not (db_manager.is_connected and client):
            return
        try:
            for cl in clusters:
                client.table("r3_pattern_clusters").upsert(
                    {
                        "id": cl.id,
                        "cluster_name": cl.cluster_name,
                        "pattern_type": cl.pattern_type,
                        "shared_characteristics": cl.shared_characteristics,
                        "upi_ids": cl.upi_ids,
                        "case_ids": cl.case_ids,
                        "cluster_size": cl.cluster_size,
                        "total_amount": cl.total_amount,
                        "severity": cl.severity,
                        "is_new_pattern": cl.is_new_pattern,
                        "detected_at": cl.detected_at.isoformat(),
                        "updated_at": cl.updated_at.isoformat(),
                    },
                    on_conflict="id",
                ).execute()
            for al in alerts:
                client.table("r3_awareness_alerts").upsert(
                    {
                        "id": al.id,
                        "pattern_signature": al.pattern_signature,
                        "title": al.title,
                        "summary": al.summary,
                        "recommended_action": al.recommended_action,
                        "severity": al.severity,
                        "cluster_id": al.cluster_id,
                        "related_upi_ids": al.related_upi_ids,
                        "related_case_count": al.related_case_count,
                        "is_active": al.is_active,
                        "created_at": al.created_at.isoformat(),
                        "updated_at": al.updated_at.isoformat(),
                    },
                    on_conflict="pattern_signature",
                ).execute()
        except Exception:
            # Table may not exist yet in Supabase before SQL migration; local r3_store.json remains authoritative
            pass

    def get_awareness_alerts(self, active_only: bool = True) -> List[AwarenessAlert]:
        if not self._alerts:
            self.analyze_patterns_and_alerts(persist=True)
        alerts = list(self._alerts.values())
        if active_only:
            alerts = [a for a in alerts if a.is_active]
        return sorted(alerts, key=lambda a: a.created_at, reverse=True)

    def toggle_alert_status(self, alert_id: str, is_active: bool) -> Optional[AwarenessAlert]:
        for sig, al in self._alerts.items():
            if al.id == alert_id:
                al.is_active = is_active
                al.updated_at = datetime.now(timezone.utc)
                self._save_store()
                self._sync_r3_to_supabase([], [al])
                return al
        return None

    # ------------------------------------------------------------------
    # R3.4: Real Database Analytics & 30-Case Sample Seeder
    # ------------------------------------------------------------------
    @staticmethod
    def _parse_case_dt(case: Dict[str, Any]) -> datetime:
        raw_dt = str(case.get("incident_date") or case.get("created_at") or "")
        if raw_dt:
            try:
                dt = datetime.fromisoformat(raw_dt.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(timezone.utc)
            except Exception:
                pass
        return datetime.now(timezone.utc)

    @staticmethod
    def _resolve_upi_app(case: Dict[str, Any]) -> str:
        explicit = (case.get("app_used") or "").strip()
        if explicit:
            return explicit
        text = f"{case.get('title', '')} {case.get('fraud_description', '')}".lower()
        if "phonepe" in text:
            return "PhonePe"
        if "google pay" in text or "gpay" in text:
            return "Google Pay"
        if "paytm" in text:
            return "Paytm"
        if "bhim" in text:
            return "BHIM"
        if "amazon pay" in text:
            return "Amazon Pay"
        if "whatsapp" in text and "pay" in text:
            return "WhatsApp Pay"
        return "Unspecified"

    def get_admin_analytics(
        self,
        assistance_stats: Optional[Dict[str, Any]] = None,
        range_days: Optional[int] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        dataset: str = "all",
    ) -> Dict[str, Any]:
        insights = self.analyze_patterns_and_alerts(persist=True)
        cases = self._load_all_cases()

        total_cases = len(cases)
        total_amount = round(sum(float(c.get("amount_lost") or 0.0) for c in cases), 2)
        sample_count = sum(1 for c in cases if c.get("is_sample_data"))
        real_count = total_cases - sample_count

        now_utc = datetime.now(timezone.utc)
        today_str = now_utc.strftime("%Y-%m-%d")
        new_cases_today = 0
        fraud_amount_today = 0.0
        for c in cases:
            dt = self._parse_case_dt(c)
            if dt.strftime("%Y-%m-%d") == today_str:
                new_cases_today += 1
                fraud_amount_today = round(fraud_amount_today + float(c.get("amount_lost") or 0.0), 2)

        # Apply dataset & date filters for charts
        ds = (dataset or "all").strip().lower()
        filtered_cases: List[Dict[str, Any]] = []
        start_bound: Optional[datetime] = None
        end_bound: Optional[datetime] = None

        if range_days is not None and range_days > 0:
            start_bound = (now_utc - timedelta(days=range_days - 1)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
        if start_date:
            try:
                start_bound = datetime.fromisoformat(start_date.strip()).replace(
                    hour=0, minute=0, second=0, microsecond=0, tzinfo=timezone.utc
                )
            except Exception:
                pass
        if end_date:
            try:
                end_bound = datetime.fromisoformat(end_date.strip()).replace(
                    hour=23, minute=59, second=59, microsecond=999999, tzinfo=timezone.utc
                )
            except Exception:
                pass

        for c in cases:
            is_sample = bool(c.get("is_sample_data"))
            if ds == "real" and is_sample:
                continue
            if ds == "sample" and not is_sample:
                continue
            dt = self._parse_case_dt(c)
            if start_bound and dt < start_bound:
                continue
            if end_bound and dt > end_bound:
                continue
            filtered_cases.append(c)

        filtered_amount = round(sum(float(c.get("amount_lost") or 0.0) for c in filtered_cases), 2)

        # Daily, weekly, monthly, category, UPI app, and top payee UPI aggregations
        daily_map: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"date": "", "cases": 0, "amount": 0.0})
        weekly_map: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"week": "", "cases": 0, "amount": 0.0})
        monthly_map: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"month": "", "cases": 0, "amount": 0.0})
        category_map: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"category": "", "cases": 0, "amount": 0.0})
        app_map: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"app_name": "", "cases": 0, "amount": 0.0})
        upi_map: Dict[str, Dict[str, Any]] = defaultdict(
            lambda: {"upi_id": "", "report_count": 0, "total_amount": 0.0, "case_numbers": []}
        )

        for c in filtered_cases:
            amt = float(c.get("amount_lost") or 0.0)
            dt = self._parse_case_dt(c)

            day_key = dt.strftime("%Y-%m-%d")
            daily_map[day_key]["date"] = day_key
            daily_map[day_key]["cases"] += 1
            daily_map[day_key]["amount"] = round(daily_map[day_key]["amount"] + amt, 2)

            iso_year, iso_week, _ = dt.isocalendar()
            wk_key = f"{iso_year}-W{iso_week:02d}"
            weekly_map[wk_key]["week"] = wk_key
            weekly_map[wk_key]["cases"] += 1
            weekly_map[wk_key]["amount"] = round(weekly_map[wk_key]["amount"] + amt, 2)

            mo_key = dt.strftime("%Y-%m")
            monthly_map[mo_key]["month"] = mo_key
            monthly_map[mo_key]["cases"] += 1
            monthly_map[mo_key]["amount"] = round(monthly_map[mo_key]["amount"] + amt, 2)

            cat = c.get("fraud_category") or "OTHER"
            category_map[cat]["category"] = cat
            category_map[cat]["cases"] += 1
            category_map[cat]["amount"] = round(category_map[cat]["amount"] + amt, 2)

            app_name = self._resolve_upi_app(c)
            app_map[app_name]["app_name"] = app_name
            app_map[app_name]["cases"] += 1
            app_map[app_name]["amount"] = round(app_map[app_name]["amount"] + amt, 2)

            upi = (c.get("beneficiary_upi_id") or "").strip().lower()
            if upi:
                upi_map[upi]["upi_id"] = upi
                upi_map[upi]["report_count"] += 1
                upi_map[upi]["total_amount"] = round(upi_map[upi]["total_amount"] + amt, 2)
                upi_map[upi]["case_numbers"].append(c["case_number"])

        daily_trends = sorted(daily_map.values(), key=lambda x: x["date"])
        weekly_trends = sorted(weekly_map.values(), key=lambda x: x["week"])
        monthly_trends = sorted(monthly_map.values(), key=lambda x: x["month"])
        top_upis = sorted(
            [u for u in upi_map.values() if u["report_count"] >= 1],
            key=lambda x: (x["report_count"], x["total_amount"]),
            reverse=True,
        )[:10]
        categories = sorted(category_map.values(), key=lambda x: x["cases"], reverse=True)
        upi_apps = sorted(app_map.values(), key=lambda x: x["cases"], reverse=True)

        return {
            "total_cases": total_cases,
            "total_amount": total_amount,
            "new_cases_today": new_cases_today,
            "fraud_amount_today": fraud_amount_today,
            "sample_case_count": sample_count,
            "real_case_count": real_count,
            "has_sample_data": sample_count > 0,
            "filtered_cases": len(filtered_cases),
            "filtered_amount": filtered_amount,
            "applied_filters": {
                "dataset": ds,
                "range_days": range_days,
                "start_date": start_date,
                "end_date": end_date,
            },
            "daily_trends": daily_trends,
            "weekly_trends": weekly_trends,
            "monthly_trends": monthly_trends,
            "top_reported_upis": top_upis,
            "category_breakdown": categories,
            "upi_app_breakdown": upi_apps,
            "clusters": [c.model_dump() for c in insights.clusters],
            "unclustered_count": insights.unclustered_count,
            "newly_detected_patterns": [c.model_dump() for c in insights.newly_detected_patterns],
            "alerts_total": len(insights.alerts),
            "alerts_active": sum(1 for a in insights.alerts if a.is_active),
            "assistance_stats": assistance_stats or {},
        }

    def seed_sample_cases(self) -> Dict[str, Any]:
        """
        Seeds 30 realistic sample fraud cases into the database (Supabase + local fallback)
        forming 3 genuine clusters + 5 unclustered isolated cases across the last 14 days.
        """
        existing = self._load_all_cases()
        existing_numbers = {c["case_number"] for c in existing}

        # Pick a valid victim_id from profiles (so FK constraint in Supabase is satisfied)
        victim_id = None
        client = db_manager.admin_client or db_manager.client
        if db_manager.is_connected and client:
            try:
                p_rows = client.table("profiles").select("id").limit(1).execute().data or []
                if p_rows:
                    victim_id = str(p_rows[0]["id"])
            except Exception:
                pass
        if not victim_id:
            primary = auth_service.get_primary_user()
            victim_id = primary.id if primary else "user_demo_772"

        now = datetime.now(timezone.utc)
        sample_specs: List[Tuple[str, str, str, str, float, str, int, str]] = [
            # Cluster 1: Fake Cashback & Lottery Reward Ring (9 cases)
            ("GH-R3-001", "PhonePe Scratch Cashback Scam", "LOTTERY_REWARD_SCAM", "rewards.claim77@ybl", 4999.0, "Claimed ₹5,000 cashback reward link that triggered UPI collect debit.", 13, "PhonePe"),
            ("GH-R3-002", "Festive Lottery Prize Claim Fraud", "LOTTERY_REWARD_SCAM", "rewards.claim77@ybl", 12500.0, "Received WhatsApp lottery reward message asking to approve cashback request.", 12, "PhonePe"),
            ("GH-R3-003", "GPay Reward Voucher Debit Scam", "LOTTERY_REWARD_SCAM", "rewards.claim77@ybl", 9800.0, "Fake reward scratch card redirected to UPI collect from rewards.claim77@ybl.", 10, "Google Pay"),
            ("GH-R3-004", "Diwali Bonus Cashback Link Fraud", "LOTTERY_REWARD_SCAM", "rewards.claim77@ybl", 15000.0, "Clicked bonus cashback link and lost ₹15,000 via UPI pin approval.", 7, "PhonePe"),
            ("GH-R3-005", "Spin & Win Cashback Trap", "LOTTERY_REWARD_SCAM", "cashback.win99@ybl", 6400.0, "Spin wheel prize popup initiated unauthorized UPI debit for cashback.", 11, "Paytm"),
            ("GH-R3-006", "Merchant Cashback Reward Scam", "LOTTERY_REWARD_SCAM", "cashback.win99@ybl", 8200.0, "Fake cashback offer sent via SMS led to debit to cashback.win99@ybl.", 6, "PhonePe"),
            ("GH-R3-007", "UPI Loyalty Cashback Fraud", "LOTTERY_REWARD_SCAM", "cashback.win99@ybl", 11200.0, "Fraudster promised ₹2,000 reward bonus if ₹11,200 collect was accepted.", 4, "Google Pay"),
            ("GH-R3-008", "Bumper Lottery Claim UPI Scam", "LOTTERY_REWARD_SCAM", "prize.bonus88@okaxis", 24500.0, "Caller claimed victim won lottery prize and tricked into approving UPI mandate.", 3, "Google Pay"),
            ("GH-R3-009", "Instant Reward Bonus Phishing", "LOTTERY_REWARD_SCAM", "prize.bonus88@okaxis", 7500.0, "Reward bonus SMS link triggered debit to prize.bonus88@okaxis.", 1, "BHIM"),

            # Cluster 2: OLX & Marketplace QR Collect Scam Network (8 cases)
            ("GH-R3-010", "OLX Sofa Buyer QR Scan Fraud", "QR_CODE_SCAM", "army.olx.pay@okicici", 18000.0, "Buyer posing as army officer on OLX sent QR code to scan and receive money.", 12, "Google Pay"),
            ("GH-R3-011", "OLX Bike Advance QR Scam", "QR_CODE_SCAM", "army.olx.pay@okicici", 25000.0, "Fake army buyer on OLX asked to scan QR code twice to receive advance.", 9, "PhonePe"),
            ("GH-R3-012", "Marketplace Camera QR Debit", "QR_CODE_SCAM", "army.olx.pay@okicici", 32000.0, "OLX buyer sent QR code claiming scan to receive ₹32,000 payment.", 5, "Google Pay"),
            ("GH-R3-013", "Quikr Laptop QR Collect Scam", "QR_CODE_SCAM", "qr.seller88@paytm", 21500.0, "Marketplace buyer asked to scan QR code on Paytm to verify account.", 11, "Paytm"),
            ("GH-R3-014", "OLX Fridge Buyer QR Fraud", "QR_CODE_SCAM", "qr.seller88@paytm", 14000.0, "Buyer sent QR image on WhatsApp after OLX chat; scanning debited ₹14,000.", 8, "Paytm"),
            ("GH-R3-015", "Secondhand Phone QR Scam", "QR_CODE_SCAM", "qr.seller88@paytm", 16500.0, "OLX buyer requested QR scan for advance token transfer.", 2, "PhonePe"),
            ("GH-R3-016", "OLX Scooty Buyer QR Fraud", "QR_CODE_SCAM", "olx.verify.desk@oksbi", 28000.0, "Fraudulent buyer sent QR code claiming marketplace payment verification.", 4, "BHIM"),
            ("GH-R3-017", "Furniture Sale QR Collect Trap", "QR_CODE_SCAM", "olx.verify.desk@oksbi", 19500.0, "OLX buyer tricked seller into scanning QR code to receive advance.", 0, "Google Pay"),

            # Cluster 3: Fake Bank KYC & Account Freeze Phishing (8 cases)
            ("GH-R3-018", "SBI KYC Expiry Account Block Scam", "KYC_PHISHING", "sbi.kyc.update@ybl", 45000.0, "SMS warned SBI account will freeze today unless KYC updated via AnyDesk.", 13, "PhonePe"),
            ("GH-R3-019", "SBI PAN KYC Verification Fraud", "KYC_PHISHING", "sbi.kyc.update@ybl", 38000.0, "Caller impersonated SBI KYC officer and used TeamViewer to transfer funds.", 8, "Google Pay"),
            ("GH-R3-020", "YONO KYC Freeze Phishing", "KYC_PHISHING", "sbi.kyc.update@ybl", 52000.0, "Fake KYC blocked alert led to UPI transfer to sbi.kyc.update@ybl.", 3, "PhonePe"),
            ("GH-R3-021", "HDFC Account Suspend KYC Scam", "KYC_PHISHING", "hdfc.verify.desk@okhdfcbank", 65000.0, "Fake HDFC verification call warned account freeze without PAN KYC update.", 10, "Google Pay"),
            ("GH-R3-022", "HDFC NetBanking KYC Phishing", "KYC_PHISHING", "hdfc.verify.desk@okhdfcbank", 29000.0, "Installed AnyDesk on caller instruction to complete HDFC KYC verification.", 6, "Paytm"),
            ("GH-R3-023", "HDFC Credit Card KYC Fraud", "KYC_PHISHING", "hdfc.verify.desk@okhdfcbank", 41000.0, "Phishing link claimed HDFC account suspended pending KYC fee.", 1, "Google Pay"),
            ("GH-R3-024", "RBI Compliance Freeze Scam", "KYC_PHISHING", "rbi.compliance@paytm", 85000.0, "Fraudster posed as RBI compliance desk threatening account freeze.", 7, "Paytm"),
            ("GH-R3-025", "Bank KYC Re-Verification Fraud", "KYC_PHISHING", "rbi.compliance@paytm", 34000.0, "Account freeze threat forced urgent KYC verification payment.", 0, "PhonePe"),

            # 5 Unclustered / Diverse Isolated Cases (must NOT be forced into clusters)
            ("GH-R3-026", "Fake Electricity Bill Disconnection", "UTILITY_BILL_SCAM", "bescom.bill.desk91@okaxis", 7800.0, "SMS threatened power cut tonight unless bill paid via unknown link.", 9, "Google Pay"),
            ("GH-R3-027", "Work-From-Home Job Registration Fee", "JOB_SCAM", "hr.recruit.portal44@ibl", 5500.0, "Paid registration deposit for part-time data entry job offer.", 5, "PhonePe"),
            ("GH-R3-028", "Telegram Crypto Doubling Scheme", "INVESTMENT_SCAM", "alpha.crypto.pool@ybl", 50000.0, "Transferred funds to Telegram group promising 2x crypto returns.", 4, "Paytm"),
            ("GH-R3-029", "International Courier Customs Duty", "COURIER_SCAM", "dhl.customs.clear22@oksbi", 22000.0, "Caller claimed parcel held at customs and demanded clearance fee.", 2, "BHIM"),
            ("GH-R3-030", "Instant Personal Loan Processing Fee", "LOAN_SCAM", "quick.finserv.loan@okicici", 11500.0, "Fake loan app collected processing fee upfront and vanished.", 1, "Google Pay"),
        ]

        created_count = 0
        for case_num, title, cat, upi, amt, desc, days_ago, app_used in sample_specs:
            if case_num in existing_numbers:
                continue
            dt = now - timedelta(days=days_ago, hours=(created_count % 8))
            cid = f"case_r3_{case_num.lower().replace('-', '_')}"
            row = {
                "id": cid,
                "case_number": case_num,
                "victim_id": victim_id,
                "title": title,
                "fraud_category": cat,
                "fraud_description": desc,
                "incident_date": dt.isoformat(),
                "transaction_id_utr": f"412890{100000 + created_count:06d}",
                "amount_lost": amt,
                "beneficiary_upi_id": upi,
                "beneficiary_bank": "YES BANK" if upi.endswith("@ybl") else ("ICICI Bank" if "icici" in upi else "SBI"),
                "app_used": app_used,
                "status": "SUBMITTED_TO_CYBER_CELL" if days_ago > 5 else "REVIEW_PENDING",
                "golden_hour_active": days_ago == 0,
                "evidence_count": 1,
                "is_sample_data": True,
                "created_at": dt.isoformat(),
                "updated_at": dt.isoformat(),
            }

            inserted_supa = False
            if db_manager.is_connected and db_manager.admin_client:
                try:
                    db_manager.admin_client.table("fraud_cases").upsert(row, on_conflict="id").execute()
                    inserted_supa = True
                except Exception:
                    # Fallback if optional columns haven't been added yet in Supabase
                    try:
                        row_no_flag = {
                            k: v
                            for k, v in row.items()
                            if k not in ("is_sample_data", "app_used", "sender_upi_id", "beneficiary_name", "extraction_confirmed")
                        }
                        db_manager.admin_client.table("fraud_cases").upsert(row_no_flag, on_conflict="id").execute()
                        inserted_supa = True
                    except Exception as e:
                        print(f"[R3Service] Sample seed supabase warning ({case_num}): {e}")

            if not inserted_supa:
                from app.schemas.dashboard import FraudCaseDetail, CaseStatus
                dashboard_service._cases[cid] = FraudCaseDetail(
                    id=cid,
                    case_number=case_num,
                    victim_id=victim_id,
                    title=title,
                    fraud_category=cat,
                    fraud_description=desc,
                    incident_date=dt.isoformat() if hasattr(dt, "isoformat") else str(dt),
                    transaction_id_utr=row["transaction_id_utr"],
                    amount_lost=amt,
                    beneficiary_upi_id=upi,
                    beneficiary_bank=row["beneficiary_bank"],
                    app_used=app_used,
                    status=CaseStatus(row["status"]),
                    created_at=dt,
                    updated_at=dt,
                    golden_hour_active=row["golden_hour_active"],
                    evidence_count=1,
                    evidence_items=[],
                )
            created_count += 1

        if not (db_manager.is_connected and db_manager.admin_client):
            dashboard_service._save_to_disk()

        already_seeded_count = sum(1 for spec in sample_specs if spec[0] in existing_numbers)
        insights = self.analyze_patterns_and_alerts(persist=True)
        return {
            "seeded_new_cases": created_count,
            "already_seeded_count": already_seeded_count,
            "duplicate_prevented": created_count == 0,
            "total_cases_analyzed": insights.total_cases_analyzed,
            "clusters_detected": len(insights.clusters),
            "unclustered_cases": insights.unclustered_count,
            "alerts_generated": len(insights.alerts),
        }


r3_service = R3Service()
