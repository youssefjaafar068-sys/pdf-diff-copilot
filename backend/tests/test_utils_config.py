from __future__ import annotations

import importlib

from app import config
from app.utils import (
    estimate_tokens,
    extract_json_object,
    normalize_whitespace,
    parse_page_refs,
    sanitize_filename,
    sha256_bytes,
    sha256_file,
    truncate_middle,
)


def test_settings_read_env(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("MODEL_NAME", "custom-text")
    monkeypatch.setenv("VISION_MODEL_NAME", "custom-vision")
    monkeypatch.setenv("VISION_BASE_URL", "https://vision.test/v1")
    monkeypatch.setenv("MAX_UPLOAD_MB", "12")
    s = importlib.reload(config).Settings()
    assert s.openai_api_key == "test-key"
    assert s.openai_base_url == "https://example.test/v1"
    assert s.model_name == "custom-text"
    assert s.vision_model_name == "custom-vision"
    assert s.vision_base_url == "https://vision.test/v1"
    assert s.max_upload_bytes == 12 * 1024 * 1024
    # Restore module state for other tests
    monkeypatch.delenv("OPENAI_API_KEY")
    monkeypatch.delenv("OPENAI_BASE_URL")
    monkeypatch.delenv("MODEL_NAME")
    monkeypatch.delenv("VISION_MODEL_NAME")
    monkeypatch.delenv("VISION_BASE_URL")
    monkeypatch.delenv("MAX_UPLOAD_MB")
    importlib.reload(config)


def test_sanitize_filename_blocks_traversal():
    assert sanitize_filename("../../etc/passwd") == "passwd"
    assert sanitize_filename(r"C:\Windows\System32\evil.pdf") == "evil.pdf"
    assert sanitize_filename("../../../") == "document"
    assert sanitize_filename("عقد الخدمات v2.PDF") == "عقد الخدمات v2.PDF"


def test_sha256_helpers(tmp_path):
    assert sha256_bytes(b"abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    p = tmp_path / "a.bin"
    p.write_bytes(b"abc")
    assert sha256_file(p) == sha256_bytes(b"abc")


def test_parse_page_refs():
    assert parse_page_refs("انظر [[2]] وصفحة 5 و page 3 و [[2]]") == [2, 5, 3]
    assert parse_page_refs("لا توجد استشهادات") == []


def test_extract_json_object():
    assert extract_json_object('{"a": 1}') == {"a": 1}
    assert extract_json_object('prefix {"names": ["أحمد"], "nested": {"x": "}"}} suffix') == {
        "names": ["أحمد"], "nested": {"x": "}"}
    }
    assert extract_json_object("لا يوجد JSON") is None


def test_text_helpers():
    assert normalize_whitespace("أ\r\n\r\n\r\nب   ج") == "أ\n\nب ج"
    assert estimate_tokens("") == 0
    assert estimate_tokens("نص تجريبي") >= 1
    assert "[truncated]" in truncate_middle("x" * 100, 20)
