"""Convert the demo audit documents from .txt to .pdf and .docx.

Member 2's upload path extracts text with Apache PDFBox (.pdf) and Apache POI
(.docx), so the demo needs real files in those formats, not plain text.

This is a one-off authoring tool, not part of the service. Its dependencies live in
`requirements-dev.txt`, deliberately separate from `requirements.txt` so the running
service does not pull PDF libraries it never uses.

    pip install -r requirements-dev.txt
    python demo-data/convert_demo_docs.py

Re-running overwrites the generated files. The .txt files remain the source of truth;
edit those and re-run rather than editing a .pdf or .docx by hand.
"""

from __future__ import annotations

import pathlib
import re
import sys

DEMO_DIR = pathlib.Path(__file__).parent
SOURCES = sorted(DEMO_DIR.glob("*.txt"))

# Lines that should render as headings rather than body text.
HEADING_PREFIXES = ("NEXORA TECHNOLOGIES",)
SECTION_RE = re.compile(r"^\d+\.\s+\S")        # "1. SCOPE"
RECORD_RE = re.compile(r"^(FIND|AC|BR|DR|LOG)-\d")  # "FIND-001", "AC-01"


def _is_rule(line: str) -> bool:
    stripped = line.strip()
    return len(stripped) > 10 and set(stripped) <= {"-", "="}


def to_docx(source: pathlib.Path, target: pathlib.Path) -> None:
    from docx import Document
    from docx.shared import Pt

    document = Document()
    style = document.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)

    for raw in source.read_text(encoding="utf-8").splitlines():
        line = raw.rstrip()
        if _is_rule(line):
            continue
        if not line:
            document.add_paragraph("")
            continue
        if line.startswith(HEADING_PREFIXES):
            document.add_heading(line, level=1)
        elif SECTION_RE.match(line):
            document.add_heading(line, level=2)
        elif RECORD_RE.match(line):
            paragraph = document.add_paragraph()
            paragraph.add_run(line).bold = True
        else:
            document.add_paragraph(line)

    document.save(target)


def to_pdf(source: pathlib.Path, target: pathlib.Path) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    width, height = A4
    left = 20 * mm
    top = height - 20 * mm
    bottom = 20 * mm
    leading = 4.6 * mm
    max_chars = 95

    pdf = canvas.Canvas(str(target), pagesize=A4)
    pdf.setTitle(source.stem)
    y = top

    def new_page() -> float:
        pdf.showPage()
        return top

    for raw in source.read_text(encoding="utf-8").splitlines():
        line = raw.rstrip()
        if _is_rule(line):
            # Draw the separator as an actual rule.
            if y < bottom + leading:
                y = new_page()
            pdf.setStrokeColorRGB(0.6, 0.6, 0.6)
            pdf.line(left, y + 1 * mm, width - left, y + 1 * mm)
            y -= leading
            continue

        bold = bool(
            line.startswith(HEADING_PREFIXES)
            or SECTION_RE.match(line)
            or RECORD_RE.match(line)
        )
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", 9)

        # Wrap long lines so no text is lost off the right edge.
        chunks = [line[i : i + max_chars] for i in range(0, len(line), max_chars)] or [""]
        for chunk in chunks:
            if y < bottom:
                y = new_page()
                pdf.setFont("Helvetica-Bold" if bold else "Helvetica", 9)
            pdf.drawString(left, y, chunk)
            y -= leading

    pdf.save()


def main() -> int:
    if not SOURCES:
        print(f"No .txt files found in {DEMO_DIR}")
        return 1

    try:
        import docx  # noqa: F401
        import reportlab  # noqa: F401
    except ImportError as exc:
        print(f"Missing a conversion dependency: {exc}")
        print("  pip install -r requirements-dev.txt")
        return 1

    for source in SOURCES:
        docx_path = source.with_suffix(".docx")
        pdf_path = source.with_suffix(".pdf")
        to_docx(source, docx_path)
        to_pdf(source, pdf_path)
        print(
            f"  {source.name:34} -> {docx_path.name} "
            f"({docx_path.stat().st_size // 1024} KB), "
            f"{pdf_path.name} ({pdf_path.stat().st_size // 1024} KB)"
        )

    print(f"\nConverted {len(SOURCES)} documents.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
