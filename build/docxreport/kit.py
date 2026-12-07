# -*- coding: utf-8 -*-
"""DOCX 排版工具箱：A4、微軟正黑體、品牌藍，沿用期中書面報告的版式語言。

提供：文件初始化、標題階層、本文／清單、表格（含表說）、圖片（含圖說與來源）、
提示框、分頁、橫向節、頁尾頁碼。所有函式回傳建立的物件，方便後續微調。
"""
from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
PROJ_ASSETS = ROOT / "build" / "proj_assets"

FONT = "微軟正黑體"
BRAND = RGBColor(0x0B, 0x4F, 0x8F)
ORANGE = RGBColor(0xC4, 0x3E, 0x06)
INK = RGBColor(0x1F, 0x29, 0x37)
MUTED = RGBColor(0x5B, 0x66, 0x70)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
HEADER_FILL = "E9EFF7"
ZEBRA_FILL = "F7F9FC"
BORDER_HEX = "C9D3DE"
CALLOUT_FILL = "F1F5FA"

PPR_ORDER = [
    "w:pStyle", "w:keepNext", "w:keepLines", "w:pageBreakBefore", "w:framePr",
    "w:widowControl", "w:numPr", "w:suppressLineNumbers", "w:pBdr", "w:shd",
    "w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap",
    "w:overflowPunct", "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN",
    "w:bidi", "w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind",
    "w:contextualSpacing", "w:mirrorIndents", "w:suppressOverlap", "w:jc",
    "w:textDirection", "w:textAlignment", "w:textboxTightWrap", "w:outlineLvl",
    "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr", "w:pPrChange",
]

TCPR_ORDER = [
    "w:cnfStyle", "w:tcW", "w:gridSpan", "w:hMerge", "w:vMerge", "w:tcBorders",
    "w:shd", "w:noWrap", "w:tcMar", "w:textDirection", "w:tcFitText",
    "w:vAlign", "w:hideMark", "w:headers", "w:cellIns", "w:cellDel",
    "w:cellMerge", "w:tcPrChange",
]

TBLPR_ORDER = [
    "w:tblStyle", "w:tblpPr", "w:tblOverlap", "w:bidiVisual",
    "w:tblStyleRowBandSize", "w:tblStyleColBandSize", "w:tblW", "w:jc",
    "w:tblCellSpacing", "w:tblInd", "w:tblBorders", "w:shd", "w:tblLayout",
    "w:tblCellMar", "w:tblLook", "w:tblCaption", "w:tblDescription",
]

TRPR_ORDER = [
    "w:cnfStyle", "w:divId", "w:gridBefore", "w:gridAfter", "w:wBefore",
    "w:wAfter", "w:cantSplit", "w:trHeight", "w:tblHeader", "w:tblCellSpacing",
    "w:jc", "w:hidden", "w:ins", "w:del", "w:trPrChange",
]


def _insert_in_order(parent, el, order):
    tag = el.tag.split("}")[-1]
    want = "w:" + tag
    idx = order.index(want) if want in order else len(order)
    for child in list(parent):
        ctag = "w:" + child.tag.split("}")[-1]
        cidx = order.index(ctag) if ctag in order else len(order)
        if cidx > idx:
            parent.insert(list(parent).index(child), el)
            return el
    parent.append(el)
    return el


def set_run_font(run, size=10.5, color=INK, bold=False, italic=False, font=FONT):
    run.font.name = font
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), font)
    rfonts.set(qn("w:hAnsi"), font)
    rfonts.set(qn("w:eastAsia"), font)
    rfonts.set(qn("w:cs"), font)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color


def add_rich(p, text, size=10.5, color=INK, bold=False):
    """寫入支援 **粗體** 的行內文字，回傳最後一個 run。"""
    last = None
    for part in re.split(r"(\*\*.+?\*\*)", text):
        if not part:
            continue
        is_bold = part.startswith("**") and part.endswith("**") and len(part) > 4
        run = p.add_run(part[2:-2] if is_bold else part)
        set_run_font(run, size=size, color=color, bold=bold or is_bold)
        last = run
    return last


# ---------------------------------------------------------------- 段落樣式

def _p_border(p, edge="bottom", color=BORDER_HEX, sz=8, space=4):
    pPr = p._p.get_or_add_pPr()
    pBdr = pPr.find(qn("w:pBdr"))
    if pBdr is None:
        pBdr = _insert_in_order(pPr, OxmlElement("w:pBdr"), PPR_ORDER)
    el = OxmlElement("w:" + edge)
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(sz))
    el.set(qn("w:space"), str(space))
    el.set(qn("w:color"), color)
    pBdr.append(el)


