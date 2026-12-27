from concurrent.futures import ThreadPoolExecutor
import threading
import time

import pytest
from app.services.ocr_service import OCRService, _OCR_LOCK

def test_ocr_serializes_across_instances(monkeypatch):
    active = 0
    peak = 0
    workers = set()
    gate = threading.Barrier(3)

    def fake(self, file_path):
        nonlocal active, peak
        workers.add(threading.get_ident())
        active += 1
        peak = max(peak, active)
        time.sleep(0.05)
        active -= 1
        return {"text": file_path}

    monkeypatch.setattr(OCRService, "_extract_text_unlocked", fake)
    services = [OCRService.__new__(OCRService) for _ in range(3)]

    def run(i):
        gate.wait(timeout=2)
        return services[i].extract_text(str(i))

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(run, range(3)))
    assert results == [{"text": str(i)} for i in range(3)]
    assert peak == 1
    assert len(workers) == 1

def test_lock_released_on_exception(monkeypatch):
    def fail(self, file_path):
        raise RuntimeError("test")

    monkeypatch.setattr(OCRService, "_extract_text_unlocked", fail)
    service = OCRService.__new__(OCRService)
    with pytest.raises(RuntimeError):
        service.extract_text("file")
    assert _OCR_LOCK.acquire(timeout=1)
    _OCR_LOCK.release()
