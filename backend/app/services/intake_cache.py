"""Short-lived, bounded, owner-scoped intake analysis cache."""
import hashlib
import json
import threading
import time
from collections import OrderedDict

_MAX_ENTRIES = 64
_MAX_BYTES = 65536
_TTL_SECONDS = 900
_entries = OrderedDict()
_lock = threading.Lock()

def fingerprint(path):
    try:
        digest = hashlib.sha256()
        with open(path, "rb") as source:
            for block in iter(lambda: source.read(65536), b""):
                digest.update(block)
        return digest.hexdigest()
    except (OSError, TypeError):
        return None

def remember(owner_id, evidence_id, digest, analysis):
    if not owner_id or not evidence_id or not digest or not isinstance(analysis, dict):
        return
    summary = analysis.get("raw_text_summary") or ""
    transaction = analysis.get("transaction") or {}
    if not summary or summary == "No text recognized by OCR from image.":
        if not isinstance(transaction, dict) or not any(transaction.values()):
            return
    try:
        data = json.dumps(analysis, ensure_ascii=False).encode("utf-8")
    except (TypeError, ValueError):
        return
    if len(data) > _MAX_BYTES:
        return
    key = (str(owner_id), str(evidence_id), digest)
    now = time.monotonic()
    with _lock:
        for old_key, (expires, _) in list(_entries.items()):
            if expires <= now:
                _entries.pop(old_key, None)
        _entries[key] = (now + _TTL_SECONDS, data)
        _entries.move_to_end(key)
        while len(_entries) > _MAX_ENTRIES:
            _entries.popitem(last=False)

def take(owner_id, evidence_id, path):
    digest = fingerprint(path)
    if not owner_id or not evidence_id or not digest:
        return None
    key = (str(owner_id), str(evidence_id), digest)
    with _lock:
        entry = _entries.pop(key, None)
    if entry is None or entry[0] <= time.monotonic():
        return None
    return json.loads(entry[1])