def _shade_paragraph(p, fill):
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    _insert_in_order(pPr, shd, PPR_ORDER)


def _first_line_chars(p, chars=200, pt=21.0):
    pPr = p._p.get_or_add_pPr()
    ind = pPr.find(qn("w:ind"))
    if ind is None:
        ind = _insert_in_order(pPr, OxmlElement("w:ind"), PPR_ORDER)
    ind.set(qn("w:firstLineChars"), str(chars))
    ind.set(qn("w:firstLine"), str(int(pt * 20)))


def h1(doc, text, number=None, new_page=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(20)
    pf.space_after = Pt(10)
    pf.keep_with_next = True
    if new_page:
        pf.page_break_before = True
    _p_border(p, "bottom", "0B4F8F", 14, 6)
    if number:
        r = p.add_run(f"{number}　")
        set_run_font(r, size=17, color=BRAND, bold=True)
    r = p.add_run(text)
    set_run_font(r, size=17, color=BRAND, bold=True)
    p.style = doc.styles["Heading 1"]
    return p


def h2(doc, text, number=None, new_page=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(14)
    pf.space_after = Pt(6)
    pf.keep_with_next = True
    if new_page:
        pf.page_break_before = True
    p.style = doc.styles["Heading 2"]
    if number:
        r = p.add_run(f"{number}　")
        set_run_font(r, size=13.5, color=BRAND, bold=True)
    r = p.add_run(text)
    set_run_font(r, size=13.5, color=BRAND, bold=True)
    return p


def h3(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(10)
    pf.space_after = Pt(4)
    pf.keep_with_next = True
    r = p.add_run(text)
    set_run_font(r, size=11.5, color=INK, bold=True)
    p.style = doc.styles["Heading 3"]
    return p


def body(doc, text, size=10.5, indent=True, space_after=6, align="justify", color=INK):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.line_spacing = 1.4
    pf.alignment = {"justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
                    "left": WD_ALIGN_PARAGRAPH.LEFT,
                    "center": WD_ALIGN_PARAGRAPH.CENTER}[align]
    if indent:
        _first_line_chars(p, 200, 21.0)
    add_rich(p, text, size=size, color=color)
    return p


def bullet(doc, text, size=10.5, level=0, space_after=3):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.75 + 0.55 * level)
    pf.first_line_indent = Cm(-0.45)
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.line_spacing = 1.35
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    mark = "・" if level else "•"
    r = p.add_run(mark + "　")
    set_run_font(r, size=size, color=BRAND, bold=True)
    add_rich(p, text, size=size)
    return p


def numbered(doc, n, text, size=10.5, space_after=3):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.8)
    pf.first_line_indent = Cm(-0.8)
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.line_spacing = 1.35
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    r = p.add_run(f"{n}.　")
    set_run_font(r, size=size, color=BRAND, bold=True)
    add_rich(p, text, size=size)
    return p


def callout(doc, title, lines, fill=CALLOUT_FILL, accent="0B4F8F", size=9.5):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.3)
    pf.right_indent = Cm(0.2)
    pf.space_before = Pt(6)
    pf.space_after = Pt(10)
    pf.line_spacing = 1.35
    _shade_paragraph(p, fill)
    _p_border(p, "left", accent, 18, 8)
    if title:
        r = p.add_run(title)
        set_run_font(r, size=size + 0.5, color=BRAND, bold=True)
    for i, line in enumerate(lines):
        if title or i:
            p.add_run().add_break()
        add_rich(p, line, size=size, color=INK)
    return p


def caption_table(doc, number, title):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(8)
    pf.space_after = Pt(3)
    pf.keep_with_next = True
    r = p.add_run(f"表 {number}　")
    set_run_font(r, size=9.5, color=BRAND, bold=True)
    r = p.add_run(title)
    set_run_font(r, size=9.5, color=INK, bold=True)
    return p


