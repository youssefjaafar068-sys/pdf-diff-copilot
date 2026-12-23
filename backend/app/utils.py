"""Shared utilities: hashing, sanitisation, token estimation, text helpers."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

_CHUNK_SIZE = 1024 * 1024


def sha256_file(path: str | Path) -> str:
    """Stream a file and return its hex SHA-256 digest."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            block = f.read(_CHUNK_SIZE)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sanitize_filename(name: str) -> str:
    """Neutralise path-traversal and dangerous characters in a filename."""
    # drop any directory component (Windows or POSIX separators)
    name = re.split(r"[\\/]", str(name))[-1]
    name = unicodedata.normalize("NFKD", name)
    # keep letters, digits, spaces, dot, dash, underscore (Unicode-aware)
    name = re.sub(r"[^\w.\- ]", "_", name, flags=re.UNICODE)
    name = name.strip(" .")
    name = re.sub(r"_+", "_", name)
    return name or "document"


def normalize_whitespace(text: str) -> str:
    """Normalise line endings and collapse runs of spaces (keep paragraphs)."""
    if not text:
        return ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def estimate_tokens(text: str) -> int:
    """Rough token estimate (~3.6 chars/token for mixed Arabic/English)."""
    if not text:
        return 0
    return max(1, int(len(text) / 3.6))


def truncate_middle(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    half = max_chars // 2
    return text[:half] + "\n…[truncated]…\n" + text[-half:]


_PAGE_REF_RE = re.compile(
    r"\[\[\s*(\d+)\s*\]\]"  # [[N]]
    r"|\[?(?:صفحة|ص|page|p\.?)\s*[:#]?\s*(\d+)\]?"  # صفحة N / page N
    r"|(\d+)\s*-\s*(?:صفحة|page)"  # N - صفحة (rare)
    , re.IGNORECASE,
)


def parse_page_refs(text: str) -> list[int]:
    """Extract ordered, unique page-number references from an answer."""
    seen: list[int] = []
    for m in _PAGE_REF_RE.finditer(text or ""):
        for group in m.groups():
            if group is not None:
                n = int(group)
                if n > 0 and n not in seen:
                    seen.append(n)
    return seen


def extract_json_object(text: str) -> dict[str, Any] | None:
    """Best-effort extraction of the first JSON object from an LLM reply."""
    if not text:
        return None
    # direct parse first
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    # find the outermost {...} block (balanced scan)
    start = text.find("{")
    if start == -1:
        return None
    depth = 0
    in_str = False
    escape = False
    for i in range(start, len(text)):
        c = text[i]
        if in_str:
            if escape:
                escape = False
            elif c == "\\":
                escape = True
            elif c == '"':
                in_str = False
            continue
        if c == '"':
            in_str = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                try:
                    obj = json.loads(text[start : i + 1])
                    if isinstance(obj, dict):
                        return obj
                except Exception:
                    pass
                break
    return None
