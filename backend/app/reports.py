"""Report generation: Markdown and print-ready HTML for client delivery."""
from __future__ import annotations

import html
import json
import re
from datetime import datetime
from typing import Any

from . import __version__


# ---------------------------------------------------------------------------
# Minimal Markdown -> HTML (safe: input is HTML-escaped first)
# ---------------------------------------------------------------------------
def _escape(text: str) -> str:
    return html.escape(text, quote=False)


def _inline_md(line: str) -> str:
    """Apply inline emphasis (input is already HTML-escaped)."""
    line = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", line)
    line = re.sub(r"`(.+?)`", r"<code>\1</code>", line)
    line = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", line)
    return line


_TABLE_SEP_RE = re.compile(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?$")


def markdown_to_html(md: str) -> str:
    """Convert a small, well-understood Markdown subset to safe HTML."""
    lines = _escape(md or "").splitlines()
    out: list[str] = []
    in_list: str | None = None
    in_code = False
    code_buf: list[str] = []
    para: list[str] = []
    table_rows: list[list[str]] = []

    def flush_para() -> None:
        nonlocal para
        if para:
            out.append("<p>" + " ".join(para) + "</p>")
            para = []

    def close_list() -> None:
        nonlocal in_list
        if in_list:
            out.append(f"</{in_list}>")
            in_list = None

    def flush_table() -> None:
        nonlocal table_rows
        if not table_rows:
            return
        rows = table_rows
        table_rows = []
        head, body = rows[0], rows[1:]
        parts = ["<table>", "<tr>" + "".join(f"<th>{c}</th>" for c in head) + "</tr>"]
        for row in body:
            parts.append(
                "<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>"
            )
        parts.append("</table>")
        out.append("".join(parts))

    def is_table_line(stripped: str) -> bool:
        return len(stripped) >= 2 and stripped.startswith("|") and stripped.endswith("|")

    for line in lines:
        if line.strip().startswith("```"):
            flush_para()
            close_list()
            flush_table()
            if in_code:
                out.append("<pre><code>" + "<br>".join(code_buf) + "</code></pre>")
                code_buf = []
                in_code = False
            else:
                in_code = True
            continue
        if in_code:
            code_buf.append(line)
            continue

        stripped = line.strip()
        if not stripped:
            flush_para()
            close_list()
            flush_table()
            continue

        if stripped.startswith("#"):
            flush_para()
            close_list()
            flush_table()
            level = len(stripped) - len(stripped.lstrip("#"))
            out.append(f"<h{min(level, 4)}>{_inline_md(stripped.lstrip('#').strip())}</h{min(level, 4)}>")
            continue

        if is_table_line(stripped):
            flush_para()
            close_list()
            if _TABLE_SEP_RE.match(stripped):
                continue
            table_rows.append([_inline_md(c.strip()) for c in stripped.strip("|").split("|")])
            continue

        m = re.match(r"^([-*+]|\d+[.)])\s+(.*)$", stripped)
        if m:
            flush_para()
            close_list()
            flush_table()
            kind = "ul" if m.group(1) in ("-", "*", "+") else "ol"
            if in_list != kind:
                close_list()
                in_list = kind
                out.append(f"<{kind}>")
            out.append(f"<li>{_inline_md(m.group(2))}</li>")
            continue

        if stripped.startswith(">"):
            flush_para()
            close_list()
            flush_table()
            out.append(f"<blockquote>{_inline_md(stripped.lstrip('>').strip())}</blockquote>")
            continue

        flush_table()
        para.append(_inline_md(line))

    flush_para()
    close_list()
    flush_table()
    if in_code:
        out.append("<pre><code>" + "<br>".join(code_buf) + "</code></pre>")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Shared HTML shell
# ---------------------------------------------------------------------------
def _html_shell(title: str, body_html: str, rtl: bool = True) -> str:
    direction = "rtl" if rtl else "ltr"
    lang = "ar" if rtl else "en"
    return f"""<!DOCTYPE html>
<html lang="{lang}" dir="{direction}">
<head>
<meta charset="utf-8">
<title>{_escape(title)}</title>
<style>
  :root {{ --accent:#0f6b4f; --muted:#667; --border:#e5e7eb; }}
  * {{ box-sizing:border-box; }}
  body {{ font-family:'Segoe UI', Tahoma, system-ui, sans-serif; margin:0; color:#111827;
        background:#fff; line-height:1.7; }}
  .wrap {{ max-width:900px; margin:0 auto; padding:32px 24px; }}
  header {{ border-bottom:3px solid var(--accent); padding-bottom:12px; margin-bottom:24px; }}
  header h1 {{ margin:0 0 4px; font-size:1.6rem; }}
  header .meta {{ color:var(--muted); font-size:.85rem; }}
  h2 {{ color:var(--accent); margin-top:28px; border-bottom:1px solid var(--border); padding-bottom:6px; }}
  h3 {{ margin-top:20px; }}
  table {{ border-collapse:collapse; width:100%; margin:12px 0; }}
  th, td {{ border:1px solid var(--border); padding:8px 10px; text-align:start; vertical-align:top; }}
  th {{ background:#f3f4f6; }}
  blockquote {{ border-inline-start:4px solid var(--accent); margin:12px 0; padding:8px 16px;
        background:#f9fafb; color:#374151; }}
  code {{ background:#f3f4f6; padding:1px 5px; border-radius:4px; }}
  pre {{ background:#0f172a; color:#e2e8f0; padding:14px; border-radius:8px; overflow:auto; }}
  .badge {{ display:inline-block; padding:2px 10px; border-radius:999px; font-size:.8rem; font-weight:600; }}
  .high {{ background:#fdecea; color:#b3261e; }}
  .medium {{ background:#fff4e5; color:#b26a00; }}
  .low {{ background:#e8f5e9; color:#1e7a34; }}
  .added {{ background:#e8f5e9; }}
  .removed {{ background:#fdecea; text-decoration:line-through; }}
  .quote {{ font-style:italic; color:#334155; }}
  .diff {{ border:1px solid var(--border); border-radius:8px; padding:12px; margin:10px 0; }}
  @media print {{ .wrap {{ max-width:none; padding:0; }} }}
</style>
</head>
<body><div class="wrap">{body_html}</div></body>
</html>"""


def _entities_tables(entities: dict[str, Any]) -> str:
    parts: list[str] = []
    labels = {
        "names": "الأسماء / الأشخاص",
        "organizations": "الجهات / المنظمات",
        "amounts": "المبالغ",
        "dates": "التواريخ",
        "clauses": "أرقام البنود",
    }
    for key, label in labels.items():
        values = entities.get(key) or []
        if isinstance(values, str):
            values = [values]
        if not values:
            continue
        parts.append(f"### {label}\n")
        parts.append("| # | القيمة |")
        parts.append("|---|---|")
        for i, v in enumerate(values, 1):
            parts.append(f"| {i} | {v} |")
        parts.append("")
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Single-document report
# ---------------------------------------------------------------------------
def build_single_report(document: dict[str, Any], summary_md: str,
                        entities: dict[str, Any] | None,
                        messages: list[dict[str, Any]] | None) -> tuple[str, str]:
    title = f"تقرير تحليل — {document['original_filename']}"
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    md_lines = [
        f"# {title}",
        "",
        f"- اسم الملف: `{document['original_filename']}`",
        f"- عدد الصفحات: {document['page_count']}",
        f"- عدد الكلمات: {document['word_count']}",
        f"- بصمة SHA-256: `{document['sha256'][:16]}…`",
        f"- تاريخ التقرير: {now}",
        "",
        "## الملخص التنفيذي",
        "",
        summary_md or "_لا يوجد ملخص بعد — شغّل التحليل أولاً._",
        "",
    ]

    if entities:
        md_lines += ["## الكيانات المستخرجة", "", _entities_tables(entities)]

    if messages:
        md_lines += ["## سجل الأسئلة والأجوبة", ""]
        for m in messages:
            role = "السؤال" if m["role"] == "user" else "الإجابة"
            citations = json.loads(m.get("citations_json") or "[]")
            cite = f" (الصفحات: {', '.join(map(str, citations))})" if citations else ""
            md_lines.append(f"### {role}{cite}")
            md_lines.append("")
            md_lines.append(m["content"])
            md_lines.append("")

    markdown = "\n".join(md_lines).strip() + "\n"
    body = markdown_to_html(markdown)
    html_doc = _html_shell(title, body, rtl=True)
    return markdown, html_doc


# ---------------------------------------------------------------------------
# Comparison report
# ---------------------------------------------------------------------------
def build_compare_report(doc_a: dict[str, Any], doc_b: dict[str, Any],
                         comparison: dict[str, Any]) -> tuple[str, str]:
    title = "تقرير مقارنة المستندات"
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    s = comparison.get("summary", {})
    diffs = comparison.get("diffs", [])

    md_lines = [
        f"# {title}",
        "",
        f"- المستند (الأصل): `{doc_a['original_filename']}` — {doc_a['page_count']} صفحة",
        f"- المستند (المراجَع): `{doc_b['original_filename']}` — {doc_b['page_count']} صفحة",
        f"- تاريخ التقرير: {now}",
        "",
        "## ملخص المقارنة",
        "",
        f"- إجمالي التعديلات: {s.get('changes_total', 0)}",
        f"- تأثير مرتفع: {s.get('impact_high', 0)}",
        f"- تأثير متوسط: {s.get('impact_medium', 0)}",
        f"- تأثير منخفض: {s.get('impact_low', 0)}",
        f"- أقسام مضافة: {s.get('sections_added', 0)} / محذوفة: {s.get('sections_removed', 0)} / معدّلة: {s.get('sections_modified', 0)}",
        "",
    ]

    if diffs:
        md_lines.append("## تفاصيل الفروقات")
        md_lines.append("")
        impact_label = {"high": "مرتفع", "medium": "متوسط", "low": "منخفض"}
        for i, d in enumerate(diffs, 1):
            md_lines.append(f"### {i}. [{impact_label.get(d['impact'], d['impact'])}] {d['type']}")
            md_lines.append("")
            if d.get("section"):
                md_lines.append(f"**القسم:** {d['section']}")
                md_lines.append("")
            if d.get("old_text"):
                md_lines.append(f"**قبل:** {d['old_text']}")
                md_lines.append("")
            if d.get("new_text"):
                md_lines.append(f"**بعد:** {d['new_text']}")
                md_lines.append("")
            md_lines.append(f"**الأثر:** {d.get('reason', '')}")
            md_lines.append("")

    markdown = "\n".join(md_lines).strip() + "\n"

    # Build rich HTML with colour-coded side-by-side view
    body_parts = [
        f"<header><h1>{_escape(title)}</h1>"
        f"<div class='meta'>{_escape(doc_a['original_filename'])} ← مقابل → {_escape(doc_b['original_filename'])}"
        f" &nbsp;|&nbsp; {now}</div></header>",
        "<h2>ملخص المقارنة</h2>",
        "<table><tr><th>إجمالي التعديلات</th><th>مرتفع</th><th>متوسط</th><th>منخفض</th></tr>",
        f"<tr><td>{s.get('changes_total', 0)}</td><td>{s.get('impact_high', 0)}</td>"
        f"<td>{s.get('impact_medium', 0)}</td><td>{s.get('impact_low', 0)}</td></tr></table>",
        "<h2>تفاصيل الفروقات</h2>",
    ]
    impact_label = {"high": "مرتفع", "medium": "متوسط", "low": "منخفض"}
    for i, d in enumerate(diffs, 1):
        badge = impact_label.get(d["impact"], d["impact"])
        body_parts.append(
            f"<div class='diff'><strong>{i}.</strong> "
            f"<span class='badge {d['impact']}'>{badge}</span> "
            f"<span>({d['type']})</span>"
        )
        if d.get("section"):
            body_parts.append(f"<div><em>القسم:</em> {_escape(d['section'])}</div>")
        if d.get("old_text"):
            body_parts.append(f"<div class='removed'><strong>قبل:</strong> {_escape(d['old_text'])}</div>")
        if d.get("new_text"):
            body_parts.append(f"<div class='added'><strong>بعد:</strong> {_escape(d['new_text'])}</div>")
        body_parts.append(f"<div><strong>الأثر:</strong> {_escape(d.get('reason', ''))}</div></div>")

    html_doc = _html_shell(title, "\n".join(body_parts), rtl=True)
    return markdown, html_doc
