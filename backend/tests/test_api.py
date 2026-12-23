from __future__ import annotations

import json
from pathlib import Path

from app import config


def test_provider_key_headers_do_not_persist(client):
    headers = {"X-API-Key": "sk-test-key", "X-LLM-Provider": "google", "X-LLM-Model": "gemini-2.5-flash"}
    r = client.get("/api/health", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["provider"] == "google"
    assert body["key_source"] == "request"
    assert body["model"] == "gemini-2.5-flash"
    assert body["llm_available"] is True
    assert "generativelanguage.googleapis.com" in body["base_url"]
    assert set(body["providers"]) == {"openai", "google", "anthropic"}

    anth = client.get("/api/health", headers={"X-API-Key": "sk-ant-test", "X-LLM-Provider": "anthropic"})
    assert anth.status_code == 200
    assert anth.json()["provider"] == "anthropic"
    assert anth.json()["model"] == config.PROVIDERS["anthropic"]["default_model"]

    bad = client.get("/api/health", headers={"X-API-Key": "k", "X-LLM-Provider": "unknown"})
    assert bad.status_code == 400


def test_health_and_static(client, fake_llm):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["llm_available"] is True
    assert body["model"] == "fake-text-model"
    assert body["vision_model"] == "fake-vision-model"

    assert client.get("/").status_code == 200
    assert "PDF Diff Copilot" in client.get("/").text
    assert "dir=\"rtl\"" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/styles.css").status_code == 200


def test_upload_validation_dedupe_and_security(client, sample_pdfs):
    # wrong type
    r = client.post("/api/documents/upload", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert r.status_code == 400

    # empty file
    r = client.post("/api/documents/upload", files={"file": ("empty.pdf", b"", "application/pdf")})
    assert r.status_code == 400

    # oversize
    old_limit = config.settings.max_upload_mb
    config.settings.max_upload_mb = 0
    try:
        r = client.post("/api/documents/upload", files={"file": ("big.pdf", b"%PDF-1.4" + b"x" * 5000, "application/pdf")})
        assert r.status_code == 413
    finally:
        config.settings.max_upload_mb = old_limit

    # encrypted PDF -> clear 400 without crashing
    r = client.post("/api/documents/upload", files={"file": ("locked.pdf", sample_pdfs["encrypted"].read_bytes(), "application/pdf")})
    assert r.status_code == 400
    assert "كلمة مرور" in r.json()["detail"]

    # valid upload with traversal filename
    with open(sample_pdfs["v1"], "rb") as f:
        r = client.post("/api/documents/upload", files={"file": ("../../contract_v1.pdf", f, "application/pdf")})
    assert r.status_code == 200
    data = r.json()
    assert data["duplicate"] is False
    doc = data["document"]
    assert doc["status"] == "ready"
    assert doc["page_count"] == 1
    assert "/" not in doc["filename"] and ".." not in doc["filename"]
    assert len(doc["sha256"]) == 64

    # duplicate SHA-256
    with open(sample_pdfs["v1"], "rb") as f:
        r2 = client.post("/api/documents/upload", files={"file": ("copy.pdf", f, "application/pdf")})
    assert r2.status_code == 200
    assert r2.json()["duplicate"] is True
    assert r2.json()["document"]["id"] == doc["id"]
    assert len(client.get("/api/documents").json()) == 1

    # pages & images
    detail = client.get(f"/api/documents/{doc['id']}").json()
    assert detail["pages"][0]["page_number"] == 1
    assert client.get(f"/api/documents/{doc['id']}/page/1/text").json()["tables"]
    img = client.get(f"/api/documents/{doc['id']}/page/1/image?dpi=72")
    assert img.status_code == 200 and img.headers["content-type"] == "image/png"
    assert client.post(f"/api/documents/{doc['id']}/page/1/render").status_code == 200
    assert client.get("/api/documents/does-not-exist").status_code == 404


def test_analyze_entities_export_and_ocr(client, uploaded_docs, fake_llm):
    doc_id = uploaded_docs["v1"]["id"]
    r = client.post(f"/api/documents/{doc_id}/analyze", json={})
    assert r.status_code == 200
    body = r.json()
    assert "100,000" in body["summary"] or "النقاط الرئيسية" in body["summary"]
    assert body["entities"]["amounts"] == ["100,000 ريال"]
    assert body["usage"]["prompt_tokens"] > 0
    assert body["cost_usd"] >= 0

    # JSON & CSV server-side exports
    j = client.get(f"/api/documents/{doc_id}/entities/export?format=json")
    assert j.status_code == 200
    assert json.loads(j.content)["dates"] == ["2025-01-15"]
    c = client.get(f"/api/documents/{doc_id}/entities/export?format=csv")
    assert c.status_code == 200
    assert "type,value" in c.text and "100,000" in c.text
    assert client.get(f"/api/documents/{doc_id}/entities/export?format=xml").status_code == 422

    # OCR on scanned document uses vision model
    scan_id = uploaded_docs["scanned"]["id"]
    ocr = client.post(f"/api/documents/{scan_id}/ocr", json={})
    assert ocr.status_code == 200
    assert ocr.json()["pages"][0]["text"] == "نص مستخرج من الصورة [[1]]"
    assert any(call.get("vision") is True for call in fake_llm.calls)
    assert client.get(f"/api/documents/{scan_id}").json()["has_text"] is True

    # entities export before analysis -> 409
    assert client.get(f"/api/documents/{scan_id}/entities/export").status_code == 409


def test_sessions_chat_stream_and_nonstream(client, uploaded_docs, fake_llm):
    doc_id = uploaded_docs["v1"]["id"]
    s = client.post("/api/sessions", json={"document_id": doc_id, "mode": "single"})
    assert s.status_code == 200
    sid = s.json()["session_id"]
    assert len(client.get("/api/sessions").json()) == 1

    # non-streaming
    r = client.post(f"/api/sessions/{sid}/messages?stream=false", json={"content": "ما المبلغ؟"})
    assert r.status_code == 200
    assert r.json()["citations"] == [1]
    assert r.json()["cost_usd"] > 0

    # streaming SSE
    with client.stream("POST", f"/api/sessions/{sid}/messages?stream=true", json={"content": "وما المدة؟"}) as resp:
        assert resp.status_code == 200
        raw = "".join(resp.iter_text())
    assert "data: " in raw and '"type": "done"' in raw
    assert '"citations": [1]' in raw

    session = client.get(f"/api/sessions/{sid}").json()
    assert len(session["messages"]) == 4  # user+assistant twice
    assert any(m["role"] == "assistant" and m["citations"] == [1] for m in session["messages"])


def test_compare_and_report_exports(client, uploaded_docs, fake_llm):
    a, b = uploaded_docs["v1"]["id"], uploaded_docs["v2"]["id"]
    r = client.post("/api/compare", json={"document_id_a": a, "document_id_b": b})
    assert r.status_code == 200
    body = r.json()
    assert body["comparison"]["summary"]["changes_total"] > 0
    assert body["comparison"]["summary"]["impact_high"] >= 1
    assert body["semantic_summary"]  # produced by mocked LLM

    md = client.post("/api/reports/export", json={"kind": "single", "document_id": a, "format": "markdown"})
    assert md.status_code == 200 and md.json()["filename"].endswith(".md")
    html = client.post("/api/reports/export", json={"kind": "single", "document_id": a, "format": "html"})
    assert html.status_code == 200 and "<html" in html.json()["content"]

    cmp_md = client.post("/api/reports/export", json={
        "kind": "compare", "document_id": a, "document_id_b": b,
        "comparison": body["comparison"], "format": "markdown",
    })
    assert cmp_md.status_code == 200 and "تقرير مقارنة" in cmp_md.json()["content"]
    assert client.post("/api/reports/export", json={"kind": "single", "document_id": a, "format": "pdf"}).status_code == 400

    cost = client.get("/api/cost/summary").json()
    assert cost["model"] == "fake-text-model"
    assert cost["prompt_tokens"] > 0

    assert client.delete(f"/api/documents/{a}").json()["deleted"] is True
    assert client.get(f"/api/documents/{a}").status_code == 404
