import math
import re
import os
import uuid
from datetime import datetime
from typing import Tuple, List, Optional
from fastapi import UploadFile

from app.core.config import settings

# Allowed MIME types for digital evidence
ALLOWED_MIME_TYPES = [
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/webp",
    "application/pdf",
    "application/octet-stream"  # Browser fallback for some binary image blobs
]

# Sensitive credential detection patterns (regex)
SENSITIVE_PATTERNS = [
    # UPI PIN patterns (typically 4 or 6 digits explicitly labeled as PIN)
    (re.compile(r'\b(?:upi\s*pin|mpin|pin)[\s:=]+(\d{4,6})\b', re.IGNORECASE), "[REDACTED-PIN]"),
    # OTP patterns (4 to 8 digits explicitly labeled as OTP)
    (re.compile(r'\b(?:otp|one\s*time\s*password|verification\s*code)[\s:=]+(\d{4,8})\b', re.IGNORECASE), "[REDACTED-OTP]"),
    # CVV / CVC patterns
    (re.compile(r'\b(?:cvv|cvc|security\s*code)[\s:=]+(\d{3,4})\b', re.IGNORECASE), "[REDACTED-CVV]"),
    # Passwords
    (re.compile(r'\b(?:password|passwd|pwd)[\s:=]+([^\s]+)\b', re.IGNORECASE), "[REDACTED-PASSWORD]"),
]

UPI_VPA_RE = re.compile(r"^[a-zA-Z0-9._\-]{2,64}@[a-zA-Z0-9.\-]{2,64}$")
UTR_RE = re.compile(r"^[A-Za-z0-9]{8,22}$")
XSS_RE = re.compile(r"<\s*script\b|javascript:|on\w+\s*=", re.IGNORECASE)
DATE_PATTERNS = (
    re.compile(r"^\d{4}-\d{2}-\d{2}(?:[T\s]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?$"),
    re.compile(r"^\d{2}[-/]\d{2}[-/]\d{4}$"),
    re.compile(r"^\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}$"),
)
TIME_RE = re.compile(r"^\d{1,2}:\d{2}(?::\d{2})?(?:\s*(?:AM|PM|IST|UTC))?$", re.IGNORECASE)


def validate_file_magic_bytes(content: bytes, filename: str) -> Tuple[bool, str]:
    """Verifies binary file signature matches the declared extension to block disguised executables/scripts."""
    if not filename or "." not in filename:
        return False, "Missing file extension."
    ext = filename.rsplit(".", 1)[-1].lower()
    if ext == "png":
        if not content.startswith(b"\x89PNG\r\n\x1a\n"):
            return False, "File content does not match PNG signature."
    elif ext in ("jpg", "jpeg"):
        if not content.startswith(b"\xff\xd8\xff"):
            return False, "File content does not match JPEG signature."
    elif ext == "webp":
        if len(content) < 12 or content[:4] != b"RIFF" or content[8:12] != b"WEBP":
            return False, "File content does not match WEBP signature."
    elif ext == "pdf":
        if not content.lstrip().startswith(b"%PDF-"):
            return False, "File content does not match PDF signature."
    else:
        return False, f"Unsupported file extension '.{ext}'."
    return True, "Valid"


def normalize_optional_upi(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if not UPI_VPA_RE.match(cleaned):
        raise ValueError("Invalid UPI ID format. Expected format like merchant@okaxis.")
    return cleaned


def normalize_optional_utr(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if not UTR_RE.match(cleaned):
        raise ValueError("Invalid UTR / Reference ID. Expected 8-22 alphanumeric characters.")
    return cleaned


def validate_finite_amount(value: Optional[float], max_amount: float = 100_000_000.0) -> Optional[float]:
    if value is None:
        return None
    if not math.isfinite(value) or value < 0 or value > max_amount:
        raise ValueError(f"Transaction amount must be between 0 and {int(max_amount):,}.")
    return round(float(value), 2)


def validate_optional_date(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if XSS_RE.search(cleaned):
        raise ValueError("Malformed date value.")
    if any(p.match(cleaned) for p in DATE_PATTERNS):
        return cleaned
    try:
        datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        return cleaned
    except ValueError:
        raise ValueError("Invalid date format. Expected YYYY-MM-DD or ISO-8601 timestamp.")


def validate_optional_time(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if not TIME_RE.match(cleaned):
        raise ValueError("Invalid time format. Expected HH:MM or HH:MM AM/PM.")
    return cleaned


def validate_safe_user_text(value: str, field_name: str = "Input") -> str:
    cleaned = value.strip()
    if XSS_RE.search(cleaned):
        raise ValueError(f"{field_name} contains disallowed HTML/script markup.")
    has_creds, violations = contains_sensitive_credentials(cleaned)
    if has_creds:
        raise ValueError(
            f"{field_name} must NEVER contain PINs, OTPs, CVVs, or passwords ({violations[0]})."
        )
    return cleaned


def sanitize_filename(filename: str) -> str:
    """
    Sanitize and create a safe randomized unique filename
    to avoid path traversal, overwrites, or malformed characters.
    """
    base_name = os.path.basename(filename)
    clean_name = re.sub(r'[^a-zA-Z0-9_\.-]', '_', base_name)
    ext = clean_name.split('.')[-1].lower() if '.' in clean_name else "bin"
    unique_id = uuid.uuid4().hex[:12]
    return f"{unique_id}_{clean_name}"


def validate_file_extension(filename: str) -> bool:
    """Checks if file extension is allowed."""
    if not filename or '.' not in filename:
        return False
    ext = filename.split('.')[-1].lower()
    return ext in settings.ALLOWED_EXTENSIONS


def validate_mime_type(content_type: str) -> bool:
    """Checks if the MIME type is within the permitted evidence whitelist."""
    if not content_type:
        return False
    clean_mime = content_type.split(";")[0].strip().lower()
    return clean_mime in ALLOWED_MIME_TYPES


def validate_file_safety(file: UploadFile, max_size_bytes: int = None) -> Tuple[bool, str]:
    """Validates uploaded file against allowed extensions and MIME types."""
    if not file.filename:
        return False, "Filename cannot be empty"

    if not validate_file_extension(file.filename):
        return False, f"File extension not permitted. Allowed: {', '.join(settings.ALLOWED_EXTENSIONS)}"

    if file.content_type and not validate_mime_type(file.content_type):
        return False, f"File MIME type '{file.content_type}' is not supported."

    return True, "Valid"


def scan_for_forbidden_credentials(text: str) -> List[str]:
    """Scans text for forbidden keywords or credential disclosures like UPI PINs or OTPs."""
    violations = []
    text_lower = text.lower()

    for keyword in settings.FORBIDDEN_KEYWORDS:
        if keyword in text_lower:
            violations.append(f"Contains prohibited sensitive credential keyword: '{keyword}'")

    for pattern, _ in SENSITIVE_PATTERNS:
        if pattern.search(text):
            violations.append("Contains pattern resembling sensitive credentials (PIN/OTP/CVV)")
            break

    return violations


def contains_sensitive_credentials(text: str) -> Tuple[bool, List[str]]:
    """Returns True if any prohibited credentials or keywords exist."""
    violations = scan_for_forbidden_credentials(text)
    return len(violations) > 0, violations


def redact_sensitive_credentials(text: str) -> str:
    """Redacts any accidental PIN, OTP, CVV, or password disclosures from extracted text."""
    sanitized = text
    for pattern, replacement in SENSITIVE_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)
    return sanitized


def redact_sensitive_text(text: str) -> str:
    """Alias for redact_sensitive_credentials."""
    return redact_sensitive_credentials(text)