def caption_figure(doc, number, title, source=None, width_note=None):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(4)
    pf.space_after = Pt(10)
    pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf.line_spacing = 1.25
    r = p.add_run(f"圖 {number}　")
    set_run_font(r, size=9, color=BRAND, bold=True)
    r = p.add_run(title)
    set_run_font(r, size=9, color=INK)
    if width_note:
        r = p.add_run(f"（{width_note}）")
        set_run_font(r, size=9, color=MUTED)
    if source:
        p.add_run().add_break()
        r = p.add_run(f"來源：{source}")
        set_run_font(r, size=8, color=MUTED)
    return p


def figure(doc, path, width_cm, number, title, source=None):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(10)
    pf.space_after = Pt(2)
    pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf.keep_with_next = True
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    return caption_figure(doc, number, title, source=source)


def figure_pair(doc, items, width_cm, gap_cm=0.35):
    """兩張圖並排，items=[(path, caption_label)]，回傳段落。"""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(6)
    pf.space_after = Pt(2)
    pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf.keep_with_next = True
    for i, (path, _label) in enumerate(items):
        if i:
            p.add_run(" " * 2)
        p.add_run().add_picture(str(path), width=Cm(width_cm))
    return p


def grid_images(doc, items, width_cm, per_row=2, gap_cm=0.4, caption_size=8):
    """多張圖以固定欄數排列，每張圖下方一行小圖說（items=[(path, caption)]）。"""
    rows = [items[i:i + per_row] for i in range(0, len(items), per_row)]
    for row in rows:
        table = doc.add_table(rows=2, cols=per_row)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        _set_table_borders(table, color="FFFFFF", sz=2)
        for ci in range(per_row):
            cell_w = Cm(width_cm + 0.35)
            table.cell(0, ci).width = cell_w
            table.cell(1, ci).width = cell_w
            _set_cell_margins(table.cell(0, ci), left=40, right=40, top=20, bottom=20)
            _set_cell_margins(table.cell(1, ci), left=40, right=40, top=0, bottom=60)
            p_img = table.cell(0, ci).paragraphs[0]
            p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img.paragraph_format.space_after = Pt(0)
            if ci < len(row):
                path, cap = row[ci]
                p_img.add_run().add_picture(str(path), width=Cm(width_cm))
                p_cap = table.cell(1, ci).paragraphs[0]
                p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_cap.paragraph_format.space_before = Pt(0)
                p_cap.paragraph_format.space_after = Pt(0)
                add_rich(p_cap, cap, size=caption_size, color=MUTED)
        _set_row_cant_split(table.rows[0])
        p_gap = doc.add_paragraph()
        p_gap.paragraph_format.space_before = Pt(0)
        p_gap.paragraph_format.space_after = Pt(2)


# ---------------------------------------------------------------- 表格

def _set_table_borders(table, color=BORDER_HEX, sz=4):
    tblPr = table._tbl.tblPr
    old = tblPr.find(qn("w:tblBorders"))
    if old is not None:
        tblPr.remove(old)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement("w:" + edge)
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)
    _insert_in_order(tblPr, borders, TBLPR_ORDER)


def _set_table_fixed(table, widths_cm):
    tblPr = table._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    _insert_in_order(tblPr, layout, TBLPR_ORDER)
    tblW = tblPr.find(qn("w:tblW"))
    if tblW is None:
        tblW = OxmlElement("w:tblW")
        _insert_in_order(tblPr, tblW, TBLPR_ORDER)
    total = int(sum(widths_cm) * 567)
    tblW.set(qn("w:w"), str(total))
    tblW.set(qn("w:type"), "dxa")
    for ci, w in enumerate(widths_cm):
        table.columns[ci].width = Cm(w)
        for cell in table.columns[ci].cells:
            cell.width = Cm(w)


def _set_cell_margins(cell, top=40, bottom=40, left=70, right=70):
    tcPr = cell._tc.get_or_add_tcPr()
    old = tcPr.find(qn("w:tcMar"))
    if old is not None:
        tcPr.remove(old)
    mar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement("w:" + side)
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    _insert_in_order(tcPr, mar, TCPR_ORDER)


def _shade_cell(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    old = tcPr.find(qn("w:shd"))
    if old is not None:
        tcPr.remove(old)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    _insert_in_order(tcPr, shd, TCPR_ORDER)


def _set_row_cant_split(row):
    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn("w:cantSplit")) is None:
        el = OxmlElement("w:cantSplit")
        _insert_in_order(trPr, el, TRPR_ORDER)


def _set_row_header(row):
    trPr = row._tr.get_or_add_trPr()
    if trPr.find(qn("w:tblHeader")) is None:
        el = OxmlElement("w:tblHeader")
        el.set(qn("w:val"), "true")
        _insert_in_order(trPr, el, TRPR_ORDER)


