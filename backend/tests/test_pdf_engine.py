from __future__ import annotations

import json
from pathlib import Path

import pytest

from app import db, pdf_engine


def test_process_text_and_tables(isolated_env, sample_pdfs):
    doc_id = "doc_v1"
    db.insert_document(doc_id, "doc_v1.pdf", "contract_v1.pdf", "sha", str(sample_pdfs["v1"]), 1000)
    progress = []
    summary = pdf_engine.process_document(doc_id, sample_pdfs["v1"], lambda d, t: progress.append((d, t)))

    assert summary["page_count"] == 1
    assert summary["has_text"] is True
    assert summary["word_count"] > 20
    assert progress == [(1, 1)]

    doc = db.get_document(doc_id)
    assert doc["status"] == "ready"
    pages = db.get_pages(doc_id)
    assert pages[0]["page_number"] == 1
    # Arabic text must be readable (not visually reversed)
    assert "المادة 2: المبلغ الإجمالي" in pages[0]["raw_text"]
    assert "100,000" in pages[0]["raw_text"]
    tables = json.loads(pages[0]["tables_json"])
    assert len(tables) == 1
    assert tables[0]["header"] == ["البند", "القيمة", "التاريخ"]
    assert len(tables[0]["rows"]) >= 3

    text = pdf_engine.build_document_text(doc_id)
    assert "<<<PAGE 1 START>>>" in text
    assert pdf_engine.fit_document_context(doc_id, 10)[1] is True
    assert pdf_engine.fit_document_context(doc_id, 100000)[1] is False


def test_extract_tables_direct(sample_pdfs):
    dicts, markdown = pdf_engine.extract_tables(sample_pdfs["v1"], 0)
    assert dicts and "| البند | القيمة |" in markdown[0]


def test_scanned_page_is_detected_and_rendered(isolated_env, sample_pdfs):
    doc_id = "doc_scan"
    db.insert_document(doc_id, "doc_scan.pdf", "scanned.pdf", "sha2", str(sample_pdfs["scanned"]), 1000)
    summary = pdf_engine.process_document(doc_id, sample_pdfs["scanned"])
    assert summary["has_text"] is False
    assert summary["word_count"] == 0
    page = db.get_page(doc_id, 1)
    assert page["image_path"] and Path(page["image_path"]).exists()
    assert pdf_engine.detect_scanned(["", "   "]) is True
    assert pdf_engine.detect_scanned(["نص طويل enough to count as text layer"]) is False

    rendered = pdf_engine.render_scanned_pages(doc_id, force=True)
    assert len(rendered) == 1
    assert Path(rendered[0]["image_path"]).exists()


def test_encrypted_pdf_raises_clear_error(sample_pdfs):
    with pytest.raises(pdf_engine.PDFEncryptedError):
        pdf_engine.open_pdf(sample_pdfs["encrypted"])


def test_render_page_image(isolated_env, sample_pdfs):
    doc_id = "doc_img"
    db.insert_document(doc_id, "doc_img.pdf", "v1.pdf", "sha3", str(sample_pdfs["v1"]), 1000)
    handle = pdf_engine.open_pdf(sample_pdfs["v1"])
    try:
        path = pdf_engine.render_page_image(handle, 1, doc_id, dpi=72)
    finally:
        handle.close()
    assert Path(path).exists()
    assert Path(path).stat().st_size > 1000
    # cache reuse
    assert pdf_engine.render_page_image(handle, 1, doc_id, dpi=72) == path
