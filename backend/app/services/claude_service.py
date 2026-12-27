import concurrent.futures
import os
import re
import json
import base64
import time
from typing import Dict, Any, Optional, List
from datetime import datetime
from app.core.config import settings
from app.services.validation_service import validation_service
from app.services.ocr_service import ocr_service, WINSDK_AVAILABLE, PADDLEOCR_AVAILABLE

LOW_CONFIDENCE_THRESHOLD = 0.75

KNOWN_UPI_HANDLES = {
    "ybl", "ibl", "axl", "okicici", "okaxis", "oksbi", "okhdfcbank",
    "paytm", "ptyes", "ptaxis", "pthdfc", "ptsbi", "upi", "icici", "sbi",
    "hdfcbank", "axisbank", "kotak", "barodampay", "apl", "rapl", "ikwik",
}

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False


class ClaudeService:
    def __init__(self):
        self.api_key = settings.ANTHROPIC_API_KEY
        self.client = None
        if ANTHROPIC_AVAILABLE and self.api_key and "your-claude" not in self.api_key:
            try:
                self.client = anthropic.Anthropic(api_key=self.api_key)
            except Exception:
                self.client = None

    def analyze_evidence(
        self,
        file_path: str,
        mime_type: str = "image/png",
        ocr_result: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Extracts transaction details, fraud category, and evidence from screenshot.
        Uses Claude 3.5 Sonnet Vision if configured, or actual OCR & pattern extraction.
        Never fabricates fake numbers if data is absent.
        """
        # If Claude client is configured and file exists, invoke actual Claude Vision API
        if self.client and file_path and os.path.exists(file_path):
            vision_started = time.monotonic()
            try:
                with open(file_path, "rb") as img_f:
                    img_bytes = img_f.read()
                    base64_data = base64.b64encode(img_bytes).decode("utf-8")

                media_type = mime_type
                if not media_type or media_type == "application/octet-stream":
                    if file_path.lower().endswith(".png"):
                        media_type = "image/png"
                    elif file_path.lower().endswith((".jpg", ".jpeg")):
                        media_type = "image/jpeg"
                    elif file_path.lower().endswith(".webp"):
                        media_type = "image/webp"

                system_prompt = (
                    "You are GoldenHour, a specialized fintech AI analyzing evidence of UPI fraud in India. "
                    "CRITICAL SECURITY MANDATE: NEVER extract, echo, or store UPI PINs, MPINs, OTPs, CVVs, or netbanking passwords. "
                    "Extract only factual evidence from the document: "
                    "12-digit UTR/UPI Ref No, exact debited amount, timestamp, sender UPI ID/VPA, beneficiary UPI ID/VPA, "
                    "beneficiary bank name, beneficiary account number, app used (PhonePe, Google Pay, Paytm, BHIM, etc.), "
                    "and scam category (e.g. PHISHING_PAYMENT_LINK, FAKE_QR_SCAM, LOTTERY_REWARD_SCAM, INVESTMENT_PART_TIME_JOB_SCAM, BANK_IMPERSONATION). "
                    "Strict anti-hallucination: If a field is not present or illegible, set its value to null. Never guess. "
                    "Return ONLY valid JSON matching this structure: "
                    "{\"transaction\": {\"transaction_id_utr\": str|null, \"amount\": float|null, \"timestamp\": str|null, "
                    "\"sender_upi_id\": str|null, \"beneficiary_upi_id\": str|null, \"beneficiary_account\": str|null, "
                    "\"beneficiary_bank\": str|null, \"app_used\": str|null}, "
                    "\"detected_category\": str, \"confidence_score\": float, \"raw_text_summary\": str}"
                )

                response = self.client.messages.create(
                    model=settings.ANTHROPIC_MODEL,
                    max_tokens=1024,
                    timeout=4.5,
                    system=system_prompt,
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "image",
                                    "source": {
                                        "type": "base64",
                                        "media_type": media_type,
                                        "data": base64_data
                                    }
                                },
                                {
                                    "type": "text",
                                    "text": "Extract all transaction parameters and fraud evidence from this screenshot according to instructions."
                                }
                            ]
                        }
                    ]
                )

                # Parse JSON content
                resp_text = response.content[0].text.strip()
                # Remove markdown fences if present
                if resp_text.startswith("```"):
                    lines = resp_text.splitlines()
                    resp_text = "\n".join(lines[1:-1] if lines[-1].startswith("```") else lines[1:])
                parsed = json.loads(resp_text)
                
                # Sanitize extracted text
                raw_summary = parsed.get("raw_text_summary", "")
                sanitized_summary, redacted = validation_service.inspect_and_sanitize_text(raw_summary)

                result = {
                    "transaction": parsed.get("transaction", {}),
                    "detected_category": parsed.get("detected_category", "UNAUTHORIZED_UPI_DEBIT"),
                    "confidence_score": float(parsed.get("confidence_score", 0.95)),
                    "raw_text_summary": sanitized_summary,
                    "redacted_sensitive_data": redacted,
                    "security_flags": ["Analyzed with Claude 3.5 Sonnet Vision"]
                }
                print(f"[ExtractionTiming] stage=vision outcome=success ms={(time.monotonic() - vision_started) * 1000:.0f}", flush=True)
                return result
            except Exception as e:
                # Log and fallback to genuine OCR extraction
                print(f"[ExtractionTiming] stage=vision outcome=fallback error={type(e).__name__} ms={(time.monotonic() - vision_started) * 1000:.0f}", flush=True)

        # Real OCR + Pattern Extraction Engine (operates locally without third-party API)
        ocr_started = time.monotonic()
        try:
            return self._extract_from_ocr(file_path, ocr_result=ocr_result)
        finally:
            print(f"[ExtractionTiming] stage=ocr ms={(time.monotonic() - ocr_started) * 1000:.0f}", flush=True)

    @staticmethod
    def _compute_field_confidence(
        has_value: bool,
        base_confidence: float,
        img_quality_score: float,
        penalty: float = 0.0,
        reason_if_low: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Computes a genuine, bounded field confidence score from OCR quality, pattern strength, and ambiguity."""
        if not has_value:
            return {
                "confidence": 0.0,
                "confidence_level": "NOT_FOUND",
                "requires_manual_verification": True,
                "reason": "Not found in uploaded evidence",
            }
        score = round(max(0.15, min(0.99, base_confidence * (0.45 + 0.55 * img_quality_score) - penalty)), 3)
        if score >= 0.85:
            level = "HIGH"
        elif score >= LOW_CONFIDENCE_THRESHOLD:
            level = "MEDIUM"
        else:
            level = "LOW"
        needs_manual = score < LOW_CONFIDENCE_THRESHOLD
        reason = reason_if_low if (needs_manual and reason_if_low) else (
            f"Low confidence ({round(score * 100)}%): please verify manually against bank receipt."
            if needs_manual else "Extracted with sufficient confidence"
        )
        return {
            "confidence": score,
            "confidence_level": level,
            "requires_manual_verification": needs_manual,
            "reason": reason,
        }

    @staticmethod
    def _analyze_fraud_signals(
        sanitized_text: str,
        beneficiary_vpa: Optional[str],
        beneficiary_name: Optional[str],
        amount: Optional[float],
    ) -> Dict[str, Any]:
        """
        Analyzes OCR text and extracted entities for UPI fraud signals, scam modus operandi,
        and transaction status without hardcoding dataset labels.
        """
        text_lower = sanitized_text.lower()
        combined_payee = f"{beneficiary_vpa or ''} {beneficiary_name or ''}".lower()
        indicators: List[str] = []
        risk_score = 0.0

        # Transaction status detection
        if any(w in text_lower for w in ["collect request", "requested money", "approve to receive", "pay request"]):
            tx_status = "COLLECT_REQUEST"
        elif any(w in text_lower for w in ["transaction failed", "payment failed", "declined", "failed"]):
            tx_status = "FAILED"
        elif any(w in text_lower for w in ["pending", "processing", "awaiting confirmation"]):
            tx_status = "PENDING"
        elif any(w in text_lower for w in ["successful", "completed", "paid successfully", "money sent", "debited"]):
            tx_status = "SUCCESS"
        else:
            tx_status = "UNKNOWN"

        # Category & fraud indicator rules
        category = "NEEDS_CLASSIFICATION"
        if any(w in text_lower for w in ["electricity", "power bill", "bill disconnect", "disconnect tonight", "power cut"]):
            category = "PHISHING_PAYMENT_LINK"
            indicators.append("Utility disconnection threat / phishing lure")
            risk_score += 0.55
        elif any(w in text_lower for w in ["scan to receive", "receive money qr", "qr code to receive", "fake qr", "scan qr to get"]):
            category = "FAKE_QR_SCAM"
            indicators.append("Deceptive QR code 'scan to receive' pretext")
            risk_score += 0.65
        elif any(w in text_lower for w in ["collect request", "approve request", "requested money", "enter pin to receive", "upi pin to receive"]):
            category = "UPI_COLLECT_REQUEST_FRAUD"
            indicators.append("Deceptive UPI collect / PIN-to-receive request")
            risk_score += 0.65
        elif any(w in text_lower for w in ["anydesk", "teamviewer", "rustdesk", "quicksupport", "screen share", ".apk", "download apk"]):
            category = "REMOTE_ACCESS_APP_SCAM"
            indicators.append("Remote access / malicious APK instruction")
            risk_score += 0.70
        elif any(w in text_lower for w in ["kyc update", "card blocked", "pan card expired", "bank officer", "nodal officer", "sim block", "sim update", "account suspended"]):
            category = "IMPERSONATION_SCAM"
            indicators.append("Bank / telecom / government impersonation keywords")
            risk_score += 0.55
        elif any(w in text_lower for w in ["lottery", "reward prize", "winner prize", "cashback claim", "kbc", "lucky draw", "claim bonus", "prize money"]):
            category = "PHISHING_PAYMENT_LINK"
            indicators.append("Lottery / prize / cashback advance-fee lure")
            risk_score += 0.55
        elif any(w in text_lower for w in ["part time job", "task earning", "telegram task", "daily income", "work from home task", "prepaid task", "trade margin"]):
            category = "PHISHING_PAYMENT_LINK"
            indicators.append("Part-time task / investment margin lure")
            risk_score += 0.55
        elif any(w in text_lower for w in ["custom duty", "e-challan", "tax verify", "refund verify", "courier hold", "parcel hold", "processing fee"]):
            category = "IMPERSONATION_SCAM"
            indicators.append("Fee/clearance/impersonation pretext")
            risk_score += 0.45
        elif any(w in text_lower for w in ["fraud", "unauthorized", "disputed", "scam", "cheated"]):
            category = "UNAUTHORIZED_UPI_DEBIT"
            indicators.append("Explicit unauthorized/disputed transaction indicator")
            risk_score += 0.50

        # Secondary payee/VPA suspicious cues
        suspicious_payee_tokens = [
            "kyc", "verify", "claim", "reward", "bonus", "luckydraw", "lottery",
            "cashback", "helpline", "support", "loan", "task", "customduty",
            "taxverify", "echallan", "simupdate", "cardlimit", "trademargin",
            "jobportal", "airrefund", "goldpromo", "escrow", "powergrid", "courier",
        ]
        matched_tokens = [tok for tok in suspicious_payee_tokens if tok in combined_payee]
        if matched_tokens:
            indicators.append(f"Suspicious payee/VPA terms: {', '.join(matched_tokens[:3])}")
            risk_score += min(0.45, 0.25 + 0.10 * len(matched_tokens))
            if category == "NEEDS_CLASSIFICATION":
                if any(t in matched_tokens for t in ["kyc", "simupdate", "cardlimit", "echallan", "customduty", "taxverify"]):
                    category = "IMPERSONATION_SCAM"
                elif any(t in matched_tokens for t in ["claim", "reward", "bonus", "luckydraw", "lottery", "cashback", "task", "jobportal"]):
                    category = "PHISHING_PAYMENT_LINK"
                else:
                    category = "UNAUTHORIZED_UPI_DEBIT"

        # Urgency / coercion signals
        if any(w in text_lower for w in ["urgent", "immediately", "within 10 min", "tonight", "blocked", "freeze"]):
            indicators.append("High-urgency / coercive wording")
            risk_score += 0.20

        # Legitimate retail / personal cues reduce false positives when no strong fraud lure exists
        legit_cues = ["kirana", "grocery", "supermarket", "pharmacy", "medical", "restaurant", "cafe", "bakery", "dinner", "lunch", "rent", "bookstore", "fuel", "petrol", "dairy", "fruits", "vegetables", "salon"]
        if any(c in text_lower or c in combined_payee for c in legit_cues) and risk_score < 0.40:
            risk_score = max(0.0, risk_score - 0.25)

        risk_score = round(min(1.0, max(0.0, risk_score)), 3)
        is_fraud_suspected = risk_score >= 0.45

        if risk_score >= 0.70:
            risk_level = "HIGH"
        elif risk_score >= 0.45:
            risk_level = "MEDIUM"
        else:
            risk_level = "LOW"

        return {
            "is_fraud_suspected": is_fraud_suspected,
            "fraud_risk_score": risk_score,
            "fraud_risk_level": risk_level,
            "fraud_indicators": indicators,
            "detected_category": category,
            "transaction_status": tx_status,
        }

    def _extract_from_ocr(
        self, file_path: str, ocr_result: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Runs actual local OCR (Windows native / PaddleOCR) and extracts parameters without inventing data.
        Returns null for any parameters not genuinely found in the screenshot, along with genuine
        per-field confidence scores and manual verification flags.
        """
        raw_text = ""
        is_blurry = False
        quality_warning = None
        quality_metrics: Dict[str, Any] = {"quality_score": 0.90}

        if ocr_result is not None:
            raw_text = ocr_result.get("text", "")
            is_blurry = ocr_result.get("is_blurry", False)
            quality_warning = ocr_result.get("quality_warning")
            quality_metrics = ocr_result.get("quality_metrics") or quality_metrics
        elif file_path and os.path.exists(file_path):
            ocr_res = ocr_service.extract_text(file_path)
            raw_text = ocr_res.get("text", "")
            is_blurry = ocr_res.get("is_blurry", False)
            quality_warning = ocr_res.get("quality_warning")
            quality_metrics = ocr_res.get("quality_metrics") or quality_metrics

        img_q = float(quality_metrics.get("quality_score", 0.90))
        sanitized_text, redacted = validation_service.inspect_and_sanitize_text(raw_text)
        # Standardize full-width colons and OCR currency substitutions
        sanitized_text = sanitized_text.replace("：", ":").replace("尺", "₹")

        # 1. 12-Digit UTR Number & App Transaction ID
        utr = None
        utr_match_type = "none"
        utr_match = re.search(
            r"(?:UTR|UPI\s*Ref(?:\s*No)?|UPI\s*transaction\s*ID|Transaction\s*Ref|Ref(?:erence)?\s*(?:No)?|Txn\s*ID|RRN)\s*(?:\([^)]*\))?\s*[:\-]?\s*([0-9]{12})\b",
            sanitized_text,
            re.IGNORECASE
        )
        all_12_digits = [
            c for c in re.findall(r"(?<!\d)([0-9]{12})(?!\d)", sanitized_text)
            if not (c.startswith("91") and len(c) == 12 and c[2] in "6789")
        ]
        if utr_match:
            utr = utr_match.group(1)
            utr_match_type = "labeled"
        else:
            for cand in all_12_digits:
                if not cand.startswith("91") or len(cand) != 12:
                    utr = cand
                    utr_match_type = "standalone"
                    break

        tx_id_ref = None
        tx_ref_match = re.search(
            r"(?:Google\s*transaction\s*ID|Paytm\s*Order\s*ID|Order\s*ID|Transaction\s*ID)\s*[:\-]?\s*([A-Za-z0-9]{12,35})",
            sanitized_text,
            re.IGNORECASE
        )
        if tx_ref_match:
            tx_id_ref = tx_ref_match.group(1)

        # 2. Transaction Amount
        amount = None
        amt_match_type = "none"
        amt_match = re.search(
            r"(?:Amount|Paid\s*Amount)\s*[:\-]?\s*(?:₹|Rs\.?|INR)?\s*([0-9,]+(?:\.[0-9]{1,2})?)",
            sanitized_text,
            re.IGNORECASE
        )
        if not amt_match:
            amt_match = re.search(
                r"(?:Paid|Total)\s*[:\-]?\s*(?:₹|Rs\.?|INR)?\s*([0-9,]+(?:\.[0-9]{1,2})?)|(?:₹|Rs\.?|INR)\s*[:\-]?\s*([0-9,]+(?:\.[0-9]{1,2})?)",
                sanitized_text,
                re.IGNORECASE
            )
        if amt_match:
            raw_amt = amt_match.group(1) if amt_match.lastindex == 1 else (amt_match.group(1) or amt_match.group(2))
            try:
                amount = float(raw_amt.replace(",", ""))
                amt_match_type = "labeled_currency"
            except (ValueError, AttributeError):
                amount = None
        if amount is None:
            dec_matches = re.findall(r"\b([0-9]{1,3}(?:,[0-9]{2,3})*\.[0-9]{2}|[0-9]{2,7}\.[0-9]{2})\b", sanitized_text)
            if dec_matches:
                try:
                    amount = float(dec_matches[0].replace(",", ""))
                    amt_match_type = "decimal_fallback"
                except ValueError:
                    amount = None
            else:
                comma_matches = re.findall(r"\b([1-9][0-9]{0,2}(?:,[0-9]{2,3})+)\b", sanitized_text)
                if comma_matches:
                    try:
                        amount = float(comma_matches[0].replace(",", ""))
                        amt_match_type = "comma_fallback"
                    except ValueError:
                        amount = None

        distinct_amounts = set()
        for a_tok in re.findall(r"(?:₹|Rs\.?|INR)\s*([0-9,]+(?:\.[0-9]{1,2})?)", sanitized_text, re.IGNORECASE):
            try:
                distinct_amounts.add(float(a_tok.replace(",", "")))
            except ValueError:
                pass

        # 3. VPAs (UPI IDs) - strict regex with '@'
        vpas = re.findall(r"\b([a-zA-Z0-9.\-_]{2,64}@[a-zA-Z]{2,32})\b", sanitized_text)
        beneficiary_vpa = None
        sender_vpa = None
        vpa_match_type = "none"

        # Detect two-column OCR block where labels appear clustered before values
        text_lower_vpa = sanitized_text.lower()
        if len(vpas) == 2:
            idx0 = sanitized_text.find(vpas[0])
            idx1 = sanitized_text.find(vpas[1])
            ben_lbl_pos = min(
                [p for p in [
                    text_lower_vpa.find("beneficiary upi"),
                    text_lower_vpa.find("payee upi"),
                    text_lower_vpa.find("paid to"),
                ] if p != -1],
                default=-1,
            )
            snd_lbl_pos = min(
                [p for p in [
                    text_lower_vpa.find("sender upi"),
                    text_lower_vpa.find("from upi"),
                    text_lower_vpa.find("payer upi"),
                ] if p != -1],
                default=-1,
            )
            if ben_lbl_pos != -1 and snd_lbl_pos != -1 and ben_lbl_pos < snd_lbl_pos < idx0 < idx1:
                beneficiary_vpa = vpas[0]
                sender_vpa = vpas[1]
                vpa_match_type = "column_ordered"

        if not beneficiary_vpa and not sender_vpa:
            for v in vpas:
                idx = sanitized_text.find(v)
                context_before = sanitized_text[max(0, idx - 60):idx].lower()
                if any(k in context_before for k in ["debited from", "from:", "from ", "sender", "payer", "victim"]):
                    if not sender_vpa:
                        sender_vpa = v
                elif any(k in context_before for k in ["paid to", "to:", "to ", "beneficiary", "payee", "transfer to", "upi id:"]):
                    if not beneficiary_vpa:
                        beneficiary_vpa = v
                        vpa_match_type = "labeled"

        if not beneficiary_vpa and vpas:
            non_sender_vpas = [v for v in vpas if v != sender_vpa]
            if non_sender_vpas:
                if len(vpas) == 1 and "sender upi" in text_lower_vpa and not any(
                    lbl in text_lower_vpa for lbl in ["beneficiary upi", "payee upi", "upi id:"]
                ):
                    sender_vpa = vpas[0]
                else:
                    beneficiary_vpa = non_sender_vpas[0]
                    if vpa_match_type == "none":
                        vpa_match_type = "fallback"
        if not sender_vpa and len(vpas) > 1:
            non_ben_vpas = [v for v in vpas if v != beneficiary_vpa]
            if non_ben_vpas:
                sender_vpa = non_ben_vpas[0]

        # 4. Payee & Payer Details (Name + Bank)
        beneficiary_name = None
        ben_name_match = re.search(
            r"(?:Beneficiary\s*Name|Payee\s*Name)\s*[:\-]?\s*\n?\s*([A-Za-z][A-Za-z0-9 &.\-]{2,38}?)(?=\s*(?:\r?\n|UPI\s*ID|Payee\s*UPI|Beneficiary\s*Bank|Merchant|$))",
            sanitized_text,
            re.IGNORECASE
        )
        if not ben_name_match:
            ben_name_match = re.search(
                r"(?:Paid\s+to|To\s*:)\s*[:\-]?\s*\n?\s*([A-Za-z][A-Za-z0-9 &.\-]{2,38}?)(?=\s*(?:\r?\n|@|[0-9]{4,}|UPI\s*ID|Payee\s*UPI|Beneficiary|Merchant|Payment|Transfer|$))",
                sanitized_text,
                re.IGNORECASE
            )
        if ben_name_match:
            cand_name = ben_name_match.group(1).strip()
            if cand_name.startswith("O "):
                cand_name = cand_name[2:].strip()
            # Filter out label words captured in two-column OCR layouts
            if not any(lbl in cand_name.lower() for lbl in ["beneficiary upi", "beneficiary bank", "transaction ref", "upi id", "receive"]):
                beneficiary_name = cand_name

        sender_name = None
        snd_name_match = re.search(
            r"(?:Payer\s*Name|Sender\s*Name|From\s*Name)\s*[:\-]\s*\n?\s*([A-Za-z][A-Za-z .\-]{2,35}?)(?=\s*(?:\r?\n|Debited|Sender|UPI|@|\d|$))",
            sanitized_text,
            re.IGNORECASE
        )
        if snd_name_match:
            cand_sn = snd_name_match.group(1).strip()
            if not any(lbl in cand_sn.lower() for lbl in ["debited from", "sender upi", "upi id"]):
                sender_name = cand_sn

        known_banks_re = r"(?:Axis Bank|State Bank of India|SBI|HDFC Bank|ICICI Bank|YES BANK|Punjab National Bank|PNB|Kotak|Bank of Baroda|Canara Bank)"
        sender_bank = None
        # Masked account format (e.g. "Axis Bank XX4192" or "HDFC Bank 8821") strongly identifies the payer's debited account
        masked_bank_match = re.search(
            rf"\b({known_banks_re}\s+(?:XX|\*+)?\d{{4}})\b",
            sanitized_text,
            re.IGNORECASE
        )
        if masked_bank_match:
            sender_bank = masked_bank_match.group(1).strip()
        else:
            snd_bank_match = re.search(
                rf"(?:Debited\s*from|From\s*Bank|Paid\s*from)\s*[:\-]\s*({known_banks_re}(?:\s+(?:XX|\*+)?\d{{3,4}})?)",
                sanitized_text,
                re.IGNORECASE
            )
            if snd_bank_match:
                sender_bank = snd_bank_match.group(1).strip()

        text_lower = sanitized_text.lower()
        bank_name = None
        ben_bank_match = re.search(
            rf"(?:Beneficiary\s*Bank|Receiving\s*Bank)\s*[:\-]\s*({known_banks_re})",
            sanitized_text,
            re.IGNORECASE
        )
        if ben_bank_match:
            bank_name = ben_bank_match.group(1).strip()
        else:
            # Avoid picking the masked sender bank (e.g. "SBI XX1904") as beneficiary bank when another bank is present
            masked_lower = sender_bank.lower() if sender_bank else ""
            masked_bank_prefix = masked_lower.split(" xx")[0].strip() if " xx" in masked_lower else ""
            for b in [
                "Axis Bank", "State Bank of India", "SBI", "HDFC Bank", "ICICI Bank",
                "YES BANK", "Punjab National Bank", "PNB", "Kotak", "Bank of Baroda", "Canara Bank"
            ]:
                if b.lower() in text_lower:
                    if sender_bank and re.search(rf"\b{re.escape(b)}\s+(?:XX|\*+)?\d{{4}}\b", sanitized_text, re.IGNORECASE):
                        # Only accept this bank if it also appears standalone without XX\d{4}
                        without_masked = re.sub(rf"\b{re.escape(b)}\s+(?:XX|\*+)?\d{{4}}\b", "", sanitized_text, flags=re.IGNORECASE)
                        if b.lower() not in without_masked.lower():
                            continue
                    bank_name = b
                    break

        payer_parts = [p for p in [sender_name, sender_vpa, sender_bank] if p]
        payer_details = " | ".join(payer_parts) if payer_parts else None

        payee_parts = [p for p in [beneficiary_name, beneficiary_vpa, bank_name] if p]
        payee_details = " | ".join(payee_parts) if payee_parts else None

        # 5. Date & Time from Screenshot
        date_str = None
        date_match_type = "none"
        time_str = None
        time_match_type = "none"

        labeled_time_match = re.search(
            r"(?:Transaction\s*Time|Time)\s*[:\-]\s*((?:0?[1-9]|1[0-2]):[0-5][0-9]\s*(?:am|pm|AM|PM)|(?:[01]?[0-9]|2[0-3]):[0-5][0-9])",
            sanitized_text,
            re.IGNORECASE
        )
        all_12h_times = re.findall(r"((?:0?[1-9]|1[0-2]):[0-5][0-9]\s*(?:am|pm|AM|PM))", sanitized_text)
        all_24h_times = re.findall(r"\b((?:[01]?[0-9]|2[0-3]):[0-5][0-9])\b", sanitized_text)
        if labeled_time_match:
            time_str = labeled_time_match.group(1).strip()
            time_match_type = "12h_ampm" if re.search(r"am|pm", time_str, re.IGNORECASE) else "24h_fallback"
        elif all_12h_times:
            time_str = all_12h_times[-1].strip() if len(all_12h_times) > 1 else all_12h_times[0].strip()
            time_match_type = "12h_ampm"
        elif all_24h_times:
            # Skip standalone top status bar clock if multiple 24h times exist
            time_str = all_24h_times[-1].strip() if len(all_24h_times) > 1 else all_24h_times[0].strip()
            time_match_type = "24h_fallback"

        date_match = re.search(
            r"([0-3]?[0-9]\s*(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s*20\d{2})",
            sanitized_text,
            re.IGNORECASE
        )
        if date_match:
            date_match_type = "explicit_month"
        else:
            date_match = re.search(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b", sanitized_text)
            if date_match:
                date_match_type = "numeric_fallback"

        if date_match:
            raw_date = date_match.group(1).strip()
            dm = re.match(r"([0-3]?[0-9])\s*([A-Za-z]+)\s*(20\d{2})", raw_date, re.IGNORECASE)
            if dm:
                date_str = f"{dm.group(1)} {dm.group(2).capitalize()} {dm.group(3)}"
            else:
                date_str = raw_date

        timestamp_str = None
        if date_str and time_str:
            timestamp_str = f"{date_str}, {time_str}"
        elif date_str:
            timestamp_str = date_str
        elif time_str:
            timestamp_str = time_str

        # 6. Fraudster Phone Number (from SMS or WhatsApp)
        fraudster_phone = None
        phone_matches = re.findall(r"(?<![a-zA-Z0-9])(?:(?:\+91|91)[\s-]?)?([6-9]\d{9})(?![a-zA-Z0-9])", sanitized_text)
        for cand in phone_matches:
            if utr and cand in utr:
                continue
            if tx_id_ref and cand in tx_id_ref:
                continue
            context_idx = sanitized_text.find(cand)
            surrounding = sanitized_text[max(0, context_idx - 35):min(len(sanitized_text), context_idx + 35)].lower()
            if any(h in surrounding for h in ["support", "helpline", "toll free", "customer care"]):
                continue
            fraudster_phone = f"+91{cand}"
            break

        # 7. Payment App Detection
        app_used = "UPI"
        if "phonepe" in text_lower:
            app_used = "PhonePe"
        elif "gpay" in text_lower or "google pay" in text_lower:
            app_used = "Google Pay"
        elif "paytm" in text_lower:
            app_used = "Paytm"
        elif "bhim" in text_lower:
            app_used = "BHIM UPI"
        elif "cred" in text_lower:
            app_used = "CRED"

        # 8. Fraud Signal Analysis & Transaction Classification
        fraud_analysis = self._analyze_fraud_signals(
            sanitized_text=sanitized_text,
            beneficiary_vpa=beneficiary_vpa,
            beneficiary_name=beneficiary_name,
            amount=amount,
        )
        category = fraud_analysis["detected_category"]

        # 9. Per-Field Confidence Scoring (Image Quality + Match Strength + Ambiguity)
        utr_base = 0.95 if utr_match_type == "labeled" else (0.68 if utr_match_type == "standalone" else 0.0)
        utr_penalty = 0.16 if len(set(all_12_digits)) > 1 else 0.0
        tx_id_val = utr or tx_id_ref
        tx_id_base = utr_base if utr else (0.66 if tx_id_ref else 0.0)

        amt_base = (
            0.94 if amt_match_type == "labeled_currency"
            else (0.70 if amt_match_type == "decimal_fallback" else (0.62 if amt_match_type == "comma_fallback" else 0.0))
        )
        amt_penalty = 0.18 if len(distinct_amounts) > 1 else 0.0

        date_base = 0.93 if date_match_type == "explicit_month" else (0.73 if date_match_type == "numeric_fallback" else 0.0)
        time_base = 0.92 if time_match_type == "12h_ampm" else (0.68 if time_match_type == "24h_fallback" else 0.0)
        time_penalty = 0.16 if len(set(all_12h_times)) > 1 or (time_match_type == "24h_fallback" and len(set(all_24h_times)) > 1) else 0.0

        vpa_handle = beneficiary_vpa.split("@", 1)[1].lower() if (beneficiary_vpa and "@" in beneficiary_vpa) else ""
        vpa_base = 0.93 if vpa_match_type in {"labeled", "column_ordered"} else (0.68 if vpa_match_type == "fallback" else 0.0)
        vpa_penalty = (0.14 if len(set(vpas)) > 2 else 0.0) + (0.10 if vpa_handle and vpa_handle not in KNOWN_UPI_HANDLES else 0.0)

        payer_base = 0.91 if (sender_vpa and (sender_bank or sender_name)) else (0.72 if payer_details else 0.0)
        payee_base = 0.91 if (beneficiary_name and (beneficiary_vpa or bank_name)) else (0.70 if payee_details else 0.0)

        field_confidence = {
            "transaction_id_utr": self._compute_field_confidence(utr is not None, utr_base, img_q, utr_penalty),
            "transaction_id": self._compute_field_confidence(tx_id_val is not None, tx_id_base, img_q, utr_penalty),
            "amount": self._compute_field_confidence(amount is not None, amt_base, img_q, amt_penalty),
            "transaction_date": self._compute_field_confidence(date_str is not None, date_base, img_q),
            "transaction_time": self._compute_field_confidence(time_str is not None, time_base, img_q, time_penalty),
            "beneficiary_upi_id": self._compute_field_confidence(beneficiary_vpa is not None, vpa_base, img_q, vpa_penalty),
            "payer_details": self._compute_field_confidence(payer_details is not None, payer_base, img_q),
            "payee_details": self._compute_field_confidence(payee_details is not None, payee_base, img_q),
            "app_used": self._compute_field_confidence(app_used != "UPI", 0.95 if app_used != "UPI" else 0.45, img_q),
            "beneficiary_bank": self._compute_field_confidence(bank_name is not None, 0.90 if bank_name else 0.0, img_q),
        }

        present_confs = [
            field_confidence[k]["confidence"]
            for k in ["transaction_id", "amount", "transaction_date", "transaction_time", "beneficiary_upi_id"]
            if field_confidence[k]["confidence"] > 0
        ]
        confidence = round(sum(present_confs) / len(present_confs), 3) if present_confs else 0.0
        low_confidence_fields = [
            k for k, v in field_confidence.items()
            if v["requires_manual_verification"]
        ]
        requires_manual_verification = bool(is_blurry or low_confidence_fields)

        flags = []
        if is_blurry:
            flags.append("Warning: Image text was blurry or partially unreadable.")
        if not utr:
            flags.append("12-digit UTR not found in this image.")
        if not beneficiary_vpa:
            flags.append("Beneficiary UPI VPA not found in this image.")
        if requires_manual_verification:
            flags.append("Manual user verification requested due to low confidence or missing fields.")

        return {
            "transaction": {
                "transaction_id_utr": utr,
                "amount": amount,
                "timestamp": timestamp_str,
                "transaction_date": date_str,
                "transaction_time": time_str,
                "sender_upi_id": sender_vpa,
                "sender_name": sender_name,
                "sender_bank": sender_bank,
                "beneficiary_upi_id": beneficiary_vpa,
                "beneficiary_name": beneficiary_name,
                "beneficiary_bank": bank_name,
                "payer_details": payer_details,
                "payee_details": payee_details,
                "app_used": app_used,
                "transaction_ref_id": tx_id_ref
            },
            "fraudster_phone": fraudster_phone,
            "detected_category": category,
            "fraud_analysis": fraud_analysis,
            "transaction_classification": {
                "app_used": app_used,
                "transaction_status": fraud_analysis["transaction_status"],
                "scam_category": category,
            },
            "confidence_score": confidence,
            "field_confidence": field_confidence,
            "low_confidence_fields": low_confidence_fields,
            "requires_manual_verification": requires_manual_verification,
            "quality_metrics": quality_metrics,
            "raw_text_summary": sanitized_text or "No text recognized by OCR from image.",
            "redacted_sensitive_data": redacted,
            "is_blurry": is_blurry,
            "quality_warning": quality_warning,
            "security_flags": flags
        }


    def generate_complaint_draft(self, victim_data: Dict[str, Any], transaction_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generates standard complaint text formatted for the National Cyber Crime Reporting Portal (1930)
        and the Bank Nodal Officer.
        """
        utr = transaction_data.get("transaction_id_utr") or "PENDING_VERIFICATION"
        amount = transaction_data.get("amount") or 0.0
        beneficiary_upi = transaction_data.get("beneficiary_upi_id") or "UNKNOWN / NOT DETECTED"
        victim_bank = victim_data.get("victim_bank_name") or "Victim Issuing Bank"
        victim_name = victim_data.get("victim_name") or "Citizen Complainant"

        cyber_portal_text = (
            f"FORMAL COMPLAINT UNDER IT ACT & BNS REGARDING UNAUTHORIZED UPI TRANSACTION\n\n"
            f"To,\n"
            f"The Cyber Crime Investigation Cell / National Cyber Crime Reporting Portal (1930)\n\n"
            f"1. VICTIM PARTICULARS:\n"
            f"Name: {victim_name}\n"
            f"Contact: {victim_data.get('victim_phone', 'Not provided')}\n"
            f"Bank: {victim_bank}\n\n"
            f"2. FRAUDULENT TRANSACTION DETAILS:\n"
            f"12-Digit UTR / Ref No: {utr}\n"
            f"Amount Debited: INR {amount:,.2f}\n"
            f"Beneficiary / Fraudster UPI ID: {beneficiary_upi}\n"
            f"App Used: {transaction_data.get('app_used', 'UPI App')}\n"
            f"Incident Timeline: Within the Golden Hour window\n\n"
            f"3. STATEMENT OF FACTS:\n"
            f"{victim_data.get('incident_description', 'Victim was induced into an unauthorized UPI transfer.')}\n\n"
            f"4. PRAYER / RELIEF REQUESTED:\n"
            f"- Immediate request for lien marking / debit freeze on the beneficiary account at the receiving bank.\n"
            f"- Issuance of NCRP Cyber Acknowledgement Number for formal police cognizance.\n"
            f"- Retrieval of logs under Rule 3(1) of Information Technology Guidelines.\n\n"
            f"DISCLAIMER: This document has been verified by the complainant. GoldenHour does not auto-submit complaints."
        )

        bank_letter_text = (
            f"URGENT: REQUEST FOR IMMEDIATE LIEN / DEBIT FREEZE ON FRAUDULENT UPI BENEFICIARY\n\n"
            f"To,\n"
            f"The Principal Nodal Officer / Fraud Risk Management Team\n"
            f"{victim_bank}\n\n"
            f"Dear Sir/Madam,\n"
            f"Subject: Immediate dispute & lien request for unauthorized UPI transaction Ref {utr}\n\n"
            f"I am writing within the Golden Hour window to register an urgent fraud dispute. "
            f"An unauthorized amount of INR {amount:,.2f} was siphoned from my account on {datetime.now().strftime('%Y-%m-%d')} "
            f"to beneficiary VPA {beneficiary_upi} with UTR {utr}.\n\n"
            f"As per RBI Master Directions on Customer Protection (RBI/2017-18/15), I have zero/limited liability "
            f"having reported this immediately. Kindly coordinate with the beneficiary bank's Nodal Officer "
            f"to place a hold/lien on the beneficiary's wallet/account.\n\n"
            f"Sincerely,\n{victim_name}"
        )

        return {
            "cyber_crime_portal_draft": cyber_portal_text,
            "bank_nodal_letter_draft": bank_letter_text
        }

    def analyze_intake_screenshots(self, file_items: list) -> Dict[str, Any]:
        """
        Processes multiple intake screenshots (receipts, SMS, WhatsApp chats, bank receipts)
        using Claude Vision and/or genuine OCR and regex patterns.
        Parallelizes multi-file extraction and records actual processing duration.
        """
        t_start = time.perf_counter()
        all_extracted_items = []
        combined_texts = []
        
        best_utr = None
        best_beneficiary_upi = None
        best_fraudster_phone = None
        best_amount = None
        best_timestamp = None
        best_date = None
        best_time = None
        best_sender_upi = None
        best_sender_name = None
        best_sender_bank = None
        best_beneficiary_name = None
        best_payer_details = None
        best_payee_details = None
        detected_category = "UNAUTHORIZED_UPI_DEBIT"
        detected_app = "UPI"
        detected_bank = None
        best_field_confs: Dict[str, Dict[str, Any]] = {}

        def _analyze_one(item_obj: dict) -> Dict[str, Any]:
            p = item_obj.get("local_path") or item_obj.get("storage_path") or ""
            ct = item_obj.get("content_type", "image/png")
            from app.services import intake_cache
            before = intake_cache.fingerprint(p)
            analysis = self.analyze_evidence(file_path=p, mime_type=ct)
            if before and before == intake_cache.fingerprint(p):
                intake_cache.remember(item_obj.get("owner_id"), item_obj.get("evidence_id"), before, analysis)
            return analysis

        if len(file_items) > 1:
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(3, len(file_items))) as pool:
                analyses = list(pool.map(_analyze_one, file_items))
        else:
            analyses = [_analyze_one(item) for item in file_items]

        for item, analysis in zip(file_items, analyses):
            path = item.get("local_path") or item.get("storage_path") or ""
            filename = item.get("original_filename", "evidence.png")
            evidence_id = item.get("evidence_id", "")
            content_type = item.get("content_type", "image/png")

            tx = analysis.get("transaction", {})
            raw_summary = analysis.get("raw_text_summary", "")
            combined_texts.append(raw_summary)
            item_fc = analysis.get("field_confidence", {}) or {}
            for fk, fv in item_fc.items():
                if fk not in best_field_confs or (fv.get("confidence", 0.0) > best_field_confs[fk].get("confidence", 0.0)):
                    best_field_confs[fk] = fv

            item_utr = tx.get("transaction_id_utr")
            item_amount = tx.get("amount")
            item_time = tx.get("timestamp")
            item_date = tx.get("transaction_date")
            item_clock_time = tx.get("transaction_time")
            item_sender_vpa = tx.get("sender_upi_id")
            item_sender_name = tx.get("sender_name")
            item_sender_bank = tx.get("sender_bank")
            item_ben_vpa = tx.get("beneficiary_upi_id")
            item_ben_name = tx.get("beneficiary_name")
            item_payer_details = tx.get("payer_details")
            item_payee_details = tx.get("payee_details")
            item_app = tx.get("app_used")
            item_bank = tx.get("beneficiary_bank")

            # Strict VPA validation: must contain '@' and not be a bare phone number
            if item_ben_vpa and ("@" not in item_ben_vpa or re.match(r"^[0-9+]+$", item_ben_vpa)):
                item_ben_vpa = None

            # Detect phone number in SMS/WhatsApp
            item_phone = analysis.get("fraudster_phone")

            # Detect category
            cat = analysis.get("detected_category", "UNAUTHORIZED_UPI_DEBIT")
            if cat != "UNAUTHORIZED_UPI_DEBIT":
                detected_category = cat

            # Assign category to item
            ev_category = "UPI_RECEIPT"
            content_lower = raw_summary.lower()
            if item_utr or item_ben_vpa or any(w in content_lower for w in ["phonepe", "gpay", "paytm", "upi ref", "transaction", "paid to", "payment mode"]):
                ev_category = "UPI_RECEIPT"
            elif any(w in content_lower for w in ["statement", "passbook", "account statement"]):
                ev_category = "BANK_STATEMENT"
            elif any(w in content_lower for w in ["sms", "alert", "message", "debited from", "a/c"]):
                ev_category = "SMS_ALERT"
            elif any(w in content_lower for w in ["whatsapp", "chat", "telegram", "conversation", "hello", "hi"]) or "chat" in filename.lower():
                ev_category = "WHATSAPP_CHAT"

            # Propagate best detected fields
            if item_utr and not best_utr:
                best_utr = item_utr
            if item_ben_vpa and not best_beneficiary_upi:
                best_beneficiary_upi = item_ben_vpa
            if item_amount and not best_amount:
                best_amount = item_amount
            if item_phone and not best_fraudster_phone:
                best_fraudster_phone = item_phone
            if item_time and not best_timestamp:
                best_timestamp = item_time
            if item_date and not best_date:
                best_date = item_date
            if item_clock_time and not best_time:
                best_time = item_clock_time
            if item_sender_vpa and not best_sender_upi:
                best_sender_upi = item_sender_vpa
            if item_sender_name and not best_sender_name:
                best_sender_name = item_sender_name
            if item_sender_bank and not best_sender_bank:
                best_sender_bank = item_sender_bank
            if item_ben_name and not best_beneficiary_name:
                best_beneficiary_name = item_ben_name
            if item_payer_details and not best_payer_details:
                best_payer_details = item_payer_details
            if item_payee_details and not best_payee_details:
                best_payee_details = item_payee_details
            if item_app and item_app != "UPI":
                detected_app = item_app
            if item_bank and not detected_bank:
                detected_bank = item_bank

            all_extracted_items.append({
                "evidence_id": evidence_id,
                "file_name": filename,
                "file_size": item.get("file_size", 0),
                "content_type": content_type,
                "category": ev_category,
                "storage_path": path,
                "extracted_text_summary": raw_summary[:200] if raw_summary else "",
                "transaction_id_utr": item_utr,
                "amount": item_amount,
                "timestamp": item_time,
                "sender_upi_id": item_sender_vpa,
                "beneficiary_upi_id": item_ben_vpa,
                "fraudster_phone": item_phone,
                "beneficiary_bank": item_bank,
                "app_used": item_app,
                "detected_category": cat,
                "is_blurry": analysis.get("is_blurry", False),
                "quality_warning": analysis.get("quality_warning")
            })

        # Determine overall category & title based on aggregated evidence
        if detected_category == "PHISHING_PAYMENT_LINK":
            incident_title = f"Unauthorized {detected_app} Transfer via Phishing Link"
        elif detected_category == "FAKE_QR_SCAM":
            incident_title = f"Unauthorized Debit via Deceptive QR Code Scam"
        elif detected_category == "UPI_COLLECT_REQUEST_FRAUD":
            incident_title = f"Deceptive UPI Collect Request Fraud"
        elif detected_category == "REMOTE_ACCESS_APP_SCAM":
            incident_title = f"Cyber Fraud via Remote Screen Access"
        elif detected_category == "IMPERSONATION_SCAM":
            incident_title = f"Unauthorized Transaction via Official Impersonation"
        elif detected_category == "UNAUTHORIZED_UPI_DEBIT":
            incident_title = f"Unauthorized {detected_app} Debit Fraud Incident"
        else:
            detected_category = "NEEDS_CLASSIFICATION"
            incident_title = f"Reported {detected_app} Transaction (Needs Classification)"

        # Synthesize incident narrative strictly without invented dates/amounts
        desc_parts = []
        if best_timestamp:
            desc_parts.append(f"On {best_timestamp}, an unauthorized transaction of {detected_app} was reported by the user.")
        else:
            desc_parts.append(f"An alleged unauthorized {detected_app} transaction was reported by the user. The transaction date and time could not be identified from the uploaded evidence.")

        if detected_category == "PHISHING_PAYMENT_LINK":
            desc_parts.append("The fraud was initiated via a deceptive notification or message containing a malicious payment link.")
        elif detected_category == "FAKE_QR_SCAM":
            desc_parts.append("The perpetrator instructed the user to scan a QR code under the pretext of receiving funds, resulting in an unauthorized debit.")
        elif detected_category == "UPI_COLLECT_REQUEST_FRAUD":
            desc_parts.append("The user received a deceptive UPI collect request disguised as incoming credit.")
        elif detected_category == "REMOTE_ACCESS_APP_SCAM":
            desc_parts.append("The victim was induced into installing a remote access application.")
        elif detected_category == "IMPERSONATION_SCAM":
            desc_parts.append("The perpetrator impersonated a bank or government official demanding verification.")
        elif detected_category == "UNAUTHORIZED_UPI_DEBIT":
            desc_parts.append("Funds were debited from the account without the user's voluntary authorization.")
        else:
            desc_parts.append("The incident modus operandi requires classification based on complainant review.")

        if best_beneficiary_upi:
            desc_parts.append(f"Funds were routed to fraudulent beneficiary UPI VPA '{best_beneficiary_upi}'.")
        else:
            desc_parts.append("Beneficiary UPI ID could not be identified from the uploaded evidence.")

        if best_utr:
            desc_parts.append(f"The transaction reference / UTR is {best_utr}.")
        else:
            desc_parts.append("The 12-digit UTR was not detected in the uploaded evidence and must be verified with the bank.")

        if best_fraudster_phone:
            desc_parts.append(f"The fraudster was contacted at or operated from mobile number {best_fraudster_phone}.")

        incident_description = " ".join(desc_parts)

        # Track missing fields for clear warning in UI
        missing = []
        if not best_utr:
            missing.append("12-digit UPI Transaction ID (UTR)")
        if not best_beneficiary_upi:
            missing.append("Beneficiary UPI ID / VPA")
        if not best_timestamp:
            missing.append("Transaction Date & Time")
        # Fraudster phone number is only relevant if communication evidence (SMS or WhatsApp) is provided
        has_comm_evidence = any(
            it.get("category") in ["SMS_ALERT", "WHATSAPP_CHAT"]
            for it in all_extracted_items
        )
        if has_comm_evidence and not best_fraudster_phone:
            missing.append("Fraudster Phone Number")

        # Conflict & Quality Warnings
        fields: Dict[str, Any] = {}
        conflict_warnings: List[str] = []
        quality_warnings: List[str] = []

        seen_utrs = set()
        seen_amounts = set()
        seen_vpas = set()

        utr_source = None
        vpa_source = None
        amount_source = None
        phone_source = None
        time_source = None
        bank_source = None
        app_source = None

        for it in all_extracted_items:
            fn = it.get("file_name", "evidence")
            u = it.get("transaction_id_utr")
            if u:
                seen_utrs.add((u, fn))
                if not utr_source:
                    utr_source = fn
            a = it.get("amount")
            if a is not None:
                seen_amounts.add((a, fn))
                if not amount_source:
                    amount_source = fn
            v = it.get("beneficiary_upi_id")
            if v:
                seen_vpas.add((v, fn))
                if not vpa_source:
                    vpa_source = fn
            p = it.get("fraudster_phone")
            if p and not phone_source:
                phone_source = fn
            t = it.get("timestamp")
            if t and not time_source:
                time_source = fn
            b = it.get("beneficiary_bank")
            if b and not bank_source:
                bank_source = fn
            app = it.get("app_used")
            if app and app != "UPI" and not app_source:
                app_source = fn

            if it.get("is_blurry"):
                quality_warnings.append(
                    f"Screenshot '{fn}' appears blurry or low-resolution: {it.get('quality_warning') or 'text partially unreadable'}"
                )

        distinct_utrs = {u for u, _ in seen_utrs}
        if len(distinct_utrs) > 1:
            details = ", ".join([f"{u} ({fn})" for u, fn in seen_utrs])
            conflict_warnings.append(f"Conflicting Transaction UTRs detected across screenshots: {details}. Please verify.")

        distinct_amounts = {a for a, _ in seen_amounts}
        if len(distinct_amounts) > 1:
            details = ", ".join([f"INR {a:,.2f} ({fn})" for a, fn in seen_amounts])
            conflict_warnings.append(f"Multiple transaction amounts detected: {details}. Please confirm the amount defrauded.")

        def _build_intake_field(
            key: str,
            val: Any,
            source_file: Optional[str],
            ok_note: str,
            has_conflict: bool = False,
        ) -> Dict[str, Any]:
            if val is None or (isinstance(val, str) and not val.strip()):
                return {
                    "value": None,
                    "source_screenshot": source_file,
                    "confidence": 0.0,
                    "status": "Needs Review",
                    "requires_manual_verification": True,
                    "verification_note": "Not found in uploaded evidence",
                }
            fc = best_field_confs.get(key, {})
            conf = float(fc.get("confidence", 0.85))
            if has_conflict:
                conf = round(max(0.25, conf - 0.30), 3)
            needs_manual = has_conflict or conf < LOW_CONFIDENCE_THRESHOLD or bool(fc.get("requires_manual_verification"))
            if has_conflict:
                note = f"Conflicting values across screenshots (confidence {round(conf * 100)}%) — manual user verification required."
            elif needs_manual:
                note = fc.get("reason") or f"Low confidence ({round(conf * 100)}%) — manual user verification required."
            else:
                note = ok_note
            return {
                "value": val,
                "source_screenshot": source_file,
                "confidence": conf,
                "status": "Needs Review" if needs_manual else "Extracted",
                "requires_manual_verification": needs_manual,
                "verification_note": note,
            }

        utr_conflict = len(distinct_utrs) > 1
        amt_conflict = len(distinct_amounts) > 1

        fields["transaction_id_utr"] = _build_intake_field(
            "transaction_id_utr", best_utr, utr_source, "Extracted from payment receipt", has_conflict=utr_conflict
        )
        fields["beneficiary_upi_id"] = _build_intake_field(
            "beneficiary_upi_id", best_beneficiary_upi, vpa_source, "Verified beneficiary VPA"
        )
        fields["fraudster_phone"] = {
            "value": best_fraudster_phone,
            "source_screenshot": phone_source,
            "confidence": 0.85 if best_fraudster_phone else 0.0,
            "status": "Extracted" if best_fraudster_phone else "Needs Review",
            "requires_manual_verification": not bool(best_fraudster_phone),
            "verification_note": "Extracted from chat/SMS" if best_fraudster_phone else "Not found in uploaded evidence",
        }
        fields["amount"] = _build_intake_field(
            "amount", best_amount, amount_source, "Detected from receipt", has_conflict=amt_conflict
        )
        ts_conf = min(
            [c for c in [
                best_field_confs.get("transaction_date", {}).get("confidence", 0.0) if best_date else 0.0,
                best_field_confs.get("transaction_time", {}).get("confidence", 0.0) if best_time else 0.0,
            ] if c > 0] or [0.0]
        )
        ts_needs_manual = (not best_timestamp) or ts_conf < LOW_CONFIDENCE_THRESHOLD
        fields["transaction_date_time"] = {
            "value": best_timestamp,
            "source_screenshot": time_source,
            "confidence": ts_conf if best_timestamp else 0.0,
            "status": "Needs Review" if ts_needs_manual else "Extracted",
            "requires_manual_verification": ts_needs_manual,
            "verification_note": (
                "Not found in uploaded evidence" if not best_timestamp
                else (f"Low confidence ({round(ts_conf * 100)}%) — manual user verification required." if ts_needs_manual else "Extracted from screenshot header")
            ),
        }
        fields["transaction_date"] = _build_intake_field(
            "transaction_date", best_date, time_source, "Extracted transaction date"
        )
        fields["transaction_time"] = _build_intake_field(
            "transaction_time", best_time, time_source, "Extracted transaction time"
        )
        fields["payer_details"] = _build_intake_field(
            "payer_details", best_payer_details, utr_source or vpa_source, "Extracted payer details"
        )
        fields["payee_details"] = _build_intake_field(
            "payee_details", best_payee_details, vpa_source or utr_source, "Extracted payee details"
        )
        app_fc = best_field_confs.get("app_used", {})
        app_conf = float(app_fc.get("confidence", 0.95 if detected_app != "UPI" else 0.45))
        app_needs_manual = detected_app == "UPI" or app_conf < LOW_CONFIDENCE_THRESHOLD
        fields["app_used"] = {
            "value": detected_app,
            "source_screenshot": app_source,
            "confidence": app_conf,
            "status": "Needs Review" if app_needs_manual else "Extracted",
            "requires_manual_verification": app_needs_manual,
            "verification_note": f"Detected {detected_app} interface" if not app_needs_manual else "App interface ambiguous or low confidence — please verify manually",
        }
        fields["beneficiary_bank"] = _build_intake_field(
            "beneficiary_bank", detected_bank, bank_source, "Detected bank partner"
        )

        low_confidence_fields = [
            k for k, v in fields.items()
            if v.get("requires_manual_verification") and k != "fraudster_phone"
        ]
        requires_manual_verification = bool(low_confidence_fields or conflict_warnings or quality_warnings)

        elapsed_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        debug_diagnostics = {
            "engine_used": "windows_native_ocr" if WINSDK_AVAILABLE else "paddleocr",
            "files_processed": len(file_items),
            "extraction_duration_ms": elapsed_ms,
            "raw_ocr_length": len(" ".join(combined_texts)),
            "claude_vision_active": bool(self.client is not None),
            "extracted_parameters_count": sum(1 for v in [best_utr, best_beneficiary_upi, best_amount, best_timestamp, best_fraudster_phone] if v is not None),
            "low_confidence_fields": low_confidence_fields,
            "requires_manual_verification": requires_manual_verification,
            "ocr_text_preview": " ".join(combined_texts)[:400] if combined_texts else "No text extracted",
            "timestamp": datetime.now().isoformat()
        }

        return {
            "incident_title": incident_title,
            "scam_category": detected_category,
            "incident_description": incident_description,
            "transaction_date_time": best_timestamp,
            "transaction_date": best_date,
            "transaction_time": best_time,
            "transaction_id_utr": best_utr,
            "beneficiary_upi_id": best_beneficiary_upi,
            "fraudster_phone": best_fraudster_phone,
            "suggested_amount": best_amount,
            "app_used": detected_app,
            "beneficiary_bank": detected_bank,
            "sender_upi_id": best_sender_upi,
            "sender_name": best_sender_name,
            "sender_bank": best_sender_bank,
            "beneficiary_name": best_beneficiary_name,
            "payer_details": best_payer_details,
            "payee_details": best_payee_details,
            "missing_fields": missing,
            "low_confidence_fields": low_confidence_fields,
            "requires_manual_verification": requires_manual_verification,
            "conflict_warnings": conflict_warnings,
            "quality_warnings": quality_warnings,
            "fields": fields,
            "debug_diagnostics": debug_diagnostics,
            "uploaded_evidence": all_extracted_items
        }


claude_service = ClaudeService()
