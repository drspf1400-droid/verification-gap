#!/usr/bin/env python3
"""
Build the submission DOCX from paper/manuscript.md.

Handles headings, paragraphs, bullet lists, fenced code, pipe tables with
captions, inline bold/italic/code, and figures referenced as
![caption](file.png).

    python tools/build_docx.py
"""

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper"
SRC = PAPER / "manuscript.md"
OUT = PAPER / "Verification_Gap_Manuscript.docx"

BODY_FONT = "Times New Roman"
CODE_FONT = "Consolas"


# ---------------------------------------------------------------- inline ----

TOKEN = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\*[^*]+\*)")


def add_runs(paragraph, text, size=None, base_bold=False, base_italic=False):
    for part in TOKEN.split(text):
        if not part:
            continue
        bold = base_bold
        italic = base_italic
        mono = False
        if part.startswith("**") and part.endswith("**"):
            part = part[2:-2]
            bold = True
        elif part.startswith("`") and part.endswith("`"):
            part = part[1:-1]
            mono = True
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            part = part[1:-1]
            italic = True
        run = paragraph.add_run(part)
        run.bold = bold
        run.italic = italic
        run.font.name = CODE_FONT if mono else BODY_FONT
        if size:
            run.font.size = Pt(size)
        if mono:
            run.font.size = Pt((size or 11) - 1)


# --------------------------------------------------------------- helpers ----

def add_page_number(paragraph):
    run = paragraph.add_run()
    for instr in ("begin", "PAGE", "end"):
        if instr == "PAGE":
            fld = OxmlElement("w:instrText")
            fld.set(qn("xml:space"), "preserve")
            fld.text = "PAGE"
            run._r.append(fld)
        else:
            fld = OxmlElement("w:fldChar")
            fld.set(qn("w:fldCharType"), instr)
            run._r.append(fld)


def shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def set_cell_text(cell, text, bold=False, size=9.5):
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.space_before = Pt(1)
    add_runs(p, text, size=size, base_bold=bold)


def caption(text, size=9.5):
    p = DOC.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(4)
    add_runs(p, text, size=size)


def is_table_line(line):
    return line.strip().startswith("|") and line.strip().endswith("|")


def split_row(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


# ------------------------------------------------------------------ build ---

def main():
    global DOC
    lines = SRC.read_text(encoding="utf-8").splitlines()

    DOC = Document()
    section = DOC.sections[0]
    section.page_height = Cm(29.7)
    section.page_width = Cm(21.0)
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)
    section.left_margin = Cm(2.54)
    section.right_margin = Cm(2.54)

    normal = DOC.styles["Normal"]
    normal.font.name = BODY_FONT
    normal.font.size = Pt(11)
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_after = Pt(6)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number(footer)

    in_references = False
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # blank
        if not stripped:
            i += 1
            continue

        # fenced code
        if stripped.startswith("```"):
            i += 1
            block = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                block.append(lines[i])
                i += 1
            i += 1
            for code_line in block:
                p = DOC.add_paragraph()
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.left_indent = Cm(0.6)
                run = p.add_run(code_line if code_line else " ")
                run.font.name = CODE_FONT
                run.font.size = Pt(9)
            continue

        # headings
        if stripped.startswith("# "):
            p = DOC.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(10)
            add_runs(p, stripped[2:], size=16, base_bold=True)
            i += 1
            continue

        if stripped.startswith("## "):
            text = stripped[3:]
            in_references = text.strip().lower() == "references"
            p = DOC.add_paragraph()
            p.paragraph_format.space_before = Pt(14)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.keep_with_next = True
            add_runs(p, text, size=13, base_bold=True)
            i += 1
            continue

        if stripped.startswith("### "):
            p = DOC.add_paragraph()
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.keep_with_next = True
            add_runs(p, stripped[4:], size=11.5, base_bold=True, base_italic=True)
            i += 1
            continue

        # figure
        m = re.match(r"!\[(.*?)\]\((.+?)\)", stripped)
        if m:
            caption_text, fname = m.group(1), m.group(2)
            path = PAPER / fname
            p = DOC.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(2)
            p.add_run().add_picture(str(path), width=Cm(15.5))
            cp = DOC.add_paragraph()
            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cp.paragraph_format.space_after = Pt(10)
            add_runs(cp, caption_text, size=9.5, base_italic=True)
            i += 1
            continue

        # table
        if is_table_line(line):
            rows = []
            while i < len(lines) and is_table_line(lines[i]):
                rows.append(split_row(lines[i]))
                i += 1
            if len(rows) >= 2 and set(rows[1][0]) <= set("-: "):
                header, body = rows[0], rows[2:]
            else:
                header, body = rows[0], rows[1:]

            # caption after the table becomes the caption above it
            cap = None
            j = i
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines):
                cand = lines[j].strip()
                if re.match(r"\*\*Table \d+\.\*\*", cand):
                    cap = cand
                    i = j + 1
            if cap:
                caption(cap)

            table = DOC.add_table(rows=1 + len(body), cols=len(header))
            table.style = "Table Grid"
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            for c, text in enumerate(header):
                set_cell_text(table.rows[0].cells[c], text, bold=True)
                shade(table.rows[0].cells[c], "E8EDF3")
            for r, row in enumerate(body, start=1):
                for c, text in enumerate(row[: len(header)]):
                    set_cell_text(table.rows[r].cells[c], text)

            body_para = DOC.add_paragraph()
            body_para.paragraph_format.space_after = Pt(2)
            continue

        # references
        if in_references and re.match(r"^\d+\.\s", stripped):
            p = DOC.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.75)
            p.paragraph_format.first_line_indent = Cm(-0.75)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.0
            add_runs(p, stripped, size=9.5)
            i += 1
            continue

        # bullets
        if stripped.startswith("- "):
            p = DOC.add_paragraph(style="List Bullet")
            p.paragraph_format.space_after = Pt(2)
            add_runs(p, stripped[2:], size=11)
            i += 1
            continue

        # default paragraph
        p = DOC.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        add_runs(p, stripped, size=11)
        i += 1

    DOC.core_properties.title = (
        "Verified or Assumed? Measuring the Soundness of Post-Remediation "
        "Verification in Policy-Governed Cloud Hardening"
    )
    DOC.core_properties.subject = "Automated remediation verification"
    DOC.core_properties.author = "Sanaz Pashmforoush"

    DOC.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
