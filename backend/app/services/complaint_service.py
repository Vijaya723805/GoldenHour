import os
import json
import time
import uuid
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional

from app.core.config import settings
from app.schemas.complaint import (
    ComplaintDocType,
    DocumentLanguage,
    GeneratedDocument,
    CaseComplaintBundle,
    UpdateComplaintDraftPayload
)
from app.services.verification_service import verification_service
from app.services.extraction_service import extraction_service
from app.services.dashboard_service import dashboard_service
from app.services.auth_service import auth_service
from app.schemas.auth import UserProfile

COMPLAINTS_STORE_FILE = Path(__file__).resolve().parent.parent.parent / "uploads" / "complaints_store.json"
NOT_FOUND_LABEL = "Not found in uploaded evidence"


class ComplaintService:
    def __init__(self):
        # In-memory store for generated bundles: keyed by f"{case_id}_{language}_{user_id}"
        self._bundles: Dict[str, CaseComplaintBundle] = {}
        self._load_from_disk()

    def _save_to_disk(self):
        try:
            COMPLAINTS_STORE_FILE.parent.mkdir(parents=True, exist_ok=True)
            data = {}
            for bkey, bundle in self._bundles.items():
                data[bkey] = bundle.model_dump() if hasattr(bundle, "model_dump") else bundle.dict()
            with open(COMPLAINTS_STORE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, default=str, indent=2)
        except Exception as e:
            print(f"[ComplaintService] Could not persist complaint bundles: {e}")

    def _load_from_disk(self):
        try:
            if COMPLAINTS_STORE_FILE.exists():
                with open(COMPLAINTS_STORE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for bkey, bdata in data.items():
                    for dt_f in ["created_at", "updated_at", "citizen_approval_timestamp"]:
                        if isinstance(bdata.get(dt_f), str):
                            bdata[dt_f] = datetime.fromisoformat(bdata[dt_f])
                    for dkey, doc in bdata.get("documents", {}).items():
                        for dt_f in ["generated_at", "updated_at"]:
                            if isinstance(doc.get(dt_f), str):
                                doc[dt_f] = datetime.fromisoformat(doc[dt_f])
                    self._bundles[bkey] = CaseComplaintBundle(**bdata)
        except Exception as e:
            print(f"[ComplaintService] Could not load persisted complaint bundles: {e}")

    def get_existing_bundle(self, case_id: str, language: Optional[DocumentLanguage] = None) -> Optional[CaseComplaintBundle]:
        """Returns any already-generated bundle for the case without triggering generation."""
        if language:
            prefix = f"{case_id}_{language.value}_"
            for k, b in self._bundles.items():
                if k.startswith(prefix):
                    return b
        for b in self._bundles.values():
            if b.case_id == case_id:
                return b
        return None

    def get_or_generate_bundle(
        self,
        case_id: str,
        language: DocumentLanguage = DocumentLanguage.EN,
        force_regenerate: bool = False,
        user: Optional[UserProfile] = None
    ) -> CaseComplaintBundle:
        """Retrieves or generates all 5 complaint documents from verified case data."""
        user_key = user.id if user else "default"
        bundle_key = f"{case_id}_{language.value}_{user_key}"

        if not force_regenerate and bundle_key in self._bundles:
            existing = self._bundles[bundle_key]
            # Ensure legacy 4-doc cached bundles are upgraded to 5 docs automatically
            if len(existing.documents) >= 5 and ComplaintDocType.SUPPORTING_EVIDENCE_SUMMARY.value in existing.documents:
                return existing

        t_start = time.perf_counter()

        # Fetch verified case parameters with dynamic user identity resolution
        case_data, verified_fields, missing_fields, overall_score = self._extract_case_parameters(case_id, user)

        # Generate all 5 required documents in the requested language
        docs: Dict[str, GeneratedDocument] = {}

        # A. 1930 Helpline Call Script
        docs[ComplaintDocType.HELPLINE_1930_SCRIPT.value] = self._generate_helpline_script(
            case_data, verified_fields, missing_fields, language
        )

        # B. Cybercrime Portal Complaint Draft
        docs[ComplaintDocType.CYBERCRIME_PORTAL_DRAFT.value] = self._generate_portal_dossier(
            case_data, verified_fields, missing_fields, language
        )

        # C. Bank Fraud Complaint Letter
        docs[ComplaintDocType.BANK_FRAUD_COMPLAINT.value] = self._generate_bank_complaint(
            case_data, verified_fields, missing_fields, language
        )

        # D. Bank Account Freeze Request Draft
        docs[ComplaintDocType.BANK_FREEZE_REQUEST.value] = self._generate_freeze_request(
            case_data, verified_fields, missing_fields, language
        )

        # E. Supporting Evidence Summary
        docs[ComplaintDocType.SUPPORTING_EVIDENCE_SUMMARY.value] = self._generate_supporting_evidence_summary(
            case_data, verified_fields, missing_fields, language
        )

        elapsed_ms = round((time.perf_counter() - t_start) * 1000, 2)
        elapsed_s = round(elapsed_ms / 1000.0, 3)

        now = datetime.now()
        bundle = CaseComplaintBundle(
            case_id=case_id,
            case_number=case_data.get("case_number", f"GH-{case_id}"),
            language=language,
            documents=docs,
            missing_information_summary=missing_fields,
            overall_verified_score=overall_score,
            citizen_approved=False,
            citizen_approval_timestamp=None,
            generation_duration_ms=elapsed_ms,
            generation_duration_seconds=elapsed_s,
            created_at=now,
            updated_at=now
        )

        self._bundles[bundle_key] = bundle
        self._save_to_disk()
        dashboard_service.record_complaint_pack_generation(case_id, elapsed_ms, now.isoformat())
        return bundle

    def update_document(
        self,
        case_id: str,
        doc_type: ComplaintDocType,
        payload: UpdateComplaintDraftPayload,
        language: DocumentLanguage = DocumentLanguage.EN,
        user: Optional[UserProfile] = None
    ) -> GeneratedDocument:
        """Allows citizen to edit document text and persist revisions."""
        bundle = self.get_or_generate_bundle(case_id, language, user=user)
        
        doc_key = doc_type.value
        if doc_key not in bundle.documents:
            raise ValueError(f"Document type '{doc_key}' not found in case bundle.")

        doc = bundle.documents[doc_key]
        doc.content = payload.content
        doc.is_user_edited = True
        doc.updated_at = datetime.now()
        bundle.updated_at = datetime.now()

        self._save_to_disk()
        return doc

    def _extract_case_parameters(self, case_id: str, current_user: Optional[UserProfile] = None):
        """Pulls verified fields from case metadata, verification report, and extractions without inventing missing data."""
        case = dashboard_service._cases.get(case_id)
        if not case and current_user:
            case = dashboard_service.get_case_detail(case_id, current_user.id)
        rep = verification_service.get_or_create_report(case_id)
        case_extractions = extraction_service.get_case_extractions(case_id)

        case_number = rep.case_number if rep else (case.case_number if case else f"GH-{case_id}")
        overall_score = rep.overall_score if rep else 80.0

        # Verified fields dictionary
        verified: Dict[str, Any] = {}
        if rep and rep.verified_fields:
            for f in rep.verified_fields:
                if f.value is not None and str(f.value).strip():
                    verified[f.field_key] = f.value

        # Pull extracted fields (including transaction_time, app_used, sender_upi_id) from saved extractions
        for ext in case_extractions:
            tx = ext.transaction_info
            if "transaction_id_utr" not in verified and tx.transaction_id_utr.value:
                verified["transaction_id_utr"] = tx.transaction_id_utr.value
            if "amount" not in verified and tx.amount.value is not None:
                verified["amount"] = tx.amount.value
            if "transaction_date" not in verified and tx.transaction_date.value:
                verified["transaction_date"] = tx.transaction_date.value
            if "transaction_time" not in verified and tx.transaction_time.value:
                verified["transaction_time"] = tx.transaction_time.value
            if "beneficiary_upi_id" not in verified and tx.beneficiary_upi_id.value:
                verified["beneficiary_upi_id"] = tx.beneficiary_upi_id.value
            if "beneficiary_bank" not in verified and tx.beneficiary_bank.value:
                verified["beneficiary_bank"] = tx.beneficiary_bank.value
            if "beneficiary_name" not in verified and tx.beneficiary_name.value:
                verified["beneficiary_name"] = tx.beneficiary_name.value
            if "sender_upi_id" not in verified and tx.sender_upi_id.value:
                verified["sender_upi_id"] = tx.sender_upi_id.value
            if "app_used" not in verified and tx.app_used.value:
                verified["app_used"] = tx.app_used.value

        # Case metadata takes precedence when user confirmed/entered values
        if case:
            if case.transaction_id_utr:
                verified["transaction_id_utr"] = case.transaction_id_utr
            if case.amount_lost and case.amount_lost > 0:
                verified["amount"] = case.amount_lost
            if case.beneficiary_upi_id:
                verified["beneficiary_upi_id"] = case.beneficiary_upi_id
            if case.beneficiary_bank:
                verified["beneficiary_bank"] = case.beneficiary_bank
            if getattr(case, "transaction_date", None):
                verified["transaction_date"] = case.transaction_date
            if getattr(case, "transaction_time", None):
                verified["transaction_time"] = case.transaction_time
            if getattr(case, "app_used", None):
                verified["app_used"] = case.app_used
            if getattr(case, "sender_upi_id", None):
                verified["sender_upi_id"] = case.sender_upi_id
            if getattr(case, "beneficiary_name", None):
                verified["beneficiary_name"] = case.beneficiary_name

        # Resolve victim profile dynamically from authenticated user or case owner
        victim_profile = current_user
        if not victim_profile and case and case.contact_email:
            victim_profile = auth_service.get_user_by_email(case.contact_email)
        if not victim_profile and case and case.victim_id:
            victim_profile = auth_service.get_user_by_id(case.victim_id)
        if not victim_profile:
            victim_profile = auth_service.get_primary_user()

        victim_name = victim_profile.full_name if victim_profile and victim_profile.full_name else "Citizen Complainant"
        victim_phone = (case.contact_phone if case and case.contact_phone else None) or (victim_profile.phone_number if victim_profile else None) or "Not provided"
        victim_email = (case.contact_email if case and case.contact_email else None) or (victim_profile.email if victim_profile else None) or "Not provided"
        victim_bank = (victim_profile.bank_name if victim_profile and victim_profile.bank_name else None) or verified.get("sender_bank") or "Issuing Bank (Not specified)"

        # Missing fields detection (never invent missing fields)
        missing: List[str] = []
        if not verified.get("transaction_id_utr"):
            missing.append("12-Digit UTR / Transaction ID")
        if not verified.get("amount"):
            missing.append("Transaction Amount")
        if not verified.get("transaction_date"):
            missing.append("Transaction Date")
        if not verified.get("transaction_time"):
            missing.append("Transaction Time")
        if not verified.get("beneficiary_upi_id"):
            missing.append("Payee UPI ID (VPA)")

        # Evidence files & detailed metadata (preserve actual uploaded evidence; never invent fake filenames)
        evidence_items: List[str] = []
        evidence_records: List[Dict[str, Any]] = []
        if case and case.evidence_items:
            for e in case.evidence_items:
                evidence_items.append(e.file_name)
                cat_val = e.category.value if hasattr(e.category, "value") else str(e.category)
                evidence_records.append({
                    "evidence_id": e.id,
                    "file_name": e.file_name,
                    "category": cat_val,
                    "description": e.description or f"{cat_val.replace('_', ' ')} uploaded to private vault",
                    "uploaded_at": e.created_at.strftime("%d %b %Y, %I:%M %p") if e.created_at else NOT_FOUND_LABEL,
                    "size_kb": round((e.file_size_bytes or 0) / 1024.0, 1),
                })
        elif rep and rep.verified_fields:
            for f in rep.verified_fields:
                for fn in f.source_file_names:
                    if fn not in evidence_items and fn != "Citizen Verified Override":
                        evidence_items.append(fn)
                        evidence_records.append({
                            "evidence_id": "verified_ref",
                            "file_name": fn,
                            "category": "EVIDENCE",
                            "description": f"Source evidence for {f.label}",
                            "uploaded_at": "Attached to case",
                            "size_kb": 0.0,
                        })

        tx_date = verified.get("transaction_date") or NOT_FOUND_LABEL
        tx_time = verified.get("transaction_time") or NOT_FOUND_LABEL
        if tx_date != NOT_FOUND_LABEL and tx_time != NOT_FOUND_LABEL:
            tx_datetime_display = f"{tx_date}, {tx_time}"
        elif tx_date != NOT_FOUND_LABEL:
            tx_datetime_display = tx_date
        elif tx_time != NOT_FOUND_LABEL:
            tx_datetime_display = tx_time
        else:
            tx_datetime_display = NOT_FOUND_LABEL

        case_data = {
            "case_id": case_id,
            "case_number": case_number,
            "title": case.title if case else f"UPI Fraud Case {case_number}",
            "fraud_category": case.fraud_category if case else "UNAUTHORIZED_UPI_DEBIT",
            "victim_name": victim_name,
            "victim_phone": victim_phone,
            "victim_email": victim_email,
            "victim_bank": victim_bank,
            "incident_date": tx_date,
            "incident_time": tx_time,
            "incident_datetime_display": tx_datetime_display,
            "incident_timestamp_utc": getattr(case, "incident_timestamp_utc", None) if case else None,
            "fraudster_phone": getattr(case, "fraudster_phone", None) if case else None,
            "incident_description": (case.fraud_description if case and case.fraud_description else "Unauthorized UPI debit reported by complainant."),
            "evidence_list": evidence_items if evidence_items else [NOT_FOUND_LABEL],
            "evidence_records": evidence_records,
        }

        return case_data, verified, missing, overall_score

    # -------------------------------------------------------------------------
    # 1. BANK FRAUD COMPLAINT
    # -------------------------------------------------------------------------
    def _generate_bank_complaint(
        self,
        case_data: Dict[str, Any],
        verified: Dict[str, Any],
        missing: List[str],
        lang: DocumentLanguage
    ) -> GeneratedDocument:
        utr = verified.get("transaction_id_utr") or NOT_FOUND_LABEL
        amount = verified.get("amount") or 0.0
        amount_fmt = f"INR {amount:,.2f}" if amount else NOT_FOUND_LABEL
        vpa = verified.get("beneficiary_upi_id") or NOT_FOUND_LABEL
        ben_bank = verified.get("beneficiary_bank") or NOT_FOUND_LABEL
        date_str = case_data.get("incident_date") or NOT_FOUND_LABEL
        time_str = case_data.get("incident_time") or NOT_FOUND_LABEL
        datetime_str = case_data.get("incident_datetime_display") or NOT_FOUND_LABEL

        if lang == DocumentLanguage.TE:
            title = "బ్యాంక్ మోసం అధికారిక వివాద ఫిర్యాదు పత్రం (Bank Fraud Dispute Letter)"
            content = (
                f"తేదీ: {datetime.now().strftime('%d/%m/%Y')}\n\n"
                f"స్వీకర్త:\n"
                f"ప్రిన్సిపల్ నోడల్ ఆఫీసర్ / ఫ్రాడ్ రిస్క్ మేనేజ్‌మెంట్ సెల్,\n"
                f"{case_data['victim_bank']},\n\n"
                f"విషయం: అనధికారిక UPI లావాదేవీపై తక్షణ ఫిర్యాదు & వివాద పరిష్కార అభ్యర్థన – UTR: {utr}\n\n"
                f"గౌరవనీయులైన సర్/మేడమ్,\n\n"
                f"నా సేవింగ్స్ ఖాతా నుండి {date_str} న నా ప్రమేయం లేకుండా అనధికారిక UPI బదిలీ జరిగిందని తెలియజేయుటకు ఈ పత్రాన్ని సమర్పిస్తున్నాను. "
                f"భారతీయ రిజర్వ్ బ్యాంక్ (RBI) సర్క్యులర్ 'RBI/2017-18/15 - అనధికారిక ఎలక్ట్రానిక్ బ్యాంకింగ్ లావాదేవీలలో కస్టమర్ లయబిలిటీ పరిమితి' ప్రకారం "
                f"నేను మోసం జరిగిన వెంటనే బ్యాంక్‌కు అధికారికంగా నివేదిస్తున్నాను కావున నా లయబిలిటీ జీరో (Zero Liability) గా పరిగణించాలి.\n\n"
                f"లావాదేవీ వివరాలు:\n"
                f"• 12 అంకెల UPI UTR సంఖ్య: {utr}\n"
                f"• వివాదాస్పద మొత్తం: {amount_fmt}\n"
                f"• లబ్ధిదారుడి UPI ID (VPA): {vpa}\n"
                f"• లబ్ధిదారుడి బ్యాంక్: {ben_bank}\n"
                f"• బాధితుడి బ్యాంక్: {case_data['victim_bank']}\n\n"
                f"ఘటన సారాంశం:\n"
                f"{case_data['incident_description']}\n\n"
                f"సమర్పించిన ఆధారాలు:\n"
                + "\n".join([f"• {ev}" for ev in case_data['evidence_list']]) + "\n\n"
                f"విన్నపం / అభ్యర్థన:\n"
                f"1. ఈ వివాదాన్ని తక్షణమే మీ ఫ్రాడ్ రిస్క్ పోర్టల్‌లో నమోదు చేసి అధికారిక టికెట్/రిఫరెన్స్ నంబర్ కేటాయించండి.\n"
                f"2. లబ్ధిదారుడి బ్యాంక్ ({ben_bank}) నోడల్ విభాగాన్ని సంప్రదించి అనుమానిత నిధులపై తాత్కాలిక లీన్/హోల్డ్ విధించేలా చర్యలు తీసుకోండి.\n"
                f"3. దర్యాప్తు పూర్తయ్యే వరకు కస్టమర్ ప్రొటెక్షన్ నిబంధనల ప్రకారం నా ఖాతాకు తాత్కాలిక క్రెడిట్ అందించవలసిందిగా కోరుతున్నాను.\n\n"
                f"భవదీయుడు,\n"
                f"{case_data['victim_name']}\n"
                f"మొబైల్: {case_data['victim_phone']}"
            )
            actions = [
                "ఈ లేఖను ప్రింట్ చేసి సంతకం చేసి మీ హోమ్ బ్రాంచ్‌లో సమర్పించండి.",
                "మీ బ్యాంక్ అధికారిక కస్టమర్ కేర్ ఇమెయిల్‌కు ఈ పత్రాన్ని PDF రూపంలో పంపండి.",
                "బ్యాంక్ నుండి తప్పనిసరిగా 'సర్వీస్ రిక్వెస్ట్ (SR) నంబర్' పొందండి."
            ]
        elif lang == DocumentLanguage.HI:
            title = "बैंक धोखाधड़ी औपचारिक विवाद शिकायत पत्र (Bank Fraud Dispute Letter)"
            content = (
                f"दिनांक: {datetime.now().strftime('%d/%m/%Y')}\n\n"
                f"सेवा में,\n"
                f"प्रधान नोडल अधिकारी / फ्रॉड रिस्क मैनेजमेंट विभाग,\n"
                f"{case_data['victim_bank']},\n\n"
                f"विषय: अनधिकृत UPI लेनदेन के संबंध में तत्काल विवाद व जांच शिकायत – UTR: {utr}\n\n"
                f"महोदय/महोदया,\n\n"
                f"मैं यह औपचारिक शिकायत पत्र दिनांक {date_str} को अपने बैंक खाते से हुए अनधिकृत UPI अंतरण के संबंध में प्रस्तुत कर रहा हूँ। "
                f"भारतीय रिज़र्व बैंक (RBI) के मास्टर सर्कुलर 'RBI/2017-18/15 - अनधिकृत इलेक्ट्रॉनिक बैंकिंग लेनदेन में ग्राहकों की सीमित देयता' के अनुसार, "
                f"मैंने घटना के तत्काल भीतर बैंक को लिखित सूचना दे दी है, अतः नियमानुसार मेरी देयता शून्य (Zero Customer Liability) मानी जाए।\n\n"
                f"विवादित लेनदेन का विवरण:\n"
                f"• 12 अंकों का UPI UTR / संदर्भ संख्या: {utr}\n"
                f"• अनधिकृत कटौती राशि: {amount_fmt}\n"
                f"• प्राप्तकर्ता / जालसाज की UPI ID: {vpa}\n"
                f"• प्राप्तकर्ता बैंक: {ben_bank}\n"
                f"• प्रेषक बैंक: {case_data['victim_bank']}\n\n"
                f"घटना का विवरण:\n"
                f"{case_data['incident_description']}\n\n"
                f"संलग्न साक्ष्यों की सूची:\n"
                + "\n".join([f"• {ev}" for ev in case_data['evidence_list']]) + "\n\n"
                f"प्रार्थना / आवश्यक कार्यवाही का अनुरोध:\n"
                f"1. इस अनधिकृत लेनदेन पर तत्काल औपचारिक विवाद दर्ज कर मुझे सर्विस रिक्वेस्ट (SR) नंबर जारी करें।\n"
                f"2. लाभार्थी बैंक ({ben_bank}) के नोडल अधिकारी से संपर्क कर विवादित राशि पर तत्काल प्रशासनिक लीन (Lien) लगाने की प्रक्रिया करें।\n"
                f"3. RBI के उपभोक्ता संरक्षण दिशानिर्देशों के तहत मुझे विवाद के निपटारे तक अंतरिम राहत प्रदान करें।\n\n"
                f"भवदीय,\n"
                f"{case_data['victim_name']}\n"
                f"मोबाइल: {case_data['victim_phone']}"
            )
            actions = [
                "इस पत्र का प्रिंट निकालें, हस्ताक्षर करें और अपनी बैंक शाखा में जमा करें।",
                "बैंक के नोडल अधिकारी को अपने पंजीकृत ईमेल से यह पत्र भेजें।",
                "बैंक से पावती रसीद और सर्विस रिक्वेस्ट नंबर अवश्य प्राप्त करें।"
            ]
        else:
            title = "Formal Bank Fraud Dispute Complaint Letter"
            content = (
                f"Date: {datetime.now().strftime('%d %B %Y')}\n\n"
                f"To,\n"
                f"The Principal Nodal Officer / Fraud Risk Management Team,\n"
                f"{case_data['victim_bank']},\n\n"
                f"Subject: Formal Dispute & Fraud Investigation Request for Unauthorized UPI Transaction Ref {utr}\n\n"
                f"Dear Sir/Madam,\n\n"
                f"I am writing within the Golden Hour window to report an unauthorized, fraudulent UPI transaction debited from my bank account on {date_str}. "
                f"Under the Reserve Bank of India (RBI) Circular 'RBI/2017-18/15 - Customer Protection - Limiting Liability of Customers in Unauthorised Electronic Banking Transactions', "
                f"I am entitled to ZERO LIABILITY having notified the bank immediately upon discovery of the unauthorized electronic debit.\n\n"
                f"TRANSACTION SPECIFICS:\n"
                f"• 12-Digit UPI Transaction ID / UTR: {utr}\n"
                f"• Disputed Fraud Amount: {amount_fmt}\n"
                f"• Transaction Date: {date_str}\n"
                f"• Transaction Time: {time_str}\n"
                f"• Beneficiary / Receiving UPI VPA: {vpa}\n"
                f"• Beneficiary Bank: {ben_bank}\n"
                f"• Remitter Bank: {case_data['victim_bank']}\n\n"
                f"STATEMENT OF INCIDENT:\n"
                f"{case_data['incident_description']}\n\n"
                f"DIGITAL EVIDENCE ENCLOSED:\n"
                + "\n".join([f"• {ev}" for ev in case_data['evidence_list']]) + "\n\n"
                f"PRAYER / RELIEF SOUGHT:\n"
                f"1. Log this dispute on your internal Fraud Reporting System and issue a formal Dispute Ticket / Service Request Number.\n"
                f"2. Transmit an urgent stop-payment / lien requisition notice to the Beneficiary Bank ({ben_bank}) to hold the disputed funds.\n"
                f"3. Grant shadow credit / reversal as prescribed under RBI customer protection timelines.\n\n"
                f"Sincerely,\n"
                f"{case_data['victim_name']}\n"
                f"Contact: {case_data['victim_phone']} | Email: {case_data['victim_email']}"
            )
            actions = [
                "Print and sign this formal dispute letter for submission at your local branch.",
                "Email this document directly to your bank's Principal Nodal Officer.",
                "Ensure you receive a written Service Request (SR) confirmation number."
            ]

        return GeneratedDocument(
            doc_type=ComplaintDocType.BANK_FRAUD_COMPLAINT,
            title=title,
            language=lang,
            content=content,
            structured_fields={
                "victim_name": case_data["victim_name"],
                "victim_phone": case_data["victim_phone"],
                "sender_bank": case_data["victim_bank"],
                "transaction_id_utr": utr,
                "amount": amount,
                "beneficiary_upi_id": vpa,
                "beneficiary_bank": ben_bank,
                "incident_date": date_str,
                "incident_time": time_str
            },
            missing_fields=missing,
            action_items=actions,
            is_user_edited=False
        )

    # -------------------------------------------------------------------------
    # 2. BANK ACCOUNT FREEZE / LIEN REQUEST DRAFT
    # -------------------------------------------------------------------------
    def _generate_freeze_request(
        self,
        case_data: Dict[str, Any],
        verified: Dict[str, Any],
        missing: List[str],
        lang: DocumentLanguage
    ) -> GeneratedDocument:
        utr = verified.get("transaction_id_utr") or NOT_FOUND_LABEL
        amount = verified.get("amount") or 0.0
        amount_fmt = f"INR {amount:,.2f}" if amount else NOT_FOUND_LABEL
        vpa = verified.get("beneficiary_upi_id") or NOT_FOUND_LABEL
        ben_bank = verified.get("beneficiary_bank") or NOT_FOUND_LABEL
        ben_acc = verified.get("beneficiary_account") or NOT_FOUND_LABEL
        date_str = case_data.get("incident_date") or NOT_FOUND_LABEL
        time_str = case_data.get("incident_time") or NOT_FOUND_LABEL
        datetime_str = case_data.get("incident_datetime_display") or NOT_FOUND_LABEL

        if lang == DocumentLanguage.TE:
            title = "లబ్ధిదారుడి ఖాతా ఫ్రీజ్ / లీన్ మార్కింగ్ అభ్యర్థన పత్రం (Account Lien Request)"
            content = (
                f"తేదీ: {datetime.now().strftime('%d/%m/%Y')}\n\n"
                f"స్వీకర్త:\n"
                f"చీఫ్ విజిలెన్స్ ఆఫీసర్ & సైబర్ ఫ్రాడ్ నోడల్ డెస్క్,\n"
                f"{ben_bank},\n\n"
                f"విషయం: మోసపూరిత UPI లావాదేవీ మొత్తంపై తక్షణ 'లీన్ / డెబిట్ ఫ్రీజ్' విధించవలసిందిగా అత్యవసర విజ్ఞప్తి – UTR: {utr}\n\n"
                f"గౌరవనీయ అధికారికి,\n\n"
                f"ఈ క్రింది పేర్కొన్న మోసపూరిత UPI లావాదేవీ ద్వారా నా ఖాతా నుండి అనధికారికంగా మీ బ్యాంక్‌లో ఉన్న లబ్ధిదారుడి ఖాతాకు నిధులు బదిలీ చేయబడ్డాయి. "
                f"కేంద్ర హోం మంత్రిత్వ శాఖ (I4C) మరియు భారతీయ సైబర్ క్రైమ్ కోఆర్డినేషన్ నిబంధనల ప్రకారం, ఈ క్రింది ఖాతాపై తక్షణమే డెబిట్ ఫ్రీజ్/లీన్ మార్కింగ్ విధించాలని అభ్యర్థిస్తున్నాను:\n\n"
                f"అనుమానిత లబ్ధిదారుడి వివరాలు:\n"
                f"• లబ్ధిదారుడి UPI ID (VPA): {vpa}\n"
                f"• లబ్ధిదారుడి ఖాతా నంబర్ (లభ్యమైతే): {ben_acc}\n"
                f"• లబ్ధిదారుడి బ్యాంక్: {ben_bank}\n"
                f"• వివాదాస్పద లావాదేవీ మొత్తం: {amount_fmt}\n"
                f"• 12 అంకెల UPI UTR సంఖ్య: {utr}\n"
                f"• బదిలీ తేదీ: {date_str}\n\n"
                f"చట్టబద్ధమైన స్పష్టీకరణ:\n"
                f"ఖాతాను పూర్తిగా ఫ్రీజ్ చేయడం లేదా లీన్ మార్కింగ్ చేయడం అనేది కేవలం మీ బ్యాంక్ మరియు దర్యాప్తు సంస్థల నిర్ణయంపై ఆధారపడి ఉంటుంది. "
                f"ఈ అభ్యర్థన నేరారోపణ రుజువుగా కాక, బాధితుడి నిధులు ఉపసంహరించబడకుండా ఆపడానికి తక్షణ చర్యగా సమర్పిస్తున్నాను.\n\n"
                f"భవదీయుడు,\n"
                f"{case_data['victim_name']}\n"
                f"మొబైల్: {case_data['victim_phone']}"
            )
            actions = [
                "ఈ లేఖను లబ్ధిదారుడి బ్యాంక్ నోడల్ అధికారి ఇమెయిల్‌కు పంపండి.",
                "మీ బ్యాంక్ ఫ్రాడ్ డెస్క్ ద్వారా లబ్ధిదారుడి బ్యాంక్‌కు అంతర్గత మెసేజ్ పంపించమని కోరండి.",
                "1930 కాల్ సమయంలో ఆపరేటర్‌కు లబ్ధిదారుడి బ్యాంక్ వివరాలు తెలపండి."
            ]
        elif lang == DocumentLanguage.HI:
            title = "प्राप्तकर्ता बैंक खाता फ्रीज / लीन अनुरोध पत्र (Account Lien Request)"
            content = (
                f"दिनांक: {datetime.now().strftime('%d/%m/%Y')}\n\n"
                f"सेवा में,\n"
                f"मुख्य सतर्कता अधिकारी / साइबर फ्रॉड नोडल सेल,\n"
                f"{ben_bank},\n\n"
                f"विषय: अनधिकृत UPI धोखाधड़ी राशि पर तत्काल 'डेबिट लीन / फ्रीज' का अनुरोध – UTR: {utr}\n\n"
                f"महोदय/महोदया,\n\n"
                f"मैं यह तत्काल अनुरोध पत्र दिनांक {date_str} को हुए साइबर फ्रॉड के संबंध में प्रस्तुत कर रहा हूँ। "
                f"मेरे बैंक खाते से अनधिकृत रूप से धनराशि आपके बैंक में स्थित संदेहास्पद खाते/VPA में अंतरित हुई है। "
                f"गृह मंत्रालय (I4C) साइबर क्राइम प्रोटोकॉल के तहत, जालसाज द्वारा पैसे की निकासी रोकने हेतु निम्नलिखित खाते पर तत्काल प्रशासनिक रोक (Lien Marking) लगाने का अनुरोध है:\n\n"
                f"संदेहास्पद लाभार्थी का विवरण:\n"
                f"• लाभार्थी की UPI ID (VPA): {vpa}\n"
                f"• लाभार्थी खाता संख्या (यदि उपलब्ध हो): {ben_acc}\n"
                f"• लाभार्थी बैंक: {ben_bank}\n"
                f"• अनधिकृत कटौती राशि: {amount_fmt}\n"
                f"• 12 अंकों का UPI UTR: {utr}\n"
                f"• लेनदेन की तिथि: {date_str}\n\n"
                f"महत्वपूर्ण विधिक सूचना:\n"
                f"खाते पर लीन या फ्रीज लगाने का अधिकार पूर्णतः बैंक और संबंधित पुलिस प्रशासन के वैधानिक अधिकार क्षेत्र में है। "
                f"यह दस्तावेज गोल्डन आवर के दौरान त्वरित प्रशासनिक संज्ञान हेतु एक आधिकारिक अनुरोध पत्र है।\n\n"
                f"भवदीय,\n"
                f"{case_data['victim_name']}\n"
                f"मोबाइल: {case_data['victim_phone']}"
            )
            actions = [
                "यह पत्र प्राप्तकर्ता बैंक के नोडल अधिकारी को ईमेल द्वारा भेजें।",
                "अपने बैंक से कहें कि वे प्राप्तकर्ता बैंक को बैंकिंग नेटवर्क पर त्वरित संदेश भेजें।",
                "1930 कॉल के दौरान ऑपरेटर को प्राप्तकर्ता बैंक का नाम अवश्य नोट कराएं।"
            ]
        else:
            title = "Urgent Bank Account Lien / Debit Freeze Requisition Draft"
            content = (
                f"Date: {datetime.now().strftime('%d %B %Y')}\n\n"
                f"To,\n"
                f"The Chief Vigilance Officer / Cyber Fraud Nodal Officer,\n"
                f"{ben_bank},\n\n"
                f"Subject: Urgent Requisition to Place Administrative Lien / Debit Freeze on Fraudulent Recipient – UTR: {utr}\n\n"
                f"Dear Sir/Madam,\n\n"
                f"I am writing within the Golden Hour window to register an emergency dispute concerning an unauthorized UPI fund diversion. "
                f"A fraudulent transfer siphoned funds from my account directly to a beneficiary handle maintained at your institution. "
                f"In alignment with Ministry of Home Affairs (I4C) Citizen Financial Cyber Fraud SOPs, I respectfully request your Fraud Risk Cell "
                f"to review the suspicious transaction and place an immediate administrative debit hold / lien marking on the beneficiary account.\n\n"
                f"SUSPECTED BENEFICIARY SPECIFICS:\n"
                f"• Beneficiary UPI VPA: {vpa}\n"
                f"• Beneficiary Account (if visible): {ben_acc}\n"
                f"• Receiving Bank: {ben_bank}\n"
                f"• Disputed Fraud Amount: {amount_fmt}\n"
                f"• 12-Digit UPI Transaction ID / UTR: {utr}\n"
                f"• Transfer Date & Time: {datetime_str}\n\n"
                f"MANDATORY LEGAL DISCLAIMER:\n"
                f"The legal decision and statutory authority to freeze, restrict, or lien any bank account resides solely with the receiving bank "
                f"or law enforcement authority under Section 102 CrPC / BNSS. This requisition serves as an urgent victim notice to safeguard disputed funds.\n\n"
                f"Respectfully submitted,\n"
                f"{case_data['victim_name']}\n"
                f"Contact: {case_data['victim_phone']} | Email: {case_data['victim_email']}"
            )
            actions = [
                "Email this requisition to the Beneficiary Bank's Fraud Desk and Nodal Officer.",
                "Instruct your home bank to issue an inter-bank alert via the NPCI portal.",
                "Quote the receiving bank's IFSC/code during your 1930 telephone intake."
            ]

        return GeneratedDocument(
            doc_type=ComplaintDocType.BANK_FREEZE_REQUEST,
            title=title,
            language=lang,
            content=content,
            structured_fields={
                "beneficiary_upi_id": vpa,
                "beneficiary_account": ben_acc,
                "beneficiary_bank": ben_bank,
                "transaction_id_utr": utr,
                "amount": amount,
                "incident_date": date_str
            },
            missing_fields=missing,
            action_items=actions,
            is_user_edited=False
        )

    # -------------------------------------------------------------------------
    # 3. 1930 HELPLINE CALL SCRIPT
    # -------------------------------------------------------------------------
    def _generate_helpline_script(
        self,
        case_data: Dict[str, Any],
        verified: Dict[str, Any],
        missing: List[str],
        lang: DocumentLanguage
    ) -> GeneratedDocument:
        utr = verified.get("transaction_id_utr") or NOT_FOUND_LABEL
        amount = verified.get("amount") or 0.0
        amount_fmt = f"INR {amount:,.2f}" if amount else NOT_FOUND_LABEL
        vpa = verified.get("beneficiary_upi_id") or NOT_FOUND_LABEL
        ben_bank = verified.get("beneficiary_bank") or NOT_FOUND_LABEL
        date_str = case_data.get("incident_date") or NOT_FOUND_LABEL
        time_str = case_data.get("incident_time") or NOT_FOUND_LABEL
        datetime_str = case_data.get("incident_datetime_display") or NOT_FOUND_LABEL

        # Format UTR with spaced digits for easy verbal reading
        utr_spaced = " ".join(list(str(utr))) if utr != NOT_FOUND_LABEL else utr

        if lang == DocumentLanguage.TE:
            title = "1930 జాతీయ సైబర్ హెల్ప్‌లైన్ సంభాషణ స్క్రిప్ట్ (1930 Call Script)"
            content = (
                f"📞 1930 ఆపరేటర్‌తో మాట్లాడే విధానం (కాల్ స్క్రిప్ట్):\n\n"
                f"ఆపరేటర్ నమస్కారం చెప్పినప్పుడు మీరు చెప్పవలసిన మాటలు:\n\n"
                f"\"నమస్కారం సార్/మేడమ్, నా బ్యాంక్ ఖాతా నుండి కొద్దిసేపటి క్రితం ఒక అనధికారిక UPI మోసం జరిగింది. "
                f"నేను గోల్డెన్ అవర్ లో ఉన్నాను. దయచేసి తక్షణమే ఎన్‌సిఆర్‌పి (NCRP) పోర్టల్‌లో ఈ లావాదేవీని నమోదు చేసి మోసగాడి ఖాతాపై లీన్ పెట్టండి.\"\n\n"
                f"ఆపరేటర్ అడిగే సమాధానాలు (వెరిఫైడ్ వివరాలు చదవండి):\n"
                f"1. నా 12 అంకెల UPI UTR సంఖ్య: {utr_spaced}\n"
                f"2. డెబిట్ అయిన మొత్తం: {amount_fmt}\n"
                f"3. నా బ్యాంక్ పేరు: {case_data['victim_bank']}\n"
                f"4. మోసగాడి UPI ID (VPA): {vpa}\n"
                f"5. మోసగాడి బ్యాంక్: {ben_bank}\n"
                f"6. లావాదేవీ సమయం/తేదీ: {date_str}\n\n"
                f"కాల్ చివరలో తప్పక అడగవలసిన ప్రశ్న:\n"
                f"\"సార్, నా రిఫరెన్స్ టోకెన్ లేదా అక్నాలెడ్జ్‌మెంట్ SMS ఎప్పుడు వస్తుంది? దయచేసి టికెట్ నంబర్ చెప్పండి.\""
            )
            actions = [
                "1930 నంబర్‌కు డయల్ చేయడానికి ముందు ఈ పేజీని మీ ముందు ఉంచుకోండి.",
                "12 అంకెల UTR నంబర్‌ను ఆపరేటర్‌కు నిదానంగా స్పష్టంగా చదివి వినిపించండి.",
                "కాల్ పూర్తయ్యాక వచ్చే SMS టోకెన్‌ను జాగ్రత్తగా రాసి పెట్టుకోండి."
            ]
        elif lang == DocumentLanguage.HI:
            title = "1930 राष्ट्रीय साइबर हेल्पलाइन ऑपरेटर कॉल स्क्रिप्ट (1930 Call Script)"
            content = (
                f"📞 1930 ऑपरेटर से बात करते समय बोलने के लिए तैयार स्क्रिप्ट:\n\n"
                f"कॉल शुरू होते ही ऑपरेटर को स्पष्ट रूप से यह कहें:\n\n"
                f"\"नमस्ते, मेरे खाते से अभी-अभी एक अनधिकृत UPI लेनदेन हुआ है। "
                f"मैं अभी 'गोल्डन ऑवर' के भीतर रिपोर्ट कर रहा हूँ। कृपया तुरंत इस लेनदेन का संज्ञान लेकर प्राप्तकर्ता बैंक में राशि पर लीन (Lien) लगाएं।\"\n\n"
                f"ऑपरेटर द्वारा पूछे जाने वाले आवश्यक विवरण (स्पष्ट स्वर में बोलें):\n"
                f"1. 12 अंकों का UPI UTR नंबर: {utr_spaced}\n"
                f"2. कटी हुई राशि: {amount_fmt}\n"
                f"3. मेरे बैंक का नाम: {case_data['victim_bank']}\n"
                f"4. जालसाज की UPI ID (VPA): {vpa}\n"
                f"5. जालसाज का बैंक: {ben_bank}\n"
                f"6. लेनदेन की तिथि: {date_str}\n\n"
                f"कॉल समाप्त करने से पूर्व अनिवार्य प्रश्न:\n"
                f"\"कृपया मेरी शिकायत का NCRP पावती टोकन नंबर नोट कराएं, ताकि मैं cybercrime.gov.in पर अंतिम विवरण दर्ज कर सकूँ।\""
            )
            actions = [
                "1930 डायल करने से पहले इस स्क्रिप्ट को अपने सामने रखें।",
                "12 अंकों के UTR को एक-एक अंक करके ऑपरेटर को स्पष्ट बताएं।",
                "SMS में प्राप्त शिकायत संदर्भ टोकन को सुरक्षित नोट करें।"
            ]
        else:
            title = "1930 National Cybercrime Helpline Speaking Script"
            content = (
                f"📞 SPOKEN SCRIPT FOR 1930 OPERATOR INTAKE:\n\n"
                f"When the operator answers, state calmly and clearly:\n\n"
                f"\"Hello, I am reporting an unauthorized fraudulent UPI debit within the Golden Hour window. "
                f"I need to immediately record the transaction reference on the CFCFRMS system to alert the receiving bank to mark a lien.\"\n\n"
                f"KEY VERIFIED PARAMETERS TO COMMUNICATE (READ SLOWLY):\n"
                f"1. 12-Digit UPI Transaction UTR: {utr_spaced}\n"
                f"2. Exact Disputed Amount: {amount_fmt}\n"
                f"3. Transaction Date: {date_str}\n"
                f"4. Transaction Time: {time_str}\n"
                f"5. Payee / Fraudster UPI ID (VPA): {vpa}\n"
                f"6. My Issuing Bank: {case_data['victim_bank']}\n"
                f"7. Receiving Bank Name: {ben_bank}\n\n"
                f"INCIDENT SUMMARY TO STATE:\n"
                f"\"{case_data['incident_description']}\"\n\n"
                f"CRITICAL CLOSING QUESTION TO THE OPERATOR:\n"
                f"\"Please confirm my NCRP Acknowledgement Token number so that I can track and complete filing on cybercrime.gov.in.\""
            )
            actions = [
                "Have your bank debit SMS open alongside this script.",
                "Read the 12-digit UTR digit-by-digit for operator accuracy.",
                "Immediately write down the SMS acknowledgement token."
            ]

        return GeneratedDocument(
            doc_type=ComplaintDocType.HELPLINE_1930_SCRIPT,
            title=title,
            language=lang,
            content=content,
            structured_fields={
                "transaction_id_utr": utr,
                "amount": amount,
                "sender_bank": case_data["victim_bank"],
                "beneficiary_upi_id": vpa,
                "beneficiary_bank": ben_bank,
                "incident_date": date_str
            },
            missing_fields=missing,
            action_items=actions,
            is_user_edited=False
        )

    # -------------------------------------------------------------------------
    # 4. CYBERCRIME PORTAL COMPLAINT DRAFT (cybercrime.gov.in)
    # -------------------------------------------------------------------------
    def _generate_portal_dossier(
        self,
        case_data: Dict[str, Any],
        verified: Dict[str, Any],
        missing: List[str],
        lang: DocumentLanguage
    ) -> GeneratedDocument:
        utr = verified.get("transaction_id_utr") or NOT_FOUND_LABEL
        amount = verified.get("amount") or 0.0
        amount_fmt = f"INR {amount:,.2f}" if amount else NOT_FOUND_LABEL
        vpa = verified.get("beneficiary_upi_id") or NOT_FOUND_LABEL
        ben_bank = verified.get("beneficiary_bank") or NOT_FOUND_LABEL
        date_str = case_data.get("incident_date") or NOT_FOUND_LABEL
        time_str = case_data.get("incident_time") or NOT_FOUND_LABEL
        datetime_str = case_data.get("incident_datetime_display") or NOT_FOUND_LABEL

        if lang == DocumentLanguage.TE:
            title = "జాతీయ సైబర్ క్రైమ్ పోర్టల్ (cybercrime.gov.in) ఫిర్యాదు డ్రాఫ్ట్"
            content = (
                f"భారత ప్రభుత్వ జాతీయ సైబర్ క్రైమ్ రిపోర్టింగ్ పోర్టల్ (NCRP) ఫారమ్ వివరాలు:\n\n"
                f"పోర్టల్ విభాగాలు & పూరించవలసిన వివరాలు:\n\n"
                f"1. కేటగిరీ: ఫైనాన్షియల్ ఫ్రాడ్ (Financial Fraud) -> UPI సంబంధిత మోసం (UPI Related Fraud)\n\n"
                f"2. బాధితుడి వివరాలు (Victim Particulars):\n"
                f"• పూర్తి పేరు: {case_data['victim_name']}\n"
                f"• మొబైల్ నంబర్: {case_data['victim_phone']}\n"
                f"• ఇమెయిల్: {case_data['victim_email']}\n"
                f"• బాధితుడి బ్యాంక్: {case_data['victim_bank']}\n\n"
                f"3. లావాదేవీ వివరాలు (Transaction Details):\n"
                f"• లావాదేవీ విధానం: UPI (Unified Payments Interface)\n"
                f"• 12 అంకెల UTR సంఖ్య: {utr}\n"
                f"• బదిలీ అయిన మొత్తం: {amount_fmt}\n"
                f"• లబ్ధిదారుడి UPI ID: {vpa}\n"
                f"• లబ్ధిదారుడి బ్యాంక్: {ben_bank}\n"
                f"• ఘటన తేదీ: {date_str}\n\n"
                f"4. ఘటన పూర్తి వివరణ (Incident Description - పోర్టల్‌లో కాపీ చేయండి):\n"
                f"{case_data['incident_description']}\n\n"
                f"5. అప్‌లోడ్ చేయవలసిన ఆధారాలు:\n"
                + "\n".join([f"• {ev}" for ev in case_data['evidence_list']]) + "\n\n"
                f"డిక్లరేషన్:\n"
                f"ఈ వివరాలు నిజమైనవని నేను ధృవీకరిస్తున్నాను. GoldenHour AI ఆటోమేటిక్‌గా పోలీసులకు ఫిర్యాదు చేయదు; నేనే స్వయంగా పోర్టల్‌లో నమోదు చేస్తున్నాను."
            )
            actions = [
                "https://cybercrime.gov.in వెబ్‌సైట్‌కి వెళ్ళండి.",
                "'Report Financial Fraud' పై క్లిక్ చేసి పై టెక్స్ట్‌ను పేస్ట్ చేయండి.",
                "మీ ఆధారాల స్క్రీన్‌షాట్‌లను అటాచ్ చేసి ఫిర్యాదు సబ్మిట్ చేయండి."
            ]
        elif lang == DocumentLanguage.HI:
            title = "राष्ट्रीय साइबर अपराध पोर्टल (cybercrime.gov.in) शिकायत प्रारूप"
            content = (
                f"गृह मंत्रालय राष्ट्रीय साइबर अपराध रिपोर्टिंग पोर्टल (NCRP) हेतु संरचित शिकायत:\n\n"
                f"पोर्टल के अनुसार आवश्यक फील्ड व विवरण:\n\n"
                f"1. अपराध श्रेणी: वित्तीय धोखाधड़ी (Financial Fraud) -> UPI संबंधी धोखाधड़ी (UPI Related Fraud)\n\n"
                f"2. शिकायतकर्ता का विवरण (Complainant Details):\n"
                f"• पूरा नाम: {case_data['victim_name']}\n"
                f"• मोबाइल नंबर: {case_data['victim_phone']}\n"
                f"• ईमेल आईडी: {case_data['victim_email']}\n"
                f"• पीड़ित का बैंक: {case_data['victim_bank']}\n\n"
                f"3. लेनदेन का विवरण (Transaction Particulars):\n"
                f"• भुगतान माध्यम: UPI\n"
                f"• 12 अंकों का UTR नंबर: {utr}\n"
                f"• कटी हुई राशि: {amount_fmt}\n"
                f"• संदिग्ध की UPI ID: {vpa}\n"
                f"• संदिग्ध का बैंक: {ben_bank}\n"
                f"• घटना की तिथि: {date_str}\n\n"
                f"4. घटना का विवरण (Incident Narrative - पोर्टल में पेस्ट करें):\n"
                f"{case_data['incident_description']}\n\n"
                f"5. संलग्न साक्ष्य फाइलें:\n"
                + "\n".join([f"• {ev}" for ev in case_data['evidence_list']]) + "\n\n"
                f"घोषणा:\n"
                f"मैं प्रमाणित करता हूँ कि उपरोक्त सभी साक्ष्य सत्य हैं। GoldenHour स्वचालित रूप से शिकायत दर्ज नहीं करता; यह प्रारूप केवल आधिकारिक पोर्टल पर स्वयं दर्ज करने के लिए है।"
            )
            actions = [
                "आधिकारिक पोर्टल https://cybercrime.gov.in पर जाएं।",
                "'Report Financial Fraud' विकल्प चुनकर इस विवरण को फॉर्म में पेस्ट करें।",
                "स्क्रीनशॉट अटैच कर शिकायत दर्ज करें और पावती रसीद डाउनलोड करें।"
            ]
        else:
            title = "National Cyber Crime Reporting Portal (cybercrime.gov.in) Complaint Dossier"
            content = (
                f"FORMAL COMPLAINT DOSSIER FOR NATIONAL CYBER CRIME REPORTING PORTAL (NCRP):\n\n"
                f"1. COMPLAINT CLASSIFICATION:\n"
                f"Category: Financial Fraud -> UPI Related Fraud / Phishing\n\n"
                f"2. COMPLAINANT PARTICULARS:\n"
                f"• Full Name: {case_data['victim_name']}\n"
                f"• Mobile Number: {case_data['victim_phone']}\n"
                f"• Email: {case_data['victim_email']}\n"
                f"• Remitter Bank: {case_data['victim_bank']}\n\n"
                f"3. DISPUTED TRANSACTION PARTICULARS:\n"
                f"• Payment Channel: {verified.get('app_used') or 'UPI (Unified Payments Interface)'}\n"
                f"• 12-Digit Reference / UTR Number: {utr}\n"
                f"• Total Disputed Loss: {amount_fmt}\n"
                f"• Suspect Beneficiary VPA: {vpa}\n"
                f"• Suspect Beneficiary Bank: {ben_bank}\n"
                f"• Transaction Date: {date_str}\n"
                f"• Transaction Time: {time_str}\n\n"
                f"4. INCIDENT NARRATIVE (COPY-PASTE READY FOR PORTAL):\n"
                f"{case_data['incident_description']}\n\n"
                f"5. EVIDENCE ATTACHMENT INDEX:\n"
                + "\n".join([f"• {ev}" for ev in case_data['evidence_list']]) + "\n\n"
                f"LEGAL ATTESTATION:\n"
                f"I attest that the information provided is accurate to the best of my knowledge. "
                f"GoldenHour provides this draft to assist self-filing and does not automatically submit complaints to law enforcement."
            )
            actions = [
                "Visit the official portal at https://cybercrime.gov.in.",
                "Click on 'Report Financial Fraud' and populate the form using this dossier.",
                "Attach the screenshot evidence files and record your formal acknowledgement number."
            ]

        return GeneratedDocument(
            doc_type=ComplaintDocType.CYBERCRIME_PORTAL_DRAFT,
            title=title,
            language=lang,
            content=content,
            structured_fields={
                "victim_name": case_data["victim_name"],
                "victim_phone": case_data["victim_phone"],
                "victim_email": case_data["victim_email"],
                "sender_bank": case_data["victim_bank"],
                "transaction_id_utr": utr,
                "amount": amount,
                "beneficiary_upi_id": vpa,
                "beneficiary_bank": ben_bank,
                "incident_date": date_str,
                "incident_time": time_str
            },
            missing_fields=missing,
            action_items=actions,
            is_user_edited=False
        )

    # -------------------------------------------------------------------------
    # 5. SUPPORTING EVIDENCE SUMMARY
    # -------------------------------------------------------------------------
    def _generate_supporting_evidence_summary(
        self,
        case_data: Dict[str, Any],
        verified: Dict[str, Any],
        missing: List[str],
        lang: DocumentLanguage
    ) -> GeneratedDocument:
        utr = verified.get("transaction_id_utr") or NOT_FOUND_LABEL
        amount = verified.get("amount") or 0.0
        amount_fmt = f"INR {amount:,.2f}" if amount else NOT_FOUND_LABEL
        vpa = verified.get("beneficiary_upi_id") or NOT_FOUND_LABEL
        ben_bank = verified.get("beneficiary_bank") or NOT_FOUND_LABEL
        sender_upi = verified.get("sender_upi_id") or NOT_FOUND_LABEL
        app_used = verified.get("app_used") or NOT_FOUND_LABEL
        date_str = case_data.get("incident_date") or NOT_FOUND_LABEL
        time_str = case_data.get("incident_time") or NOT_FOUND_LABEL
        records = case_data.get("evidence_records") or []

        if records:
            evidence_lines_en = "\n".join(
                [
                    f"{idx}. File: {r['file_name']} | Category: {r['category']} | "
                    f"Size: {r['size_kb']} KB | Uploaded: {r['uploaded_at']}\n"
                    f"   Description: {r['description']}"
                    for idx, r in enumerate(records, 1)
                ]
            )
        else:
            evidence_lines_en = f"• {NOT_FOUND_LABEL}"

        if lang == DocumentLanguage.TE:
            title = "సహాయక ఆధారాల సారాంశ పత్రం (Supporting Evidence Summary)"
            content = (
                f"కేసు సంఖ్య: {case_data['case_number']} | తయారీ తేదీ: {datetime.now().strftime('%d/%m/%Y %I:%M %p')}\n\n"
                f"1. అప్‌లోడ్ చేసిన స్క్రీన్‌షాట్ ఆధారాలు:\n"
                f"{evidence_lines_en}\n\n"
                f"2. వెలికితీసిన & ధృవీకరించిన లావాదేవీ వివరాలు:\n"
                f"• 12 అంకెల UTR / లావాదేవీ ID: {utr}\n"
                f"• మొత్తం: {amount_fmt}\n"
                f"• లావాదేవీ తేదీ: {date_str}\n"
                f"• లావాదేవీ సమయం: {time_str}\n"
                f"• లబ్ధిదారుడి UPI ID (VPA): {vpa}\n"
                f"• లబ్ధిదారుడి బ్యాంక్: {ben_bank}\n"
                f"• చెల్లింపు యాప్: {app_used}\n\n"
                f"3. ఘటన సారాంశం:\n"
                f"{case_data['incident_description']}\n\n"
                f"గమనిక: GoldenHour అసలు స్క్రీన్‌షాట్‌లను ప్రైవేట్ వాల్ట్‌లో భద్రపరుస్తుంది మరియు PIN/OTP వంటి రహస్య వివరాలను సేకరించదు."
            )
            actions = [
                "cybercrime.gov.in పోర్టల్‌లో ఫిర్యాదుతో పాటు ఈ ఆధారాల సారాంశాన్ని అటాచ్ చేయండి.",
                "అసలు స్క్రీన్‌షాట్‌లను ఎడిట్ చేయకుండా లేదా క్రాప్ చేయకుండా భద్రపరచండి."
            ]
        elif lang == DocumentLanguage.HI:
            title = "सहायक साक्ष्य सारांश दस्तावेज़ (Supporting Evidence Summary)"
            content = (
                f"केस संख्या: {case_data['case_number']} | तिथि: {datetime.now().strftime('%d/%m/%Y %I:%M %p')}\n\n"
                f"1. अपलोड किए गए स्क्रीनशॉट व साक्ष्य संदर्भ:\n"
                f"{evidence_lines_en}\n\n"
                f"2. निकाले गए एवं सत्यापित लेनदेन विवरण:\n"
                f"• 12 अंकों का UTR / लेनदेन आईडी: {utr}\n"
                f"• राशि: {amount_fmt}\n"
                f"• लेनदेन की तिथि: {date_str}\n"
                f"• लेनदेन का समय: {time_str}\n"
                f"• प्राप्तकर्ता UPI ID (VPA): {vpa}\n"
                f"• प्राप्तकर्ता बैंक: {ben_bank}\n"
                f"• भुगतान ऐप: {app_used}\n\n"
                f"3. घटना विवरण:\n"
                f"{case_data['incident_description']}\n\n"
                f"सूचना: सभी मूल स्क्रीनशॉट सुरक्षित रूप से संरक्षित हैं और कोई भी UPI PIN/OTP संग्रहीत नहीं किया गया है।"
            )
            actions = [
                "बैंक और cybercrime.gov.in पोर्टल पर इस साक्ष्य सारांश को मूल स्क्रीनशॉट के साथ संलग्न करें।",
                "सभी मूल डिजिटल रसीदें जांच पूर्ण होने तक सुरक्षित रखें।"
            ]
        else:
            title = "Supporting Evidence Summary & Transaction Dossier"
            content = (
                f"CASE REFERENCE: {case_data['case_number']} | GENERATED: {datetime.now().strftime('%d %B %Y, %I:%M %p')}\n\n"
                f"1. UPLOADED SCREENSHOT & EVIDENCE REFERENCES:\n"
                f"{evidence_lines_en}\n\n"
                f"2. EXTRACTED & CONFIRMED TRANSACTION DETAILS:\n"
                f"• 12-Digit UTR / Transaction ID: {utr}\n"
                f"• Transaction Amount: {amount_fmt}\n"
                f"• Transaction Date: {date_str}\n"
                f"• Transaction Time: {time_str}\n"
                f"• Payee / Beneficiary UPI ID (VPA): {vpa}\n"
                f"• Beneficiary Bank: {ben_bank}\n"
                f"• Sender UPI ID: {sender_upi}\n"
                f"• Payment Channel / App: {app_used}\n\n"
                f"3. RELEVANT INCIDENT INFORMATION:\n"
                f"• Incident Title: {case_data.get('title', case_data['case_number'])}\n"
                f"• Fraud Category: {case_data.get('fraud_category', 'UNAUTHORIZED_UPI_DEBIT')}\n"
                f"• Complainant Name: {case_data['victim_name']}\n"
                f"• Complainant Contact: {case_data['victim_phone']} | Email: {case_data['victim_email']}\n"
                f"• Incident Summary: {case_data['incident_description']}\n\n"
                f"INTEGRITY & PRIVACY ATTESTATION:\n"
                f"Original screenshots are preserved unaltered in private case storage. Unavailable fields are explicitly marked "
                f"as '{NOT_FOUND_LABEL}' and are never fabricated. No PINs, OTPs, or passwords are stored."
            )
            actions = [
                "Attach this evidence index alongside your original screenshots when filing on cybercrime.gov.in.",
                "Submit a copy to your bank branch fraud desk with your dispute Service Request."
            ]

        return GeneratedDocument(
            doc_type=ComplaintDocType.SUPPORTING_EVIDENCE_SUMMARY,
            title=title,
            language=lang,
            content=content,
            structured_fields={
                "victim_name": case_data["victim_name"],
                "victim_phone": case_data["victim_phone"],
                "sender_bank": case_data["victim_bank"],
                "transaction_id_utr": utr,
                "amount": amount,
                "beneficiary_upi_id": vpa,
                "beneficiary_bank": ben_bank,
                "incident_date": date_str,
                "incident_time": time_str,
                "evidence_count": len(records)
            },
            missing_fields=missing,
            action_items=actions,
            is_user_edited=False
        )


complaint_service = ComplaintService()
