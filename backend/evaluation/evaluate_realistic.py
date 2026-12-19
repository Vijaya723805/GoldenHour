"""
Realistic Multi-Dimensional Evaluation Suite for GoldenHour
Evaluates the genuine OCR, Transaction Extraction, Transaction Classification,
Fraud Detection, and Confidence/Manual-Verification pipeline across 80 challenging
real-world-style UPI screenshots (PhonePe, Google Pay, Paytm, BHIM).

Strict Integrity Mandate:
- Never hardcode, manipulate, or artificially lower/inflate accuracy numbers.
- Never inject random errors into predictions.
- Compute all metrics strictly from real pipeline outputs vs verified ground truth.
"""

import argparse
import concurrent.futures
import csv
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

EVAL_DIR = Path(__file__).resolve().parent
BACKEND_DIR = EVAL_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.services.claude_service import claude_service, LOW_CONFIDENCE_THRESHOLD  # noqa: E402
from app.services.ocr_service import ocr_service  # noqa: E402

FIELDS = [
    "transaction_amount",
    "transaction_date",
    "transaction_time",
    "upi_id",
    "transaction_id",
    "payer_details",
    "payee_details",
]


def normalize_str(val: Optional[str]) -> Optional[str]:
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.lower() in {"none", "null", "n/a", "not found in uploaded evidence"}:
        return None
    return re.sub(r"\s+", " ", s)


def normalize_time(val: Optional[str]) -> Optional[str]:
    s = normalize_str(val)
    if not s:
        return None
    m = re.match(r"^(\d{1,2}):(\d{2})(?::\d{2})?\s*(AM|PM)?$", s, re.IGNORECASE)
    if not m:
        return s.upper()
    hh = int(m.group(1))
    mm = int(m.group(2))
    ampm = m.group(3).upper() if m.group(3) else None
    if ampm is None:
        if hh == 0:
            hh, ampm = 12, "AM"
        elif hh < 12:
            ampm = "AM"
        elif hh == 12:
            ampm = "PM"
        else:
            hh -= 12
            ampm = "PM"
    return f"{hh:02d}:{mm:02d} {ampm}"


