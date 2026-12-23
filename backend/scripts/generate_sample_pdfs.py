"""Generate reproducible sample PDFs for manual demo and automated tests.

Produces, in ``data/samples`` by default:
  - ``contract_v1.pdf``      text + structured table (original version)
  - ``contract_v2.pdf``      revised version (amount/date/clause/table edits)
  - ``scanned_sample.pdf``   image-only page (no text layer)
  - ``encrypted_sample.pdf`` password-protected PDF (password: ``secret``)

Usage:
    python scripts/generate_sample_pdfs.py [output_dir]
"""
from __future__ import annotations

import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

try:
    import pymupdf as fitz
except ImportError:  # pragma: no cover
    import fitz

ROOT = Path(__file__).resolve().parent.parent
SCRIPT_DIR = Path(__file__).resolve().parent
FONT_CANDIDATES = [
    SCRIPT_DIR / "fonts" / "NotoSansArabic-Regular.ttf",
    Path("C:/Windows/Fonts/arial.ttf"),
    Path("C:/Windows/Fonts/tahoma.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf"),
    Path("/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf"),
    Path("/Library/Fonts/Arial.ttf"),
    Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
]

V1_TEXT = [
    ("المادة 1: موضوع العقد", "يلتزم المورد بتقديم خدمات الاستشار التقنية لمدة سنتين وفق الشروط الواردة في هذا العقد."),
    ("المادة 2: المبلغ الإجمالي", "يبلغ المقابل المالي الإجمالي 100,000 ريال سعودي يدفع على ثلاث دفعات."),
    ("المادة 3: تاريخ البدء", "يبدأ العمل في تاريخ 2025-01-15 ويُنتهي في 2027-01-14."),
    ("المادة 4: الالتزامات", "يلتزم الطرف الثاني بتسليم التقارير الشهرية خلال خمسة أيام عمل من نهاية كل شهر."),
]

V2_TEXT = [
    ("المادة 1: موضوع العقد", "يلتزم المورد بتقديم خدمات الاستشار التقنية لمدة سنتين وفق الشروط الواردة في هذا العقد."),
    ("المادة 2: المبلغ الإجمالي", "يبلغ المقابل المالي الإجمالي 150,000 ريال سعودي يدفع على أربع دفعات."),
    ("المادة 3: تاريخ البدء", "يبدأ العمل في تاريخ 2025-03-01 ويُنتهي في 2027-02-28."),
    ("المادة 4: الالتزامات", "يلتزم الطرف الثاني بتسليم التقارير الشهرية خلال خمسة أيام عمل، وتُفرض غرامة 5,000 ريال عند التأخير."),
    ("المادة 5: السرية", "يلتزم الطرفان بالحفاظ على سرية المعلومات التجارية لمدة خمس سنوات بعد انتهاء العقد."),
]

TABLE_V1 = [
    ["البند", "القيمة", "التاريخ"],
    ["الدفعة الأولى", "40,000 ريال", "2025-01-15"],
    ["الدفعة الثانية", "30,000 ريال", "2025-07-15"],
    ["الدفعة الثالثة", "30,000 ريال", "2026-01-15"],
]

TABLE_V2 = [
    ["البند", "القيمة", "التاريخ"],
    ["الدفعة الأولى", "50,000 ريال", "2025-03-01"],
    ["الدفعة الثانية", "40,000 ريال", "2025-09-01"],
    ["الدفعة الثالثة", "30,000 ريال", "2026-03-01"],
    ["الدفعة الرابعة", "30,000 ريال", "2026-09-01"],
]

ENGLISH_V1 = [
    ("1. Subject", "The supplier shall provide technical consulting services for two years under the terms of this contract."),
    ("2. Total Amount", "The total consideration is 100,000 SAR payable in three installments."),
    ("3. Start Date", "Work starts on 2025-01-15 and ends on 2027-01-14."),
    ("4. Obligations", "The second party shall deliver monthly reports within five business days."),
]
ENGLISH_V2 = [
    ("1. Subject", "The supplier shall provide technical consulting services for two years under the terms of this contract."),
    ("2. Total Amount", "The total consideration is 150,000 SAR payable in four installments."),
    ("3. Start Date", "Work starts on 2025-03-01 and ends on 2027-02-28."),
    ("4. Obligations", "The second party shall deliver monthly reports within five business days; a 5,000 SAR penalty applies for delay."),
    ("5. Confidentiality", "Both parties shall keep commercial information confidential for five years."),
]
TABLE_EN_V1 = [
    ["Item", "Amount", "Date"],
    ["Installment 1", "40,000 SAR", "2025-01-15"],
    ["Installment 2", "30,000 SAR", "2025-07-15"],
    ["Installment 3", "30,000 SAR", "2026-01-15"],
]
TABLE_EN_V2 = [
    ["Item", "Amount", "Date"],
    ["Installment 1", "50,000 SAR", "2025-03-01"],
    ["Installment 2", "40,000 SAR", "2025-09-01"],
    ["Installment 3", "30,000 SAR", "2026-03-01"],
    ["Installment 4", "30,000 SAR", "2026-09-01"],
]


