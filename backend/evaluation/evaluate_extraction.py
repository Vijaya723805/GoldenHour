"""
R1.2 Extraction Accuracy Evaluation Script
Evaluates the existing GoldenHour extraction pipeline across 40 UPI screenshots
(10 PhonePe, 10 Google Pay, 10 Paytm, 10 BHIM) against verified ground truth.

Formula:
Accuracy = (Correct field extractions / Total evaluated fields) * 100

Unavailable fields rule:
When a field is marked unavailable (null) in ground truth, the extraction pipeline
is scored Correct ONLY if it also returns null (anti-hallucination rule). If it
invents or mis-attributes a value, it is scored Incorrect.
"""

import csv
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

EVAL_DIR = Path(__file__).resolve().parent
BACKEND_DIR = EVAL_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.services.claude_service import claude_service  # noqa: E402

FIELDS = ["utr", "amount", "date", "time", "payee_upi_id"]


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
    # Normalize e.g. "9:14 pm" -> "09:14 PM" or "21:14" -> "09:14 PM"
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


def split_timestamp(ts: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    s = normalize_str(ts)
    if not s:
        return None, None
    if "," in s:
        parts = [p.strip() for p in s.split(",", 1)]
        return parts[0] or None, parts[1] or None
    # Check if purely date or purely time
    if re.search(r"(?:am|pm|\d{1,2}:\d{2})", s, re.IGNORECASE) and not re.search(r"20\d{2}", s):
        return None, s
    return s, None


def compare_field(field: str, expected: Any, extracted: Any) -> Tuple[bool, str]:
    """Returns (is_correct, status_tag) where status_tag in {'CORRECT', 'MISSING', 'INCORRECT'}."""
    if field == "amount":
        exp_num = float(expected) if expected is not None else None
        ext_num = float(extracted) if extracted is not None else None
        if exp_num is None and ext_num is None:
            return True, "CORRECT"
        if exp_num is not None and ext_num is None:
            return False, "MISSING"
        if exp_num is None and ext_num is not None:
            return False, "INCORRECT"
        if abs(exp_num - ext_num) < 0.01:
            return True, "CORRECT"
        return False, "INCORRECT"

    if field == "date":
        exp_n = normalize_date(expected)
        ext_n = normalize_date(extracted)
    elif field == "time":
        exp_n = normalize_time(expected)
        ext_n = normalize_time(extracted)
    elif field == "payee_upi_id":
        exp_n = normalize_str(expected)
        ext_n = normalize_str(extracted)
        if exp_n:
            exp_n = exp_n.lower()
        if ext_n:
            ext_n = ext_n.lower()
    else:
        exp_n = normalize_str(expected)
        ext_n = normalize_str(extracted)

    if exp_n is None and ext_n is None:
        return True, "CORRECT"
    if exp_n is not None and ext_n is None:
        return False, "MISSING"
    if exp_n is None and ext_n is not None:
        return False, "INCORRECT"
    if exp_n == ext_n:
        return True, "CORRECT"
    return False, "INCORRECT"


def run_evaluation(save_report: bool = True) -> Dict[str, Any]:
    gt_path = EVAL_DIR / "ground_truth.json"
    with open(gt_path, "r", encoding="utf-8") as f:
        dataset = json.load(f)

    total_fields = 0
    total_correct = 0

    field_stats = {fld: {"correct": 0, "total": 0, "missing": 0, "incorrect": 0} for fld in FIELDS}
    app_stats: Dict[str, Dict[str, int]] = {}
    per_screenshot_results: List[Dict[str, Any]] = []
    errors_list: List[Dict[str, Any]] = []

    started = time.perf_counter()

    for entry in dataset:
        img_path = EVAL_DIR / entry["file_path"]
        app_name = entry["app"]
        if app_name not in app_stats:
            app_stats[app_name] = {"screenshots": 0, "correct": 0, "total": 0, "missing": 0, "incorrect": 0}
        app_stats[app_name]["screenshots"] += 1

        t0 = time.perf_counter()
        analysis = claude_service.analyze_evidence(str(img_path), mime_type="image/png")
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

        tx = analysis.get("transaction", {})
        ts_date, ts_time = split_timestamp(tx.get("timestamp"))
        extracted_map = {
            "utr": tx.get("transaction_id_utr"),
            "amount": tx.get("amount"),
            "date": tx.get("transaction_date") or ts_date,
            "time": tx.get("transaction_time") or ts_time,
            "payee_upi_id": tx.get("beneficiary_upi_id"),
        }

        shot_correct = 0
        field_details = {}
        for fld in FIELDS:
            exp_val = entry.get(fld)
            ext_val = extracted_map.get(fld)
            is_ok, tag = compare_field(fld, exp_val, ext_val)

            total_fields += 1
            field_stats[fld]["total"] += 1
            app_stats[app_name]["total"] += 1

            if is_ok:
                total_correct += 1
                shot_correct += 1
                field_stats[fld]["correct"] += 1
                app_stats[app_name]["correct"] += 1
            else:
                if tag == "MISSING":
                    field_stats[fld]["missing"] += 1
                    app_stats[app_name]["missing"] += 1
                else:
                    field_stats[fld]["incorrect"] += 1
                    app_stats[app_name]["incorrect"] += 1

                errors_list.append({
                    "id": entry["id"],
                    "app": app_name,
                    "file_path": entry["file_path"],
                    "field": fld,
                    "status": tag,
                    "expected": exp_val,
                    "extracted": ext_val,
                })

            field_details[fld] = {
                "expected": exp_val,
                "extracted": ext_val,
                "status": tag,
            }

        per_screenshot_results.append({
            "id": entry["id"],
            "app": app_name,
            "file_path": entry["file_path"],
            "correct_fields": shot_correct,
            "total_fields": len(FIELDS),
            "accuracy_pct": round((shot_correct / len(FIELDS)) * 100, 2),
            "processing_ms": elapsed_ms,
            "fields": field_details,
        })

    total_duration_s = round(time.perf_counter() - started, 2)
    overall_accuracy = round((total_correct / total_fields) * 100, 2) if total_fields else 0.0

    field_accuracy = {
        fld: {
            "correct": st["correct"],
            "total": st["total"],
            "missing": st["missing"],
            "incorrect": st["incorrect"],
            "accuracy_pct": round((st["correct"] / st["total"]) * 100, 2) if st["total"] else 0.0,
        }
        for fld, st in field_stats.items()
    }

    app_accuracy = {
        app: {
            "screenshots": st["screenshots"],
            "correct": st["correct"],
            "total": st["total"],
            "missing": st["missing"],
            "incorrect": st["incorrect"],
            "accuracy_pct": round((st["correct"] / st["total"]) * 100, 2) if st["total"] else 0.0,
        }
        for app, st in app_stats.items()
    }

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "formula": "Accuracy = (Correct field extractions / Total evaluated fields) * 100",
        "unavailable_field_policy": (
            "Fields absent in the screenshot are marked null in ground truth. "
            "Extraction is scored Correct only if the pipeline returns null (no hallucination); "
            "any invented or mis-attributed value is scored Incorrect."
        ),
        "total_screenshots": len(dataset),
        "total_evaluated_fields": total_fields,
        "total_correct_extractions": total_correct,
        "overall_accuracy_pct": overall_accuracy,
        "target_accuracy_pct": 90.0,
        "target_met": overall_accuracy >= 90.0,
        "total_evaluation_seconds": total_duration_s,
        "field_wise_accuracy": field_accuracy,
        "application_wise_accuracy": app_accuracy,
        "incorrect_and_missing_extractions": errors_list,
        "per_screenshot_results": per_screenshot_results,
    }

    if save_report:
        reports_dir = EVAL_DIR / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)

        json_report_path = reports_dir / "accuracy_report.json"
        with open(json_report_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)

        csv_report_path = reports_dir / "accuracy_report.csv"
        with open(csv_report_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "id", "app", "file_path",
                "utr_expected", "utr_extracted", "utr_status",
                "amount_expected", "amount_extracted", "amount_status",
                "date_expected", "date_extracted", "date_status",
                "time_expected", "time_extracted", "time_status",
                "payee_upi_expected", "payee_upi_extracted", "payee_upi_status",
                "screenshot_accuracy_pct", "processing_ms"
            ])
            for row in per_screenshot_results:
                flds = row["fields"]
                writer.writerow([
                    row["id"], row["app"], row["file_path"],
                    flds["utr"]["expected"], flds["utr"]["extracted"], flds["utr"]["status"],
                    flds["amount"]["expected"], flds["amount"]["extracted"], flds["amount"]["status"],
                    flds["date"]["expected"], flds["date"]["extracted"], flds["date"]["status"],
                    flds["time"]["expected"], flds["time"]["extracted"], flds["time"]["status"],
                    flds["payee_upi_id"]["expected"], flds["payee_upi_id"]["extracted"], flds["payee_upi_id"]["status"],
                    row["accuracy_pct"], row["processing_ms"]
                ])

    return report