def add_table(doc, header, rows, widths, font=9.0, header_font=9.0,
              center_cols=(), bold_first=False, zebra=True, note=None,
              header_fill=HEADER_FILL, align_left=True, row_split=False):
    ncols = len(header)
    table = doc.add_table(rows=len(rows) + 1, cols=ncols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    _set_table_borders(table)
    _set_table_fixed(table, widths)

    all_rows = [header] + rows
    for ri, row in enumerate(all_rows):
        tr = table.rows[ri]
        if not row_split:
            _set_row_cant_split(tr)
        for ci in range(ncols):
            cell = table.cell(ri, ci)
            _set_cell_margins(cell)
            p = cell.paragraphs[0]
            pf = p.paragraph_format
            pf.space_before = Pt(0)
            pf.space_after = Pt(0)
            pf.line_spacing = 1.15
            if ci in center_cols:
                pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif align_left:
                pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
            text = str(row[ci]) if ci < len(row) else ""
            if ri == 0:
                _shade_cell(cell, header_fill)
                add_rich(p, text, size=header_font, color=INK, bold=True)
                pf.keep_with_next = True
            else:
                bold = bold_first and ci == 0
                add_rich(p, text, size=font, color=INK, bold=bold)
                if zebra and ri % 2 == 0:
                    _shade_cell(cell, ZEBRA_FILL)
    _set_row_header(table.rows[0])
    if note:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(10)
        p.paragraph_format.line_spacing = 1.2
        add_rich(p, note, size=8.5, color=MUTED)
    else:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(6)
    return table


# ---------------------------------------------------------------- 版面

def new_document():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(1.905)
    sec.bottom_margin = Cm(1.905)
    sec.left_margin = Cm(1.905)
    sec.right_margin = Cm(1.905)
    sec.header_distance = Cm(1.0)
    sec.footer_distance = Cm(0.9)

    style = doc.styles["Normal"]
    style.font.name = FONT
    style.font.size = Pt(10.5)
    style.font.color.rgb = INK
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), FONT)
    pf = style.paragraph_format
    pf.line_spacing = 1.4
    pf.space_before = Pt(0)
    pf.space_after = Pt(6)

    for name, size in (("Heading 1", 17), ("Heading 2", 13.5), ("Heading 3", 11.5)):
        st = doc.styles[name]
        st.font.name = FONT
        st.font.size = Pt(size)
        st.font.color.rgb = BRAND
        st.font.bold = True
        srpr = st.element.get_or_add_rPr()
        srf = srpr.find(qn("w:rFonts"))
        if srf is None:
            srf = OxmlElement("w:rFonts")
            srpr.insert(0, srf)
        for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            srf.set(qn(attr), FONT)
        st.paragraph_format.space_before = Pt(0)
        st.paragraph_format.space_after = Pt(0)
        st.paragraph_format.keep_with_next = True
    return doc


def add_footer(section, left_text):
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"{left_text}　—　")
    set_run_font(r, size=8, color=MUTED)
    run = p.add_run()
    set_run_font(run, size=8, color=MUTED)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    num = OxmlElement("w:t")
    num.text = "1"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(num)
    run._r.append(fld_end)
    r = p.add_run("　—")
    set_run_font(r, size=8, color=MUTED)


def page_break(doc):
    doc.add_page_break()


def landscape_section(doc):
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width = Cm(29.7)
    sec.page_height = Cm(21.0)
    sec.top_margin = Cm(1.7)
    sec.bottom_margin = Cm(1.7)
    sec.left_margin = Cm(1.7)
    sec.right_margin = Cm(1.7)
    sec.header_distance = Cm(1.0)
    sec.footer_distance = Cm(0.8)
    return sec


def portrait_section(doc):
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    sec.orientation = WD_ORIENT.PORTRAIT
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(1.905)
    sec.bottom_margin = Cm(1.905)
    sec.left_margin = Cm(1.905)
    sec.right_margin = Cm(1.905)
    sec.header_distance = Cm(1.0)
    sec.footer_distance = Cm(0.9)
    return sec


def hr(doc, color=BORDER_HEX, sz=6, before=2, after=6):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    _p_border(p, "bottom", color, sz, 1)
    p.paragraph_format.line_spacing = 1.0
    return p


def blank(doc, size=6):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    return p