def _register_font() -> str:
    for candidate in FONT_CANDIDATES:
        if candidate.exists():
            try:
                pdfmetrics.registerFont(TTFont("SampleUnicode", str(candidate)))
                return "SampleUnicode"
            except Exception:  # pragma: no cover
                continue
    return "Helvetica"


def _build_contract(path: Path, clauses: list[tuple[str, str]], table: list[list[str]], font: str) -> None:
    doc = SimpleDocTemplate(str(path), pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm)
    is_unicode = font != "Helvetica"
    body = ParagraphStyle("body", fontName=font, fontSize=10.5, leading=17, spaceAfter=9)
    heading = ParagraphStyle("heading", fontName=font, fontSize=13, leading=18,
                             spaceBefore=8, spaceAfter=6, textColor=colors.HexColor("#0f6b4f"))
    story = [Paragraph("عقد خدمات استشارية" if is_unicode else "Consulting Services Agreement", heading),
             Spacer(1, 4 * mm)]
    for title, text in clauses:
        story.append(Paragraph(title, heading))
        story.append(Paragraph(text, body))
    story.append(Spacer(1, 5 * mm))
    t = Table(table, hAlign="RIGHT" if is_unicode else "LEFT", colWidths=[52 * mm, 48 * mm, 40 * mm])
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), font),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8f0ec")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#9ca3af")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(t)
    doc.build(story)


def _build_scanned(path: Path) -> None:
    """Create a PDF whose single page contains only an image (no text layer)."""
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(img)
    font = None
    for candidate in FONT_CANDIDATES:
        if candidate.exists():
            try:
                font = ImageFont.truetype(str(candidate), 42)
                break
            except Exception:  # pragma: no cover
                continue
    if font is None:
        font = ImageFont.load_default()
    lines = ["SCANNED DOCUMENT - IMAGE ONLY", "", "Invoice number: INV-2025-0091", "Total due: 12,500 SAR", "Date: 2025-04-01"]
    y = 160
    for line in lines:
        draw.text((120, y), line, fill="black", font=font)
        y += 80
    jpg = path.with_suffix(".jpg")
    img.save(jpg, "JPEG", quality=85)
    try:
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        page.insert_image(page.rect, filename=str(jpg))
        doc.save(str(path), deflate=True)
        doc.close()
    finally:
        jpg.unlink(missing_ok=True)


def generate_samples(out_dir: Path | None = None) -> dict[str, Path]:
    out_dir = out_dir or (ROOT / "data" / "samples")
    out_dir.mkdir(parents=True, exist_ok=True)
    font = _register_font()
    arabic = font != "Helvetica"

    paths = {
        "v1": out_dir / "contract_v1.pdf",
        "v2": out_dir / "contract_v2.pdf",
        "scanned": out_dir / "scanned_sample.pdf",
        "encrypted": out_dir / "encrypted_sample.pdf",
    }
    _build_contract(paths["v1"], V1_TEXT if arabic else ENGLISH_V1,
                    TABLE_V1 if arabic else TABLE_EN_V1, font)
    _build_contract(paths["v2"], V2_TEXT if arabic else ENGLISH_V2,
                    TABLE_V2 if arabic else TABLE_EN_V2, font)
    _build_scanned(paths["scanned"])

    # Protected PDF: user password "secret" (empty owner password)
    src = fitz.open(str(paths["v1"]))
    try:
        src.save(str(paths["encrypted"]), encryption=fitz.PDF_ENCRYPT_AES_256,
                 user_pw="secret", owner_pw="owner-secret")
    finally:
        src.close()
    return paths


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    created = generate_samples(target)
    for key, p in created.items():
        print(f"{key}: {p} ({p.stat().st_size} bytes)")
