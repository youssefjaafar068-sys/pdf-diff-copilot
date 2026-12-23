"""FastAPI application: REST API + static UI for PDF Diff Copilot."""
from __future__ import annotations

import base64
import json
import os
import shutil
from contextlib import asynccontextmanager
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import iterate_in_threadpool, run_in_threadpool

from . import comparator, config, db, llm, llm_client, pdf_engine, reports
from .llm_client import LLMError, Usage
from .utils import (
    extract_json_object,
    parse_page_refs,
    sanitize_filename,
    sha256_bytes,
)

@asynccontextmanager
async def _lifespan(_app: FastAPI):
    db.init_db()
    # Jobs run in this process only, so anything still "processing" at startup
    # was interrupted; surface it as an error so the file can be re-uploaded.
    for stalled in db.list_documents():
        if stalled["status"] == "processing":
            db.update_document(
                stalled["id"],
                status="error",
                error="توقفت المعالجة قبل اكتمالها — أعد رفع الملف.",
            )
    yield


app = FastAPI(title="PDF Diff Copilot", version="1.0.0", lifespan=_lifespan)

ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
    if origin.strip()
] or ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

_executor = ThreadPoolExecutor(max_workers=config.settings.max_workers)

# ---------------------------------------------------------------------------
# LLM prompt fragments
# ---------------------------------------------------------------------------
SUMMARY_INSTRUCTION = (
    "اكتب ملخصاً تنفيذياً منظماً بلغة المستند نفسها، يتضمن ثلاثة أقسام بعناوين واضحة:\n"
    "1) النقاط الرئيسية — أهم ما ينص عليه المستند.\n"
    "2) الأرقام والتواريخ المهمة — المبالغ والنسب والمواعيد الحاسمة.\n"
    "3) الالتزامات أو المخاطر — ما يلتزم به الأطراف وأي بنود تحمل مخاطر.\n"
    "استخدم قوائم نقطية، واستشهد برقم الصفحة بصيغة [[N]] لكل معلومة."
)

ENTITIES_INSTRUCTION = (
    "استخرج الكيانات من المستند وأعدها كائن JSON فقط (بدون أي نص إضافي أو شرح أو علامات كود) بالمفاتيح التالية، "
    "كل قيمة مصفوفة نصوص (أو مصفوفة فارغة إن لم يوجد):\n"
    '{"names": ["أسماء الأشخاص"], "organizations": ["الجهات/المنظمات"], '
    '"amounts": ["المبالغ مع العملة"], "dates": ["التواريخ"], "clauses": ["أرقام البنود/المواد"]}'
)

COMPARE_INSTRUCTION = (
    "أنت محلل عقود. فيما يلي قائمة الفروقات بين نسختين من مستند (قديمة وجديدة). "
    "اكتب ملخصاً موجزاً ومنظماً بلغة عربية واضحة يشرح أثر التعديلات على الأطراف، "
    "مع إبراز التعديلات مرتفعة الأثر أولاً. لا تختلق تفاصيل غير موجودة."
)


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------
class AnalyzeRequest(BaseModel):
    page_range: list[int] | None = None
    vision: bool = False


class OcrRequest(BaseModel):
    page_range: list[int] | None = None


class SessionCreate(BaseModel):
    document_id: str
    document2_id: str | None = None
    mode: str = "single"
    title: str = ""


class ChatRequest(BaseModel):
    content: str = Field(min_length=1, max_length=20_000)
    page_range: list[int] | None = None
    vision: bool = False


class CompareRequest(BaseModel):
    document_id_a: str
    document_id_b: str


class ExportRequest(BaseModel):
    kind: str = "single"  # single | compare
    document_id: str
    document_id_b: str | None = None
    session_id: str | None = None
    format: str = "markdown"  # markdown | html
    comparison: dict[str, Any] | None = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _usage_from_dict(d: dict[str, Any]) -> Usage:
    return Usage(
        prompt_tokens=int(d.get("prompt_tokens", 0) or 0),
        cached_tokens=int(d.get("cached_tokens", 0) or 0),
        completion_tokens=int(d.get("completion_tokens", 0) or 0),
    )


