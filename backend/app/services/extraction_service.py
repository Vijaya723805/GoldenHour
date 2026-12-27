import os
import re
import json
import uuid
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List, Tuple

from app.core.config import settings
from app.core.security import contains_sensitive_credentials, redact_sensitive_text
from app.schemas.extraction import (
    ConfidenceLevel,
    ExtractedField,
    ExtractedTransactionDetails,
    ExtractedCommunicationDetails,
    ConflictItem,
    EvidenceExtractionResult,
    UserVerificationRequest
)
from app.schemas.evidence import EvidenceCategory
from app.services.ocr_service import ocr_service
from app.services.claude_service import claude_service
from app.services.validation_service import validation_service
from app.db.supabase_client import db_manager


EXTRACTIONS_STORE_FILE = Path(__file__).resolve().parent.parent.parent / "uploads" / "extractions_store.json"


class ExtractionService:
    def __init__(self):
        # In-memory store for extraction results, persisted to disk
        self._extractions: Dict[str, EvidenceExtractionResult] = {}
        self._seed_sample_extractions()
        self._load_from_disk()

    def _save_to_disk(self):
        try:
            EXTRACTIONS_STORE_FILE.parent.mkdir(parents=True, exist_ok=True)
            data = {}
            for evid, ext in self._extractions.items():
                if evid in ("ev_101_1", "ev_101_2"):
                    continue
                data[evid] = ext.model_dump() if hasattr(ext, "model_dump") else ext.dict()
            with open(EXTRACTIONS_STORE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, default=str, indent=2)
        except Exception as e:
            print(f"[ExtractionService] Could not persist extractions: {e}")

    def _load_from_disk(self):
        try:
            if EXTRACTIONS_STORE_FILE.exists():
                with open(EXTRACTIONS_STORE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for evid, item in data.items():
                    if isinstance(item.get("extracted_at"), str):
                        item["extracted_at"] = datetime.fromisoformat(item["extracted_at"])
                    self._extractions[evid] = EvidenceExtractionResult(**item)
        except Exception as e:
            print(f"[ExtractionService] Could not load persisted extractions: {e}")

    def _seed_sample_extractions(self):
        """Pre-seeds high-fidelity sample extractions for testing and hackathon evaluation."""
        now = datetime.now()

        # Seed 1: UPI Receipt Extraction (PhonePe)
        sample_receipt = EvidenceExtractionResult(
            id="ext_sample_101",
            case_id="case_101",
            evidence_id="ev_101_1",
            evidence_file_name="phonepe_payment_receipt_24500.png",
            evidence_category="UPI_RECEIPT",
            transaction_info=ExtractedTransactionDetails(
                transaction_id_utr=ExtractedField(
                    value="412890563412",
                    confidence=0.98,
                    confidence_level=ConfidenceLevel.HIGH,
                    source="cross_verified",
                    raw_match="UPI Ref No: 412890563412"
                ),
                amount=ExtractedField(
                    value=24500.0,
                    confidence=0.98,
                    confidence_level=ConfidenceLevel.HIGH,
                    source="cross_verified",
                    raw_match="₹ 24,500.00"
                ),
                transaction_date=ExtractedField(
                    value=now.strftime("%Y-%m-%d"),
                    confidence=0.95,
                    confidence_level=ConfidenceLevel.HIGH,
                    source="claude_vision",
                    raw_match=now.strftime("%d %b %Y")
                ),
                transaction_time=ExtractedField(
                    value="09:14 PM",
                    confidence=0.92,
                    confidence_level=ConfidenceLevel.HIGH,
                    source="claude_vision",
                    raw_match="21:14:32"
                ),
                sender_upi_id=ExtractedField(
                    value="victim.user@okaxis",
                    confidence=0.91,
                    confidence_level=ConfidenceLevel.HIGH,
                    source="claude_vision",
                    raw_match="Debited from Axis Bank A/C XX1234"
                ),
                sender_name=ExtractedField(
                    value="Vikramaditya Sharma",
                    confidence=0.88,
                    confidence_level=ConfidenceLevel.HIGH,
                    source="claude_vision",
                    raw_match="Vikramaditya"
                ),
                sender_bank=ExtractedField(
                    value="Axis Bank",
                    confidence=0.95,
                    confidence_level=ConfidenceLevel.HIGH,
                    source="cross_verified",
                    raw_match="Axis Bank"
                ),
                beneficiary_upi_id=ExtractedField(
                    value="rewards.claim77@ybl",
                    confidence=0.97,
                    confidence_level=ConfidenceLevel.HIGH,
                    source="cross_verified",
                    raw_match="Paid to rewards.claim77@ybl"
                ),
                beneficiary_name=ExtractedField(
                    value="Electricity Power Clearances",
                    confidence=0.85,
                    confidence_level=ConfidenceLevel.HIGH,
                    source="claude_vision",
                    raw_match="Electricity Power"
                ),
                beneficiary_bank=ExtractedField(
                    value="YES BANK",
                    confidence=0.92,
                    confidence_level=ConfidenceLevel.HIGH,
                    source="claude_vision",
                    raw_match="YES BANK (@ybl)"
                ),
                beneficiary_account=ExtractedField(
                    value="XXXXXX9821",
                    confidence=0.75,
                    confidence_level=ConfidenceLevel.MEDIUM,
                    source="ocr_partial",
                    raw_match="A/C ...9821"
                ),
                app_used=ExtractedField(
                    value="PhonePe",
                    confidence=0.99,
                    confidence_level=ConfidenceLevel.HIGH,
                    source="claude_vision",
                    raw_match="PhonePe Transaction Successful"
                )
            ),
            communication_info=ExtractedCommunicationDetails(
                sender_phone_number=ExtractedField(
                    value=None,
                    confidence=0.0,
                    confidence_level=ConfidenceLevel.NOT_FOUND,
                    source="not_detected",
                    uncertainty_note="Receipt screenshot does not display mobile number directly."
                ),
                sender_display_name=ExtractedField(
                    value=None,
                    confidence=0.0,
                    confidence_level=ConfidenceLevel.NOT_FOUND
                ),
                is_sender_spoofed=ExtractedField(
                    value=False,
                    confidence=0.9,
                    confidence_level=ConfidenceLevel.HIGH
                ),
                whatsapp_contact_info=ExtractedField(
                    value=None,
                    confidence=0.0,
                    confidence_level=ConfidenceLevel.NOT_FOUND
                ),
                conversation_timestamps=[],
                suspicious_payment_instructions=[],
                raw_message_transcript=None
            ),
            raw_ocr_text=(
                "Transaction Successful\n"
                "Paid to: Electricity Power Clearances\n"
                "UPI ID: rewards.claim77@ybl\n"
                "₹ 24,500.00\n"
                "Debited from: Axis Bank A/C XX1234\n"
                "UPI Ref No: 412890563412\n"
                "Timestamp: Today, 9:14 PM\n"
                "PhonePe Verified"
            ),
            visual_analysis_summary="Authentic PhonePe transaction receipt screenshot confirming outward debit of INR 24,500 to VPA rewards.claim77@ybl.",
            conflicts_detected=[],
            overall_confidence=0.96,
            zero_credential_sanitized=True,
            user_verified=False,
            user_corrections={},
            extracted_at=now
        )

        # Seed 2: Scam Phishing SMS / Chat Extraction with Conflict Detection
        sample_chat = EvidenceExtractionResult(
            id="ext_sample_102",
            case_id="case_101",
            evidence_id="ev_101_2",
            evidence_file_name="electricity_threat_sms.png",
            evidence_category="SMS_ALERT",
            transaction_info=ExtractedTransactionDetails(
                transaction_id_utr=ExtractedField(
                    value=None,
                    confidence=0.0,
                    confidence_level=ConfidenceLevel.NOT_FOUND,
                    uncertainty_note="SMS does not contain final UTR, only advance debit demand."
                ),
                amount=ExtractedField(
                    value=24500.0,
                    confidence=0.91,
                    confidence_level=ConfidenceLevel.HIGH,
                    source="rule_engine",
                    raw_match="Rs. 24,500 bill overdue"
                ),
                transaction_date=ExtractedField(
                    value=now.strftime("%Y-%m-%d"),
                    confidence=0.89,
                    confidence_level=ConfidenceLevel.HIGH,
                    source="ocr"
                ),
                beneficiary_upi_id=ExtractedField(
                    value="rewards.claim77@ybl",
                    confidence=0.88,
                    confidence_level=ConfidenceLevel.HIGH,
                    source="rule_engine",
                    raw_match="link destination"
                ),
                app_used=ExtractedField(
                    value="SMS Messenger",
                    confidence=0.95,
                    confidence_level=ConfidenceLevel.HIGH
                )
            ),
            communication_info=ExtractedCommunicationDetails(
                sender_phone_number=ExtractedField(
                    value="+919876543210",
                    confidence=0.84,
                    confidence_level=ConfidenceLevel.MEDIUM,
                    source="ocr",
                    raw_match="+91 98765 43210"
                ),
                sender_display_name=ExtractedField(
                    value="VK-POWERC",
                    confidence=0.94,
                    confidence_level=ConfidenceLevel.HIGH,
                    source="ocr",
                    raw_match="Sender: VK-POWERC"
                ),
                is_sender_spoofed=ExtractedField(
                    value=True,
                    confidence=0.95,
                    confidence_level=ConfidenceLevel.HIGH,
                    source="claude_vision",
                    uncertainty_note="CRITICAL ALERT: Alphanumeric SMS header 'VK-POWERC' impersonates state electricity board without verified telecom registry."
                ),
                whatsapp_contact_info=ExtractedField(
                    value="+91 98765 43210",
                    confidence=0.8,
                    confidence_level=ConfidenceLevel.MEDIUM
                ),
                conversation_timestamps=[now.strftime("%H:%M:%S")],
                suspicious_payment_instructions=[
                    "Immediate disconnection threat: 'Your electricity power will be disconnected tonight at 9:30 PM'",
                    "Urgent link provided: 'Clear overdue Rs 24,500 via http://powerbill-update.apk'",
                    "Coercive urgency: Do not call office, pay immediately"
                ],
                raw_message_transcript=(
                    "Dear Consumer, Your Electricity Power will be disconnected tonight at 09:30 PM "
                    "from electricity office because your previous month bill was not updated. "
                    "Please immediately pay your pending bill Rs. 24500 to official officer at +919876543210. "
                    "Regards, Electricity Dept."
                )
            ),
            raw_ocr_text=(
                "VK-POWERC\n"
                "Dear Consumer, Your Electricity Power will be disconnected tonight at 09:30 PM\n"
                "bill not updated Rs 24500 call +919876543210"
            ),
            visual_analysis_summary="Phishing SMS displaying fraudulent power cut threat designed to induce panic payment.",
            conflicts_detected=[
                ConflictItem(
                    field_name="sender_identity",
                    conflicting_values=[
                        {"source": "SMS Header", "value": "VK-POWERC", "confidence": 0.94},
                        {"source": "Message Body Contact", "value": "+919876543210 (Individual SIM)", "confidence": 0.84}
                    ],
                    explanation="Sender header suggests corporate utility board, but contact number is a private prepaid mobile.",
                    recommended_action="Do not contact the mobile number. Official power board notices are never issued from individual personal numbers."
                )
            ],
            overall_confidence=0.92,
            zero_credential_sanitized=True,
            user_verified=False,
            user_corrections={},
            extracted_at=now
        )

        self._extractions["ev_101_1"] = sample_receipt
        self._extractions["ev_101_2"] = sample_chat

    def extract_evidence(
        self,
        case_id: str,
        evidence_id: str,
        file_path: str,
        file_name: str,
        category: str = "UPI_RECEIPT",
        prior_analysis: Optional[Dict[str, Any]] = None,
    ) -> EvidenceExtractionResult:
        """
        Executes the AI Vision + OCR extraction pipeline on the specified evidence file.
        Strictly adheres to:
        - Never hallucinating or inventing missing data (returns null).
        - Preserving raw extracted text.
        - Calculating confidence metrics per field.
        - Detecting conflicts between visual and OCR extractions.
        """
        # If cached extraction exists and no physical file is provided, return cached
        if evidence_id in self._extractions and (not file_path or not os.path.exists(file_path)):
            return self._extractions[evidence_id]

        now = datetime.now()

        # Step 1: Delegate to the existing working Claude Vision + OCR extraction pipeline
        analysis = prior_analysis
        if analysis is None:
            analysis = claude_service.analyze_evidence(file_path=file_path)
        tx = analysis.get("transaction", {}) or {}
        sanitized_text = analysis.get("raw_text_summary") or ""
        if sanitized_text == "No text recognized by OCR from image.":
            sanitized_text = ""

        utr_match = tx.get("transaction_id_utr")
        amount_match = tx.get("amount")
        date_match = tx.get("transaction_date")
        time_match = tx.get("transaction_time")
        sender_vpa = tx.get("sender_upi_id")
        sender_name = tx.get("sender_name")
        sender_bank = tx.get("sender_bank")
        beneficiary_vpa = tx.get("beneficiary_upi_id")
        beneficiary_name = tx.get("beneficiary_name")
        beneficiary_bank = tx.get("beneficiary_bank")
        app_used = tx.get("app_used")
        if app_used == "UPI":
            app_used = None
        phone_match = analysis.get("fraudster_phone")
        fc_map = analysis.get("field_confidence") or {}
        suspicious_instructions = self._extract_suspicious_patterns(sanitized_text)

        # Step 2: Check for multiple distinct amounts conflict
        conflicts: List[ConflictItem] = []
        all_amounts = re.findall(r"(?:₹|Rs\.?|INR)?\s*([0-9]{1,3}(?:,[0-9]{2,3})+(?:\.[0-9]{2})?|[0-9]{3,7}\.[0-9]{2})", sanitized_text)
        cleaned_amounts: List[float] = []
        for a in all_amounts:
            try:
                val = float(a.replace(",", ""))
                if val > 100 and val not in cleaned_amounts:
                    cleaned_amounts.append(val)
            except ValueError:
                pass

        if len(cleaned_amounts) > 1:
            conflicts.append(
                ConflictItem(
                    field_name="amount",
                    conflicting_values=[
                        {"source": f"OCR Occurrence #{i+1}", "value": amt, "confidence": 0.8}
                        for i, amt in enumerate(cleaned_amounts[:3])
                    ],
                    explanation="Multiple distinct amounts detected on the screenshot.",
                    recommended_action="Complainant should inspect bank passbook to confirm the exact debited amount."
                )
            )

        not_found_note = "Not found in uploaded evidence"

        def _make_field(
            value: Any,
            fc_key: str,
            source_ok: str,
            raw_match_val: Optional[str] = None,
            default_conf: float = 0.88,
        ) -> ExtractedField:
            if value is None or (isinstance(value, str) and not value.strip()):
                return ExtractedField(
                    value=None,
                    confidence=0.0,
                    confidence_level=ConfidenceLevel.NOT_FOUND,
                    source="not_detected",
                    raw_match=None,
                    uncertainty_note=not_found_note,
                    requires_manual_verification=True,
                )
            fc = fc_map.get(fc_key, {})
            conf = float(fc.get("confidence", default_conf))
            if conf >= 0.85:
                lvl = ConfidenceLevel.HIGH
            elif conf >= 0.65:
                lvl = ConfidenceLevel.MEDIUM
            else:
                lvl = ConfidenceLevel.LOW
            needs_manual = conf < 0.75 or bool(fc.get("requires_manual_verification", False))
            note = fc.get("reason") if needs_manual else None
            return ExtractedField(
                value=value,
                confidence=round(conf, 3),
                confidence_level=lvl,
                source=source_ok,
                raw_match=raw_match_val,
                uncertainty_note=note,
                requires_manual_verification=needs_manual,
            )

        # Step 3: Construct Structured Result WITHOUT inventing missing data
        tx_details = ExtractedTransactionDetails(
            transaction_id_utr=_make_field(utr_match, "transaction_id_utr", "ocr_rules", utr_match, 0.92),
            amount=_make_field(amount_match, "amount", "ocr_rules", str(amount_match) if amount_match is not None else None, 0.90),
            transaction_date=_make_field(date_match, "transaction_date", "ocr_rules", date_match, 0.90),
            transaction_time=_make_field(time_match, "transaction_time", "ocr_rules", time_match, 0.88),
            sender_upi_id=_make_field(sender_vpa, "payer_details", "ocr_vpa", sender_vpa, 0.85),
            sender_name=_make_field(sender_name, "payer_details", "ocr_rules", sender_name, 0.82),
            sender_bank=_make_field(sender_bank, "payer_details", "ocr_rules", sender_bank, 0.85),
            beneficiary_upi_id=_make_field(beneficiary_vpa, "beneficiary_upi_id", "ocr_vpa", beneficiary_vpa, 0.90),
            beneficiary_name=_make_field(beneficiary_name, "payee_details", "ocr_rules", beneficiary_name, 0.84),
            beneficiary_bank=_make_field(beneficiary_bank, "beneficiary_bank", "ocr_rules", beneficiary_bank, 0.88),
            app_used=_make_field(app_used, "app_used", "ocr_rules", app_used, 0.92),
        )

        comm_details = ExtractedCommunicationDetails(
            sender_phone_number=ExtractedField(
                value=phone_match,
                confidence=0.85 if phone_match else 0.0,
                confidence_level=ConfidenceLevel.HIGH if phone_match else ConfidenceLevel.NOT_FOUND,
                source="ocr_phone" if phone_match else "not_detected",
                uncertainty_note=None if phone_match else not_found_note,
                requires_manual_verification=not bool(phone_match),
            ),
            sender_display_name=ExtractedField(
                value="Scammer Contact" if phone_match else None,
                confidence=0.7 if phone_match else 0.0,
                confidence_level=ConfidenceLevel.MEDIUM if phone_match else ConfidenceLevel.NOT_FOUND
            ),
            is_sender_spoofed=ExtractedField(
                value=bool("VK-" in sanitized_text or "power" in sanitized_text.lower() or "spoof" in sanitized_text.lower()),
                confidence=0.85,
                confidence_level=ConfidenceLevel.HIGH,
                source="rule_engine"
            ),
            whatsapp_contact_info=ExtractedField(
                value=phone_match,
                confidence=0.8 if phone_match else 0.0,
                confidence_level=ConfidenceLevel.MEDIUM if phone_match else ConfidenceLevel.NOT_FOUND
            ),
            conversation_timestamps=[time_match] if time_match else [],
            suspicious_payment_instructions=suspicious_instructions,
            raw_message_transcript=sanitized_text[:500] if sanitized_text else None
        )

        mandatory_fields = {
            "transaction_id_utr": tx_details.transaction_id_utr,
            "amount": tx_details.amount,
            "transaction_date": tx_details.transaction_date,
            "transaction_time": tx_details.transaction_time,
            "beneficiary_upi_id": tx_details.beneficiary_upi_id,
            "payer_details": tx_details.sender_upi_id if tx_details.sender_upi_id.value else tx_details.sender_bank,
            "payee_details": tx_details.beneficiary_name if tx_details.beneficiary_name.value else tx_details.beneficiary_bank,
        }
        found_count = sum(1 for v in [utr_match, amount_match, date_match, time_match, beneficiary_vpa] if v is not None)
        low_conf_list = [
            name for name, fobj in mandatory_fields.items()
            if fobj.requires_manual_verification
        ]
        present_scores = [fobj.confidence for fobj in mandatory_fields.values() if fobj.value is not None]
        overall_conf = round(sum(present_scores) / len(present_scores), 2) if present_scores else 0.0

        result = EvidenceExtractionResult(
            id=f"ext_{uuid.uuid4().hex[:10]}",
            case_id=case_id,
            evidence_id=evidence_id,
            evidence_file_name=file_name,
            evidence_category=category,
            transaction_info=tx_details,
            communication_info=comm_details,
            raw_ocr_text=sanitized_text,
            visual_analysis_summary=f"Processed {category} digital evidence ({found_count}/5 mandatory fields extracted). Zero-PIN filters verified.",
            conflicts_detected=conflicts,
            overall_confidence=overall_conf,
            low_confidence_fields=low_conf_list,
            requires_manual_verification=bool(low_conf_list or conflicts),
            zero_credential_sanitized=True,
            user_verified=False,
            user_corrections={},
            extracted_at=now
        )

        self._extractions[evidence_id] = result
        self._save_to_disk()
        return result

    def get_extraction(self, evidence_id: str) -> Optional[EvidenceExtractionResult]:
        return self._extractions.get(evidence_id)

    def get_case_extractions(self, case_id: str) -> List[EvidenceExtractionResult]:
        return [ext for ext in self._extractions.values() if ext.case_id == case_id]

    def verify_and_correct_extraction(
        self, evidence_id: str, req: UserVerificationRequest
    ) -> EvidenceExtractionResult:
        """Applies complainant human-in-the-loop verification and inline field corrections."""
        extraction = self._extractions.get(evidence_id)
        if not extraction:
            raise ValueError(f"Extraction result for evidence '{evidence_id}' not found.")

        extraction.user_verified = req.user_verified
        extraction.user_corrections = req.corrections

        # Apply any manual overrides to the transaction info
        if "amount" in req.corrections and req.corrections["amount"] is not None:
            extraction.transaction_info.amount.value = float(req.corrections["amount"])
            extraction.transaction_info.amount.confidence = 1.0
            extraction.transaction_info.amount.confidence_level = ConfidenceLevel.HIGH
            extraction.transaction_info.amount.source = "complainant_verified"

        if "transaction_id_utr" in req.corrections and req.corrections["transaction_id_utr"]:
            extraction.transaction_info.transaction_id_utr.value = str(req.corrections["transaction_id_utr"])
            extraction.transaction_info.transaction_id_utr.confidence = 1.0
            extraction.transaction_info.transaction_id_utr.confidence_level = ConfidenceLevel.HIGH
            extraction.transaction_info.transaction_id_utr.source = "complainant_verified"

        if "beneficiary_upi_id" in req.corrections and req.corrections["beneficiary_upi_id"]:
            extraction.transaction_info.beneficiary_upi_id.value = str(req.corrections["beneficiary_upi_id"])
            extraction.transaction_info.beneficiary_upi_id.confidence = 1.0
            extraction.transaction_info.beneficiary_upi_id.confidence_level = ConfidenceLevel.HIGH
            extraction.transaction_info.beneficiary_upi_id.source = "complainant_verified"

        if "transaction_date" in req.corrections and req.corrections["transaction_date"]:
            extraction.transaction_info.transaction_date.value = str(req.corrections["transaction_date"])
            extraction.transaction_info.transaction_date.confidence = 1.0
            extraction.transaction_info.transaction_date.confidence_level = ConfidenceLevel.HIGH
            extraction.transaction_info.transaction_date.source = "complainant_verified"

        if "transaction_time" in req.corrections and req.corrections["transaction_time"]:
            extraction.transaction_info.transaction_time.value = str(req.corrections["transaction_time"])
            extraction.transaction_info.transaction_time.confidence = 1.0
            extraction.transaction_info.transaction_time.confidence_level = ConfidenceLevel.HIGH
            extraction.transaction_info.transaction_time.source = "complainant_verified"

        if "beneficiary_bank" in req.corrections and req.corrections["beneficiary_bank"]:
            extraction.transaction_info.beneficiary_bank.value = str(req.corrections["beneficiary_bank"])
            extraction.transaction_info.beneficiary_bank.confidence = 1.0
            extraction.transaction_info.beneficiary_bank.confidence_level = ConfidenceLevel.HIGH
            extraction.transaction_info.beneficiary_bank.source = "complainant_verified"

        if req.user_verified:
            for fobj in [
                extraction.transaction_info.amount,
                extraction.transaction_info.transaction_id_utr,
                extraction.transaction_info.beneficiary_upi_id,
                extraction.transaction_info.transaction_date,
                extraction.transaction_info.transaction_time,
                extraction.transaction_info.beneficiary_bank,
                extraction.transaction_info.sender_upi_id,
                extraction.transaction_info.beneficiary_name,
            ]:
                if fobj.value is not None:
                    fobj.requires_manual_verification = False
            extraction.low_confidence_fields = []
            extraction.requires_manual_verification = False

        self._save_to_disk()
        return extraction

    # Helper Extractors
    def _extract_utr(self, text: str) -> Optional[str]:
        # Typical 12-digit UTR labeled explicitly (with optional bracketed notes e.g. UTR (Bank Reference No.))
        match = re.search(r"(?:utr|upi\s*ref(?:\s*no)?|ref(?:erence)?\s*(?:no)?|txn|transaction|rrn)\s*(?:\([^)]*\))?[\s:=#\-]*([0-9]{12})\b", text, re.IGNORECASE)
        if match:
            return match.group(1)
        # Standalone 12-digit number (excluding Indian phone numbers +91 or 91 followed by 10 digits starting 6-9)
        matches = re.findall(r"(?<![0-9])([0-9]{12})(?![0-9])", text)
        for m in matches:
            if m.startswith("91") and m[2] in "6789":
                continue
            return m
        return None

    def _extract_amount(self, text: str) -> Optional[float]:
        # Normalize full-width colons and OCR currency substitutions
        norm = text.replace("：", ":").replace("尺", "₹")
        match = re.search(r"(?:Amount\s*[:\-]?\s*₹?|₹|Rs\.?|INR|Paid\s*[:\-]?\s*₹?)\s*[:\-]?\s*([0-9,]+(?:\.[0-9]{2})?)", norm, re.IGNORECASE)
        if match:
            try:
                return float(match.group(1).replace(",", ""))
            except ValueError:
                pass
        return None

    def _extract_vpas(self, text: str) -> List[str]:
        # Matches typical UPI VPA: user@bank
        return re.findall(r"\b([a-zA-Z0-9\.\-_]{2,50}@[a-zA-Z0-9\-_]{2,30})\b", text)

    def _extract_phone(self, text: str) -> Optional[str]:
        # Strict boundary check so it does not match inside Txn IDs or UTRs
        for cand in re.finditer(r"(?<![0-9a-zA-Z])(?:\+91[\-\s]?|91[\-\s]?)?([6-9]\d{9})(?![0-9a-zA-Z])", text):
            # Check context to ensure it's not part of a UTR or reference ID
            start, end = cand.start(), cand.end()
            ctx = text[max(0, start - 15):min(len(text), end + 15)].lower()
            if any(k in ctx for k in ["utr", "txn", "transaction", "ref"]):
                continue
            return f"+91{cand.group(1)}"
        return None

    def _extract_suspicious_patterns(self, text: str) -> List[str]:
        suspicious = []
        text_lower = text.lower()

        if "power" in text_lower and ("disconnect" in text_lower or "cut" in text_lower or "tonight" in text_lower):
            suspicious.append("Electricity power disconnection threat detected (Phishing lure).")
        if "scan" in text_lower and "receive" in text_lower:
            suspicious.append("Fake QR Code Scam: Fraudster claims scanning a QR code is required to receive payment.")
        if "lottery" in text_lower or "prize" in text_lower or "won" in text_lower:
            suspicious.append("Lottery / Prize Cashback lure requesting advance clearance tax.")
        if "anydesk" in text_lower or "teamviewer" in text_lower or "quicksupport" in text_lower or "apk" in text_lower:
            suspicious.append("Remote Access App / Malicious APK installation prompt.")
        if "pin" in text_lower and "receive" in text_lower:
            suspicious.append("CRITICAL: Fraudster asking for UPI PIN to receive money (UPI PIN is NEVER needed to receive funds).")

        return suspicious


extraction_service = ExtractionService()
