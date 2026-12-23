from __future__ import annotations

from app import comparator, reports


def test_split_sections_and_match():
    old = "مقدمة قبل البند الأول\nالمادة 1: المبلغ\nالقيمة 100,000 ريال.\nالمادة 2: المدة\nsنتان."
    new = "مقدمة قبل البند الأول\nالمادة 1: المبلغ\nالقيمة 150,000 ريال.\nالمادة 2: المدة\nsنتان.\nالمادة 3: السرية\nخمس سنوات."
    secs_old = comparator.split_sections(old)
    secs_new = comparator.split_sections(new)
    assert len(secs_old) >= 3
    matched = comparator.match_sections(secs_old, secs_new)
    assert any(s["status"] == "added" for s in matched)
    assert any(s["status"] == "modified" for s in matched)


def test_classify_impact():
    assert comparator.classify_impact("المبلغ 100,000 ريال", "المبلغ 150,000 ريال")[0] == "high"
    assert comparator.classify_impact("يبدأ في 2025-01-15", "يبدأ في 2025-03-01")[0] == "medium"
    assert comparator.classify_impact("", "يلتزم الطرف بغرامة 5,000 ريال")[0] == "high"
    assert comparator.classify_impact("صياغة بسيطة", "صياغة طفيفة")[0] == "low"


def test_compare_texts_strips_page_markers_and_detects_changes():
    old = "<<<PAGE 1 START>>>المادة 1: المبلغ\n100,000 ريال\n<<<PAGE 1 END>>>"
    new = "<<<PAGE 1 START>>>المادة 1: المبلغ\n150,000 ريال\n<<<PAGE 1 END>>>"
    res = comparator.compare_texts(old, new)
    assert res["summary"]["changes_total"] >= 1
    assert res["summary"]["impact_high"] >= 1
    assert all("<<<PAGE" not in d["old_text"] and "<<<PAGE" not in d["new_text"] for d in res["diffs"])


def test_diff_tables():
    a = [{"header": ["البند", "القيمة"], "rows": [["دفعة 1", "40,000"], ["دفعة 2", "30,000"]]}]
    b = [{"header": ["البند", "القيمة"], "rows": [["دفعة 1", "50,000"], ["دفعة 2", "30,000"]]}]
    diffs = comparator.diff_tables(a, b)
    assert len(diffs) == 1
    assert diffs[0]["impact"] == "high"
    assert "50,000" in diffs[0]["new_text"]


def test_reports_escape_xss_and_render():
    html = reports.markdown_to_html("# عنوان\n<script>alert(1)</script>\n- **عريض** `كود`")
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert "<strong>عريض</strong>" in html

    doc = {"original_filename": "عقد.pdf", "page_count": 2, "word_count": 100, "sha256": "a" * 64}
    md, html_doc = reports.build_single_report(doc, "ملخص [[1]]", {"names": ["أحمد"]}, [])
    assert "تقرير تحليل" in md and "أحمد" in md and "dir=\"rtl\"" in html_doc

    md2, html2 = reports.build_compare_report(doc, doc, {"summary": {"changes_total": 1}, "diffs": [
        {"type": "modified", "impact": "high", "old_text": "100", "new_text": "150", "reason": "مبلغ"}
    ]})
    assert "150" in md2 and "badge high" in html2
