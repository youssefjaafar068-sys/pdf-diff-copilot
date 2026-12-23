"""Structural, textual, and semantic comparison of two PDF versions.

The deterministic (rule-based) engine produces:
- a section-level match between the two documents;
- sentence/paragraph-level diffs (added / removed / modified);
- an impact classification (high / medium / low) with a short Arabic reason.

The LLM "semantic summary" is added by the caller (``main.py``) so this module
stays fully testable without a model.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Any

from .utils import normalize_whitespace

# ---------------------------------------------------------------------------
# Section detection
# ---------------------------------------------------------------------------
_HEADING_RE = re.compile(
    r"^\s*(?:"
    r"البند|بند|المادة|مادة|الفصل|فصل|القسم|قسم|"
    r"المُلحق|الملحق|ملحق|"
    r"section|article|clause|appendix|part|"
    r"\d{1,3}[\.\)\-]\s*\d{0,3}[\.\)\-]?|"   # 1. / 1.2 / 1)
    r"\d{1,3}\s*[\)\-]"
    r")\s*[:\-]?\s*\S",
    re.IGNORECASE,
)


def _is_heading(line: str) -> bool:
    stripped = line.strip()
    if not stripped or len(stripped) > 120:
        return False
    return bool(_HEADING_RE.match(stripped))


def split_sections(text: str) -> list[dict[str, Any]]:
    """Split document text into a list of ``{title, body, index}`` sections.

    A "section" starts at a heading-like line and runs until the next one.
    Text before the first heading becomes a preamble section.
    """
    lines = (text or "").splitlines()
    sections: list[dict[str, Any]] = []
    current_title = ""
    current_body: list[str] = []
    preamble: list[str] = []

    for line in lines:
        if _is_heading(line):
            if current_body or current_title:
                sections.append({"title": current_title, "body": "\n".join(current_body).strip()})
            elif preamble:
                sections.append({"title": "", "body": "\n".join(preamble).strip()})
                preamble = []
            current_title = line.strip()
            current_body = []
        else:
            if current_title or current_body:
                current_body.append(line)
            else:
                preamble.append(line)

    if current_body or current_title:
        sections.append({"title": current_title, "body": "\n".join(current_body).strip()})
    elif preamble:
        sections.append({"title": "", "body": "\n".join(preamble).strip()})

    for i, s in enumerate(sections):
        s["index"] = i
    return sections


# ---------------------------------------------------------------------------
# Impact classification
# ---------------------------------------------------------------------------
_HIGH_RE = re.compile(
    r"(مبلغ|مبالغ|قيمة|المقابل|أجر|رسوم|غرامة|غرامات|تعويض|عقوبة|"
    r"فسخ|إنهاء|إلغاء|يلتزم|التزام|التزامات|مسؤولية|مسؤول|يضمن|ضمان|"
    r"فائدة|نسبة|حصة|أسهم|ملكية|سرية|سرّية|amount|price|fee|penalty|"
    r"terminat|liab|obligat|warrant|interest|confidential|ownership)",
    re.IGNORECASE,
)
_MED_RE = re.compile(
    r"(تاريخ|موعد|مدة|مدّة|أجل|تجديد|تعديل|إشعار|تنبيه|"
    r"date|deadline|duration|term|renewal|notice|amendment|schedule)",
    re.IGNORECASE,
)
_MONEY_RE = re.compile(
    r"(ريال|ريالات|دولار|يورو|جنيه|درهم|مبلغ|مبالغ|مئ[aأ][%ء]|"
    r"\b(?:SAR|USD|EUR|GBP|AED)\b|\$|€|£)",
    re.IGNORECASE,
)
_YEAR_RE = re.compile(r"\d{4}")


def classify_impact(old_text: str, new_text: str) -> tuple[str, str]:
    """Return (impact, reason) for a textual change."""
    old = old_text or ""
    new = new_text or ""

    added = new and not old
    removed = old and not new

    def score(t: str) -> int:
        s = 0
        if _HIGH_RE.search(t):
            s += 3
        if _MED_RE.search(t):
            s += 1
        return s

    s = score(old) + score(new)

    # numeric changes (amounts, percentages, dates) are always notable
    nums = re.findall(r"\d+(?:[.,]\d+)?", new) + re.findall(r"\d+(?:[.,]\d+)?", old)
    has_number_change = bool(nums) and old != new
    # currency mentions or large numbers (excluding 4-digit years) signal money
    non_year_nums = [n for n in nums if not _YEAR_RE.fullmatch(n)]
    has_money = bool(_MONEY_RE.search(old + " " + new)) or any(
        len(re.sub(r"[^\d]", "", n)) >= 5 for n in non_year_nums
    )

    if added:
        if s >= 3 or has_money:
            return "high", "إضافة نص جديد يتضمن التزامات أو مبالغ أو شروط جوهرية."
        if s >= 1 or has_number_change:
            return "medium", "إضافة بند جديد يتضمن مواعيد أو بيانات تحتاج مراجعة."
        return "low", "إضافة نص توضيحي غير جوهري."

    if removed:
        if s >= 3 or has_money:
            return "high", "حذف نص يتضمن التزامات أو مبالغ أو شروط جوهرية."
        if s >= 1:
            return "medium", "حذف بند يتضمن مواعيد أو تفاصيل قد تكون مؤثرة."
        return "low", "حذف نص توضيحي غير جوهري."

    if has_number_change and (s >= 3 or has_money):
        return "high", "تعديل قيمة أو مبلغ أو التزام جوهري — يجب التحقق منه بدقة."
    if has_number_change:
        return "medium", "تعديل رقم أو تاريخ أو نسبة بين النسختين."
    if s >= 1:
        return "medium", "تعديل في صياغة بند يحتوي على مواعيد أو شروط."
    return "low", "تعديل في الصياغة دون تغيير جوهري في المعنى."


# ---------------------------------------------------------------------------
# Diffing
# ---------------------------------------------------------------------------
def _sentences(text: str) -> list[str]:
    # split into sentence-ish units, keep them non-empty
    parts = re.split(r"(?<=[.!؟?])\s+|\n+", normalize_whitespace(text))
    return [p.strip() for p in parts if p.strip()]


@dataclass
class Diff:
    type: str  # added | removed | modified
    old_text: str
    new_text: str
    impact: str
    reason: str


def diff_texts(old_text: str, new_text: str) -> list[dict[str, Any]]:
    """Sentence-level diff via difflib.SequenceMatcher, with impact analysis."""
    import difflib

    old_sents = _sentences(old_text)
    new_sents = _sentences(new_text)
    matcher = difflib.SequenceMatcher(a=old_sents, b=new_sents, autojunk=False)
    diffs: list[dict[str, Any]] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        old_chunk = " ".join(old_sents[i1:i2]).strip()
        new_chunk = " ".join(new_sents[j1:j2]).strip()
        if tag == "delete":
            impact, reason = classify_impact(old_chunk, "")
            diffs.append(asdict(Diff("removed", old_chunk, "", impact, reason)))
        elif tag == "insert":
            impact, reason = classify_impact("", new_chunk)
            diffs.append(asdict(Diff("added", "", new_chunk, impact, reason)))
        else:  # replace
            impact, reason = classify_impact(old_chunk, new_chunk)
            diffs.append(asdict(Diff("modified", old_chunk, new_chunk, impact, reason)))
    return diffs


# ---------------------------------------------------------------------------
# Section matching
# ---------------------------------------------------------------------------
def _norm_title(title: str) -> str:
    t = re.sub(r"[\s:\.\-_]+", " ", title).strip().lower()
    t = re.sub(r"[ًٌٍَُِّْ]", "", t)  # strip Arabic diacritics
    return t


def match_sections(old_sections: list[dict[str, Any]], new_sections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Pair sections between the two versions and report their status."""
    import difflib

    old_titles = [_norm_title(s["title"]) for s in old_sections]
    new_titles = [_norm_title(s["title"]) for s in new_sections]

    # greedy pairing by title similarity
    result: list[dict[str, Any]] = []
    new_matched: set[int] = set()
    for oi, ot in enumerate(old_titles):
        best = None
        best_score = 0.0
        for ni, nt in enumerate(new_titles):
            if ni in new_matched:
                continue
            score = difflib.SequenceMatcher(a=ot, b=nt, autojunk=False).ratio()
            if ot and nt and ot == nt:
                score = 1.0
            if score > best_score:
                best_score, best = score, ni
        if best is not None and best_score >= 0.5:
            new_matched.add(best)
            old_s = old_sections[oi]
            new_s = new_sections[best]
            if old_s["body"].strip() == new_s["body"].strip():
                status = "same"
            else:
                status = "modified"
            result.append({
                "status": status,
                "old_title": old_s["title"],
                "new_title": new_s["title"],
                "old_body": old_s["body"],
                "new_body": new_s["body"],
                "diffs": diff_texts(old_s["body"], new_s["body"]) if status == "modified" else [],
            })
        else:
            result.append({
                "status": "removed",
                "old_title": old_sections[oi]["title"],
                "new_title": "",
                "old_body": old_sections[oi]["body"],
                "new_body": "",
                "diffs": diff_texts(old_sections[oi]["body"], ""),
            })

    for ni, new_s in enumerate(new_sections):
        if ni not in new_matched:
            result.append({
                "status": "added",
                "old_title": "",
                "new_title": new_s["title"],
                "old_body": "",
                "new_body": new_s["body"],
                "diffs": diff_texts("", new_s["body"]),
            })

    return result