def _client_for_request(request: Request) -> Any:
    """Use per-request provider/API key from headers, else the server env client.

    Headers (sent by the frontend's model settings):
      X-API-Key, X-LLM-Provider (openai|google|anthropic),
      X-LLM-Model, X-LLM-Base-URL
    Keys are never persisted on the server.
    """
    key = (request.headers.get("X-API-Key") or "").strip()
    if not key:
        return llm.get_client()

    provider = (request.headers.get("X-LLM-Provider") or "openai").strip().lower()
    if provider not in config.PROVIDERS:
        raise HTTPException(400, "مزوّد غير مدعوم. المزوّدات المتاحة: openai, google, anthropic")
    preset = config.PROVIDERS[provider]
    custom_base = (request.headers.get("X-LLM-Base-URL") or "").strip()
    base_url = custom_base or preset["base_url"]
    model = (request.headers.get("X-LLM-Model") or "").strip() or preset["default_model"]
    vision_model = (request.headers.get("X-LLM-Vision-Model") or "").strip()
    settings = config.Settings(
        provider=provider,
        openai_api_key=key,
        openai_base_url=base_url,
        model_name=model,
        vision_model_name=vision_model,
        vision_base_url="",
    )
    return llm_client.LLMClient(settings)


def _require_ready(doc: dict[str, Any] | None) -> dict[str, Any]:
    if doc is None:
        raise HTTPException(404, "المستند غير موجود.")
    if doc["status"] == "error":
        raise HTTPException(409, f"فشلت معالجة الملف: {doc.get('error') or 'خطأ غير معروف'}")
    if doc["status"] != "ready":
        raise HTTPException(409, "لا يزال المستند قيد المعالجة.")
    return doc


def _document_payload(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": doc["id"],
        "filename": doc["original_filename"],
        "sha256": doc["sha256"],
        "size_bytes": doc["size_bytes"],
        "page_count": doc["page_count"],
        "processed_pages": doc["processed_pages"],
        "word_count": doc["word_count"],
        "has_text": bool(doc["has_text"]),
        "status": doc["status"],
        "error": doc["error"],
        "created_at": doc["created_at"],
    }


def _process_job(doc_id: str, file_path: str) -> None:
    def cb(done: int, total: int) -> None:
        db.update_document(doc_id, processed_pages=done)

    try:
        pdf_engine.process_document(doc_id, file_path, cb)
    except pdf_engine.PDFEncryptedError as exc:
        db.update_document(doc_id, status="error", error=str(exc))
    except Exception as exc:  # noqa: BLE001
        db.update_document(doc_id, status="error", error=str(exc))


def _render_data_url(doc: dict[str, Any], page_number: int) -> str:
    handle = pdf_engine.open_pdf(doc["file_path"])
    try:
        path = pdf_engine.render_page_image(handle, page_number, doc["id"])
    finally:
        handle.close()
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _collect_vision_images(doc: dict[str, Any], page_range: list[int] | None,
                           vision: bool, max_images: int = 12) -> list[dict[str, Any]]:
    """Attach rendered page images when vision mode is requested for a scanned
    document (or an explicit page range)."""
    if not vision:
        return []
    if not page_range and doc["has_text"]:
        return []
    pages = db.get_pages(doc["id"])
    target: list[int] = []
    if page_range:
        target = [p for p in page_range if 1 <= p <= doc["page_count"]]
    else:
        target = [p["page_number"] for p in pages if not (p["raw_text"] or "").strip()]
    images: list[dict[str, Any]] = []
    for pn in target[:max_images]:
        try:
            images.append({"type": "image_url", "image_url": {"url": _render_data_url(doc, pn)}})
        except Exception:  # noqa: BLE001
            continue
    return images