def print_report(report: Dict[str, Any]):
    print("=" * 78)
    print("GOLDENHOUR R1.2 - 40-SCREENSHOT EXTRACTION ACCURACY EVALUATION")
    print("=" * 78)
    print(f"Screenshots Evaluated : {report['total_screenshots']}")
    print(f"Total Evaluated Fields: {report['total_evaluated_fields']}")
    print(f"Correct Extractions   : {report['total_correct_extractions']}")
    print(f"Overall Accuracy      : {report['overall_accuracy_pct']}% (Target >= {report['target_accuracy_pct']}%)")
    print(f"Total Time            : {report['total_evaluation_seconds']}s")

    print("\n--- Field-wise Accuracy ---")
    for fld, st in report["field_wise_accuracy"].items():
        print(f"  {fld:<15}: {st['accuracy_pct']:6.2f}% ({st['correct']}/{st['total']}) | Missing: {st['missing']}, Incorrect: {st['incorrect']}")

    print("\n--- Application-wise Accuracy ---")
    for app, st in report["application_wise_accuracy"].items():
        print(f"  {app:<15}: {st['accuracy_pct']:6.2f}% ({st['correct']}/{st['total']}) across {st['screenshots']} screenshots")

    if report["incorrect_and_missing_extractions"]:
        print(f"\n--- Incorrect / Missing Extractions ({len(report['incorrect_and_missing_extractions'])}) ---")
        for err in report["incorrect_and_missing_extractions"]:
            print(f"  [{err['id']} | {err['app']}] {err['field']} ({err['status']}): expected={err['expected']!r}, got={err['extracted']!r}")
    else:
        print("\nNo incorrect or missing extractions!")
    print("=" * 78)


if __name__ == "__main__":
    rep = run_evaluation(save_report=True)
    print_report(rep)
