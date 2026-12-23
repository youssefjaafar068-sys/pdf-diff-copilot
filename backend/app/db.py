"""SQLite persistence: schema creation and data access helpers.

Every accessor opens a short-lived connection (SQLite is cheap) so the module
is safe to use from FastAPI's thread pool and from tests. Paths are read from
``app.config`` at call time to allow test monkeypatching.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any, Iterable

from . import config


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_conn() -> sqlite3.Connection:
    config.ensure_dirs()
    conn = sqlite3.connect(str(config.DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id                TEXT PRIMARY KEY,
    filename          TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    sha256            TEXT NOT NULL,
    file_path         TEXT NOT NULL,
    size_bytes        INTEGER DEFAULT 0,
    page_count        INTEGER DEFAULT 0,
    processed_pages   INTEGER DEFAULT 0,
    word_count        INTEGER DEFAULT 0,
    has_text          INTEGER DEFAULT 1,
    status            TEXT NOT NULL DEFAULT 'processing',
    error             TEXT,
    created_at        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_documents_sha256 ON documents(sha256);

CREATE TABLE IF NOT EXISTS pages (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id   TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    page_number   INTEGER NOT NULL,
    raw_text      TEXT DEFAULT '',
    word_count    INTEGER DEFAULT 0,
    tables_json   TEXT DEFAULT '[]',
    has_images    INTEGER DEFAULT 0,
    image_path    TEXT,
    ocr_text      TEXT,
    created_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_pages_doc ON pages(document_id, page_number);

CREATE TABLE IF NOT EXISTS sessions (
    id           TEXT PRIMARY KEY,
    document_id  TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    document2_id TEXT REFERENCES documents(id) ON DELETE CASCADE,
    mode         TEXT NOT NULL DEFAULT 'single',
    title        TEXT DEFAULT '',
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id        TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    role              TEXT NOT NULL,
    content           TEXT NOT NULL,
    citations_json    TEXT DEFAULT '[]',
    prompt_tokens     INTEGER DEFAULT 0,
    cached_tokens     INTEGER DEFAULT 0,
    completion_tokens INTEGER DEFAULT 0,
    cost_usd          REAL DEFAULT 0.0,
    model             TEXT DEFAULT '',
    created_at        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id);

CREATE TABLE IF NOT EXISTS analyses (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id       TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    kind              TEXT NOT NULL,
    content_json      TEXT NOT NULL,
    prompt_tokens     INTEGER DEFAULT 0,
    cached_tokens     INTEGER DEFAULT 0,
    completion_tokens INTEGER DEFAULT 0,
    cost_usd          REAL DEFAULT 0.0,
    created_at        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_analyses_doc ON analyses(document_id, kind);
"""