# ---------------------------------------------------------------------------
# Lifecycle
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health(request: Request) -> dict[str, Any]:
    client = _client_for_request(request)
    by_header = bool((request.headers.get("X-API-Key") or "").strip())
    return {
        "status": "ok",
        "version": "1.0.0",
        "provider": getattr(client, "provider", config.settings.provider),
        "key_source": "request" if by_header else "env",
        "model": client.model,
        "vision_model": client.vision_model,
        "llm_available": client.available,
        "base_url": config.settings.openai_base_url if not by_header else getattr(client.settings, "openai_base_url", ""),
        "vision_base_url": config.settings.vision_base_url or config.settings.openai_base_url,
        "providers": config.PROVIDERS,
    }


# ---------------------------------------------------------------------------
# Upload + documents
# ---------------------------------------------------------------------------
@app.post("/api/documents/upload")
async def upload_document(file: UploadFile = File(...)) -> dict[str, Any]:
    original = sanitize_filename(file.filename or "document.pdf")
    filename = original
    ext = Path(filename).suffix.lower()
    if ext not in config.ALLOWED_EXTENSIONS:
        raise HTTPException(400, "يُسمح فقط بملفات PDF.")

    data = await file.read()
    if not data:
        raise HTTPException(400, "الملف فارغ.")
    if len(data) > config.settings.max_upload_bytes:
        raise HTTPException(413, f"حجم الملف يتجاوز الحد المسموح ({config.settings.max_upload_mb} ميجابايت).")

    sha = sha256_bytes(data)
    existing = db.get_document_by_sha(sha)
    if existing:
        if existing["status"] == "error":
            # A previously failed upload must not block a fresh attempt.
            db.delete_document(existing["id"])
            Path(existing["file_path"]).unlink(missing_ok=True)
            shutil.rmtree(config.IMAGE_DIR / existing["id"], ignore_errors=True)
        else:
            return {
                "duplicate": True,
                "message": "هذا الملف مرفوع مسبقاً (تطابق بصمة SHA-256).",
                "document": _document_payload(existing),
            }

    doc_id = uuid4().hex
    stored_name = f"{doc_id}.pdf"
    config.ensure_dirs()
    dest = config.UPLOAD_DIR / stored_name
    dest.write_bytes(data)

    # validate openability immediately for a clear encrypted-file error
    try:
        handle = pdf_engine.open_pdf(dest)
        handle.close()
    except pdf_engine.PDFEncryptedError as exc:
        dest.unlink(missing_ok=True)
        raise HTTPException(400, str(exc))
    except pdf_engine.PDFProcessingError as exc:
        dest.unlink(missing_ok=True)
        raise HTTPException(400, str(exc))

    db.insert_document(doc_id, stored_name, original, sha, str(dest), len(data))
    if config.settings.sync_processing:
        await run_in_threadpool(_process_job, doc_id, str(dest))
    else:
        _executor.submit(_process_job, doc_id, str(dest))
    return {"duplicate": False, "document": _document_payload(db.get_document(doc_id))}


@app.get("/api/documents")
def list_documents() -> list[dict[str, Any]]:
    return [_document_payload(d) for d in db.list_documents()]


@app.get("/api/documents/{doc_id}")
def get_document(doc_id: str) -> dict[str, Any]:
    doc = db.get_document(doc_id)
    if doc is None:
        raise HTTPException(404, "المستند غير موجود.")
    payload = _document_payload(doc)
    payload["pages"] = [
        {
            "page_number": p["page_number"],
            "word_count": p["word_count"],
            "has_images": bool(p["has_images"]),
            "has_ocr": bool(p["ocr_text"]),
            "text_length": len(p["raw_text"] or ""),
        }
        for p in db.get_pages(doc_id)
    ]
    return payload


