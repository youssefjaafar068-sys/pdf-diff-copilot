from __future__ import annotations

import json

from app import db


def test_document_and_dedupe(isolated_env):
    db.insert_document("d1", "d1.pdf", "contract.pdf", "abc123", "/tmp/d1.pdf", 1024)
    row = db.get_document("d1")
    assert row is not None
    assert row["sha256"] == "abc123"
    assert row["status"] == "processing"
    assert db.get_document_by_sha("abc123")["id"] == "d1"
    assert db.get_document_by_sha("missing") is None

    db.update_document("d1", status="ready", page_count=3, word_count=42)
    assert db.get_document("d1")["word_count"] == 42
    assert len(db.list_documents()) == 1

    db.delete_document("d1")
    assert db.get_document("d1") is None


def test_pages_sessions_messages_and_usage(isolated_env):
    db.insert_document("d1", "d1.pdf", "a.pdf", "sha1", "/tmp/d1.pdf", 10)
    pid = db.insert_page("d1", 1, "نص الصفحة", 2, json.dumps([{"header": ["أ"], "rows": []}]), False)
    assert isinstance(pid, int)
    assert db.get_pages("d1")[0]["raw_text"] == "نص الصفحة"
    db.update_page(pid, ocr_text="نص من الصورة", image_path="/tmp/p1.png")
    assert db.get_page("d1", 1)["image_path"] == "/tmp/p1.png"

    db.create_session("s1", "d1", "single", None, "جلسة")
    assert db.get_session("s1")["title"] == "جلسة"
    assert len(db.list_sessions()) == 1

    db.insert_message("s1", "user", "سؤال")
    db.insert_message("s1", "assistant", "جواب [[1]]", [1], 100, 20, 30, 0.001, "m")
    msgs = db.get_messages("s1")
    assert len(msgs) == 2
    assert json.loads(msgs[1]["citations_json"]) == [1]

    db.upsert_analysis("d1", "entities", {"names": ["أحمد"]}, 50, 10, 5, 0.0005)
    assert db.get_analysis("d1", "entities")["content_json"]

    usage = db.usage_summary()
    assert usage["prompt_tokens"] == 150
    assert usage["cached_tokens"] == 30
    assert usage["completion_tokens"] == 35
    assert usage["cost_usd"] > 0

    db.upsert_analysis("d1", "entities", {"names": ["سارة"]})
    assert "سارة" in db.get_analysis("d1", "entities")["content_json"]
    assert db.usage_summary()["prompt_tokens"] == 100
