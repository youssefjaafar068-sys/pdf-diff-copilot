"""PDF extraction engine built on PyMuPDF (fitz) and pdfplumber.

Responsibilities:
- open PDFs safely, surfacing encrypted/protected documents without crashing;
- extract raw text with page numbers and coordinates;
- extract tables (pdfplumber) into structured dicts + Markdown;
- detect image-only (scanned) pages;
- render pages to high-resolution PNG for the viewer and for vision/OCR;
- estimate tokens and split oversized documents into chunks.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable

try:
    import pymupdf as fitz  # PyMuPDF >= 1.24
except ImportError:  # pragma: no cover - older wheels
    import fitz

from . import config, db
from .utils import estimate_tokens, normalize_whitespace


class PDFEncryptedError(Exception):
    """Raised when a PDF is password-protected and cannot be opened."""


class PDFProcessingError(Exception):
    """Raised for unexpected PDF processing failures."""


def open_pdf(path: str | Path) -> fitz.Document:
    """Open a PDF, translating encryption into a clear error."""
    try:
        doc = fitz.open(str(path))
    except Exception as exc:  # noqa: BLE001
        raise PDFProcessingError(f"تعذّر فتح الملف: {exc}") from exc

    if doc.needs_pass:
        # try empty password for PDFs that are "owner"-locked only
        try:
            if not doc.authenticate(""):
                doc.close()
                raise PDFEncryptedError("الملف محمي بكلمة مرور ولا يمكن فتحه.")
        except PDFEncryptedError:
            raise
        except Exception:  # noqa: BLE001
            doc.close()
            raise PDFEncryptedError("الملف محمي بكلمة مرور ولا يمكن فتحه.")
    return doc


_ARABIC_RE = re.compile(r"[\u0600-\u06FF]")


def page_text(page: fitz.Page) -> str:
    """Extract page text with PyMuPDF (fitz), with page numbers preserved by caller."""
    try:
        return normalize_whitespace(page.get_text("text") or "")
    except Exception:  # noqa: BLE001
        return ""


def rtl_safe_page_text(fitz_text: str, plumber_page: Any) -> str:
    """Correct PyMuPDF's reversed RTL runs using pdfplumber's bidi-aware output.

    PyMuPDF extracts Arabic glyphs in visual (reversed) order; pdfplumber's
    pdfminer backend applies the Unicode bidi algorithm. For Arabic pages we
    therefore prefer pdfplumber's text when it contains Arabic characters.
    """
    text = normalize_whitespace(fitz_text)
    if not _ARABIC_RE.search(text):
        return text
    try:
        plumber_text = normalize_whitespace(plumber_page.extract_text() or "")
    except Exception:  # noqa: BLE001
        return text
    return plumber_text if _ARABIC_RE.search(plumber_text) else text


def page_has_images(page: fitz.Page) -> bool:
    try:
        return len(page.get_images(full=True)) > 0
    except Exception:  # noqa: BLE001
        return False


def _table_to_dict(table: list[list[str | None]]) -> dict[str, Any]:
    rows = [[("" if c is None else str(c)).strip() for c in row] for row in table]
    # drop fully-empty rows
    rows = [r for r in rows if any(c for c in r)]
    header = rows[0] if rows else []
    body = rows[1:] if len(rows) > 1 else []
    return {"header": header, "rows": body, "row_count": len(rows), "col_count": max((len(r) for r in rows), default=0)}


def _table_to_markdown(table: list[list[str | None]]) -> str:
    rows = [[("" if c is None else str(c)).replace("\n", " ").replace("|", "\\|").strip() for c in row]
            for row in table]
    rows = [r for r in rows if any(c for c in r)]
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    header, body = rows[0], rows[1:]
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join(["---"] * width) + " |"]
    for r in body:
        lines.append("| " + " | ".join(r) + " |")
    return "\n".join(lines)


def extract_tables(path: str | Path, page_index: int, pdf: Any = None) -> tuple[list[dict[str, Any]], list[str]]:
    """Extract tables from a single page (0-based index).

    Returns ``(tables_dicts, tables_markdown)``. ``pdf`` is an optional open
    pdfplumber handle to avoid re-opening the file per page.
    """
    import pdfplumber  # lazy import (heavier dependency)

    owns_pdf = pdf is None
    try:
        if owns_pdf:
            pdf = pdfplumber.open(str(path))
        tables = []
        if 0 <= page_index < len(pdf.pages):
            try:
                raw = pdf.pages[page_index].extract_tables() or []
            except Exception:  # noqa: BLE001
                raw = []
            for t in raw:
                if t and any(any(c for c in row) for row in t):
                    tables.append(t)
        dicts = [_table_to_dict(t) for t in tables]
        markdown = [_table_to_markdown(t) for t in tables]
        return dicts, markdown
    finally:
        if owns_pdf and pdf is not None:
            try:
                pdf.close()
            except Exception:  # noqa: BLE001
                pass


def detect_scanned(texts: list[str], min_chars_per_page: int = 25) -> bool:
    """Return True when the document appears to lack a text layer."""
    if not texts:
        return True
    meaningful = [t for t in texts if t and len(t.strip()) >= min_chars_per_page]
    return len(meaningful) == 0


def render_page_image(doc: fitz.Document, page_number: int, document_id: str,
                      dpi: int | None = None, force: bool = False) -> str:
    """Render one page (1-based) to PNG, cached on disk per DPI. Returns the path."""
    dpi = max(50, min(int(dpi or config.settings.page_render_dpi), 300))
    config.ensure_dirs()
    target_dir = config.IMAGE_DIR / document_id
    target_dir.mkdir(parents=True, exist_ok=True)
    # Keep a copy at the configured OCR/vision resolution and one per requested DPI.
    target = target_dir / f"page_{page_number:04d}_{dpi}.png"
    if target.exists() and not force:
        return str(target)
    if page_number < 1 or page_number > doc.page_count:
        raise PDFProcessingError(f"الصفحة {page_number} غير موجودة (عدد الصفحات: {doc.page_count}).")

    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)
    try:
        pix = doc.load_page(page_number - 1).get_pixmap(matrix=mat, alpha=False)
        pix.save(str(target))
    except Exception as exc:  # noqa: BLE001
        raise PDFProcessingError(f"تعذّر تحويل الصفحة {page_number} إلى صورة: {exc}") from exc
    return str(target)


def process_document(document_id: str, file_path: str | Path,
                     progress_cb: Callable[[int, int], None] | None = None) -> dict[str, Any]:
    """Extract every page and persist it. Returns a summary dict.

    ``progress_cb(done_pages, total_pages)`` is invoked after each page.
    """
    import pdfplumber  # lazy import

    doc = open_pdf(file_path)
    page_count = doc.page_count
    texts: list[str] = []
    total_words = 0
    try:
        with pdfplumber.open(str(file_path)) as pdf:
            for i in range(page_count):
                pg = doc.load_page(i)
                text = rtl_safe_page_text(page_text(pg), pdf.pages[i])
                word_count = len(text.split())
                total_words += word_count
                has_images = page_has_images(pg)
                tables_dicts, _ = extract_tables(file_path, i, pdf=pdf)
                page_id = db.insert_page(
                    document_id=document_id,
                    page_number=i + 1,
                    raw_text=text,
                    word_count=word_count,
                    tables_json=json.dumps(tables_dicts, ensure_ascii=False),
                    has_images=has_images,
                )
                # Scanned / image-only pages need a rendered PNG for vision/OCR.
                if word_count == 0 or (has_images and word_count < 10):
                    try:
                        img_path = render_page_image(doc, i + 1, document_id)
                        db.update_page(page_id, image_path=img_path)
                    except PDFProcessingError:  # pragma: no cover - keep extraction going
                        pass
                texts.append(text)
                if progress_cb:
                    progress_cb(i + 1, page_count)
    finally:
        doc.close()

    scanned = detect_scanned(texts)
    db.update_document(
        document_id,
        page_count=page_count,
        processed_pages=page_count,
        word_count=total_words,
        has_text=int(not scanned),
        status="ready",
    )
    return {"page_count": page_count, "word_count": total_words, "has_text": not scanned}


def render_scanned_pages(document_id: str, page_range: list[int] | None = None,
                         force: bool = False) -> list[dict[str, Any]]:
    """Ensure PNG renders exist for pages without a usable text layer.

    Returns a list of ``{page_number, image_path}`` entries. Cached files on
    disk are reused (``render_page_image`` short-circuits when present).
    """
    doc_row = db.get_document(document_id)
    if doc_row is None:
        raise PDFProcessingError("المستند غير موجود.")
    pages = db.get_pages(document_id)
    if page_range:
        allowed = set(page_range)
        pages = [p for p in pages if p["page_number"] in allowed]
    target = [
        p for p in pages
        if force or not (p["raw_text"] or "").strip() or not (p["image_path"] or "")
    ]
    if not target:
        return []
    handle = open_pdf(doc_row["file_path"])
    rendered: list[dict[str, Any]] = []
    try:
        for p in target:
            pn = p["page_number"]
            try:
                img_path = render_page_image(handle, pn, document_id, force=force)
                db.update_page(p["id"], image_path=img_path)
                rendered.append({"page_number": pn, "image_path": img_path})
            except PDFProcessingError:  # pragma: no cover - skip un-renderable page
                continue
    finally:
        handle.close()
    return rendered


def _strip_table_rows(text: str, tables: list[dict[str, Any]]) -> str:
    """Drop text lines that are just table rows (cells already compared separately)."""
    cells: set[str] = set()
    for table in tables or []:
        for cell in table.get("header") or []:
            cells.add(normalize_whitespace(str(cell)))
        for row in table.get("rows") or []:
            for cell in row or []:
                cells.add(normalize_whitespace(str(cell)))
    cells = {c for c in cells if len(c) >= 2}
    if not cells:
        return text
    ordered = sorted(cells, key=len, reverse=True)
    kept: list[str] = []
    for line in (text or "").splitlines():
        norm = normalize_whitespace(line)
        if norm:
            remainder = norm
            hits = 0
            for cell in ordered:
                if cell in remainder:
                    hits += 1
                    remainder = remainder.replace(cell, " ")
            leftover = re.sub(r"[\s|,;:\-–—.]+", "", remainder)
            if hits >= 2 and len(leftover) <= 2:
                continue
        kept.append(line)
    return "\n".join(kept)


def _page_text_for_context(page: dict[str, Any], include_ocr: bool = True) -> str:
    text = page["raw_text"] or ""
    ocr = (page.get("ocr_text") or "").strip() if include_ocr else ""
    # OCR text is copied into raw_text for text-less pages; avoid duplicating it.
    if ocr and ocr not in text:
        text = (text + "\n\n" + ocr).strip()
    return text


def build_document_text(document_id: str, page_range: list[int] | None = None,
                        include_ocr: bool = True, exclude_tables: bool = False) -> str:
    """Assemble page texts into one deterministic string with page markers."""
    pages = db.get_pages(document_id)
    if page_range:
        allowed = set(page_range)
        pages = [p for p in pages if p["page_number"] in allowed]
    parts: list[str] = []
    for p in pages:
        text = _page_text_for_context(p, include_ocr=include_ocr)
        if exclude_tables:
            try:
                tables = json.loads(p["tables_json"] or "[]")
            except (ValueError, TypeError):
                tables = []
            text = _strip_table_rows(text, tables if isinstance(tables, list) else [])
        parts.append(f"\n\n<<<PAGE {p['page_number']} START>>>\n{text}\n<<<PAGE {p['page_number']} END>>>")
    return "".join(parts)


def page_index_overview(document_id: str, max_pages: int = 200,
                        page_range: list[int] | None = None) -> str:
    """Compact page-by-page map (number + word count + first line) for huge docs."""
    pages = db.get_pages(document_id)
    if page_range:
        allowed = set(page_range)
        pages = [p for p in pages if p["page_number"] in allowed]
    lines = []
    for p in pages[:max_pages]:
        first = " ".join((p["raw_text"] or "").split()[:12])
        lines.append(f"- صفحة {p['page_number']} ({p['word_count']} كلمة): {first}")
    return "\n".join(lines)


def fit_document_context(document_id: str, max_tokens: int,
                         page_range: list[int] | None = None) -> tuple[str, bool]:
    """Return (context_text, truncated).

    When the full text exceeds ``max_tokens`` the context becomes a page-map
    overview followed by as many complete pages as still fit the budget.
    """
    full = build_document_text(document_id, page_range=page_range)
    if estimate_tokens(full) <= max_tokens:
        return full, False
    pages = db.get_pages(document_id)
    if page_range:
        allowed = set(page_range)
        pages = [p for p in pages if p["page_number"] in allowed]
    overview = page_index_overview(document_id, page_range=page_range)
    context = "فهرس الصفحات:\n" + overview
    budget = max(0, max_tokens - estimate_tokens(context))
    for p in pages[:200]:
        text = _page_text_for_context(p)
        block = f"\n\n<<<PAGE {p['page_number']} START>>>\n{text}\n<<<PAGE {p['page_number']} END>>>"
        cost = estimate_tokens(block)
        if cost > budget:
            break
        context += block
        budget -= cost
    return context, True