@app.delete("/api/documents/{doc_id}")
def delete_document(doc_id: str) -> dict[str, Any]:
    doc = db.get_document(doc_id)
    if doc is None:
        raise HTTPException(404, "المستند غير موجود.")
    db.delete_document(doc_id)
    try:
        Path(doc["file_path"]).unlink(missing_ok=True)
    except OSError:  # noqa: BLE001
        pass
    img_dir = config.IMAGE_DIR / doc_id
    shutil.rmtree(img_dir, ignore_errors=True)
    return {"deleted": True}


@app.get("/api/documents/{doc_id}/page/{page_number}/text")
def get_page_text(doc_id: str, page_number: int) -> dict[str, Any]:
    _require_ready(db.get_document(doc_id))
    page = db.get_page(doc_id, page_number)
    if page is None:
        raise HTTPException(404, "الصفحة غير موجودة.")
    return {
        "page_number": page["page_number"],
        "text": page["raw_text"],
        "ocr_text": page["ocr_text"],
        "tables": json.loads(page["tables_json"] or "[]"),
        "word_count": page["word_count"],
    }


@app.get("/api/documents/{doc_id}/page/{page_number}/image")
def get_page_image(doc_id: str, page_number: int, dpi: int = 0) -> FileResponse:
    doc = _require_ready(db.get_document(doc_id))
    if page_number < 1 or page_number > doc["page_count"]:
        raise HTTPException(404, "الصفحة غير موجودة.")
    handle = pdf_engine.open_pdf(doc["file_path"])
    try:
        path = pdf_engine.render_page_image(handle, page_number, doc_id, dpi or None)
    finally:
        handle.close()
    return FileResponse(path, media_type="image/png")


@app.post("/api/documents/{doc_id}/page/{page_number}/render")
def render_page(doc_id: str, page_number: int) -> dict[str, Any]:
    doc = _require_ready(db.get_document(doc_id))
    handle = pdf_engine.open_pdf(doc["file_path"])
    try:
        path = pdf_engine.render_page_image(
            handle, page_number, doc_id, config.settings.page_render_dpi
        )
    finally:
        handle.close()
    return {"page_number": page_number, "image_url": f"/api/documents/{doc_id}/page/{page_number}/image"}


@app.post("/api/documents/{doc_id}/ocr")
def ocr_pages(request: Request, doc_id: str, payload: OcrRequest | None = None) -> dict[str, Any]:
    doc = _require_ready(db.get_document(doc_id))
    client = _client_for_request(request)
    if not client.available:
        raise HTTPException(503, "لم يتم إعداد OPENAI_API_KEY — تعذّر تفعيل وضع تحليل الصور.")

    payload = payload or OcrRequest()
    pages = db.get_pages(doc_id)
    if payload.page_range:
        pages = [p for p in pages if p["page_number"] in set(payload.page_range)]
    if len(pages) > 30:
        raise HTTPException(400, "حدّد نطاق صفحات بحد أقصى 30 صفحة لكل عملية OCR.")

    # Cache rendered PNGs for the requested pages before calling the vision model.
    pdf_engine.render_scanned_pages(doc_id, [p["page_number"] for p in pages], force=True)

    usage_total = Usage()
    results: list[dict[str, Any]] = []
    for p in pages:
        data_url = _render_data_url(doc, p["page_number"])
        messages = [{
            "role": "user",
            "content": [
                {"type": "text", "text": "استخرج النص الكامل من هذه الصفحة حرفياً كما يظهر، "
                 "بما فيه الجداول والأرقام. أعد النص فقط دون أي تعليق."},
                {"type": "image_url", "image_url": {"url": data_url}},
            ],
        }]
        result = client.complete(messages, temperature=0.0, max_tokens=4000, vision=True)
        ocr_text = result.content.strip()
        usage_total.prompt_tokens += result.usage.prompt_tokens
        usage_total.cached_tokens += result.usage.cached_tokens
        usage_total.completion_tokens += result.usage.completion_tokens
        db.update_page(p["id"], ocr_text=ocr_text)
        # surface OCR text as the page text when the page had none
        if not (p["raw_text"] or "").strip():
            db.update_page(p["id"], raw_text=ocr_text, word_count=len(ocr_text.split()))
        results.append({"page_number": p["page_number"], "text": ocr_text})

    db.update_document(doc_id, has_text=1)
    return {
        "pages": results,
        "usage": usage_total.to_dict(),
        "cost_usd": client.cost_usd(usage_total),
    }


