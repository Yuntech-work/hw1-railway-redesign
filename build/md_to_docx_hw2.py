# -*- coding: utf-8 -*-
"""把 docs/HW2_投影版_講稿.md 轉成排版好的 DOCX（A4、微軟正黑體、藍色標題）。"""
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
MD_PATH = ROOT / "docs" / "HW2_投影版_講稿.md"
OUT_PATH = ROOT / "output" / "介面設計_HW2_投影版講稿_第13組.docx"

FONT = "微軟正黑體"
BLUE = RGBColor(0x0B, 0x4F, 0x8F)
ORANGE = RGBColor(0xC4, 0x3E, 0x06)
INK = RGBColor(0x1F, 0x29, 0x37)
MUTED = RGBColor(0x5B, 0x66, 0x70)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_HEX = "F2F5F9"
BORDER_HEX = "C9D3DE"


def set_run_font(run, size=10.5, color=INK, bold=False, italic=False):
    run.font.name = FONT
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), FONT)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color


def add_runs(p, text, size=10.5, color=INK, bold=False):
    parts = re.split(r"(\*\*.*?\*\*)", text)
    for part in parts:
        if not part:
            continue
        is_bold = part.startswith("**") and part.endswith("**") and len(part) >= 4
        t = part[2:-2] if is_bold else part
        r = p.add_run(t)
        set_run_font(r, size=size, color=color, bold=bold or is_bold)


def p_border(p, edge="bottom", color=BORDER_HEX, sz=8, space=4):
    pPr = p._p.get_or_add_pPr()
    pBdr = pPr.find(qn("w:pBdr"))
    if pBdr is None:
        pBdr = OxmlElement("w:pBdr")
        pPr.append(pBdr)
    el = OxmlElement("w:" + edge)
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(sz))
    el.set(qn("w:space"), str(space))
    el.set(qn("w:color"), color)
    pBdr.append(el)


def shade(p, fill):
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    pPr.append(shd)


def add_title(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(24)
    p.paragraph_format.space_after = Pt(10)
    p_border(p, "bottom", BLUE.__str__(), 16, 6)
    r = p.add_run(text)
    set_run_font(r, size=26, color=BLUE, bold=True)


def add_h1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(16)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.keep_with_next = True
    p_border(p, "bottom", BORDER_HEX, 6, 3)
    r = p.add_run(text)
    set_run_font(r, size=15, color=BLUE, bold=True)


def add_h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    p_border(p, "left", "C43E06", 18, 6)
    p.paragraph_format.left_indent = Cm(0.15)
    r = p.add_run(text)
    set_run_font(r, size=12, color=BLUE, bold=True)


def add_body(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.25
    add_runs(p, text, size=10.5, color=INK)


def add_bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.left_indent = Cm(0.7)
    p.paragraph_format.first_line_indent = Cm(-0.35)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.2
    add_runs(p, text, size=10.5, color=INK)


def add_quote(doc, lines):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.4)
    p.paragraph_format.right_indent = Cm(0.4)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6)
    shade(p, LIGHT_HEX)
    p_border(p, "left", BLUE.__str__(), 18, 6)
    for idx, line in enumerate(lines):
        if idx:
            p.add_run().add_break()
        add_runs(p, line, size=9.5, color=MUTED)


def add_hr(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    p_border(p, "bottom", BORDER_HEX, 6, 2)


def set_cell_margins(cell, top=35, bottom=35, left=70, right=70):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement("w:" + side)
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        tcMar.append(el)
    tcPr.append(tcMar)


def shade_cell(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def set_table_borders(table):
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement("w:" + edge)
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), BORDER_HEX)
        borders.append(el)
    tblPr.append(borders)


def column_widths(n):
    if n == 5:
        return [3.2, 1.6, 5.4, 1.6, 3.2]
    if n == 4:
        return [1.5, 4.8, 7.2, 3.5]
    if n == 3:
        return [3.0, 7.4, 6.6]
    if n == 2:
        return [5.0, 12.0]
    return [17.0 / n] * n


def add_table(doc, rows):
    if not rows:
        return
    ncols = max(len(r) for r in rows)
    rows = [r + [""] * (ncols - len(r)) for r in rows]
    table = doc.add_table(rows=len(rows), cols=ncols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)
    widths = column_widths(ncols)
    for ri, row in enumerate(rows):
        for ci, text in enumerate(row):
            cell = table.cell(ri, ci)
            cell.width = Cm(widths[ci])
            set_cell_margins(cell)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            if ri == 0:
                shade_cell(cell, "0B4F8F")
                add_runs(p, text, size=8.8, color=WHITE, bold=True)
            else:
                if ri % 2 == 0:
                    shade_cell(cell, "F7F9FC")
                add_runs(p, text, size=8.5, color=INK)
    # repeat header row
    trPr = table.rows[0]._tr.get_or_add_trPr()
    tblHeader = OxmlElement("w:tblHeader")
    tblHeader.set(qn("w:val"), "true")
    trPr.append(tblHeader)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def add_page_number_footer(section):
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p.add_run("第 ")
    set_run_font(r1, size=8, color=MUTED)
    run = p.add_run()
    set_run_font(run, size=8, color=MUTED)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)
    r3 = p.add_run(" 頁")
    set_run_font(r3, size=8, color=MUTED)


def add_header(section):
    header = section.header
    p = header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = p.add_run("第 13 組｜HW2 投影版講稿（全講版）")
    set_run_font(r, size=8, color=MUTED)


def parse_table(lines, start):
    rows = []
    i = start
    while i < len(lines) and lines[i].strip().startswith("|"):
        raw = lines[i].strip()
        cells = [c.strip() for c in raw.strip("|").split("|")]
        is_sep = all(re.match(r"^:?-+:?$", c.replace(" ", "")) for c in cells if c != "")
        if not is_sep:
            rows.append(cells)
        i += 1
    return rows, i


def main():
    text = MD_PATH.read_text(encoding="utf-8")
    lines = text.splitlines()

    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(1.8)
    section.bottom_margin = Cm(1.8)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(2.0)
    section.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(10.5)
    normal._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), FONT)
    normal.paragraph_format.line_spacing = 1.25

    add_header(section)
    add_page_number_footer(section)

    # 文件屬性
    doc.core_properties.title = "作業二｜投影版上台講稿（全講版）"
    doc.core_properties.author = "第 13 組"

    i = 0
    first_h1 = True
    while i < len(lines):
        line = lines[i].rstrip()
        s = line.strip()
        if not s:
            i += 1
            continue
        if s == "<!-- pagebreak -->":
            doc.add_page_break()
            i += 1
            continue
        if s == "---":
            add_hr(doc)
            i += 1
            continue
        if s.startswith("# "):
            add_title(doc, s[2:].strip())
            first_h1 = False
            i += 1
            continue
        if s.startswith("## "):
            add_h1(doc, s[3:].strip())
            i += 1
            continue
        if s.startswith("### "):
            add_h2(doc, s[4:].strip())
            i += 1
            continue
        if s.startswith(">"):
            qlines = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                qlines.append(lines[i].strip()[1:].strip())
                i += 1
            add_quote(doc, qlines)
            continue
        if s.startswith("- "):
            add_bullet(doc, s[2:].strip())
            i += 1
            continue
        if s.startswith("|"):
            rows, i = parse_table(lines, i)
            add_table(doc, rows)
            continue
        add_body(doc, s)
        i += 1

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_PATH))
    print("saved:", OUT_PATH)
    print("bytes:", OUT_PATH.stat().st_size)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    main()
