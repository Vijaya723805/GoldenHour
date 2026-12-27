from types import SimpleNamespace
from app.services.claude_service import ClaudeService

def test_fallback_timing_excludes_evidence(tmp_path, monkeypatch, capsys):
    image = tmp_path / "private-name.png"
    image.write_bytes(b"private-bytes")
    service = ClaudeService()

    def fail(**kwargs):
        raise RuntimeError("private-error")
    service.client = SimpleNamespace(messages=SimpleNamespace(create=fail))
    monkeypatch.setattr(service, "_extract_from_ocr", lambda *args, **kwargs: {"ok": True})
    assert service.analyze_evidence(str(image)) == {"ok": True}
    output = capsys.readouterr().out
    assert "stage=vision outcome=fallback" in output
    assert "stage=ocr" in output
    assert "private" not in output

def test_vision_success_timing(tmp_path, monkeypatch, capsys):
    image = tmp_path / "private-name.png"
    image.write_bytes(b"private-bytes")
    service = ClaudeService()
    reply = SimpleNamespace(content=[SimpleNamespace(text='{"transaction": {}}')])
    service.client = SimpleNamespace(messages=SimpleNamespace(create=lambda **kwargs: reply))
    result = service.analyze_evidence(str(image))
    output = capsys.readouterr().out
    assert result["transaction"] == {}
    assert "stage=vision outcome=success" in output
    assert "stage=ocr" not in output
    assert "private" not in output