# ---------------------------------------------------------------------------
# Analysis (summary + entities)
# ---------------------------------------------------------------------------
def _normalize_entities(raw: Any) -> dict[str, list[str]]:
    source = raw if isinstance(raw, dict) else {}
    out: dict[str, list[str]] = {}
    for key in ("names", "organizations", "amounts", "dates", "clauses"):
        values = source.get(key) or []
        if isinstance(values, str):
            values = [values]
        if not isinstance(values, list):
            values = [values]
        out[key] = [str(v).strip() for v in values if str(v).strip()]
    return out


@app.get("/api/documents/{doc_id}/analysis")
def get_analysis(doc_id: str) -> dict[str, Any]:
    """Return the previously saved analysis for a document, if any."""
    _require_ready(db.get_document(doc_id))
    summary_row = db.get_analysis(doc_id, "summary")
    entities_row = db.get_analysis(doc_id, "entities")
    if not summary_row and not entities_row:
        raise HTTPException(404, "لم يتم تحليل المستند بعد.")
    summary = ""
    if summary_row:
        decoded = json.loads(summary_row["content_json"])
        summary = decoded if isinstance(decoded, str) else str(decoded)
    entities = _normalize_entities(
        json.loads(entities_row["content_json"]) if entities_row else None
    )
    rows = [r for r in (summary_row, entities_row) if r is not None]
    prompt_tokens = sum(int(r["prompt_tokens"] or 0) for r in rows)
    cached_tokens = sum(int(r["cached_tokens"] or 0) for r in rows)
    completion_tokens = sum(int(r["completion_tokens"] or 0) for r in rows)
    return {
        "summary": summary,
        "entities": entities,
        "truncated": False,
        "saved": True,
        "usage": {
            "prompt_tokens": prompt_tokens,
            "cached_tokens": cached_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        },
        "cost_usd": round(sum(float(r["cost_usd"] or 0.0) for r in rows), 6),
    }


@app.post("/api/documents/{doc_id}/analyze")
def analyze_document(request: Request, doc_id: str, payload: AnalyzeRequest | None = None) -> dict[str, Any]:
    doc = _require_ready(db.get_document(doc_id))
    client = _client_for_request(request)
    if not client.available:
        raise HTTPException(503, "لم يتم إعداد OPENAI_API_KEY — أضِف المفتاح في .env ثم أعد التشغيل.")

    payload = payload or AnalyzeRequest()
    context, truncated = pdf_engine.fit_document_context(
        doc_id, config.settings.max_doc_tokens, payload.page_range
    )
    base = llm.build_messages(llm.SYSTEM_TEMPLATE, context)
    images = _collect_vision_images(doc, payload.page_range, payload.vision)

    def instruction(text: str) -> dict[str, Any]:
        if not images:
            return {"role": "user", "content": text}
        return {"role": "user", "content": [{"type": "text", "text": text}, *images]}

    try:
        summary_res = client.complete(base + [instruction(SUMMARY_INSTRUCTION)], temperature=0.2, vision=bool(images))
        entities_res = client.complete(base + [instruction(ENTITIES_INSTRUCTION)], temperature=0.0, vision=bool(images))
    except LLMError as exc:
        raise HTTPException(502, str(exc)) from exc
    entities = _normalize_entities(extract_json_object(entities_res.content))

    combined = Usage(
        prompt_tokens=summary_res.usage.prompt_tokens + entities_res.usage.prompt_tokens,
        cached_tokens=summary_res.usage.cached_tokens + entities_res.usage.cached_tokens,
        completion_tokens=summary_res.usage.completion_tokens + entities_res.usage.completion_tokens,
    )

    db.upsert_analysis(doc_id, "summary", summary_res.content,
                       summary_res.usage.prompt_tokens, summary_res.usage.cached_tokens,
                       summary_res.usage.completion_tokens, client.cost_usd(summary_res.usage))
    db.upsert_analysis(doc_id, "entities", entities,
                       entities_res.usage.prompt_tokens, entities_res.usage.cached_tokens,
                       entities_res.usage.completion_tokens, client.cost_usd(entities_res.usage))

    return {
        "summary": summary_res.content,
        "entities": entities,
        "truncated": truncated,
        "usage": combined.to_dict(),
        "cost_usd": client.cost_usd(combined),
    }