# ---------------------------------------------------------------------------
# Top-level comparison
# ---------------------------------------------------------------------------
_PAGE_MARKER_RE = re.compile(r"<<<PAGE\s+\d+\s+(?:START|END)>>>")


def strip_page_markers(text: str) -> str:
    """Remove internal page-delimiter markers before linguistic diffing."""
    return _PAGE_MARKER_RE.sub("", text or "").strip()


def _flatten_tables(tables: list[dict[str, Any]] | None) -> list[str]:
    """Turn structured tables into comparable ``"header | cell"`` statements."""
    lines: list[str] = []
    for idx, table in enumerate(tables or [], 1):
        header = table.get("header") or []
        rows = table.get("rows") or []
        head = " | ".join(str(c).strip() for c in header if str(c).strip())
        for r in rows:
            cells = " | ".join(str(c).strip() for c in r if str(c).strip())
            if cells:
                lines.append(f"[جدول {idx}: {head}] {cells}")
    return lines


def diff_tables(tables_a: list[dict[str, Any]] | None,
                tables_b: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Row/structure-level diff of pdfplumber tables with impact classification."""
    import difflib

    flat_a = _flatten_tables(tables_a)
    flat_b = _flatten_tables(tables_b)
    matcher = difflib.SequenceMatcher(a=flat_a, b=flat_b, autojunk=False)
    out: list[dict[str, Any]] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        old_chunk = "\n".join(flat_a[i1:i2])
        new_chunk = "\n".join(flat_b[j1:j2])
        kind = {"delete": "removed", "insert": "added", "replace": "modified"}[tag]
        impact, reason = classify_impact(old_chunk, new_chunk)
        out.append({
            "type": kind,
            "old_text": old_chunk,
            "new_text": new_chunk,
            "impact": impact,
            "reason": reason,
            "section": "الجداول",
        })
    return out


def compare_texts(old_text: str, new_text: str,
                  tables_a: list[dict[str, Any]] | None = None,
                  tables_b: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Deterministic full comparison of two document texts (and optional tables)."""
    old_text = strip_page_markers(old_text)
    new_text = strip_page_markers(new_text)
    old_sections = split_sections(old_text)
    new_sections = split_sections(new_text)

    # fall back to a single pseudo-section when no headings detected
    if not old_sections:
        old_sections = [{"title": "", "body": normalize_whitespace(old_text), "index": 0}]
    if not new_sections:
        new_sections = [{"title": "", "body": normalize_whitespace(new_text), "index": 0}]

    matched = match_sections(old_sections, new_sections)

    all_diffs: list[dict[str, Any]] = []
    for sec in matched:
        for d in sec["diffs"]:
            all_diffs.append({**d, "section": sec["new_title"] or sec["old_title"]})

    table_diffs = diff_tables(tables_a, tables_b) if (tables_a is not None or tables_b is not None) else []
    all_diffs = all_diffs + table_diffs

    def count(impact: str) -> int:
        return sum(1 for d in all_diffs if d["impact"] == impact)

    return {
        "sections": matched,
        "diffs": all_diffs,
        "table_diffs": table_diffs,
        "summary": {
            "sections_total": len(matched),
            "sections_added": sum(1 for s in matched if s["status"] == "added"),
            "sections_removed": sum(1 for s in matched if s["status"] == "removed"),
            "sections_modified": sum(1 for s in matched if s["status"] == "modified"),
            "sections_same": sum(1 for s in matched if s["status"] == "same"),
            "changes_total": len(all_diffs),
            "table_changes": len(table_diffs),
            "impact_high": count("high"),
            "impact_medium": count("medium"),
            "impact_low": count("low"),
        },
    }