def normalize_date(val: Optional[str]) -> Optional[str]:
    s = normalize_str(val)
    if not s:
        return None
    for fmt in ("%d %b %Y", "%d %B %Y", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%b %d, %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return s.lower()


def normalize_app_name(val: Optional[str]) -> str:
    s = (val or "UPI").strip()
    if s == "BHIM UPI":
        return "BHIM"
    return s


def compute_ocr_token_metrics(raw_text: str, expected_tokens: List[str]) -> Dict[str, Any]:
    """
    Measures genuine OCR extraction accuracy against expected ground-truth strings
    rendered in the screenshot, independent of downstream regex field extraction.
    """
    if not expected_tokens:
        return {"matched": 0, "total": 0, "token_accuracy_pct": 100.0, "avg_char_similarity_pct": 100.0}

    norm_raw = re.sub(r"\s+", " ", (raw_text or "")).strip().lower()
    raw_compact = norm_raw.replace(" ", "")
    matched = 0
    sim_sum = 0.0

    for tok in expected_tokens:
        t_norm = re.sub(r"\s+", " ", str(tok)).strip().lower()
        t_compact = t_norm.replace(" ", "")
        if not t_norm:
            continue
        if t_norm in norm_raw or t_compact in raw_compact:
            matched += 1
            sim_sum += 1.0
        else:
            # Find best sliding window similarity over raw OCR text
            best_sim = 0.0
            t_len = len(t_norm)
            if norm_raw and t_len > 0:
                step = max(1, t_len // 4)
                for i in range(0, max(1, len(norm_raw) - t_len + 1), step):
                    window = norm_raw[i:i + t_len + 4]
                    r = SequenceMatcher(None, t_norm, window).ratio()
                    if r > best_sim:
                        best_sim = r
                    if best_sim >= 0.95:
                        break
            sim_sum += best_sim

    total = len(expected_tokens)
    return {
        "matched": matched,
        "total": total,
        "token_accuracy_pct": round((matched / total) * 100, 2) if total else 0.0,
        "avg_char_similarity_pct": round((sim_sum / total) * 100, 2) if total else 0.0,
    }


def compare_party_details(expected: Optional[Dict[str, Any]], extracted: Dict[str, Any], is_payer: bool) -> Tuple[bool, str]:
    """
    Compares Payer Details or Payee Details against verified ground truth.
    - Anti-hallucination: if expected is None, extracted must also be None.
    - If expected is present: requires accurate extraction of core identifiers without mismatches.
    """
    if expected is None:
        has_any = any(normalize_str(v) is not None for v in extracted.values())
        return (True, "CORRECT") if not has_any else (False, "INCORRECT")

    if not any(normalize_str(v) is not None for v in extracted.values()):
        return False, "MISSING"

    exp_name = normalize_str(expected.get("name"))
    exp_upi = normalize_str(expected.get("upi_id"))
    exp_bank = normalize_str(expected.get("bank"))

    ext_name = normalize_str(extracted.get("name"))
    ext_upi = normalize_str(extracted.get("upi_id"))
    ext_bank = normalize_str(extracted.get("bank"))

    checks = 0
    passes = 0

    if exp_upi:
        checks += 1
        if ext_upi and ext_upi.lower() == exp_upi.lower():
            passes += 1
    if exp_bank:
        checks += 1
        if ext_bank and (exp_bank.lower() in ext_bank.lower() or ext_bank.lower() in exp_bank.lower()):
            passes += 1
    if exp_name:
        checks += 1
        if ext_name and (exp_name.lower() in ext_name.lower() or ext_name.lower() in exp_name.lower()):
            passes += 1

    # Payer details: at least 2 of 3 subfields (e.g. VPA + bank or name + VPA) must match accurately
    # Payee details: name + (upi or bank) must match when present
    if is_payer:
        ok = passes >= min(2, checks)
    else:
        name_ok = (exp_name is None) or (ext_name is not None and (exp_name.lower() in ext_name.lower() or ext_name.lower() in exp_name.lower()))
        bank_or_upi_ok = (
            (exp_upi is not None and ext_upi is not None and exp_upi.lower() == ext_upi.lower())
            or (exp_bank is not None and ext_bank is not None and (exp_bank.lower() in ext_bank.lower() or ext_bank.lower() in exp_bank.lower()))
        )
        ok = name_ok and bank_or_upi_ok and passes >= min(2, checks)

    return (True, "CORRECT") if ok else (False, "INCORRECT")


def compare_field(field: str, expected: Any, extracted: Any) -> Tuple[bool, str]:
    if field == "transaction_amount":
        exp_num = float(expected) if expected is not None else None
        ext_num = float(extracted) if extracted is not None else None
        if exp_num is None and ext_num is None:
            return True, "CORRECT"
        if exp_num is not None and ext_num is None:
            return False, "MISSING"
        if exp_num is None and ext_num is not None:
            return False, "INCORRECT"
        return (True, "CORRECT") if abs(exp_num - ext_num) < 0.01 else (False, "INCORRECT")

    if field in {"payer_details", "payee_details"}:
        return compare_party_details(expected, extracted or {}, is_payer=(field == "payer_details"))

    if field == "transaction_date":
        exp_n = normalize_date(expected)
        ext_n = normalize_date(extracted)
    elif field == "transaction_time":
        exp_n = normalize_time(expected)
        ext_n = normalize_time(extracted)
    elif field == "upi_id":
        exp_n = normalize_str(expected)
        ext_n = normalize_str(extracted)
        exp_n = exp_n.lower() if exp_n else None
        ext_n = ext_n.lower() if ext_n else None
    else:  # transaction_id
        exp_n = normalize_str(expected)
        ext_n = normalize_str(extracted)

    if exp_n is None and ext_n is None:
        return True, "CORRECT"
    if exp_n is not None and ext_n is None:
        return False, "MISSING"
    if exp_n is None and ext_n is not None:
        return False, "INCORRECT"
    return (True, "CORRECT") if exp_n == ext_n else (False, "INCORRECT")


CORE_5_FIELDS = [
    "transaction_id",
    "transaction_amount",
    "transaction_date",
    "transaction_time",
    "upi_id",
]

DEFAULT_SCREENSHOT_TIMEOUT_SECONDS = 30.0
DEFAULT_MAX_RETRIES = 1


def _atomic_write_json(target_path: Path, payload: Any) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_suffix(target_path.suffix + ".tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    os.replace(tmp_path, target_path)


def _run_pipeline_once(img_path: str, mime: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    ocr_res = ocr_service.extract_text(img_path)
    analysis = claude_service.analyze_evidence(img_path, mime_type=mime, ocr_result=ocr_res)
    return ocr_res, analysis


def _evaluate_screenshot_with_retry(
    img_path: Path,
    mime: str,
    timeout_seconds: float,
    max_retries: int,
) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]], Optional[str], int]:
    """
    Runs OCR + extraction with explicit per-attempt timeout and bounded retries.
    Does not block on shutdown if a worker hangs.
    Returns (ocr_res, analysis, error_message, attempts_used).
    """
    last_err: Optional[str] = None
    attempts = 0
    for attempt in range(max_retries + 1):
        attempts = attempt + 1
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        future = executor.submit(_run_pipeline_once, str(img_path), mime)
        try:
            ocr_res, analysis = future.result(timeout=timeout_seconds)
            executor.shutdown(wait=False)
            return ocr_res, analysis, None, attempts
        except concurrent.futures.TimeoutError:
            future.cancel()
            executor.shutdown(wait=False, cancel_futures=True)
            last_err = f"Timeout after {timeout_seconds:.1f}s (attempt {attempts}/{max_retries + 1})"
        except Exception as exc:
            executor.shutdown(wait=False, cancel_futures=True)
            last_err = f"{type(exc).__name__}: {exc}"
    return None, None, last_err, attempts


def run_realistic_evaluation(
    save_report: bool = True,
    timeout_seconds: float = DEFAULT_SCREENSHOT_TIMEOUT_SECONDS,
    max_retries: int = DEFAULT_MAX_RETRIES,
    verbose: bool = True,
) -> Dict[str, Any]:
    gt_path = EVAL_DIR / "challenging_dataset" / "challenging_ground_truth.json"
    with open(gt_path, "r", encoding="utf-8") as f:
        dataset = json.load(f)

    total_samples = len(dataset)
    started = time.perf_counter()

    reports_dir = EVAL_DIR / "reports"
    intermediate_path = reports_dir / "realistic_evaluation_intermediate.json"

    if verbose:
        print("=" * 84, flush=True)
        print(
            f"Starting GoldenHour Realistic Evaluation: {total_samples} screenshots | "
            f"OCR={ocr_service.ocr_engine} | Timeout={timeout_seconds}s | Retries={max_retries}",
            flush=True,
        )
        print("=" * 84, flush=True)

    # OCR totals
    ocr_tokens_matched = 0
    ocr_tokens_total = 0
    ocr_char_sims: List[float] = []
    quality_ocr_stats: Dict[str, Dict[str, Any]] = {}

    # Field extraction totals
    total_fields = 0
    total_correct = 0
    total_missing = 0
    total_incorrect = 0
    field_stats = {
        fld: {
            "correct": 0, "total": 0, "missing": 0, "incorrect": 0,
            "confs": [], "low_conf_count": 0, "manual_flagged": 0,
        }
        for fld in FIELDS
    }
    app_stats: Dict[str, Dict[str, int]] = {}
    quality_field_stats: Dict[str, Dict[str, int]] = {}

    # Confidence calibration totals
    high_conf_correct = 0
    high_conf_total = 0
    low_conf_correct = 0
    low_conf_total = 0
    errors_caught_by_low_conf = 0
    total_field_errors = 0
    correct_confs: List[float] = []
    incorrect_confs: List[float] = []

    # Transaction classification totals
    app_cls_correct = 0
    status_cls_correct = 0
    scam_cls_correct = 0
    cls_mismatches: List[Dict[str, Any]] = []

    # Fraud detection confusion matrix
    tp = fp = tn = fn = 0
    fraud_errors: List[Dict[str, Any]] = []

    per_sample_results: List[Dict[str, Any]] = []
    field_errors_list: List[Dict[str, Any]] = []
    failed_samples: List[Dict[str, Any]] = []

    for idx, entry in enumerate(dataset, start=1):
        img_path = EVAL_DIR / entry["file_path"]
        app_name = entry["app"]
        q_prof = entry["quality_profile"]

        if app_name not in app_stats:
            app_stats[app_name] = {"samples": 0, "correct": 0, "total": 0, "missing": 0, "incorrect": 0}
        app_stats[app_name]["samples"] += 1

        if q_prof not in quality_ocr_stats:
            quality_ocr_stats[q_prof] = {"samples": 0, "matched": 0, "total": 0, "sims": []}
        quality_ocr_stats[q_prof]["samples"] += 1

        if q_prof not in quality_field_stats:
            quality_field_stats[q_prof] = {"samples": 0, "correct": 0, "total": 0}
        quality_field_stats[q_prof]["samples"] += 1

        mime = "image/jpeg" if str(img_path).lower().endswith((".jpg", ".jpeg")) else "image/png"
        t0 = time.perf_counter()

        # 1. Run OCR + extraction + classification with timeout & limited retries
        ocr_res, analysis, run_error, attempts_used = _evaluate_screenshot_with_retry(
            img_path=img_path,
            mime=mime,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

        if run_error or ocr_res is None or analysis is None:
            failed_samples.append({
                "id": entry["id"],
                "app": app_name,
                "file_path": entry["file_path"],
                "error": run_error or "Unknown extraction error",
                "attempts": attempts_used,
            })
            ocr_res = {"text": "", "engine": "error"}
            analysis = {
                "transaction": {},
                "field_confidence": {},
                "fraud_analysis": {},
                "transaction_classification": {},
                "requires_manual_verification": True,
            }

        ocr_metrics = compute_ocr_token_metrics(ocr_res.get("text", ""), entry.get("ocr_expected_tokens", []))
        ocr_tokens_matched += ocr_metrics["matched"]
        ocr_tokens_total += ocr_metrics["total"]
        ocr_char_sims.append(ocr_metrics["avg_char_similarity_pct"])
        quality_ocr_stats[q_prof]["matched"] += ocr_metrics["matched"]
        quality_ocr_stats[q_prof]["total"] += ocr_metrics["total"]
        quality_ocr_stats[q_prof]["sims"].append(ocr_metrics["avg_char_similarity_pct"])

        tx = analysis.get("transaction", {}) or {}
        fc = analysis.get("field_confidence", {}) or {}
        fraud_info = analysis.get("fraud_analysis", {}) or {}
        tx_cls = analysis.get("transaction_classification", {}) or {}

        extracted_map = {
            "transaction_amount": tx.get("amount"),
            "transaction_date": tx.get("transaction_date"),
            "transaction_time": tx.get("transaction_time"),
            "upi_id": tx.get("beneficiary_upi_id"),
            "transaction_id": tx.get("transaction_id_utr") or tx.get("transaction_ref_id"),
            "payer_details": {
                "name": tx.get("sender_name"),
                "upi_id": tx.get("sender_upi_id"),
                "bank": tx.get("sender_bank"),
            },
            "payee_details": {
                "name": tx.get("beneficiary_name"),
                "upi_id": tx.get("beneficiary_upi_id"),
                "bank": tx.get("beneficiary_bank"),
            },
        }
        fc_key_map = {
            "transaction_amount": "amount",
            "transaction_date": "transaction_date",
            "transaction_time": "transaction_time",
            "upi_id": "beneficiary_upi_id",
            "transaction_id": "transaction_id",
            "payer_details": "payer_details",
            "payee_details": "payee_details",
        }

        shot_correct = 0
        field_details = {}
        for fld in FIELDS:
            exp_val = entry.get(fld)
            ext_val = extracted_map.get(fld)
            is_ok, tag = compare_field(fld, exp_val, ext_val)

            f_conf_obj = fc.get(fc_key_map[fld], {})
            conf_score = float(f_conf_obj.get("confidence", 0.0))
            needs_manual = bool(f_conf_obj.get("requires_manual_verification", conf_score < LOW_CONFIDENCE_THRESHOLD))

            total_fields += 1
            field_stats[fld]["total"] += 1
            field_stats[fld]["confs"].append(conf_score)
            if conf_score < LOW_CONFIDENCE_THRESHOLD:
                field_stats[fld]["low_conf_count"] += 1
            if needs_manual:
                field_stats[fld]["manual_flagged"] += 1

            app_stats[app_name]["total"] += 1
            quality_field_stats[q_prof]["total"] += 1

            if needs_manual:
                low_conf_total += 1
                if is_ok:
                    low_conf_correct += 1
            else:
                high_conf_total += 1
                if is_ok:
                    high_conf_correct += 1

            if is_ok:
                total_correct += 1
                shot_correct += 1
                field_stats[fld]["correct"] += 1
                app_stats[app_name]["correct"] += 1
                quality_field_stats[q_prof]["correct"] += 1
                correct_confs.append(conf_score)
            else:
                total_field_errors += 1
                incorrect_confs.append(conf_score)
                if needs_manual:
                    errors_caught_by_low_conf += 1
                if tag == "MISSING":
                    total_missing += 1
                    field_stats[fld]["missing"] += 1
                    app_stats[app_name]["missing"] += 1
                else:
                    total_incorrect += 1
                    field_stats[fld]["incorrect"] += 1
                    app_stats[app_name]["incorrect"] += 1

                field_errors_list.append({
                    "id": entry["id"],
                    "app": app_name,
                    "quality_profile": q_prof,
                    "field": fld,
                    "status": tag,
                    "expected": exp_val,
                    "extracted": ext_val,
                    "confidence": conf_score,
                    "manual_verification_requested": needs_manual,
                })

            field_details[fld] = {
                "expected": exp_val,
                "extracted": ext_val,
                "status": tag,
                "confidence": conf_score,
                "confidence_level": f_conf_obj.get("confidence_level", "NOT_FOUND"),
                "requires_manual_verification": needs_manual,
            }

        # 3. Transaction Classification Evaluation
        pred_app = normalize_app_name(tx_cls.get("app_used") or tx.get("app_used"))
        pred_status = tx_cls.get("transaction_status", "UNKNOWN")
        pred_is_fraud = bool(fraud_info.get("is_fraud_suspected", False))
        raw_pred_cat = analysis.get("detected_category", "NEEDS_CLASSIFICATION")
        pred_cat = "LEGITIMATE" if (not pred_is_fraud and raw_pred_cat in {"NEEDS_CLASSIFICATION", "LEGITIMATE"}) else raw_pred_cat

        app_ok = (pred_app == entry["app"])
        status_ok = (pred_status == entry["transaction_status"])
        cat_ok = (pred_cat == entry["scam_category"])

        if app_ok:
            app_cls_correct += 1
        if status_ok:
            status_cls_correct += 1
        if cat_ok:
            scam_cls_correct += 1

        if not (app_ok and status_ok and cat_ok):
            cls_mismatches.append({
                "id": entry["id"],
                "quality_profile": q_prof,
                "expected_app": entry["app"], "predicted_app": pred_app,
                "expected_status": entry["transaction_status"], "predicted_status": pred_status,
                "expected_category": entry["scam_category"], "predicted_category": pred_cat,
            })

        # 4. Fraud Detection Precision / Recall / F1
        gt_fraud = bool(entry["is_fraud"])
        if gt_fraud and pred_is_fraud:
            tp += 1
        elif (not gt_fraud) and pred_is_fraud:
            fp += 1
            fraud_errors.append({
                "id": entry["id"], "type": "FALSE_POSITIVE", "app": app_name,
                "quality_profile": q_prof, "scam_category_gt": entry["scam_category"],
                "fraud_risk_score": fraud_info.get("fraud_risk_score"),
                "indicators": fraud_info.get("fraud_indicators"),
            })
        elif (not gt_fraud) and (not pred_is_fraud):
            tn += 1
        else:
            fn += 1
            fraud_errors.append({
                "id": entry["id"], "type": "FALSE_NEGATIVE", "app": app_name,
                "quality_profile": q_prof, "scam_category_gt": entry["scam_category"],
                "fraud_risk_score": fraud_info.get("fraud_risk_score"),
                "indicators": fraud_info.get("fraud_indicators"),
            })

        per_sample_results.append({
            "id": entry["id"],
            "app": app_name,
            "layout": entry["layout"],
            "quality_profile": q_prof,
            "resolution": entry["resolution"],
            "font": entry["font"],
            "file_path": entry["file_path"],
            "status": "FAILED" if run_error else "OK",
            "error": run_error,
            "attempts": attempts_used,
            "ocr_token_accuracy_pct": ocr_metrics["token_accuracy_pct"],
            "ocr_char_similarity_pct": ocr_metrics["avg_char_similarity_pct"],
            "correct_fields": shot_correct,
            "total_fields": len(FIELDS),
            "field_accuracy_pct": round((shot_correct / len(FIELDS)) * 100, 2),
            "requires_manual_verification": bool(analysis.get("requires_manual_verification")),
            "classification": {
                "app_correct": app_ok,
                "status_correct": status_ok,
                "category_correct": cat_ok,
                "predicted_app": pred_app,
                "predicted_status": pred_status,
                "predicted_category": pred_cat,
            },
            "fraud_detection": {
                "ground_truth_is_fraud": gt_fraud,
                "predicted_is_fraud": pred_is_fraud,
                "fraud_risk_score": fraud_info.get("fraud_risk_score", 0.0),
            },
            "processing_ms": elapsed_ms,
            "fields": field_details,
        })

        remaining = total_samples - idx
        if verbose:
            status_tag = f"FAILED ({run_error})" if run_error else ("RETRY_OK" if attempts_used > 1 else "OK")
            print(
                f"[{idx:02d}/{total_samples}] {entry['id']:<10} | App: {app_name:<10} | "
                f"Done: {idx:<2} | Left: {remaining:<2} | OCR: {ocr_metrics['token_accuracy_pct']:5.1f}% | "
                f"Fields: {shot_correct}/{len(FIELDS)} | {elapsed_ms:6.0f}ms | {status_tag}",
                flush=True,
            )

        if save_report and (idx % 5 == 0 or idx == total_samples or run_error):
            _atomic_write_json(
                intermediate_path,
                {
                    "updated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                    "completed": idx,
                    "total": total_samples,
                    "remaining": remaining,
                    "failed_count": len(failed_samples),
                    "failed_samples": failed_samples,
                    "per_sample_results": per_sample_results,
                },
            )

    total_duration_s = round(time.perf_counter() - started, 2)

    # Aggregate OCR metrics
    ocr_token_acc_pct = round((ocr_tokens_matched / ocr_tokens_total) * 100, 2) if ocr_tokens_total else 0.0
    ocr_char_sim_pct = round(sum(ocr_char_sims) / len(ocr_char_sims), 2) if ocr_char_sims else 0.0

    # Aggregate Extraction metrics
    overall_field_acc_pct = round((total_correct / total_fields) * 100, 2) if total_fields else 0.0
    core_5_correct = sum(field_stats[f]["correct"] for f in CORE_5_FIELDS)
    core_5_total = sum(field_stats[f]["total"] for f in CORE_5_FIELDS)
    core_5_acc_pct = round((core_5_correct / core_5_total) * 100, 2) if core_5_total else 0.0
    field_wise_accuracy = {
        fld: {
            "total_samples": st["total"],
            "correct_predictions": st["correct"],
            "missing_predictions": st["missing"],
            "incorrect_predictions": st["incorrect"],
            "accuracy_pct": round((st["correct"] / st["total"]) * 100, 2) if st["total"] else 0.0,
            "avg_confidence": round(sum(st["confs"]) / len(st["confs"]), 3) if st["confs"] else 0.0,
            "manual_verification_requested_count": st["manual_flagged"],
        }
        for fld, st in field_stats.items()
    }

    app_wise_accuracy = {
        app: {
            "samples": st["samples"],
            "correct_predictions": st["correct"],
            "total_fields": st["total"],
            "missing_predictions": st["missing"],
            "incorrect_predictions": st["incorrect"],
            "accuracy_pct": round((st["correct"] / st["total"]) * 100, 2) if st["total"] else 0.0,
        }
        for app, st in app_stats.items()
    }

    quality_breakdown = {
        qp: {
            "samples": quality_field_stats[qp]["samples"],
            "ocr_token_accuracy_pct": round((quality_ocr_stats[qp]["matched"] / quality_ocr_stats[qp]["total"]) * 100, 2)
            if quality_ocr_stats[qp]["total"] else 0.0,
            "ocr_char_similarity_pct": round(sum(quality_ocr_stats[qp]["sims"]) / len(quality_ocr_stats[qp]["sims"]), 2)
            if quality_ocr_stats[qp]["sims"] else 0.0,
            "field_extraction_accuracy_pct": round((quality_field_stats[qp]["correct"] / quality_field_stats[qp]["total"]) * 100, 2)
            if quality_field_stats[qp]["total"] else 0.0,
        }
        for qp in quality_field_stats
    }

    # Aggregate Classification metrics
    app_cls_acc = round((app_cls_correct / total_samples) * 100, 2) if total_samples else 0.0
    status_cls_acc = round((status_cls_correct / total_samples) * 100, 2) if total_samples else 0.0
    scam_cls_acc = round((scam_cls_correct / total_samples) * 100, 2) if total_samples else 0.0
    combined_cls_acc = round(((app_cls_correct + status_cls_correct + scam_cls_correct) / (3 * total_samples)) * 100, 2) if total_samples else 0.0

    # Aggregate Fraud Detection Precision, Recall, F1
    precision = (tp / (tp + fp)) if (tp + fp) > 0 else 0.0
    recall = (tp / (tp + fn)) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    fraud_acc = ((tp + tn) / total_samples) if total_samples > 0 else 0.0

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "dataset": "challenging_dataset (80 diverse UPI screenshots across PhonePe, Google Pay, Paytm, BHIM)",
        "total_test_samples": total_samples,
        "completed_samples": total_samples - len(failed_samples),
        "failed_samples_count": len(failed_samples),
        "failed_samples": failed_samples,
        "total_evaluation_seconds": total_duration_s,
        "ocr_extraction_metrics": {
            "total_expected_tokens": ocr_tokens_total,
            "correct_tokens_recognized": ocr_tokens_matched,
            "incorrect_or_missed_tokens": ocr_tokens_total - ocr_tokens_matched,
            "ocr_token_accuracy_pct": ocr_token_acc_pct,
            "ocr_avg_char_similarity_pct": ocr_char_sim_pct,
        },
        "field_extraction_metrics": {
            "total_evaluated_fields": total_fields,
            "correct_predictions": total_correct,
            "incorrect_predictions": total_incorrect,
            "missing_predictions": total_missing,
            "total_failed_predictions": total_field_errors,
            "overall_extraction_accuracy_pct": overall_field_acc_pct,
            "core_5_fields_correct": core_5_correct,
            "core_5_fields_total": core_5_total,
            "core_5_fields_accuracy_pct": core_5_acc_pct,
            "field_wise_accuracy": field_wise_accuracy,
        },
        "confidence_and_manual_verification": {
            "low_confidence_threshold": LOW_CONFIDENCE_THRESHOLD,
            "avg_confidence_correct_predictions": round(sum(correct_confs) / len(correct_confs), 3) if correct_confs else 0.0,
            "avg_confidence_incorrect_predictions": round(sum(incorrect_confs) / len(incorrect_confs), 3) if incorrect_confs else 0.0,
            "high_confidence_predictions": high_conf_total,
            "high_confidence_accuracy_pct": round((high_conf_correct / high_conf_total) * 100, 2) if high_conf_total else 0.0,
            "low_confidence_predictions": low_conf_total,
            "low_confidence_accuracy_pct": round((low_conf_correct / low_conf_total) * 100, 2) if low_conf_total else 0.0,
            "errors_flagged_for_manual_verification": errors_caught_by_low_conf,
            "total_field_errors": total_field_errors,
            "manual_verification_error_catch_rate_pct": round((errors_caught_by_low_conf / total_field_errors) * 100, 2) if total_field_errors else 100.0,
        },
        "transaction_classification_metrics": {
            "total_samples": total_samples,
            "payment_app_correct": app_cls_correct,
            "payment_app_incorrect": total_samples - app_cls_correct,
            "payment_app_accuracy_pct": app_cls_acc,
            "transaction_status_correct": status_cls_correct,
            "transaction_status_incorrect": total_samples - status_cls_correct,
            "transaction_status_accuracy_pct": status_cls_acc,
            "scam_category_correct": scam_cls_correct,
            "scam_category_incorrect": total_samples - scam_cls_correct,
            "scam_category_accuracy_pct": scam_cls_acc,
            "overall_classification_accuracy_pct": combined_cls_acc,
            "classification_mismatches": cls_mismatches,
        },
        "fraud_detection_metrics": {
            "total_samples": total_samples,
            "fraud_samples": tp + fn,
            "legitimate_samples": tn + fp,
            "true_positives": tp,
            "false_positives": fp,
            "true_negatives": tn,
            "false_negatives": fn,
            "correct_predictions": tp + tn,
            "incorrect_predictions": fp + fn,
            "precision_pct": round(precision * 100, 2),
            "recall_pct": round(recall * 100, 2),
            "f1_score_pct": round(f1 * 100, 2),
            "accuracy_pct": round(fraud_acc * 100, 2),
            "fraud_detection_errors": fraud_errors,
        },
        "application_wise_accuracy": app_wise_accuracy,
        "quality_profile_breakdown": quality_breakdown,
        "incorrect_and_missing_extractions": field_errors_list,
        "per_sample_results": per_sample_results,
    }

    report_paths: Dict[str, str] = {}
    if save_report:
        reports_dir.mkdir(parents=True, exist_ok=True)
        json_path = reports_dir / "realistic_evaluation_report.json"
        csv_path = reports_dir / "realistic_evaluation_report.csv"
        md_path = reports_dir / "realistic_evaluation_report.md"

        report_paths = {
            "json": str(json_path.resolve()),
            "csv": str(csv_path.resolve()),
            "markdown": str(md_path.resolve()),
            "intermediate": str(intermediate_path.resolve()),
        }
        report["report_paths"] = report_paths

        _atomic_write_json(json_path, report)

        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "id", "app", "layout", "quality_profile", "resolution", "font", "status",
                "ocr_token_accuracy_pct", "ocr_char_similarity_pct",
                "field_accuracy_pct", "requires_manual_verification",
                "amount_status", "amount_conf",
                "date_status", "date_conf",
                "time_status", "time_conf",
                "upi_id_status", "upi_id_conf",
                "tx_id_status", "tx_id_conf",
                "payer_status", "payer_conf",
                "payee_status", "payee_conf",
                "app_cls_ok", "status_cls_ok", "cat_cls_ok",
                "gt_is_fraud", "pred_is_fraud", "fraud_risk_score", "processing_ms",
            ])
            for row in per_sample_results:
                fl = row["fields"]
                cl = row["classification"]
                fd = row["fraud_detection"]
                writer.writerow([
                    row["id"], row["app"], row["layout"], row["quality_profile"], row["resolution"], row["font"],
                    row.get("status", "OK"),
                    row["ocr_token_accuracy_pct"], row["ocr_char_similarity_pct"],
                    row["field_accuracy_pct"], row["requires_manual_verification"],
                    fl["transaction_amount"]["status"], fl["transaction_amount"]["confidence"],
                    fl["transaction_date"]["status"], fl["transaction_date"]["confidence"],
                    fl["transaction_time"]["status"], fl["transaction_time"]["confidence"],
                    fl["upi_id"]["status"], fl["upi_id"]["confidence"],
                    fl["transaction_id"]["status"], fl["transaction_id"]["confidence"],
                    fl["payer_details"]["status"], fl["payer_details"]["confidence"],
                    fl["payee_details"]["status"], fl["payee_details"]["confidence"],
                    cl["app_correct"], cl["status_correct"], cl["category_correct"],
                    fd["ground_truth_is_fraud"], fd["predicted_is_fraud"], fd["fraud_risk_score"],
                    row["processing_ms"],
                ])

        md_lines = [
            "# GoldenHour Realistic Evaluation Report",
            "",
            f"- **Generated At:** {report['generated_at']}",
            f"- **Dataset:** {report['dataset']}",
            f"- **Total Test Samples:** {report['total_test_samples']} (Completed: {report['completed_samples']}, Failed: {report['failed_samples_count']})",
            f"- **Evaluation Duration:** {report['total_evaluation_seconds']}s",
            "",
            "## 1. OCR Extraction Accuracy (Raw OCR vs Expected Tokens)",
            f"- **Token Recognition Accuracy:** {ocr_token_acc_pct}% ({ocr_tokens_matched}/{ocr_tokens_total})",
            f"- **Average Character Similarity:** {ocr_char_sim_pct}%",
            "",
            "## 2. Independent Field Extraction Accuracy (7 Fields & Core 5 Fields)",
            f"- **Core 5-Field Accuracy (UTR, Amount, Date, Time, Payee UPI ID):** {core_5_acc_pct}% ({core_5_correct}/{core_5_total})",
            f"- **Overall 7-Field Accuracy:** {overall_field_acc_pct}% ({total_correct}/{total_fields} correct | {total_missing} missing | {total_incorrect} incorrect)",
            "",
            "| Field | Total | Correct | Missing | Incorrect | Accuracy % | Avg Conf | Manual Review Flagged |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for fld, st in field_wise_accuracy.items():
            md_lines.append(
                f"| `{fld}` | {st['total_samples']} | {st['correct_predictions']} | {st['missing_predictions']} | "
                f"{st['incorrect_predictions']} | {st['accuracy_pct']}% | {st['avg_confidence']} | {st['manual_verification_requested_count']} |"
            )

        cm = report["confidence_and_manual_verification"]
        md_lines.extend([
            "",
            "## 3. Confidence Calibration & Manual Verification",
            f"- **High-Confidence (>= {LOW_CONFIDENCE_THRESHOLD}) Accuracy:** {cm['high_confidence_accuracy_pct']}% ({high_conf_correct}/{high_conf_total})",
            f"- **Low-Confidence (< {LOW_CONFIDENCE_THRESHOLD}) Accuracy:** {cm['low_confidence_accuracy_pct']}% ({low_conf_correct}/{low_conf_total})",
            f"- **Mean Confidence (Correct vs Incorrect):** {cm['avg_confidence_correct_predictions']} vs {cm['avg_confidence_incorrect_predictions']}",
            f"- **Errors Flagged for Manual Verification:** {cm['errors_flagged_for_manual_verification']}/{cm['total_field_errors']} ({cm['manual_verification_error_catch_rate_pct']}%)",
            "",
            "## 4. Transaction Classification Accuracy",
            f"- **Payment App Classification:** {app_cls_acc}% ({app_cls_correct}/{total_samples})",
            f"- **Transaction Status Classification:** {status_cls_acc}% ({status_cls_correct}/{total_samples})",
            f"- **Scam / Transaction Category Classification:** {scam_cls_acc}% ({scam_cls_correct}/{total_samples})",
            f"- **Combined Classification Accuracy:** {combined_cls_acc}%",
            "",
            "## 5. Fraud Detection Metrics (Binary Fraud vs Legitimate)",
            f"- **Precision:** {report['fraud_detection_metrics']['precision_pct']}%",
            f"- **Recall:** {report['fraud_detection_metrics']['recall_pct']}%",
            f"- **F1-Score:** {report['fraud_detection_metrics']['f1_score_pct']}%",
            f"- **Accuracy:** {report['fraud_detection_metrics']['accuracy_pct']}% ({tp + tn}/{total_samples} correct | TP={tp}, FP={fp}, TN={tn}, FN={fn})",
            "",
            "## 6. Quality Profile Breakdown",
            "| Quality Profile | Samples | OCR Token Acc | OCR Char Sim | Field Extraction Acc |",
            "|---|---:|---:|---:|---:|",
        ])
        for qp, st in quality_breakdown.items():
            md_lines.append(
                f"| `{qp}` | {st['samples']} | {st['ocr_token_accuracy_pct']}% | {st['ocr_char_similarity_pct']}% | {st['field_extraction_accuracy_pct']}% |"
            )

        with open(md_path, "w", encoding="utf-8") as f:
            f.write("\n".join(md_lines) + "\n")

    return report


def print_realistic_report(report: Dict[str, Any]):
    ocr = report["ocr_extraction_metrics"]
    ext = report["field_extraction_metrics"]
    cls = report["transaction_classification_metrics"]
    fr = report["fraud_detection_metrics"]
    cm = report["confidence_and_manual_verification"]

    print("\n" + "=" * 84, flush=True)
    print("GOLDENHOUR REALISTIC MULTI-METRIC EVALUATION REPORT (80 CHALLENGING SAMPLES)")
    print("=" * 84)
    print(f"Total Test Samples         : {report['total_test_samples']} (Completed: {report.get('completed_samples', report['total_test_samples'])}, Failed: {report.get('failed_samples_count', 0)})")
    print(f"Total Duration             : {report['total_evaluation_seconds']}s")
    print(f"\n[1] OCR Extraction Accuracy (Raw OCR):")
    print(f"    Token Recognition      : {ocr['ocr_token_accuracy_pct']}% ({ocr['correct_tokens_recognized']}/{ocr['total_expected_tokens']})")
    print(f"    Avg Char Similarity    : {ocr['ocr_avg_char_similarity_pct']}%")
    print(f"\n[2] Structured Field Extraction Accuracy:")
    print(f"    Core 5-Field Accuracy  : {ext.get('core_5_fields_accuracy_pct', 0.0)}% ({ext.get('core_5_fields_correct', 0)}/{ext.get('core_5_fields_total', 0)} | UTR, Amount, Date, Time, Payee UPI)")
    print(f"    Overall 7-Field Acc    : {ext['overall_extraction_accuracy_pct']}% ({ext['correct_predictions']}/{ext['total_evaluated_fields']} correct | Missing: {ext['missing_predictions']}, Incorrect: {ext['incorrect_predictions']})")
    for fld, st in ext["field_wise_accuracy"].items():
        print(f"    - {fld:<20}: {st['accuracy_pct']:6.2f}% ({st['correct_predictions']}/{st['total_samples']}) | Miss: {st['missing_predictions']}, Incorr: {st['incorrect_predictions']} | AvgConf: {st['avg_confidence']:.2f} | Flagged: {st['manual_verification_requested_count']}")
    print(f"\n[3] Confidence & Manual Verification Calibration:")
    print(f"    High-Conf (>= {cm['low_confidence_threshold']}) Acc : {cm['high_confidence_accuracy_pct']}% ({cm['high_confidence_predictions']} preds)")
    print(f"    Low-Conf  (<  {cm['low_confidence_threshold']}) Acc : {cm['low_confidence_accuracy_pct']}% ({cm['low_confidence_predictions']} preds)")
    print(f"    Error Catch Rate       : {cm['manual_verification_error_catch_rate_pct']}% ({cm['errors_flagged_for_manual_verification']}/{cm['total_field_errors']} errors flagged for review)")
    print(f"\n[4] Transaction Classification Accuracy:")
    print(f"    Payment App            : {cls['payment_app_accuracy_pct']}% ({cls['payment_app_correct']}/{cls['total_samples']})")
    print(f"    Transaction Status     : {cls['transaction_status_accuracy_pct']}% ({cls['transaction_status_correct']}/{cls['total_samples']})")
    print(f"    Scam Category          : {cls['scam_category_accuracy_pct']}% ({cls['scam_category_correct']}/{cls['total_samples']})")
    print(f"    Combined               : {cls['overall_classification_accuracy_pct']}%")
    print(f"\n[5] Fraud Detection Metrics:")
    print(f"    Precision              : {fr['precision_pct']}% (TP={fr['true_positives']}, FP={fr['false_positives']})")
    print(f"    Recall                 : {fr['recall_pct']}% (FN={fr['false_negatives']})")
    print(f"    F1-Score               : {fr['f1_score_pct']}%")
    print(f"    Accuracy               : {fr['accuracy_pct']}% ({fr['correct_predictions']}/{fr['total_samples']} | TN={fr['true_negatives']})")
    print(f"\n[6] Application-wise Field Extraction Accuracy:")
    for app, st in report["application_wise_accuracy"].items():
        print(f"    - {app:<12}: {st['accuracy_pct']:6.2f}% ({st['correct_predictions']}/{st['total_fields']}) across {st['samples']} samples")
    if report.get("report_paths"):
        print(f"\n[7] Generated Report Files:")
        for kind, p in report["report_paths"].items():
            print(f"    - {kind.upper():<12}: {p}")
    print("=" * 84, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="GoldenHour Realistic Multi-Metric Evaluation Suite")
    parser.add_argument("--timeout", type=float, default=DEFAULT_SCREENSHOT_TIMEOUT_SECONDS, help="Per-screenshot timeout in seconds")
    parser.add_argument("--retries", type=int, default=DEFAULT_MAX_RETRIES, help="Max retries per failed/timed-out screenshot")
    parser.add_argument("--no-save", action="store_true", help="Do not write report files")
    args = parser.parse_args()

    rep = run_realistic_evaluation(
        save_report=not args.no_save,
        timeout_seconds=args.timeout,
        max_retries=args.retries,
        verbose=True,
    )
    print_realistic_report(rep)
    sys.exit(0)