@app.get("/api/documents/{doc_id}/entities/export")
def export_entities(doc_id: str, format: str = Query(default="json", pattern="^(json|csv)$")) -> Response:
    """Export the extracted entities of a document as JSON or CSV."""
    _require_ready(db.get_document(doc_id))
    row = db.get_analysis(doc_id, "entities")
    if row is None:
        raise HTTPException(409, "لم يتم استخراج الكيانات بعد — شغّل التحليل أولاً.")
    entities = json.loads(row["content_json"])
    if format == "json":
        return Response(
            content=json.dumps(entities, ensure_ascii=False, indent=2),
            media_type="application/json; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="entities_{doc_id[:8]}.json"'},
        )
    import csv
    import io

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["type", "value"])
    for key in ("names", "organizations", "amounts", "dates", "clauses"):
        values = entities.get(key) or []
        if isinstance(values, str):
            values = [values]
        for v in values:
            writer.writerow([key, str(v)])
    return Response(
        content="\ufeff" + buf.getvalue(),  # BOM for Excel-friendly Arabic CSV
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="entities_{doc_id[:8]}.csv"'},
    )


# ---------------------------------------------------------------------------
# Sessions + chat
# ---------------------------------------------------------------------------
@app.post("/api/sessions")
def create_session(payload: SessionCreate) -> dict[str, Any]:
    _require_ready(db.get_document(payload.document_id))
    if payload.document2_id:
        _require_ready(db.get_document(payload.document2_id))
    session_id = uuid4().hex
    db.create_session(session_id, payload.document_id, payload.mode, payload.document2_id, payload.title)
    return {"session_id": session_id}


@app.get("/api/sessions")
def list_sessions(document_id: str | None = None) -> list[dict[str, Any]]:
    out = []
    for s in db.list_sessions():
        if document_id and s["document_id"] != document_id:
            continue
        doc = db.get_document(s["document_id"])
        out.append({
            "id": s["id"],
            "mode": s["mode"],
            "title": s["title"],
            "document_id": s["document_id"],
            "document2_id": s["document2_id"],
            "document_name": doc["original_filename"] if doc else None,
            "created_at": s["created_at"],
        })
    return out


@app.get("/api/sessions/{session_id}")
def get_session(session_id: str) -> dict[str, Any]:
    session = db.get_session(session_id)
    if session is None:
        raise HTTPException(404, "الجلسة غير موجودة.")
    messages = db.get_messages(session_id)
    return {
        "id": session["id"],
        "mode": session["mode"],
        "document_id": session["document_id"],
        "document2_id": session["document2_id"],
        "messages": [
            {
                "id": m["id"],
                "role": m["role"],
                "content": m["content"],
                "citations": json.loads(m["citations_json"] or "[]"),
                "prompt_tokens": m["prompt_tokens"],
                "cached_tokens": m["cached_tokens"],
                "completion_tokens": m["completion_tokens"],
                "cost_usd": m["cost_usd"],
                "model": m["model"],
            }
            for m in messages
        ],
    }