def init_db() -> None:
    config.ensure_dirs()
    conn = get_conn()
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------- documents
def insert_document(doc_id: str, filename: str, original_filename: str, sha256: str,
                    file_path: str, size_bytes: int, status: str = "processing") -> None:
    conn = get_conn()
    try:
        conn.execute(
            """INSERT INTO documents
               (id, filename, original_filename, sha256, file_path, size_bytes, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (doc_id, filename, original_filename, sha256, file_path, size_bytes, status, utcnow()),
        )
        conn.commit()
    finally:
        conn.close()


def get_document(doc_id: str) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_document_by_sha(sha256: str) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM documents WHERE sha256 = ? ORDER BY created_at DESC LIMIT 1", (sha256,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def list_documents() -> list[dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM documents ORDER BY created_at DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def update_document(doc_id: str, **fields: Any) -> None:
    if not fields:
        return
    cols = ", ".join(f"{k} = ?" for k in fields)
    conn = get_conn()
    try:
        conn.execute(f"UPDATE documents SET {cols} WHERE id = ?", (*fields.values(), doc_id))
        conn.commit()
    finally:
        conn.close()


def delete_document(doc_id: str) -> None:
    conn = get_conn()
    try:
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        conn.commit()
    finally:
        conn.close()


# -------------------------------------------------------------------- pages
def insert_page(document_id: str, page_number: int, raw_text: str, word_count: int,
                tables_json: str, has_images: bool, ocr_text: str | None = None) -> None:
    conn = get_conn()
    try:
        cur = conn.execute(
            """INSERT INTO pages
               (document_id, page_number, raw_text, word_count, tables_json, has_images, ocr_text, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (document_id, page_number, raw_text, word_count, tables_json, int(has_images), ocr_text, utcnow()),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def get_pages(document_id: str) -> list[dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM pages WHERE document_id = ? ORDER BY page_number", (document_id,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_page(document_id: str, page_number: int) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT * FROM pages WHERE document_id = ? AND page_number = ?",
            (document_id, page_number),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def update_page(page_id: int, **fields: Any) -> None:
    if not fields:
        return
    cols = ", ".join(f"{k} = ?" for k in fields)
    conn = get_conn()
    try:
        conn.execute(f"UPDATE pages SET {cols} WHERE id = ?", (*fields.values(), page_id))
        conn.commit()
    finally:
        conn.close()


# ----------------------------------------------------------------- sessions
def create_session(session_id: str, document_id: str, mode: str = "single",
                   document2_id: str | None = None, title: str = "") -> None:
    conn = get_conn()
    try:
        conn.execute(
            """INSERT INTO sessions (id, document_id, document2_id, mode, title, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (session_id, document_id, document2_id, mode, title, utcnow()),
        )
        conn.commit()
    finally:
        conn.close()


def get_session(session_id: str) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def list_sessions() -> list[dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM sessions ORDER BY created_at DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ----------------------------------------------------------------- messages
def insert_message(session_id: str, role: str, content: str, citations: Iterable[int] = (),
                   prompt_tokens: int = 0, cached_tokens: int = 0,
                   completion_tokens: int = 0, cost_usd: float = 0.0, model: str = "") -> int:
    import json as _json
    conn = get_conn()
    try:
        cur = conn.execute(
            """INSERT INTO messages
               (session_id, role, content, citations_json, prompt_tokens, cached_tokens,
                completion_tokens, cost_usd, model, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (session_id, role, content, _json.dumps(list(citations), ensure_ascii=False),
             prompt_tokens, cached_tokens, completion_tokens, cost_usd, model, utcnow()),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def get_messages(session_id: str, limit: int = 100) -> list[dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
        return [dict(r) for r in reversed(rows)]
    finally:
        conn.close()


# ----------------------------------------------------------------- analyses
def upsert_analysis(document_id: str, kind: str, content: Any, prompt_tokens: int = 0,
                    cached_tokens: int = 0, completion_tokens: int = 0,
                    cost_usd: float = 0.0) -> None:
    import json as _json
    conn = get_conn()
    try:
        conn.execute("DELETE FROM analyses WHERE document_id = ? AND kind = ?", (document_id, kind))
        conn.execute(
            """INSERT INTO analyses
               (document_id, kind, content_json, prompt_tokens, cached_tokens, completion_tokens, cost_usd, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (document_id, kind, _json.dumps(content, ensure_ascii=False),
             prompt_tokens, cached_tokens, completion_tokens, cost_usd, utcnow()),
        )
        conn.commit()
    finally:
        conn.close()


def get_analysis(document_id: str, kind: str) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT * FROM analyses WHERE document_id = ? AND kind = ? ORDER BY id DESC LIMIT 1",
            (document_id, kind),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def usage_summary() -> dict[str, Any]:
    conn = get_conn()
    try:
        m = conn.execute(
            "SELECT COALESCE(SUM(prompt_tokens),0) p, COALESCE(SUM(cached_tokens),0) c, "
            "COALESCE(SUM(completion_tokens),0) o, COALESCE(SUM(cost_usd),0) cost "
            "FROM messages"
        ).fetchone()
        a = conn.execute(
            "SELECT COALESCE(SUM(prompt_tokens),0) p, COALESCE(SUM(cached_tokens),0) c, "
            "COALESCE(SUM(completion_tokens),0) o, COALESCE(SUM(cost_usd),0) cost "
            "FROM analyses"
        ).fetchone()
        return {
            "prompt_tokens": (m["p"] or 0) + (a["p"] or 0),
            "cached_tokens": (m["c"] or 0) + (a["c"] or 0),
            "completion_tokens": (m["o"] or 0) + (a["o"] or 0),
            "cost_usd": round((m["cost"] or 0.0) + (a["cost"] or 0.0), 6),
        }
    finally:
        conn.close()
