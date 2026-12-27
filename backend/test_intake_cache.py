from app.services import intake_cache as cache

def test_scope_file_and_one_shot(tmp_path):
    cache._entries.clear()
    image = tmp_path / "image"
    image.write_bytes(b"one")
    payload = {"raw_text_summary": "one", "transaction": {"amount": 1}}
    cache.remember("a", "e", cache.fingerprint(image), payload)
    assert cache.take("b", "e", image) is None
    assert cache.take("a", "other", image) is None
    image.write_bytes(b"two")
    assert cache.take("a", "e", image) is None
    image.write_bytes(b"one")
    assert cache.take("a", "e", image) == payload
    assert cache.take("a", "e", image) is None

def test_expiry_capacity_and_unusable(tmp_path, monkeypatch):
    cache._entries.clear()
    image = tmp_path / "image"
    image.write_bytes(b"one")
    digest = cache.fingerprint(image)
    payload = {"raw_text_summary": "text"}
    monkeypatch.setattr(cache, "_TTL_SECONDS", 0)
    cache.remember("a", "e", digest, payload)
    assert cache.take("a", "e", image) is None
    monkeypatch.setattr(cache, "_TTL_SECONDS", 900)
    monkeypatch.setattr(cache, "_MAX_ENTRIES", 1)
    cache.remember("a", "e", digest, payload)
    cache.remember("a", "f", digest, payload)
    assert cache.take("a", "e", image) is None
    assert cache.take("a", "f", image) == payload
    cache.remember("a", "bad", digest, {})
    assert cache.take("a", "bad", image) is None
    cache.remember("a", "large", digest, {"raw_text_summary": "x" * 100000})
    assert cache.take("a", "large", image) is None
def test_intake_reuse_and_miss(tmp_path, monkeypatch):
    from app.services.claude_service import claude_service
    from app.services.extraction_service import ExtractionService
    cache._entries.clear()
    image = tmp_path / "image"
    image.write_bytes(b"one")
    payload = {"raw_text_summary": "synthetic text", "transaction": {}}
    calls = []
    def analyze(**kwargs):
        calls.append(kwargs)
        return payload
    monkeypatch.setattr(claude_service, "analyze_evidence", analyze)
    monkeypatch.setattr(ExtractionService, "_load_from_disk", lambda self: None)
    monkeypatch.setattr(ExtractionService, "_save_to_disk", lambda self: None)
    service = ExtractionService()
    claude_service.analyze_intake_screenshots([{"local_path": str(image), "owner_id": "a", "evidence_id": "e"}])
    prior = cache.take("a", "e", image)
    result = service.extract_evidence("case", "e", str(image), "image", prior_analysis=prior)
    assert len(calls) == 1
    assert result.raw_ocr_text == payload["raw_text_summary"]
    service.extract_evidence("case", "f", str(image), "image", prior_analysis=cache.take("a", "f", image))
    assert len(calls) == 2