def _build_chat_messages(session: dict[str, Any], user_content: str,
                         page_range: list[int] | None, vision: bool) -> list[dict[str, Any]]:
    doc = db.get_document(session["document_id"])
    context, _ = pdf_engine.fit_document_context(
        session["document_id"], config.settings.max_doc_tokens, page_range
    )
    history = db.get_messages(session["id"], limit=20)
    messages = llm.build_messages(llm.SYSTEM_TEMPLATE, context, history=history)
    images = _collect_vision_images(doc, page_range, vision)
    if images:
        messages.append({"role": "user", "content": [{"type": "text", "text": user_content}, *images]})
    else:
        messages.append({"role": "user", "content": user_content})
    return messages


@app.post("/api/sessions/{session_id}/messages")
def chat(request: Request, session_id: str, payload: ChatRequest, stream: bool = Query(default=True)) -> Any:
    session = db.get_session(session_id)
    if session is None:
        raise HTTPException(404, "الجلسة غير موجودة.")
    _require_ready(db.get_document(session["document_id"]))

    client = _client_for_request(request)
    if not client.available:
        raise HTTPException(503, "لم يتم إعداد OPENAI_API_KEY — أضِف المفتاح في .env ثم أعد التشغيل.")

    # Build the prompt from the stored history *before* inserting this turn,
    # otherwise the new user message is sent to the model twice.
    messages = _build_chat_messages(session, payload.content, payload.page_range, payload.vision)
    db.insert_message(session_id, "user", payload.content, [])

    use_vision = any(
        isinstance(m.get("content"), list)
        and any(isinstance(part, dict) and "image_url" in part for part in m["content"])
        for m in messages
    )
    reply_model = client.model_for(use_vision)

    if not stream:
        try:
            result = client.complete(messages, temperature=0.3, vision=use_vision)
        except LLMError as exc:
            raise HTTPException(502, str(exc)) from exc
        citations = parse_page_refs(result.content)
        cost = client.cost_usd(result.usage)
        mid = db.insert_message(
            session_id, "assistant", result.content, citations,
            result.usage.prompt_tokens, result.usage.cached_tokens,
            result.usage.completion_tokens, cost, reply_model,
        )
        return {
            "message_id": mid,
            "content": result.content,
            "citations": citations,
            "usage": result.usage.to_dict(),
            "cost_usd": cost,
        }

    # --- streaming (SSE) ---
    def sse_gen():
        full: list[str] = []
        try:
            for ev in client.stream(messages, vision=use_vision):
                if ev["type"] == "delta":
                    full.append(ev["text"])
                    yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
                elif ev["type"] == "done":
                    usage = _usage_from_dict(ev["usage"])
                    content = ev.get("content") or "".join(full)
                    citations = parse_page_refs(content)
                    cost = client.cost_usd(usage)
                    mid = db.insert_message(
                        session_id, "assistant", content, citations,
                        usage.prompt_tokens, usage.cached_tokens,
                        usage.completion_tokens, cost, reply_model,
                    )
                    yield "data: " + json.dumps({
                        "type": "done",
                        "message_id": mid,
                        "content": content,
                        "citations": citations,
                        "usage": usage.to_dict(),
                        "cost_usd": cost,
                    }, ensure_ascii=False) + "\n\n"
                    return
        except LLMError as exc:
            yield "data: " + json.dumps({"type": "error", "message": str(exc)}, ensure_ascii=False) + "\n\n"
        except Exception as exc:  # noqa: BLE001 - never drop the SSE stream silently
            yield "data: " + json.dumps(
                {"type": "error", "message": f"تعذّر إكمال الإجابة: {exc}"}, ensure_ascii=False
            ) + "\n\n"

    return StreamingResponse(
        iterate_in_threadpool(sse_gen()),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------
@app.post("/api/compare")
def compare_documents(request: Request, payload: CompareRequest) -> dict[str, Any]:
    doc_a = _require_ready(db.get_document(payload.document_id_a))
    doc_b = _require_ready(db.get_document(payload.document_id_b))

    # Table rows are compared structurally below, so drop them from the prose diff.
    text_a = pdf_engine.build_document_text(payload.document_id_a, exclude_tables=True)
    text_b = pdf_engine.build_document_text(payload.document_id_b, exclude_tables=True)

    def _tables(doc_id: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for p in db.get_pages(doc_id):
            try:
                out.extend(json.loads(p["tables_json"] or "[]"))
            except (ValueError, TypeError):
                continue
        return out

    comparison = comparator.compare_texts(text_a, text_b, _tables(payload.document_id_a), _tables(payload.document_id_b))

    semantic = ""
    usage: dict[str, Any] | None = None
    client = _client_for_request(request)
    if client.available and comparison["diffs"]:
        diff_lines = []
        for d in comparison["diffs"][:40]:
            diff_lines.append(
                f"- [{d['impact']}] {d['type']}: قبل={d['old_text'][:200]!r} بعد={d['new_text'][:200]!r}"
            )
        msgs = [
            {"role": "system", "content": llm.SYSTEM_TEMPLATE},
            {"role": "user", "content": COMPARE_INSTRUCTION + "\n\n" + "\n".join(diff_lines)},
        ]
        try:
            res = client.complete(msgs, temperature=0.3, max_tokens=1200)
            semantic = res.content
            usage = {**res.usage.to_dict(), "cost_usd": client.cost_usd(res.usage)}
            db.upsert_analysis(
                payload.document_id_a, "compare_semantic",
                {"document_id_b": payload.document_id_b, "summary": semantic},
                res.usage.prompt_tokens, res.usage.cached_tokens,
                res.usage.completion_tokens, client.cost_usd(res.usage),
            )
        except LLMError:
            semantic = ""

    return {
        "document_a": _document_payload(doc_a),
        "document_b": _document_payload(doc_b),
        "comparison": comparison,
        "semantic_summary": semantic,
        "usage": usage,
    }


# ---------------------------------------------------------------------------
# Cost / usage
# ---------------------------------------------------------------------------
@app.get("/api/cost/summary")
def cost_summary(request: Request) -> dict[str, Any]:
    client = _client_for_request(request)
    return {
        **db.usage_summary(),
        "model": client.model,
        "prices": {
            "input_per_1m": config.settings.price_input_per_1m,
            "cached_input_per_1m": config.settings.price_cached_input_per_1m,
            "output_per_1m": config.settings.price_output_per_1m,
        },
    }


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
@app.post("/api/reports/export")
def export_report(payload: ExportRequest) -> dict[str, Any]:
    if payload.format not in ("markdown", "html"):
        raise HTTPException(400, "صيغة غير مدعومة.")

    if payload.kind == "compare":
        doc_a = _require_ready(db.get_document(payload.document_id))
        if not payload.document_id_b:
            raise HTTPException(400, "مطلوب مستند ثانٍ للمقارنة.")
        doc_b = _require_ready(db.get_document(payload.document_id_b))
        comparison = payload.comparison or {"summary": {}, "diffs": []}
        md, html_doc = reports.build_compare_report(doc_a, doc_b, comparison)
        filename = f"comparison_report_{doc_a['id'][:8]}_{doc_b['id'][:8]}"
    else:
        doc = _require_ready(db.get_document(payload.document_id))
        summary_row = db.get_analysis(payload.document_id, "summary")
        entities_row = db.get_analysis(payload.document_id, "entities")
        summary_md = json.loads(summary_row["content_json"]) if summary_row else ""
        entities = json.loads(entities_row["content_json"]) if entities_row else {}
        messages = db.get_messages(payload.session_id) if payload.session_id else None
        md, html_doc = reports.build_single_report(doc, summary_md, entities, messages)
        filename = f"analysis_report_{doc['id'][:8]}"

    content = md if payload.format == "markdown" else html_doc
    ext = "md" if payload.format == "markdown" else "html"
    return {"format": payload.format, "filename": f"{filename}.{ext}", "content": content}


# ---------------------------------------------------------------------------
# Static UI
# ---------------------------------------------------------------------------
@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(config.STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=str(config.STATIC_DIR)), name="static")
