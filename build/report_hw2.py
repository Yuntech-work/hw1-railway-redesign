#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""WS-5 簡報產生器：把 build/hw2_stats.json 變成作業二成果簡報（正文 18 頁＋附錄 A/B/C）。

執行（Windows，專案根目錄，用已裝 python-pptx 1.0.2 的內建 Python）：
    "C:\\Users\\will0\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe" build\\report_hw2.py

可選參數：
    --stats build/hw2_stats.json     數字來源（唯一，不重算）
    --out   output\\hw2\\介面設計_HW2_使用者行為統計分析報告_第13組.pptx
    --skip-bounds-check              略過投影片邊界自檢（不建議）

設計原則：
1. 只讀 build/hw2_stats.json、docs/HW2_VISIT_LOG.md、evidence/、assets/hw2/；不連網、不重算統計。
2. 沒有資料不留假數字：一律「尚無資料（N=0）」＋「資料待 12/3–12/4 蒐集後重跑」。
3. 每張圖／KPI 都有圖說：來源、資料區間、N、單位、擷取時間。
4. 每頁 speaker notes 三句：①回答什麼問題 ②圖上看到什麼＋N ③所以下一步做什麼。
5. 圖表優先用 assets/hw2/figN.png（Lead 部署後補截圖），缺圖才用 python-pptx 原生 chart 依 JSON 畫；P4 系統圖用 assets/hw2/arch1-system-flow.png，缺圖時 fallback 回方塊圖。
6. 原始資料可追溯：附錄 C 載入 hw2_stats.json 的 sql_notes；互訪佐證讀 evidence/visit/Gxx/*.png。
"""

import argparse
import json
import re
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Windows 主控台可能是 cp950，先固定 UTF-8。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # pragma: no cover
    pass

# --------------------------------------------------------------------------- #
# 設計規範（docs/HW2_REPORT_PLAN.md §2：16:9、微軟正黑體、品牌藍／行動橘）
# --------------------------------------------------------------------------- #

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Emu, Inches, Pt

FONT = "微軟正黑體"
BLUE = RGBColor(0x0B, 0x4F, 0x8F)       # 品牌藍
ORANGE = RGBColor(0xC4, 0x3E, 0x06)     # 行動橘
INK = RGBColor(0x1F, 0x29, 0x37)        # 主要文字（資料列一律深色：不用主題白字）
TABLE_BAND = RGBColor(0xF3, 0xF6, 0xFA)  # 表格斑馬紋淺底（深字）
NO_STYLE_TABLE_ID = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"  # No Style, No Grid：避免主題表格樣式覆寫字色
MUTED = RGBColor(0x5B, 0x66, 0x70)      # 次要文字
LIGHT = RGBColor(0xF2, 0xF5, 0xF9)      # 淺底
LIGHT2 = RGBColor(0xE8, 0xEE, 0xF5)     # 次淺底
BORDER = RGBColor(0xC9, 0xD3, 0xDE)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
RED = RGBColor(0xB3, 0x2D, 0x2D)
GREEN = RGBColor(0x2E, 0x6B, 0x4F)

SLIDE_W = 13.333
SLIDE_H = 7.5
MX = 0.55                  # 左右邊界
BODY_W = SLIDE_W - MX * 2  # 12.233
BODY_TOP = 1.46
BODY_BOTTOM = 6.86
BODY_H = BODY_BOTTOM - BODY_TOP

SECTION_FONT = 9.5
TITLE_FONT = 23
FOOTER_FONT = 8

TOTAL_SLIDES = 33  # 18 正文 + 附錄 A 9 + B 3 + C 3

GROUP_ORDER = [
    ("瀏覽導覽", [
        ("page_view", "頁面瀏覽", "頁面載入或跨頁載入時記目的頁（page_id 即目的頁）", "{}"),
        ("nav_click", "導覽點擊", "點導覽列連結／首頁卡片進入其他頁", "{}（target_id 區分入口）"),
        ("button_click", "按鈕點擊", "主要動作按鈕：送出、匯出、切換大字等", "{}（target_id）"),
    ]),
    ("查詢篩選", [
        ("search", "搜尋", "停止輸入 500ms 後送一次（中文組字完成才算）", "keyword_length、result_count（不存原文）"),
        ("filter_change", "篩選變更", "篩選 select 變更並完成畫面更新後", "selected_<field>、result_count"),
        ("chart_change", "圖表切換", "圖表型態切換後（含 /analytics/ 公開區）", "selected_chart"),
    ]),
    ("表單與停留", [
        ("page_duration", "頁面停留", "頁面隱藏／pagehide／停止追蹤時結算", "visible_ms、reason"),
        ("form_invalid", "表單驗證失敗", "表單原生驗證失敗（捕獲階段 invalid）", "field、reason"),
        ("form_validated", "表單驗證通過", "前端驗證通過（阻擋真的送出）", "{}"),
    ]),
]

EVENT_TYPE_LABELS = {
    "page_view": "頁面瀏覽", "nav_click": "導覽點擊", "button_click": "按鈕點擊",
    "search": "搜尋", "filter_change": "篩選變更", "chart_change": "圖表切換",
    "page_duration": "頁面停留", "form_invalid": "表單驗證失敗", "form_validated": "表單驗證通過",
}

MEMBERS = "曾宥綸 B11317017、吳嘉恩 B11317032、陳柏宏 B11317040、王慈文 B11317042"
SITE_URL = "https://railway-redesign.onrender.com/"
REPORT_DATE = "2026-12-06"
DRAFT_NOTE = "草稿 DRAFT：目前 production DB 尚無 real 事件，數字待 12/3–12/4 蒐集後重跑"
RERUN_CMD = ".venv\\Scripts\\python.exe scripts\\hw2_stats.py --phase real"
PLACEHOLDER_SUB = "待 12/3 補件（12/3 09:00–12:00 互訪後由 Lead 重跑本簡報）"

# --------------------------------------------------------------------------- #
# 低階繪圖工具
# --------------------------------------------------------------------------- #

def _rgb(color):
    return color


def set_font(run, size=None, bold=None, color=None, name=FONT, italic=None):
    """設定單一 run 的字型（含 East Asian typeface，中文才會用微軟正黑體）。"""
    run.font.name = name
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if color is not None:
        run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        node = rPr.find(qn(tag))
        if node is None:
            node = rPr.makeelement(qn(tag), {})
            rPr.append(node)
        node.set("typeface", name)


def add_text(slide, x, y, w, h, text, size=12, color=INK, bold=False,
             align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, line_spacing=1.0,
             margins=(0.02, 0.02, 0.01, 0.01), wrap=True):
    """單段文字方塊；text 可含 \n 分段（每段同格式）。"""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = wrap
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(margins[0])
    tf.margin_right = Inches(margins[1])
    tf.margin_top = Inches(margins[2])
    tf.margin_bottom = Inches(margins[3])
    lines = str(text).split("\n")
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        for seg in _split_bold(line):
            run = p.add_run()
            run.text = seg[0]
            set_font(run, size=size, bold=bold if seg[1] is None else seg[1], color=color)
    return box


def _split_bold(line):
    """支援 **粗體** 片段；回傳 [(文字, 是否粗體或 None)]。"""
    out = []
    parts = re.split(r"(\*\*.+?\*\*)", line)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            out.append((part[2:-2], True))
        else:
            out.append((part, None))
    return out or [("", None)]


def add_bullets(slide, x, y, w, h, items, size=12, color=INK, gap=5,
                bullet_color=ORANGE, line_spacing=1.12):
    """項目符號列表；items 可為字串或 (主文, 說明) 兩層。"""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.01)
    tf.margin_bottom = Inches(0.01)
    for idx, item in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        p.line_spacing = line_spacing
        if isinstance(item, tuple):
            head, detail = item[0], item[1]
            r0 = p.add_run()
            r0.text = "■ "
            set_font(r0, size=size - 1, color=bullet_color)
            r1 = p.add_run()
            r1.text = head
            set_font(r1, size=size, bold=True, color=color)
            if detail:
                r2 = p.add_run()
                r2.text = " " + detail
                set_font(r2, size=size - 0.5, color=MUTED)
        else:
            r0 = p.add_run()
            r0.text = "■ "
            set_font(r0, size=size - 1, color=bullet_color)
            for seg in _split_bold(item):
                r2 = p.add_run()
                r2.text = seg[0]
                set_font(r2, size=size, bold=seg[1], color=color)
    return box


def add_rect(slide, x, y, w, h, fill=LIGHT, line=None, radius=None,
             line_width=1.0, dash=None):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if radius:
        try:
            shape.adjustments[0] = radius
        except Exception:
            pass
    if fill is None:
        shape.fill.background()
    else:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(line_width)
        if dash:
            shape.line.dash_style = dash
    shape.shadow.inherit = False
    return shape


def shape_text(shape, text, size=12, color=INK, bold=False, align=PP_ALIGN.CENTER,
               anchor=MSO_ANCHOR.MIDDLE, line_spacing=0.95):
    tf = shape.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.03)
    tf.margin_bottom = Inches(0.03)
    lines = str(text).split("\n")
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        for seg in _split_bold(line):
            run = p.add_run()
            run.text = seg[0]
            set_font(run, size=size, bold=bold if seg[1] is None else seg[1], color=color)
    return shape


def add_arrow(slide, x1, y1, x2, y2, color=MUTED, width=1.6):
    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,
                                      Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    conn.line.color.rgb = color
    conn.line.width = Pt(width)
    ln = conn.line._get_or_add_ln()
    ln.append(parse_xml('<a:tailEnd %s type="triangle" w="med" len="med"/>' % nsdecls("a")))
    return conn


def add_picture_fit(slide, path, x, y, w, h, border=True):
    """等比縮放置中；圖片不存在回 False（由呼叫端放佔位框）。"""
    p = Path(path)
    if not p.exists():
        return False
    try:
        from PIL import Image
        with Image.open(p) as im:
            iw, ih = im.size
        if iw <= 0 or ih <= 0:
            return False
        img_ratio = iw / float(ih)
        box_ratio = w / float(h)
        if img_ratio >= box_ratio:
            nw, nh = w, w / img_ratio
        else:
            nh, nw = h, h * img_ratio
        left = x + (w - nw) / 2.0
        top = y + (h - nh) / 2.0
        pic = slide.shapes.add_picture(str(p), Inches(left), Inches(top),
                                       width=Inches(nw), height=Inches(nh))
        if border:
            pic.line.color.rgb = BORDER
            pic.line.width = Pt(0.75)
        return True
    except Exception:
        return False


def placeholder_box(slide, x, y, w, h, label="截圖待補", sub=None, fill=LIGHT,
                    border=ORANGE):
    """截圖佔位框（虛線橘框＋說明）。"""
    box = add_rect(slide, x, y, w, h, fill=fill, line=border, radius=0.06,
                   line_width=1.0, dash=MSO_LINE_DASH_STYLE.DASH)
    txt = label
    if sub:
        txt = "%s\n%s" % (label, sub)
    shape_text(box, txt, size=10.5, color=MUTED, bold=False)
    return box


def add_figure_caption(slide, x, y, w, text, size=7.6):
    return add_text(slide, x, y, w, 0.5, text, size=size, color=MUTED,
                    line_spacing=1.05)


def add_notes(slide, question, seen, nxt):
    """每頁 speaker notes 三句（docs/HW2_REPORT_PLAN.md §6 講稿骨架）。"""
    text = "\n".join([
        "① 這頁回答什麼問題：%s" % question,
        "② 圖上看到什麼＋N：%s" % seen,
        "③ 所以下一步做什麼（還不能斷定什麼）：%s" % nxt,
    ])
    slide.notes_slide.notes_text_frame.text = text


# --------------------------------------------------------------------------- #
# 表格／圖表
# --------------------------------------------------------------------------- #

def add_table(slide, x, y, w, h, headers, rows, col_widths, font_size=9,
              header_size=9, header_fill=BLUE, header_color=WHITE,
              band=True, first_col_bold=False, row_heights=None,
              align=None, cell_colors=None, header_align=PP_ALIGN.CENTER,
              compact=False, header_h=0.40, row_h=0.44):
    n_rows = len(rows) + 1
    n_cols = len(headers)
    shape = slide.shapes.add_table(n_rows, n_cols, Inches(x), Inches(y),
                                   Inches(w), Inches(h))
    table = shape.table
    # 關掉預設樣式干擾：主題表格樣式（Medium Style 2）在某些檢視器會把資料列字色套成白色，
    # 這裡直接換成「No Style, No Grid」並逐格指定填色／深色字／框線，確保任何檢視器都可讀。
    try:
        table.first_row = False
        table.first_col = False
        table.last_row = False
        table.last_col = False
        table.horz_banding = False
        table.vert_banding = False
    except Exception:
        pass
    _set_plain_table_style(table)
    total_w = sum(col_widths)
    for idx, cw in enumerate(col_widths):
        table.columns[idx].width = Emu(int(Inches(w) * (cw / total_w)))
    if compact:
        # 緊湊列高（Lead B1-b）：表頭 0.40in、資料列 0.44in，不再把列高拉滿整個配置框；
        # 資料列多到超過可用高度時，才等比例縮到框內（總高不超過 h，避免撐出內容區）。
        heights = [header_h] + [row_h] * (n_rows - 1)
        if sum(heights) > h:
            header_h2 = min(header_h, h * 0.5)
            row_h2 = max(0.24, (h - header_h2) / float(max(1, n_rows - 1)))
            heights = [header_h2] + [row_h2] * (n_rows - 1)
        shape.height = Inches(sum(heights))
        for idx, rh in enumerate(heights):
            table.rows[idx].height = Inches(rh)
    else:
        if row_heights:
            heights = row_heights
        else:
            header_h0 = min(0.38, h / float(n_rows))
            body_h = max(0.16, (h - header_h0) / float(max(1, n_rows - 1)))
            heights = [header_h0] + [body_h] * (n_rows - 1)
        scale = h / float(sum(heights))
        for idx, rh in enumerate(heights):
            table.rows[idx].height = Emu(int(Inches(rh * scale)))
    for c, head in enumerate(headers):
        _fill_cell(table.cell(0, c), head, header_size, header_color, True,
                   header_fill, header_align)
    for r, row in enumerate(rows, start=1):
        fill_color = WHITE if (r % 2 == 1 or not band) else TABLE_BAND
        if cell_colors and (r - 1) in cell_colors:
            fill_color = cell_colors[r - 1]
        for c, value in enumerate(row):
            color = INK
            bold = bool(first_col_bold and c == 0)
            al = PP_ALIGN.LEFT
            if align and c < len(align):
                al = align[c]
            _fill_cell(table.cell(r, c), value, font_size, color, bold, fill_color, al)
    return table


def compact_table_height(n_data, h_cap=99.0, header_h=0.40, row_h=0.44):
    """緊湊表格的實際總高（給 callers 排版用，和 add_table(compact=True) 同一套公式）。"""
    heights = [header_h] + [row_h] * max(0, n_data)
    if sum(heights) > h_cap:
        header_h2 = min(header_h, h_cap * 0.5)
        row_h2 = max(0.24, (h_cap - header_h2) / float(max(1, n_data)))
        heights = [header_h2] + [row_h2] * max(0, n_data)
    return sum(heights)


def _set_plain_table_style(table):
    """把表格樣式換成 No Style, No Grid（避免主題樣式蓋掉我們指定的深色字）。"""
    tbl = table._tbl
    tblPr = tbl.tblPr
    for old in tblPr.findall(qn("a:tableStyleId")):
        tblPr.remove(old)
    style = tblPr.makeelement(qn("a:tableStyleId"), {})
    style.text = NO_STYLE_TABLE_ID
    tblPr.append(style)


def _set_cell_borders(cell, color=BORDER, width_pt=0.75):
    """逐格加細框線（No Style, No Grid 沒有框線，靠這行維持表格可讀性）。"""
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        for old in tcPr.findall(qn(tag)):
            tcPr.remove(old)
    for tag in ("a:lnB", "a:lnT", "a:lnR", "a:lnL"):  # 反向 insert 讓順序符合 schema
        ln = parse_xml(
            '<a:ln %s w="%d" cap="flat" cmpd="sng" algn="ctr">'
            '<a:solidFill><a:srgbClr val="%s"/></a:solidFill>'
            '<a:prstDash val="solid"/></a:ln>' % (nsdecls("a"), int(width_pt * 12700), str(color)))
        tcPr.insert(0, ln)


def _fill_cell(cell, text, size, color, bold, fill_color, align):
    cell.fill.solid()
    cell.fill.fore_color.rgb = fill_color
    _set_cell_borders(cell)
    cell.margin_left = Inches(0.055)
    cell.margin_right = Inches(0.045)
    cell.margin_top = Inches(0.02)
    cell.margin_bottom = Inches(0.02)
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf = cell.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = 0.95
    for idx, line in enumerate(str(text).split("\n")):
        if idx > 0:
            p = tf.add_paragraph()
            p.alignment = align
            p.line_spacing = 0.95
        for seg in _split_bold(line):
            run = p.add_run()
            run.text = seg[0]
            set_font(run, size=size, bold=bold if seg[1] is None else seg[1], color=color)


def _style_chart_font(chart, base=10):
    """圖表內所有文字套微軟正黑體（含中文），並統一字級。"""
    chart.font.name = FONT
    chart.font.size = Pt(base)
    try:
        chart.font.color.rgb = MUTED
    except Exception:
        pass
    for tag in ("a:defRPr", "a:rPr"):
        for rPr in chart._chartSpace.iter(qn(tag)):
            for node_tag in ("a:ea", "a:cs"):
                node = rPr.find(qn(node_tag))
                if node is None:
                    node = rPr.makeelement(qn(node_tag), {})
                    rPr.append(node)
                node.set("typeface", FONT)


def _new_chart(slide, chart_type, x, y, w, h, categories, series, base_font=9.5):
    data = CategoryChartData()
    data.categories = categories
    for name, values, _color in series:
        data.add_series(name, values)
    graphic = slide.shapes.add_chart(chart_type, Inches(x), Inches(y),
                                     Inches(w), Inches(h), data)
    chart = graphic.chart
    _style_chart_font(chart, base=base_font)
    chart.has_legend = len(series) > 1
    if chart.has_legend:
        chart.legend.position = XL_LEGEND_POSITION.TOP
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(base_font)
    plot = chart.plots[0]
    plot.gap_width = 60
    if len(series) > 1:
        plot.overlap = -10
    for idx, (_name, _values, color) in enumerate(series):
        ser = plot.series[idx]
        if chart_type in (XL_CHART_TYPE.LINE, XL_CHART_TYPE.LINE_MARKERS):
            ser.format.line.color.rgb = color
            ser.format.line.width = Pt(2.25)
            ser.smooth = False
            try:
                ser.marker.style = 8  # circle
                ser.marker.size = 7
                ser.marker.format.fill.solid()
                ser.marker.format.fill.fore_color.rgb = color
                ser.marker.format.line.color.rgb = WHITE
            except Exception:
                pass
        else:
            ser.format.fill.solid()
            ser.format.fill.fore_color.rgb = color
            ser.format.line.fill.background()
    plot.has_data_labels = True
    try:
        labels = plot.data_labels
        labels.font.size = Pt(base_font - 1)
        labels.font.name = FONT
        labels.font.color.rgb = INK
        labels.position = XL_LABEL_POSITION.OUTSIDE_END
    except Exception:
        pass
    try:
        va = chart.value_axis
        va.has_major_gridlines = True
        va.major_gridlines.format.line.color.rgb = LIGHT2
        va.major_gridlines.format.line.width = Pt(0.75)
        va.tick_labels.font.size = Pt(base_font - 1)
        va.tick_labels.font.name = FONT
        va.format.line.color.rgb = BORDER
        ca = chart.category_axis
        ca.tick_labels.font.size = Pt(base_font - 1)
        ca.tick_labels.font.name = FONT
        ca.format.line.color.rgb = BORDER
        ca.has_major_gridlines = False
    except Exception:
        pass
    return chart


def add_line_chart(slide, x, y, w, h, categories, values, series_name="事件數",
                   color=BLUE, base_font=9.5):
    return _new_chart(slide, XL_CHART_TYPE.LINE_MARKERS, x, y, w, h,
                      categories, [(series_name, values, color)], base_font)


def add_bar_chart(slide, x, y, w, h, categories, values, series_name="事件數",
                  horizontal=False, color=BLUE, base_font=9.5):
    chart_type = XL_CHART_TYPE.BAR_CLUSTERED if horizontal else XL_CHART_TYPE.COLUMN_CLUSTERED
    return _new_chart(slide, chart_type, x, y, w, h, categories,
                      [(series_name, values, color)], base_font)


def add_grouped_bar(slide, x, y, w, h, categories, series, base_font=9, horizontal=False):
    chart_type = XL_CHART_TYPE.BAR_CLUSTERED if horizontal else XL_CHART_TYPE.COLUMN_CLUSTERED
    return _new_chart(slide, chart_type, x, y, w, h, categories, series, base_font)


# --------------------------------------------------------------------------- #
# 簡報骨架：頁首／頁尾／頁碼
# --------------------------------------------------------------------------- #

def slide_base(prs, idx, section, title, subtitle=None, kicker=None):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    # 頁首：章節（左）＋頁碼位置（右）
    add_text(slide, MX, 0.24, 7.6, 0.28, section, size=SECTION_FONT, color=ORANGE, bold=True)
    add_text(slide, SLIDE_W - MX - 3.6, 0.24, 3.6, 0.28,
             "%s ｜ %s" % (kicker or ("P%02d" % idx), "第 13 組"),
             size=SECTION_FONT, color=MUTED, align=PP_ALIGN.RIGHT)
    title_box = add_text(slide, MX, 0.52, BODY_W, 0.68, title, size=TITLE_FONT, color=BLUE, bold=True)
    title_box.name = "SLIDE_TITLE"
    if subtitle:
        add_text(slide, MX, 1.10, BODY_W, 0.28, subtitle, size=10, color=MUTED)
        add_rect(slide, MX, 1.40, 1.05, 0.045, fill=ORANGE)
    else:
        add_rect(slide, MX, 1.22, 1.05, 0.045, fill=ORANGE)
    # 頁尾
    add_rect(slide, MX, SLIDE_H - 0.42, BODY_W, 0.012, fill=LIGHT2)
    add_text(slide, MX, SLIDE_H - 0.38, 9.4, 0.28,
             "第 13 組｜臺鐵乘車資訊服務重新設計｜%s" % REPORT_DATE,
             size=FOOTER_FONT, color=MUTED)
    add_text(slide, SLIDE_W - MX - 3.2, SLIDE_H - 0.38, 3.2, 0.28,
             "%02d / %d" % (idx, TOTAL_SLIDES), size=FOOTER_FONT, color=MUTED,
             align=PP_ALIGN.RIGHT)
    return slide


# --------------------------------------------------------------------------- #
# 數字來源（只讀 build/hw2_stats.json，不重算）
# --------------------------------------------------------------------------- #

def load_stats(path):
    p = Path(path)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        raise SystemExit("找不到統計檔：%s（請先跑 scripts/hw2_stats.py）" % p)
    with p.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def fmt_int(value):
    try:
        return "{:,}".format(int(value))
    except Exception:
        return str(value)


def fmt_pct(value, dash="—"):
    if value is None:
        return dash
    return "%.1f%%" % float(value)


def capture_text(stats):
    m = stats["meta"]
    return "%s｜擷取 %s" % (m["source"], m["generated_at_label"])


def data_range_label(stats):
    return stats["meta"]["date_range"]["label"]


def fig_caption(stats, n, unit, extra=""):
    """圖說短版：來源／資料區間／N／單位／擷取時間（附錄 C 有完整口徑）。"""
    parts = [
        "來源：%s／/analytics/" % stats["meta"]["source"],
        "資料區間：%s" % data_range_label(stats),
        "N=%s" % fmt_int(n),
        "單位：%s" % unit,
        "擷取：%s" % stats["meta"]["generated_at_label"],
    ]
    text = "｜".join(parts)
    if extra:
        text += "｜" + extra
    return text


def empty_caption(stats, unit, note="尚無資料（N=0）"):
    return (
        "來源：%s｜資料區間：無資料｜N=0｜單位：%s｜擷取：%s｜%s；資料待 12/3–12/4 蒐集後重跑"
        % (stats["meta"]["source"], unit, stats["meta"]["generated_at_label"], note)
    )


def has_events(stats):
    return int(stats["kpi"]["events_total"]) > 0


def has_feedback(stats):
    return int(stats["kpi"]["feedback_total"]) > 0


def has_duration(stats):
    return int(stats["fig4_duration"]["valid_n"]) > 0


ASSETS_HW2 = ROOT / "assets" / "hw2"
ASSETS_IMPL = ROOT / "assets" / "impl"


def kpi_card(slide, x, y, w, h, label, value, unit, caption, accent=BLUE):
    add_rect(slide, x, y, w, h, fill=LIGHT)
    add_rect(slide, x, y, 0.065, h, fill=accent)
    add_text(slide, x + 0.16, y + 0.09, w - 0.28, 0.26, label, size=9.5, color=MUTED, bold=True)
    add_text(slide, x + 0.16, y + 0.34, w - 0.28, 0.62, value, size=30, color=accent, bold=True)
    add_text(slide, x + 0.16, y + 0.94, w - 0.28, 0.22, unit, size=8.5, color=MUTED)
    add_text(slide, x + 0.16, y + 1.14, w - 0.26, h - 1.18, caption, size=6.8, color=MUTED,
             line_spacing=1.02)


def insight_panel(slide, x, y, w, h, title, items, accent=BLUE, size=10.5):
    add_rect(slide, x, y, w, h, fill=LIGHT)
    add_rect(slide, x, y, w, 0.055, fill=accent)
    add_text(slide, x + 0.16, y + 0.13, w - 0.3, 0.28, title, size=11, color=accent, bold=True)
    add_bullets(slide, x + 0.14, y + 0.50, w - 0.28, h - 0.56, items, size=size)


def figure_block(slide, stats, asset, x, y, w, h, unit, n, chart_fn=None,
                 empty_label="尚無資料（N=0）", extra="", fig_tag=None):
    """優先用 assets/hw2/<asset>；否則原生 chart；再否則佔位框。回傳圖說文字。"""
    used_img = add_picture_fit(slide, ASSETS_HW2 / asset, x, y, w, h) if asset else False
    if used_img:
        # B2：圖說中的 N／資料區間一律以 hw2_stats.json 的 phase 為準，不從截圖文字猜；
        # 另標「截圖階段」讓評審知道截圖拍攝時用的 phase，避免與 JSON 數字對不上時被誤會。
        tag = "截圖：/analytics/（assets/hw2/%s）｜截圖階段：%s（N 以 JSON 為準）" % (
            asset, stats["meta"]["phase_label"])
        cap = fig_caption(stats, n, unit, extra=tag + (("｜" + extra) if extra else ""))
    elif chart_fn is not None and n:
        chart_fn()
        cap = fig_caption(stats, n, unit, extra=extra)
    else:
        placeholder_box(slide, x, y, w, h, empty_label, PLACEHOLDER_SUB)
        cap = empty_caption(stats, unit)
    add_figure_caption(slide, x, y + h + 0.05, w, cap)
    if fig_tag:
        add_rect(slide, x + w - 1.18, y + 0.02, 1.16, 0.26, fill=ORANGE, line=None, radius=0.2)
        add_text(slide, x + w - 1.15, y + 0.04, 1.1, 0.24, fig_tag, size=8, color=WHITE,
                 bold=True, align=PP_ALIGN.CENTER,
                 anchor=MSO_ANCHOR.MIDDLE)
    return cap


# --------------------------------------------------------------------------- #
# P1 封面
# --------------------------------------------------------------------------- #

def slide_cover(prs, stats):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rect(slide, 0, 0, SLIDE_W, SLIDE_H, fill=WHITE)
    add_rect(slide, 0, 0, 0.22, SLIDE_H, fill=BLUE)
    add_rect(slide, 0, 0, 0.22, 2.1, fill=ORANGE)
    add_text(slide, 0.85, 0.62, 7.4, 0.3, "介面設計（三上）｜作業二｜使用者行為統計分析", size=12,
             color=ORANGE, bold=True)
    cover_title = add_text(slide, 0.85, 1.18, 7.6, 1.5,
                           "使用者行為\n統計分析報告", size=40, color=BLUE, bold=True, line_spacing=1.02)
    cover_title.name = "SLIDE_TITLE"
    add_text(slide, 0.85, 2.95, 7.3, 0.5, "臺鐵乘車資訊服務重新設計｜第 13 組", size=20,
             color=INK, bold=True)
    add_rect(slide, 0.87, 3.62, 1.4, 0.05, fill=ORANGE)
    add_text(slide, 0.85, 3.86, 7.2, 0.9,
             "網站：" + SITE_URL + "\n組員：" + MEMBERS, size=11.5, color=MUTED, line_spacing=1.35)
    add_text(slide, 0.85, 4.98, 4.0, 0.6, "2026-12-06", size=18, color=BLUE, bold=True)
    add_text(slide, 0.85, 5.42, 4.3, 0.3, "繳交：課程平台｜上台：Week 14", size=9.5, color=MUTED)
    # 資料來源與草稿標記
    add_rect(slide, 0.85, 6.05, 7.25, 0.72, fill=LIGHT)
    add_text(slide, 0.98, 6.12, 7.0, 0.58,
             "資料來源：%s｜擷取 %s｜資料區間：%s\n%s" % (
                 stats["meta"]["source"], stats["meta"]["generated_at_label"],
                 data_range_label(stats),
                 "草稿：目前尚無 real 事件（N=%s），12/3–12/4 蒐集後重跑" % fmt_int(stats["kpi"]["events_total"])
             ),
             size=8.4, color=MUTED, line_spacing=1.15)
    # 封面主視覺
    home = ASSETS_IMPL / "01-home-guest.png"
    panel_x, panel_y, panel_w, panel_h = 8.55, 0.9, 4.25, 5.7
    add_rect(slide, panel_x, panel_y, panel_w, panel_h, fill=LIGHT)
    if not add_picture_fit(slide, home, panel_x + 0.08, panel_y + 0.08, panel_w - 0.16, panel_h - 0.16):
        placeholder_box(slide, panel_x + 0.08, panel_y + 0.08, panel_w - 0.16, panel_h - 0.16,
                        "首頁主視覺待補", "assets/impl/01-home-guest.png")
    add_text(slide, panel_x, panel_y + panel_h + 0.06, panel_w, 0.24,
             "首頁（期中成果，去識別）", size=7.8, color=MUTED, align=PP_ALIGN.CENTER)
    add_notes(slide,
              "我們是誰、要回答什麼——用事件與回饋描述這次重新設計被怎麼使用。",
              "本頁沒有數字；全篇數字來自 Neon production，擷取時間與 N 見各頁圖說。",
              "先講結論（P2），再依序講功能、口徑、五張圖與改善驗證。")
    return slide


# --------------------------------------------------------------------------- #
# P2 一頁結論
# --------------------------------------------------------------------------- #

def slide_p02(prs, stats, idx):
    K = stats["kpi"]
    RT = stats["rules_summary"]
    slide = slide_base(prs, idx, "正文｜結論先講", "一頁結論：三個發現、三個建議、一句限制", kicker="P02")
    cards = [
        ("事件總筆數", fmt_int(K["events_total"]), "筆（event_id 去重）", "N=%s｜%s" % (
            fmt_int(K["events_total"]), data_range_label(stats))),
        ("不同工作階段", fmt_int(K["sessions_total"]), "個（session_id，≠人數）", "N=%s｜%s" % (
            fmt_int(K["sessions_total"]), data_range_label(stats))),
        ("整體按讚率", fmt_pct(K["like_rate"]), "讚÷(讚+倒讚)", "分母 %s 筆回饋" % fmt_int(K["like_rate_denominator"])),
    ]
    x = MX
    for label, value, unit, cap in cards:
        kpi_card(slide, x, 1.42, 3.95, 1.66, label, value, unit, cap + "\n" + capture_text(stats))
        x += 4.11
    # 三個發現
    findings = []
    top = RT["top_page"]
    longest = RT["longest_duration"]
    like = RT["like_rate"]
    if has_events(stats):
        findings.append(("頁面熱點", top.get("text") or "尚無可比較的頁面。"))
        findings.append(("停留時間", longest.get("text") or "尚無有效停留時間。"))
    else:
        findings.append(("頁面熱點", "尚無 real 事件（N=0），12/3–12/4 蒐集後才能比較頁面操作量。"))
        findings.append(("停留時間", "尚無有效 page_duration（N=0），不補 0、不推論。"))
    findings.append(("回饋意向", like.get("text") or "尚無回饋資料。"))
    add_rect(slide, MX, 3.28, 5.98, 2.14, fill=LIGHT)
    add_rect(slide, MX, 3.28, 5.98, 0.055, fill=BLUE)
    add_text(slide, MX + 0.16, 3.40, 5.6, 0.28, "三個發現（本次樣本）", size=11.5, color=BLUE, bold=True)
    add_bullets(slide, MX + 0.14, 3.78, 5.66, 1.56, findings, size=9.6, gap=6)
    # 三個建議
    suggestions = [
        ("查詢頁預設常用起訖", "減少重複輸入與來回試錯。"),
        ("結果頁保留篩選與位置", "回到結果時不用重設條件。"),
        ("錯誤訊息寫「怎麼改」", "把 form_invalid 變成可操作的提示。"),
    ]
    add_rect(slide, MX + 6.15, 3.28, 6.08, 2.14, fill=LIGHT)
    add_rect(slide, MX + 6.15, 3.28, 6.08, 0.055, fill=ORANGE)
    add_text(slide, MX + 6.31, 3.40, 5.7, 0.28, "三個建議（待驗證假設，P16 展開）",
             size=11.5, color=ORANGE, bold=True)
    add_bullets(slide, MX + 6.29, 3.78, 5.76, 1.56, suggestions, size=9.6, gap=6)
    # 一句限制
    add_rect(slide, MX, 5.58, BODY_W, 1.08, fill=WHITE, line=ORANGE, radius=0.05, line_width=1.2)
    add_text(slide, MX + 0.18, 5.66, BODY_W - 0.36, 0.9,
             "**一句限制：**N=%s 筆事件、%s 個工作階段，是課堂互訪樣本，只做描述性統計、不宣稱代表母體；"
             "事件≠人，樣本 n<3 不排名優劣。%s" % (
                 fmt_int(K["events_total"]), fmt_int(K["sessions_total"]),
                 "目前 real 事件為 0，數字待 12/3–12/4 蒐集後重跑。" if not has_events(stats) else "",
             ),
             size=10, color=INK, line_spacing=1.22)
    add_notes(slide,
              "三個發現、三個建議與一句限制，先讓評審抓到結論。",
              "事件 N=%s、工作階段 %s、按讚率 %s（分母 %s 筆）；頁面與停留的排名見規則摘要。" % (
                  fmt_int(K["events_total"]), fmt_int(K["sessions_total"]),
                  fmt_pct(K["like_rate"]), fmt_int(K["like_rate_denominator"])),
              "三個建議都是待驗證假設，P17 說明怎麼驗；資料進來前不下因果結論。")
    return slide


# --------------------------------------------------------------------------- #
# P3 網站介紹
# --------------------------------------------------------------------------- #

def slide_p03(prs, stats, idx):
    slide = slide_base(prs, idx, "正文｜網站與功能", "網站介紹：從 Bad UI 分析到可操作的重新設計", kicker="P03")
    add_text(slide, MX, 1.38, 6.2, 0.28, "服務定位與目標使用者", size=12, color=BLUE, bold=True)
    add_bullets(slide, MX, 1.70, 6.2, 1.5, [
        ("重新設計的訂票入口", "把臺鐵原本分散的查詢、比較、訂票、取票流程收斂成單一路徑。"),
        ("目標使用者", "通勤族、返鄉旅客、第一次訂票的學生與需要大字模式的長輩。"),
    ], size=10)
    add_text(slide, MX, 3.12, 6.2, 0.28, "六大功能（期中完成、作業二加偵測）", size=12, color=BLUE, bold=True)
    chips = ["查詢", "班次比較", "票價與優惠", "訂票", "取票", "服務狀態"]
    cw, ch, gap = 1.88, 0.46, 0.15
    for i, label in enumerate(chips):
        col, row = i % 3, i // 3
        add_rect(slide, MX + col * (cw + gap), 3.46 + row * (ch + 0.14), cw, ch,
                 fill=LIGHT2, line=BORDER, radius=0.18)
        add_text(slide, MX + col * (cw + gap), 3.46 + row * (ch + 0.14) + 0.09, cw, 0.28,
                 label, size=11, color=BLUE, bold=True, align=PP_ALIGN.CENTER)
    # 演進
    y_evo = 5.06
    add_rect(slide, MX, y_evo, 2.85, 1.42, fill=LIGHT)
    add_text(slide, MX + 0.14, y_evo + 0.10, 2.6, 0.28, "期中：Redesign", size=10.5, color=BLUE, bold=True)
    add_text(slide, MX + 0.14, y_evo + 0.40, 2.58, 0.95,
             "Bad UI 分析 → A/B/C 三版設計 → 可操作實作（訂票流程）", size=9, color=INK, line_spacing=1.15)
    add_arrow(slide, MX + 2.92, y_evo + 0.72, MX + 3.22, y_evo + 0.72, color=ORANGE)
    add_rect(slide, MX + 3.30, y_evo, 2.90, 1.42, fill=LIGHT)
    add_text(slide, MX + 3.44, y_evo + 0.10, 2.66, 0.28, "作業二：加觀測", size=10.5, color=ORANGE, bold=True)
    add_text(slide, MX + 3.44, y_evo + 0.40, 2.6, 0.95,
             "9 種事件＋回饋＋Neon 落地＋/analytics/ 統計（本報告資料來源）", size=9, color=INK, line_spacing=1.15)
    # 右側首頁
    px, py, pw, ph = 7.15, 1.38, 5.62, 4.42
    add_rect(slide, px, py, pw, ph, fill=LIGHT)
    if not add_picture_fit(slide, ASSETS_IMPL / "01-home-guest.png", px + 0.06, py + 0.06, pw - 0.12, ph - 0.12):
        placeholder_box(slide, px + 0.06, py + 0.06, pw - 0.12, ph - 0.12, "首頁截圖待補")
    add_text(slide, px, py + ph + 0.05, pw, 0.42,
             "首頁（assets/impl/01-home-guest.png，去識別）｜期中成果", size=7.8, color=MUTED,
             align=PP_ALIGN.CENTER)
    add_notes(slide,
              "這個網站是什麼、給誰用、作業二比期中多了什麼。",
              "六大功能與期中成果不變，作業二新增 9 種事件、回饋、Neon 與 /analytics/；首頁截圖為期中實作。",
              "接著用 P4–P7 說明「記了什麼、怎麼記」。")
    return slide


# --------------------------------------------------------------------------- #
# P4 新增功能總覽（架構圖）
# --------------------------------------------------------------------------- #

def _arch_box(slide, x, y, w, h, title, sub, fill=LIGHT, line=BORDER, title_color=BLUE):
    add_rect(slide, x, y, w, h, fill=fill, line=line, radius=0.08, line_width=1.0)
    add_text(slide, x + 0.08, y + 0.10, w - 0.16, 0.30, title, size=10.5, color=title_color,
             bold=True, align=PP_ALIGN.CENTER)
    add_text(slide, x + 0.08, y + 0.42, w - 0.16, h - 0.48, sub, size=8.2, color=MUTED,
             align=PP_ALIGN.CENTER, line_spacing=1.05)


def slide_p04(prs, stats, idx):
    slide = slide_base(prs, idx, "正文｜新增功能", "新增功能總覽：從瀏覽、回饋到 Neon 與統計", kicker="P04")

    # ARCH-1：draw.io 系統資料流圖（assets/hw2/arch1-system-flow.drawio）。
    # 找不到 PNG 時退回原本的方塊圖，確保簡報仍可產生。
    flow_img = ASSETS_HW2 / "arch1-system-flow.png"
    if add_picture_fit(slide, flow_img, MX, 1.40, BODY_W, 5.00, border=False):
        # 依使用者指示：P4 不顯示 ARCH-1 圖說，維持畫面乾淨。
        pass
    else:
        print("[warn] assets/hw2/arch1-system-flow.png not found; P4 fallback to native diagram", file=sys.stderr)
        rows = [
            (1.52, "前端：static/js/tracker.js", "9 種事件、page_view、\n離頁 sendBeacon", "POST /api/events/",
             "JSON＋X-CSRFToken；\nbeacon 走 csrf_exempt", "後端：railway/tracking_api.py",
             "6 必填驗證、event_id 去重、\n400 錯誤碼", "UIEvent → Neon", "欄位契約見 P5"),
            (2.98, "前端：static/js/feedback.js", "讚／倒讚＋文字，\n綁 page_id", "POST /api/feedback/",
             "rating 枚舉、\n意見 1–2000 字", "後端：railway/tracking_api.py",
             "成功回 {success,id}；\n失敗保留輸入", "Feedback → Neon", "Admin 唯讀檢視"),
        ]
        for y, t1, s1, t2, s2, t3, s3, t4, s4 in rows:
            _arch_box(slide, 0.55, y, 3.05, 1.18, t1, s1)
            add_arrow(slide, 3.66, y + 0.59, 3.94, y + 0.59)
            _arch_box(slide, 4.00, y, 2.10, 1.18, t2, s2, fill=LIGHT)
            add_arrow(slide, 6.16, y + 0.59, 6.44, y + 0.59)
            _arch_box(slide, 6.50, y, 2.75, 1.18, t3, s3)
            add_arrow(slide, 9.31, y + 0.59, 9.59, y + 0.59)
            _arch_box(slide, 9.65, y, 3.13, 1.18, t4, s4, fill=LIGHT2, title_color=ORANGE)
        # 統計層
        y = 4.44
        _arch_box(slide, 0.55, y, 3.05, 1.18, "/analytics/（公開唯讀）", "KPI＋5 張圖＋CSV/JSON；\n不含 session_id／原文", title_color=ORANGE)
        add_arrow(slide, 3.66, y + 0.59, 3.94, y + 0.59, color=BLUE)
        _arch_box(slide, 4.00, y, 3.55, 1.18, "railway/analytics.py", "build_report()／chart_payload()\nphase 篩選、缺資料不補 0")
        add_arrow(slide, 7.61, y + 0.59, 7.89, y + 0.59, color=BLUE)
        _arch_box(slide, 7.95, y, 2.55, 1.18, "scripts/hw2_stats.py", "本報告唯一數字來源 →\nbuild/hw2_stats.json")
        add_arrow(slide, 10.56, y + 0.59, 10.84, y + 0.59, color=BLUE)
        _arch_box(slide, 10.90, y, 1.88, 1.18, "PPT 產生器", "只讀 JSON、\n不重算數字", title_color=ORANGE)
        add_text(slide, MX, 5.80, BODY_W, 0.28, "三個設計決策（把「記了什麼」講清楚）", size=11,
                 color=BLUE, bold=True)
        add_bullets(slide, MX, 6.10, BODY_W, 0.65, [
            ("匿名 CSRF 通道", "一般事件帶 X-CSRFToken；離頁 beacon 走 csrf_exempt 端點並驗 Origin（契約 §5）。"),
            ("去重與重送", "event_id 是 DB 唯一鍵；sessionStorage 佇列重送沿用同一 event_id，不新增列。"),
            ("隱私界線", "只收匿名 session_id、page_id、事件、評分與文字；不存搜尋原文、姓名、IP。"),
        ], size=8.6, gap=2)

    add_notes(slide,
              "作業二新增了什麼、資料怎麼從瀏覽、查詢、回饋走到資料庫與統計頁。",
              "四段流程：瀏覽／查詢 → 評論／回饋 → 傳送、驗證與落地 → 統計與報告；圖為簡化版，API 欄位、CSRF、去重等技術細節在 P5–P7 與附錄 C。",
              "接著拆開事件模型（P5）、停留時間量法（P6）與回饋（P7）。")
    return slide


# --------------------------------------------------------------------------- #
# P5 事件模型
# --------------------------------------------------------------------------- #

def slide_p05(prs, stats, idx):
    slide = slide_base(prs, idx, "正文｜事件契約", "事件模型：9 種事件、6 個必填欄位、14 個 page_id", kicker="P05")
    rows = []
    colors = {}
    r = 0
    for group, events in GROUP_ORDER:
        for key, label, when, data in events:
            rows.append([group, label, when, data])
            r += 1
    add_table(slide, MX, 1.40, 8.55, 4.62,
              ["族群", "事件", "何時送出", "data 欄位（不存個資）"],
              rows, [1.15, 1.35, 3.55, 2.5], font_size=8.2, header_size=8.8,
              align=[PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT],
              first_col_bold=True)
    # 右側欄位面板
    px, pw = 9.25, 3.53
    add_rect(slide, px, 1.40, pw, 4.62, fill=LIGHT)
    add_text(slide, px + 0.16, 1.52, pw - 0.3, 0.26, "6 個必填欄位（缺一 400）", size=10, color=BLUE, bold=True)
    fields = ["event_id（uuid4，唯一）", "session_id（工作階段）", "seq（同 session 遞增）",
              "event_type（9 取 1）", "page_id（白名單）", "occurred_at（含時區）"]
    yy = 1.82
    for f in fields:
        add_rect(slide, px + 0.16, yy, pw - 0.32, 0.29, fill=WHITE, line=BORDER, radius=0.15)
        add_text(slide, px + 0.22, yy + 0.055, pw - 0.44, 0.22, "• " + f, size=8.2, color=INK)
        yy += 0.335
    add_text(slide, px + 0.16, yy + 0.06, pw - 0.3, 0.26, "選填：target_id、ui_version、test_phase、data（≤2 KB）",
             size=7.6, color=MUTED, line_spacing=1.1)
    add_text(slide, px + 0.16, yy + 0.52, pw - 0.3, 0.26, "page_id：13 頁白名單＋analytics", size=9.4, color=BLUE, bold=True)
    add_text(slide, px + 0.16, yy + 0.78, pw - 0.28, 0.72,
             "home、search、results、compare、fares、carriage、ticket、passenger、complete、status、"
             "my_bookings、profile、login／signup；未列回 unknown。", size=7.6, color=INK, line_spacing=1.12)
    # 底部隱私
    add_rect(slide, MX, 6.14, BODY_W, 0.58, fill=WHITE, line=ORANGE, radius=0.05, line_width=1.1)
    add_text(slide, MX + 0.16, 6.20, BODY_W - 0.32, 0.46,
             "**隱私邊界：**search 只記 keyword_length／result_count，不存搜尋原文；不收姓名、學號、Email、IP；"
             "?track=0 可完全停用追蹤，?track=debug 僅 staff／DEBUG 可見。",
             size=9, color=INK, line_spacing=1.16)
    add_notes(slide,
              "我們記了什麼、欄位長什麼樣、page_id 怎麼對應到 13 個頁面。",
              "9 種事件分瀏覽、查詢、表單三族；6 個必填欄位缺一即 400；測試階段用 test_phase 與 ui_version 隔離。",
              "P6 只拆其中一個最難量的欄位：可見時間。")
    return slide


# --------------------------------------------------------------------------- #
# P6 停留時間怎麼量
# --------------------------------------------------------------------------- #

def slide_p06(prs, stats, idx):
    slide = slide_base(prs, idx, "正文｜停留時間", "停留時間怎麼量：performance.now() 分段累計到有效 n", kicker="P06")
    steps = [
        ("1", "起算", "頁面可見時\nperformance.now() 記起點"),
        ("2", "分段累計", "visibilitychange：\nhidden 暫停、visible 續計"),
        ("3", "結算送出", "pagehide／hidden／stop\n送 page_duration"),
        ("4", "附帶 data", "visible_ms（整數毫秒）\n＋ reason"),
        ("5", "有效性檢查", "可轉正整數才納入平均；\n其餘略過、不補 0"),
    ]
    x = MX
    bw = 2.245
    for num, head, detail in steps:
        add_rect(slide, x, 1.40, bw, 1.42, fill=LIGHT if num != "5" else LIGHT2,
                 line=BORDER, radius=0.06)
        add_rect(slide, x + 0.12, 1.50, 0.34, 0.34, fill=BLUE if num != "5" else ORANGE, line=None, radius=0.5)
        add_text(slide, x + 0.12, 1.545, 0.34, 0.22, num, size=10, color=WHITE, bold=True,
                 align=PP_ALIGN.CENTER)
        add_text(slide, x + 0.54, 1.54, bw - 0.62, 0.26, head, size=10.5, color=BLUE if num != "5" else ORANGE, bold=True)
        add_text(slide, x + 0.14, 1.92, bw - 0.26, 0.80, detail, size=7.9, color=INK, line_spacing=1.12)
        if num != "5":
            add_arrow(slide, x + bw + 0.01, 2.11, x + bw + 0.10, 2.11, color=MUTED, width=1.2)
        x += bw + 0.13
    # 左：Admin 截圖
    px, py, pw, ph = MX, 3.12, 5.35, 2.42
    add_rect(slide, px, py, pw, ph, fill=LIGHT)
    if not add_picture_fit(slide, ASSETS_HW2 / "admin-page-duration.png", px + 0.06, py + 0.06, pw - 0.12, ph - 0.12):
        placeholder_box(slide, px + 0.06, py + 0.06, pw - 0.12, ph - 0.12,
                        "Admin 單筆原始紀錄（visible_ms、reason）", PLACEHOLDER_SUB)
    add_text(slide, px, py + ph + 0.05, pw, 0.44,
             "佐證：Django Admin 單筆 UIEvent｜來源：Neon production｜擷取 %s" % stats["meta"]["generated_at_label"],
             size=7.4, color=MUTED, line_spacing=1.05)
    # 右：規則
    insight_panel(slide, 6.15, 3.12, 6.63, 2.42, "有效值規則與限制", [
        ("有效值", "visible_ms 需可轉正整數；0、負數、缺欄位、布林一律視為無效。"),
        ("缺資料≠0", "沒有 page_duration 的頁面不出現在圖上，不以 0 代替，也不合併頁面。"),
        ("漏收風險", "直接關分頁可能漏送；以「有效筆數」呈現，不猜測補值（P13 附 n）。"),
    ], size=9.2)
    add_rect(slide, MX, 6.10, BODY_W, 0.56, fill=WHITE, line=ORANGE, radius=0.05, line_width=1.1)
    add_text(slide, MX + 0.16, 6.18, BODY_W - 0.32, 0.44,
             "**一筆的追回方式：**用 Admin／Neon 依 event_id 找到同一筆 page_duration，核對 visible_ms 與 reason；"
             "報告至少抽查 3 張圖用 Admin 同條件數回（assets/hw2/）。", size=9, color=INK, line_spacing=1.15)
    add_notes(slide,
              "停留時間是怎麼量出來的、為什麼不是每個頁面都有平均。",
              "可見時間以 performance.now() 分段累計、離頁結算；只有可轉正整數的 visible_ms 進入平均，本頁沒有數字（口徑頁）。",
              "P13 會逐頁標有效 n；n 太小的頁面只描述、不排名。")
    return slide


# --------------------------------------------------------------------------- #
# P7 回饋功能
# --------------------------------------------------------------------------- #

def slide_p07(prs, stats, idx):
    slide = slide_base(prs, idx, "正文｜回饋功能", "回饋功能：每頁都能投票與留言，失敗不丟輸入", kicker="P07")
    add_bullets(slide, MX, 1.44, 5.95, 4.6, [
        ("讚／倒讚兩鍵", "綁定目前頁面的 page_id，與事件同一套 page_id 白名單。"),
        ("文字意見 1–2000 字", "可只投票不留言；送出去頭尾空白後長度 1–2000 字。"),
        ("成功回傳 id", "API 回 {success:true,id}；畫面顯示感謝與流水號，可回查。"),
        ("失敗保留輸入", "驗證失敗或網路錯誤都不清空，按鈕恢復可按、可直接重試。"),
        ("無障礙與大字", "鍵盤可操作、aria-live 播報狀態、大字模式不破版（390px 手機亦同）。"),
        ("Admin 唯讀", "後台只看不改；公開區不出現任何意見原文（契約 §7）。"),
    ], size=10, gap=7)
    # 兩張截圖
    slots = [
        ("feedback-form.png", "前台回饋表單（讚／倒讚＋文字）", 1.42, 2.02),
        ("feedback-success.png", "送出成功畫面（回傳 id）", 3.86, 2.02),
    ]
    for name, label, y, h in slots:
        px, pw = 6.80, 5.98
        add_rect(slide, px, y, pw, h, fill=LIGHT)
        if not add_picture_fit(slide, ASSETS_HW2 / name, px + 0.06, y + 0.06, pw - 0.12, h - 0.12):
            placeholder_box(slide, px + 0.06, y + 0.06, pw - 0.12, h - 0.12, label, PLACEHOLDER_SUB)
        add_text(slide, px, y + h + 0.02, pw, 0.22,
                 "截圖：%s｜assets/hw2/%s｜擷取 %s" % (label, name, stats["meta"]["generated_at_label"]),
                 size=7.0, color=MUTED, line_spacing=1.0)
    add_rect(slide, MX, 6.14, BODY_W, 0.54, fill=LIGHT)
    add_text(slide, MX + 0.16, 6.21, BODY_W - 0.32, 0.42,
             "**回饋是第二種訊號：**事件告訴我們「做了什麼」，回饋告訴我們「感受如何」；兩者都綁 page_id，才能在 P14 對照。",
             size=9, color=INK, line_spacing=1.12)
    add_notes(slide,
              "回饋功能長什麼樣、送出去之後發生什麼事。",
              "每頁可投票與留言；成功回傳 id、失敗保留輸入；截圖為 assets/hw2/ 的驗收圖（目前 %s）。" %
              ("待 12/3 補件" if not (ASSETS_HW2 / "feedback-form.png").exists() else "已補"),
              "P8 看四項 KPI 的實際數字；P14 把回饋與頁面事件對照。")
    return slide


# --------------------------------------------------------------------------- #
# P8 資料蒐集結果（KPI）
# --------------------------------------------------------------------------- #

def slide_p08(prs, stats, idx):
    K = stats["kpi"]
    M = stats["meta"]
    slide = slide_base(prs, idx, "正文｜資料蒐集", "資料蒐集結果：四項 KPI、樣本期間與口徑宣告", kicker="P08")
    dist = M["phase_distribution"]
    phase_text = "real %d／acceptance %d／dev %d／空 %d" % (
        dist["real"], dist["acceptance"], dist["dev"], dist["empty"])
    ui_text = "、".join("%s：%s" % (item["ui_version"] or "（空）", fmt_int(item["count"]))
                        for item in M["ui_version"]) or "—"
    cards = [
        ("KPI-1 事件總筆數", fmt_int(K["events_total"]), "筆", "N=%s｜單位：筆\n%s" % (
            fmt_int(K["events_total"]), capture_text(stats))),
        ("KPI-2 不同工作階段", fmt_int(K["sessions_total"]), "個（≠人數）", "N=%s｜單位：工作階段\n%s" % (
            fmt_int(K["sessions_total"]), capture_text(stats))),
        ("KPI-3 讚", fmt_int(K["likes"]), "筆回饋", "分母 %s 筆回饋\n%s" % (
            fmt_int(K["feedback_total"]), capture_text(stats))),
        ("KPI-4 倒讚", fmt_int(K["dislikes"]), "筆回饋", "分母 %s 筆回饋\n%s" % (
            fmt_int(K["feedback_total"]), capture_text(stats))),
    ]
    x = MX
    cw = (BODY_W - 3 * 0.12) / 4.0
    for accent, (label, value, unit, cap) in zip((BLUE, BLUE, GREEN, RED), cards):
        kpi_card(slide, x, 1.40, cw, 1.62, label, value, unit, cap, accent=accent)
        x += cw + 0.12
    rows = [
        ["整體按讚率", fmt_pct(K["like_rate"]),
         "讚÷(讚＋倒讚)＝%s÷%s" % (fmt_int(K["likes"]), fmt_int(K["like_rate_denominator"]))],
        ["有效 page_duration", "%s 筆" % fmt_int(K["valid_page_duration_n"]),
         "只算 data.visible_ms 可轉正整數；無效值略過、不補 0"],
        ["回饋率", fmt_pct(K["feedback_per_session"]),
         "回饋筆數÷工作階段數×100＝%s÷%s×100（顯示為百分比，衍生指標）" % (fmt_int(K["feedback_total"]), fmt_int(K["sessions_total"]))],
        ["資料區間", data_range_label(stats), "occurred_at 最小–最大（Asia/Taipei）"],
        ["回饋區間", stats["meta"]["feedback_range"]["label"], "Feedback.created_at（Feedback 無 test_phase）"],
        ["test_phase 分布", phase_text, "全表統計，不受 --phase 影響"],
        ["ui_version", ui_text, "版本隔離，避免新舊介面混算"],
    ]
    add_table(slide, MX, 3.24, 7.95, 2.72,
              ["指標", "數值", "口徑與分母"],
              rows, [1.55, 1.75, 4.65], font_size=8.2, header_size=8.6,
              align=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.LEFT], first_col_bold=True)
    insight_panel(slide, 8.66, 3.24, 4.12, 2.72, "口徑宣告（先講限制）", [
        ("事件≠人", "sessions 是工作階段，不是人數；一人可多個 session。"),
        ("缺資料不補 0", "平均停留與回饋只列有資料的頁面。"),
        ("回饋不分 phase", "Feedback 沒有 test_phase，回饋統計為全表。"),
        ("樣本小不排名", "n<3 只描述現況、不排名優劣。"),
    ], size=8.8, accent=ORANGE)
    add_figure_caption(slide, MX, 6.08, BODY_W,
                       "四項 KPI 與 P9–P14 圖表同源：scripts/hw2_stats.py 讀 Neon，/analytics/ 以同一支 railway/analytics.py 呈現｜"
                       + fig_caption(stats, K["events_total"], "事件"))
    add_notes(slide,
              "這次到底收到多少資料、樣本期間多長、口徑怎麼宣告。",
              "事件 N=%s、工作階段 %s、讚 %s／倒讚 %s（按讚率 %s，分母 %s）、有效停留 %s 筆。" % (
                  fmt_int(K["events_total"]), fmt_int(K["sessions_total"]), fmt_int(K["likes"]),
                  fmt_int(K["dislikes"]), fmt_pct(K["like_rate"]), fmt_int(K["like_rate_denominator"]),
                  fmt_int(K["valid_page_duration_n"])),
              "接著逐張看圖；每張圖都附 N、單位、來源與擷取時間，數字可回 /analytics/ 與 Admin 對帳。")
    return slide


# --------------------------------------------------------------------------- #
# 圖表頁共用：左圖右解讀
# --------------------------------------------------------------------------- #

def _chart_page(prs, stats, idx, section, title, kicker, asset, unit, n, chart_fn,
                insight_title, insight_items, fig_tag, empty_label="尚無資料（N=0）",
                extra="", chart_w=8.35, chart_h=4.42):
    slide = slide_base(prs, idx, section, title, kicker=kicker)
    figure_block(slide, stats, asset, MX, 1.40, chart_w, chart_h, unit, n,
                 chart_fn=chart_fn, empty_label=empty_label, extra=extra, fig_tag=fig_tag)
    insight_panel(slide, MX + chart_w + 0.18, 1.40, BODY_W - chart_w - 0.18, chart_h + 0.62,
                  insight_title, insight_items, size=9.0)
    return slide


def slide_p09(prs, stats, idx):
    F1 = stats["fig1_daily"]
    # 以 _cur_slide 傳遞目前投影片給原生圖表（figure_block 內才決定要不要畫圖）
    chart_fn = lambda: add_line_chart(_cur_slide[0], MX, 1.40, 8.35, 4.42,
                                      F1["labels"], F1["values"], "每日事件數", BLUE)
    slide = slide_base(prs, idx, "正文｜圖表 1／6", "每日操作趨勢：尖峰與冷啟動都要標註", kicker="P09")
    _cur_slide[0] = slide
    figure_block(slide, stats, "fig1.png", MX, 1.40, 8.35, 4.42, "事件數", F1["n"],
                 chart_fn=chart_fn, fig_tag="FIG-1")
    items = [
        ("看什麼", "每天的事件量；折線上升不等於使用者變多，是操作變多。"),
        ("尖峰", "課堂測試與互訪時段會出現人為尖峰，圖上要標註「不是自然流量」。"),
        ("冷啟動", "Render 免費方案首次喚醒 30–60 秒，會拉長停留、拉高跳出（P17）。"),
    ]
    if not has_events(stats):
        items.insert(0, ("目前", "real 階段 N=0，尚無日期可畫；12/3–12/4 蒐集後重跑。"))
    insight_panel(slide, MX + 8.53, 1.40, BODY_W - 8.53, 5.04, "看什麼／怎麼判讀", items, size=9.0)
    add_notes(slide,
              "每天的操作量長什麼樣，哪幾天不能當自然流量看。",
              "圖為每日事件數；N=%s、%s 天有資料（目前 real N=0，待 12/3–12/4）。" % (
                  fmt_int(F1["n"]), F1["day_count"]),
              "P17 的驗證會排除喚醒樣本；尖峰日只描述、不外推趨勢。")
    return slide


def slide_p10(prs, stats, idx):
    F2 = stats["fig2_event_types"]
    labels = list(reversed(F2["labels"]))
    values = list(reversed(F2["values"]))
    n = F2["n"]
    chart_fn = lambda: add_bar_chart(_cur_slide[0], MX, 1.40, 8.35, 4.42,
                                     labels, values, "事件數", horizontal=True, base_font=8.5)
    slide = slide_base(prs, idx, "正文｜圖表 2／6", "事件類型排行：9 種事件的分布", kicker="P10")
    _cur_slide[0] = slide
    figure_block(slide, stats, "fig2.png", MX, 1.40, 8.35, 4.42, "事件數", n,
                 chart_fn=chart_fn, fig_tag="FIG-2")
    top3 = sorted([(F2["labels"][i], F2["values"][i]) for i in range(len(F2["labels"]))],
                  key=lambda item: -item[1])[:3]
    top_text = "、".join("%s %s 筆" % (label, fmt_int(value)) for label, value in top3 if value) or "尚無資料"
    insight_panel(slide, MX + 8.53, 1.40, BODY_W - 8.53, 5.04, "看什麼／不能怎麼解讀", [
        ("看什麼", "9 種事件的比例：操作集中在瀏覽、搜尋、篩選還是表單。"),
        ("現在最多", top_text + "（N=%s）。" % fmt_int(n)),
        ("不能解讀", "這是事件數不是人數；一頁可產生 page_view＋多個 click＋duration。"),
        ("總和檢查", "9 種事件總和＝KPI-1；對不上就是口徑或篩選條件有問題。"),
    ], size=9.0)
    add_notes(slide,
              "使用者在網站上做了哪些種類的動作、集中在哪裡。",
              "9 種事件中目前最多的是 %s；事件總和 N=%s，與 KPI-1 一致。" % (top_text, fmt_int(n)),
              "P12 再拆到頁面層級；但不能把事件數當使用人數，P17 會說明樣本限制。")
    return slide


def slide_p11(prs, stats, idx):
    NAV = stats["fig3_nav_targets"]
    labels = list(reversed(NAV["labels"]))
    values = list(reversed(NAV["values"]))
    chart_fn = lambda: add_bar_chart(_cur_slide[0], MX, 1.40, 8.35, 4.42,
                                     labels, values, "nav_click 次數", horizontal=True, base_font=8.2)
    slide = slide_base(prs, idx, "正文｜圖表 3／6（選配）", "入口與導覽排行：入口好不好找的第一個線索", kicker="P11")
    _cur_slide[0] = slide
    figure_block(slide, stats, "fig3.png", MX, 1.40, 8.35, 4.42, "事件數（nav_click）", NAV["n"],
                 chart_fn=chart_fn, fig_tag="FIG-3",
                 empty_label="尚無 nav_click 資料（N=0）")
    rows = [[label, fmt_int(value)] for label, value in
            list(zip(NAV["labels"], NAV["values"]))[:8]]
    extra = "｜其他 %s 筆" % fmt_int(NAV["other_count"]) if NAV["other_count"] else ""
    insight_panel(slide, MX + 8.53, 1.40, BODY_W - 8.53, 5.04, "看什麼／怎麼用", [
        ("看什麼", "nav_click × target_id 前 8 名：哪個入口被走最多。"),
        ("入口難找線索", "首頁卡片 vs 導覽列若同目的地差距大，代表一側入口不明顯。"),
        ("target_id 缺口", "空白或不明 target 多，表示元素沒補 data-track，列入待補清單。"),
        ("替代呈現", "若 /analytics/ 無此區塊，報告改以表格呈現並標實際來源（規劃 §9 備案）。"),
    ], size=8.8)
    add_notes(slide,
              "使用者從哪個入口進站、入口是否好找。",
              "nav_click 共 N=%s 筆，前 8 名見圖；其他 %s 筆%s。" % (
                  fmt_int(NAV["n"]), fmt_int(NAV["other_count"]), extra),
              "入口排行只是線索，還要對照 P12 的頁面事件與 P13 的停留時間才敢下判斷。")
    return slide


def slide_p12(prs, stats, idx):
    F3 = stats["fig3_pages"]
    labels = list(reversed(F3["labels"]))
    values = list(reversed(F3["values"]))
    chart_fn = lambda: add_bar_chart(_cur_slide[0], MX, 1.40, 8.35, 4.42,
                                     labels, values, "事件數", horizontal=True, base_font=8.0)
    slide = slide_base(prs, idx, "正文｜圖表 4／6", "各頁面使用情況：13 頁的事件數", kicker="P12")
    _cur_slide[0] = slide
    figure_block(slide, stats, "fig4.png", MX, 1.40, 8.35, 4.42, "事件數", F3["n"],
                 chart_fn=chart_fn, fig_tag="FIG-4")
    insight_panel(slide, MX + 8.53, 1.40, BODY_W - 8.53, 5.04, "看什麼／不能怎麼解讀", [
        ("看什麼", "13 頁白名單的事件數，找出操作密集的頁面。"),
        ("不是瀏覽次數", "同一頁可有多種事件；page_view 才是瀏覽次數。"),
        ("未識別頁面", "page_id 不在白名單會顯示「未識別頁面（id）」，要回頭補映射。"),
        ("目前頁數", "有事件的頁面 %s 頁、事件 %s 筆。" % (fmt_int(F3["page_count"]), fmt_int(F3["n"]))),
    ], size=9.0)
    add_notes(slide,
              "哪些頁面被操作最多、有沒有頁面完全沒被走到。",
              "有事件的頁面 %s 頁、共 %s 筆；最多的是「%s」。" % (
                  fmt_int(F3["page_count"]), fmt_int(F3["n"]),
                  F3["labels"][0] if F3["labels"] else "尚無資料"),
              "P13 對照停留時間：操作多但停留短，可能代表反覆試錯。")
    return slide


def slide_p13(prs, stats, idx):
    F4 = stats["fig4_duration"]
    labels = list(reversed(F4["labels"]))
    values = list(reversed(F4["values"]))
    chart_fn = lambda: add_bar_chart(_cur_slide[0], MX, 1.40, 7.75, 4.42,
                                     labels, values, "平均可見秒數", horizontal=True, base_font=8.2)
    slide = slide_base(prs, idx, "正文｜圖表 5／6", "平均可見時間：只算有效值，逐頁標 n", kicker="P13")
    _cur_slide[0] = slide
    figure_block(slide, stats, "fig5.png", MX, 1.40, 7.75, 4.42, "秒", F4["valid_n"],
                 chart_fn=chart_fn, fig_tag="FIG-5",
                 empty_label="尚無有效停留時間（N=0）")
    rows = []
    for i in range(min(8, len(F4["labels"]))):
        rows.append([F4["labels"][i], "%.1f 秒" % F4["values"][i], fmt_int(F4["n"][i])])
    add_text(slide, 8.50, 1.40, 4.28, 0.28, "逐頁平均與有效 n（前 8 名）", size=10, color=BLUE, bold=True)
    # 緊湊列高：表頭 0.40in、資料列 0.44in（不再把 2 筆資料撐成 3 列高）
    add_table(slide, 8.50, 1.72, 4.28, 2.55, ["頁面", "平均", "有效 n"], rows,
              [2.25, 1.0, 0.85], font_size=8.6, header_size=8.6,
              align=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER], compact=True)
    table_h = compact_table_height(len(rows), 2.55)
    note_y = 1.72 + table_h + 0.10
    if int(F4["page_count"]) < 13:
        note = "其餘頁面有效 n=0，不列入（缺資料不補 0）；本表僅列前 8 名。"
    else:
        note = "本表僅列前 8 名；13 頁完整數字見 /analytics/ 與 build/hw2_stats.json。"
    add_text(slide, 8.50, note_y, 4.28, 0.46, note, size=8.0, color=MUTED, line_spacing=1.15)
    add_figure_caption(slide, 8.50, note_y + 0.48, 4.28,
                       "口徑：page_duration 且 data.visible_ms 可轉正整數；"
                       "平均＝總毫秒÷有效 n；缺資料的頁面不在表上、不以 0 代替。", size=7.2)
    # 表格下方補「看圖重點」，避免緊湊列高後右側留白（數字全部取自 JSON）
    panel_y = note_y + 1.05
    add_rect(slide, 8.50, panel_y, 4.28, BODY_BOTTOM - panel_y, fill=LIGHT)
    add_rect(slide, 8.50, panel_y, 4.28, 0.05, fill=ORANGE)
    add_text(slide, 8.66, panel_y + 0.12, 3.96, 0.26, "看圖重點（本次樣本）", size=10, color=ORANGE, bold=True)
    focus_items = []
    if rows:
        focus_items.append(("有效樣本", "只有 %d 頁、N=%s 筆（page_duration 且 visible_ms 可轉正整數）。" % (
            int(F4["page_count"]), fmt_int(F4["valid_n"]))))
        if len(rows) >= 2:
            focus_items.append(("最久與其次", "「%s」%.1f 秒（n=%s）；其次「%s」%.1f 秒（n=%s）。" % (
                rows[0][0], F4["values"][0], rows[0][2],
                rows[1][0], F4["values"][1], rows[1][2])))
        else:
            focus_items.append(("最久", "「%s」%.1f 秒（n=%s）。" % (
                rows[0][0], F4["values"][0], rows[0][2])))
    else:
        focus_items.append(("有效樣本", "目前沒有可轉正整數的 visible_ms（N=0）。"))
    focus_items.append(("解讀界線", "其餘頁面沒有有效值代表「沒收到」，不是 0 秒；樣本 n<3 只描述、不排名。"))
    add_bullets(slide, 8.66, panel_y + 0.44, 3.96, BODY_BOTTOM - panel_y - 0.52, focus_items,
                size=8.6, gap=4)
    add_notes(slide,
              "每個頁面平均被看多久、這個平均可信到什麼程度。",
              "有效停留 N=%s 筆、%s 頁；最長為「%s」%s 秒（有效 n=%s）。" % (
                  fmt_int(F4["valid_n"]), fmt_int(F4["page_count"]),
                  F4["labels"][0] if F4["labels"] else "尚無資料",
                  ("%.1f" % F4["values"][0]) if F4["values"] else "—",
                  fmt_int(F4["n"][0]) if F4["n"] else "0"),
              "n 太小的頁面只描述不排名；停留長可能是閱讀，也可能是找不到，需搭配 P14 回饋。")
    return slide


def slide_p14(prs, stats, idx):
    F5 = stats["fig5_feedback"]
    labels = list(reversed(F5["labels"]))
    likes = list(reversed(F5["like"]))
    dislikes = list(reversed(F5["dislike"]))
    def chart_fn():
        # 頁數少時用直立分組長條（單一類別的橫向長條會撐滿整張圖、不易讀）
        add_grouped_bar(_cur_slide[0], MX, 1.40, 7.55, 4.42, labels,
                        [("讚", likes, BLUE), ("倒讚", dislikes, ORANGE)],
                        base_font=8.4, horizontal=len(labels) > 2)
    slide = slide_base(prs, idx, "正文｜圖表 6／6", "回饋比較：各頁 like／dislike 與分母", kicker="P14")
    _cur_slide[0] = slide
    figure_block(slide, stats, "fig6.png", MX, 1.40, 7.55, 4.42, "回饋筆數", F5["n"],
                 chart_fn=chart_fn, fig_tag="FIG-6",
                 empty_label="尚無回饋資料（N=0）")
    # 文字回饋分類表（人工編碼）
    add_text(slide, 8.30, 1.40, 4.48, 0.28, "文字回饋分類（T-1，人工編碼）", size=10, color=BLUE, bold=True)
    texts = stats.get("feedback_texts", {}).get("rows", [])
    rows = []
    for item in texts[:5]:
        comment = item.get("comment") or "（未留言）"
        if len(comment) > 26:
            comment = comment[:26] + "…"
        rows.append([item["page_label"], item["rating_label"], comment, item["coding"]])
    if not rows:
        add_rect(slide, 8.30, 1.72, 4.42, 2.55, fill=LIGHT)
        placeholder_box(slide, 8.36, 1.78, 4.30, 2.43, "尚無文字回饋（N=0）",
                        "12/3–12/4 蒐集後由組員人工編碼；報表不自動判斷語氣")
    else:
        add_table(slide, 8.30, 1.72, 4.42, 2.55, ["頁面", "評分", "意見摘要", "分類"], rows,
                  [1.05, 0.62, 2.0, 0.85], font_size=7.6, header_size=7.8,
                  align=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.CENTER])
    add_figure_caption(slide, 8.30, 4.34, 4.42,
                       "分母＝該頁讚＋倒讚；Feedback 無 test_phase，為全表統計；"
                       "n<3 的頁面只描述、不比較優劣。", size=7.2)
    add_notes(slide,
              "使用者按讚還是倒讚、哪個頁面被抱怨最多。",
              "回饋 N=%s 筆、%s 頁；按讚率 %s（分母 %s 筆）。" % (
                  fmt_int(F5["n"]), fmt_int(F5["page_count"]), fmt_pct(stats["kpi"]["like_rate"]),
                  fmt_int(stats["kpi"]["like_rate_denominator"])),
              "文字意見由組員人工編碼後才進結論；回饋樣本比事件更小，不能外推。")
    return slide


# --------------------------------------------------------------------------- #
# P15 交叉解讀
# --------------------------------------------------------------------------- #

def _page_lookup(stats):
    pages = stats["fig3_pages"]
    durations = stats["fig4_duration"]
    lookup = {}
    for i, pid in enumerate(pages["page_ids"]):
        lookup[pid] = {"count": pages["values"][i], "label": pages["labels"][i],
                       "avg": None, "n": 0}
    for i, pid in enumerate(durations["page_ids"]):
        lookup.setdefault(pid, {"count": 0, "label": durations["labels"][i], "avg": None, "n": 0})
        lookup[pid]["avg"] = durations["values"][i]
        lookup[pid]["n"] = durations["n"][i]
    return lookup


def slide_p15(prs, stats, idx):
    slide = slide_base(prs, idx, "正文｜交叉解讀", "交叉解讀：把五張圖收斂成三條線索（觀察 vs 推測）", kicker="P15")
    lookup = _page_lookup(stats)
    results = lookup.get("results", {})
    search = lookup.get("search", {})
    xt = stats["cross_tab"]
    form_invalid = stats["fig2_event_types"]["values"][7] if len(stats["fig2_event_types"]["values"]) > 7 else 0
    rows = []
    def metric(page, name):
        if not page:
            return "待資料"
        if page.get("avg") is not None:
            return "%s：%s 筆事件、平均 %.1f 秒（n=%s）" % (
                name, fmt_int(page["count"]), page["avg"], fmt_int(page["n"]))
        return "%s：%s 筆事件（無有效停留）" % (name, fmt_int(page["count"]))
    evidence_prefix = "" if has_events(stats) else "（目前 N=0，以下為判讀框架，待資料驗證）"
    if has_events(stats):
        obs1 = metric(search, "查詢表單") + "；" + metric(results, "查詢結果")
        obs2 = "查詢結果頁 filter_change %s 筆、page_view %s 筆" % (
            fmt_int(_cross_value(stats, "results", "filter_change")),
            fmt_int(_cross_value(stats, "results", "page_view")))
        obs3 = "form_invalid 共 %s 筆（form_validated %s 筆）" % (
            fmt_int(form_invalid), fmt_int(_event_value(stats, "form_validated")))
    else:
        obs1 = "尚無 real 事件（N=0），12/3–12/4 蒐集後才能比較查詢與結果頁。"
        obs2 = "尚無 real 事件（N=0），filter_change／page_view 待蒐集後填入。"
        obs3 = "尚無 real 事件（N=0），form_invalid／form_validated 待蒐集後填入。"
    rows.append([
        "線索 1｜查詢反覆試錯",
        obs1,
        "P12 頁面事件、P13 有效 n",
        "%s 操作多但停留短 → 可能在反覆改條件；需用 filter_change 次數與任務成功率驗證。" % evidence_prefix,
    ])
    rows.append([
        "線索 2｜結果頁難回到原狀態",
        obs2,
        "P10 事件類型、P15 交叉表",
        "%s 篩選次數高可能是條件被清掉或對照困難；改善後看 filter_change 是否下降。" % evidence_prefix,
    ])
    rows.append([
        "線索 3｜表單錯誤訊息不可讀",
        obs3,
        "P10 事件類型、P15 交叉表",
        "%s 驗證失敗多且集中在少數欄位 → 錯誤訊息只說「必填」沒有「怎麼改」。" % evidence_prefix,
    ])
    # 緊湊列高（表頭 0.40in／資料列 0.44in）；文字若換行由列高自動長高，下方元素用保守間距避開
    add_table(slide, MX, 1.40, BODY_W, 3.92, ["線索", "觀察（本次樣本）", "證據（圖）", "推測（待驗證）"],
              rows, [1.75, 3.55, 1.95, 4.95], font_size=9.0, header_size=9.0,
              align=[PP_ALIGN.LEFT] * 4, first_col_bold=True, compact=True)
    discipline_y = 1.40 + 0.40 + 3 * 0.60 + 0.25
    add_rect(slide, MX, discipline_y, BODY_W, 1.02, fill=LIGHT)
    add_text(slide, MX + 0.16, discipline_y + 0.10, BODY_W - 0.32, 0.86,
             "**紀律：**先講觀察、再講推測；樣本 n<3 不排名。三條線索都要在 P17 用可再驗證的指標檢驗，"
             "資料進來前不把「可能」寫成「就是」。規則式摘要原文見 build/hw2_stats.json 的 rules_summary。",
             size=9.6, color=INK, line_spacing=1.2)
    # 補滿下半頁：上台可能被追問的三題（docs/HW2_REPORT_PLAN.md §6）
    qa_y = discipline_y + 1.20
    add_rect(slide, MX, qa_y, BODY_W, BODY_BOTTOM - qa_y, fill=WHITE, line=BORDER, radius=0.05)
    add_text(slide, MX + 0.18, qa_y + 0.10, BODY_W - 0.36, 0.28,
             "上台可能被問的三題（§6，先給數字再給限制）", size=10.5, color=ORANGE, bold=True)
    add_bullets(slide, MX + 0.16, qa_y + 0.44, BODY_W - 0.32, BODY_BOTTOM - qa_y - 0.52, [
        ("樣本只有 N 筆，能代表使用者嗎？", "不宣稱代表母體；這是課堂互訪樣本，只做描述性統計、每張圖附 N（P8、P17）。"),
        ("資料會不會是我們自己刷的？", "event_id 唯一鍵去重、test_phase 區分 dev／acceptance／real，數字可回 Admin 對帳（P5、P8）。"),
        ("有沒有隱私問題？", "只收匿名 session_id、page_id、事件與評分；搜尋只記長度與筆數，?track=0 可停用（P5、P18）。"),
    ], size=9.2, gap=5)
    add_notes(slide,
              "五張圖合起來說明什麼、哪些只是推測。",
              "三條線索：查詢反覆、結果頁篩選、表單錯誤；目前事件 N=%s，%s。" % (
                  fmt_int(stats["kpi"]["events_total"]),
                  "推測全部待驗證" if not has_events(stats) else "數字見左欄"),
              "P16 把線索轉成三個改法與優先序，P17 給驗收指標；被問到因果時先承認這是描述性統計。")
    return slide


def _cross_value(stats, page_id, event_type):
    xt = stats["cross_tab"]
    for row in xt["rows"]:
        if row["page_id"] == page_id:
            return row.get(event_type, 0)
    return 0


def _event_value(stats, event_type):
    keys = stats["fig2_event_types"]["keys"]
    values = stats["fig2_event_types"]["values"]
    try:
        return values[keys.index(event_type)]
    except ValueError:
        return 0


# --------------------------------------------------------------------------- #
# P16 分析→改善建議
# --------------------------------------------------------------------------- #

def slide_p16(prs, stats, idx):
    slide = slide_base(prs, idx, "正文｜改善建議", "分析→改善建議：三個觀察、三個假設、三個改法", kicker="P16")
    rows = [
        ["1", "查詢頁操作密集但停留短（P12／P13）", "預設起訖站與日期能減少來回輸入",
         "查詢頁帶入常用起訖站＋今天日期（可一鍵清除）", "P1"],
        ["2", "結果頁篩選反覆（P15 交叉表）", "回到結果頁時篩選與捲動位置被清掉",
         "結果頁保留篩選條件與捲動位置，返回上一頁即還原", "P1"],
        ["3", "form_invalid 佔一定比例（P10）", "錯誤訊息只說「必填」，沒有告訴使用者怎麼改",
         "錯誤訊息改成「哪裡錯、怎麼改」＋欄位就地提示與聚焦", "P2"],
    ]
    # 緊湊列高（表頭 0.40in／資料列 0.44in）；下方區塊用保守間距避開換行長高的列
    add_table(slide, MX, 1.40, BODY_W, 3.55, ["#", "觀察（來自哪張圖）", "假設（待驗證）", "改法", "優先"],
              rows, [0.45, 3.2, 3.2, 4.55, 0.8], font_size=8.8, header_size=9,
              align=[PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.CENTER],
              compact=True)
    proto_y = 1.40 + 0.40 + 3 * 0.60 + 0.28
    add_text(slide, MX, proto_y, BODY_W, 0.28, "改版前後對照（prototype：期中 A/B/C 三版與實作畫面）",
             size=11, color=BLUE, bold=True)
    pairs = [
        ("assets/impl/02-search-form.png", "查詢表單（現況）"),
        ("assets/impl/03-results.png", "查詢結果（現況）"),
        ("assets/impl/05-status.png", "服務狀態（錯誤訊息示例）"),
    ]
    img_y = proto_y + 0.34
    img_h = BODY_BOTTOM - img_y - 0.26
    x = MX
    for path, label in pairs:
        add_rect(slide, x, img_y, 3.94, img_h, fill=LIGHT)
        if not add_picture_fit(slide, ROOT / path, x + 0.05, img_y + 0.05, 3.84, img_h - 0.10):
            placeholder_box(slide, x + 0.05, img_y + 0.05, 3.84, img_h - 0.10, label)
        x += 4.10
    add_text(slide, MX, BODY_BOTTOM - 0.22, BODY_W, 0.20,
             "改法以「可驗證」為前提：每一項都在 P17 指定指標與樣本下限；優先序依事件量與修改成本排。",
             size=7.6, color=MUTED)
    add_notes(slide,
              "三個觀察可以怎麼變成三個可驗證的改善動作。",
              "觀察來自 P10–P15（目前 real N=%s）；三項改法都有對應指標，不是憑感覺。" %
              fmt_int(stats["kpi"]["events_total"]),
              "P17 說明每項怎麼驗、樣本下限多少；驗證前不宣稱改法有效。")
    return slide


# --------------------------------------------------------------------------- #
# P17 驗證計畫與限制
# --------------------------------------------------------------------------- #

def slide_p17(prs, stats, idx):
    slide = slide_base(prs, idx, "正文｜驗證與限制", "驗證計畫與限制：用什麼指標證明改法有效", kicker="P17")
    rows = [
        ["1 預設起訖站", "查詢任務成功率、查詢→結果的點擊數", "每組 ≥5 個 session",
         "成功率上升且多餘點擊下降"],
        ["2 保留篩選與位置", "results 的 filter_change 次數、返回後重新篩選次數", "≥5 個 session",
         "重複篩選下降、任務時間縮短"],
        ["3 錯誤訊息可讀", "form_invalid 次數、修正後 form_validated 比率", "≥10 次表單驗證",
         "invalid 佔比下降、一次通過率上升"],
    ]
    add_table(slide, MX, 1.40, 7.60, 3.05, ["改法", "驗證指標", "樣本下限", "判定"],
              rows, [1.5, 3.0, 1.5, 1.6], font_size=8.6, header_size=8.8,
              align=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.LEFT])
    add_text(slide, MX, 4.62, 7.60, 0.26, "抽樣與對帳方式", size=10.5, color=BLUE, bold=True)
    add_bullets(slide, MX, 4.92, 7.60, 1.88, [
        ("同條件數回", "至少抽查 3 張圖，用 /analytics/ 與 Admin 同條件人工數回，截圖存 assets/hw2/。"),
        ("資料凍結", "12/4 23:59 凍結；重跑 scripts/hw2_stats.py 後重新產出簡報與圖說，註明擷取時間。"),
        ("前後測", "改版上線後以同一批任務重測，比較事件與回饋；不以課堂樣本宣稱母體。"),
    ], size=9.0, gap=4)
    insight_panel(slide, 8.35, 1.40, 4.43, 4.30, "限制（上台要主動講）", [
        ("樣本小", "N=%s 筆事件、%s 個工作階段，僅描述本次樣本。" % (
            fmt_int(stats["kpi"]["events_total"]), fmt_int(stats["kpi"]["sessions_total"]))),
        ("離頁漏收", "直接關分頁可能漏送 page_duration；以有效 n 呈現、不補 0。"),
        ("冷啟動", "Render 首次喚醒 30–60 秒會拉長停留與跳出。"),
        ("測試者偏誤", "受測者多為同學與互訪組別，非真實旅客。"),
        ("回饋樣本更小", "回饋筆數少於事件，按讚率附分母、n<3 不比較。"),
    ], size=8.6, accent=ORANGE)
    add_rect(slide, 8.35, 5.86, 4.43, 0.74, fill=WHITE, line=ORANGE, radius=0.05, line_width=1.1)
    add_text(slide, 8.47, 5.92, 4.2, 0.62,
             "**資料待蒐集：**目前 real N=%s；12/3–12/4 蒐集後由 Lead 重跑，"
             "本簡報為草稿、數字屆時全部更新。" % fmt_int(stats["kpi"]["events_total"]),
             size=8.6, color=INK, line_spacing=1.15)
    add_notes(slide,
              "怎麼證明改法有效、哪些限制要先承認。",
              "三項改法各有指標與樣本下限；目前事件 N=%s、工作階段 %s，樣本不足以做推論。" % (
                  fmt_int(stats["kpi"]["events_total"]), fmt_int(stats["kpi"]["sessions_total"])),
              "12/4 凍結資料後重跑統計與簡報；被問到代表性時，一律回到 N 與描述性統計。")
    return slide


# --------------------------------------------------------------------------- #
# P18 結論與 GenAI 聲明
# --------------------------------------------------------------------------- #

def slide_p18(prs, stats, idx):
    K = stats["kpi"]
    slide = slide_base(prs, idx, "正文｜結論", "結論與 GenAI 聲明：可追溯、不編造", kicker="P18")
    add_text(slide, MX, 1.40, 6.60, 0.28, "三句總結", size=12, color=BLUE, bold=True)
    items = [
        ("把「怎麼用」變成資料", "9 種事件＋6 必填欄位＋回饋，全部落 Neon，原始紀錄可用 event_id 追回。"),
        ("本次樣本長這樣", "事件 N=%s 筆、工作階段 %s 個、讚 %s／倒讚 %s（按讚率 %s，分母 %s）。" % (
            fmt_int(K["events_total"]), fmt_int(K["sessions_total"]), fmt_int(K["likes"]),
            fmt_int(K["dislikes"]), fmt_pct(K["like_rate"]), fmt_int(K["like_rate_denominator"]))),
        ("下一步", "12/3–12/4 蒐集後重跑統計與簡報，用 P17 的前後測驗證三個改法。"),
    ]
    yy = 1.74
    for num, (head, detail) in enumerate(items, start=1):
        add_rect(slide, MX, yy, 6.60, 1.00, fill=LIGHT)
        add_rect(slide, MX, yy, 0.065, 1.00, fill=ORANGE)
        add_text(slide, MX + 0.20, yy + 0.10, 6.2, 0.28, "%d. %s" % (num, head), size=11, color=BLUE, bold=True)
        add_text(slide, MX + 0.20, yy + 0.40, 6.2, 0.55, detail, size=8.8, color=INK, line_spacing=1.12)
        yy += 1.12
    # 可追溯宣告
    add_rect(slide, MX, 5.22, 6.60, 1.52, fill=WHITE, line=BORDER, radius=0.05)
    add_text(slide, MX + 0.18, 5.30, 6.24, 0.26, "資料可追溯宣告", size=10.5, color=BLUE, bold=True)
    add_text(slide, MX + 0.18, 5.60, 6.24, 1.08,
             "所有數字由 scripts/hw2_stats.py 從 Neon production 查詢，產出 build/hw2_stats.json；"
             "簡報只讀這個檔、不重算。/analytics/ 用同一支 railway/analytics.py，口徑與 SQL 見附錄 C；"
             "至少 3 張圖用 Admin 同條件數回並截圖（assets/hw2/）。", size=8.6, color=INK, line_spacing=1.18)
    # GenAI 聲明
    px, pw = 7.35, 5.43
    add_rect(slide, px, 1.40, pw, 5.34, fill=LIGHT)
    add_rect(slide, px, 1.40, pw, 0.055, fill=BLUE)
    add_text(slide, px + 0.18, 1.54, pw - 0.36, 0.28, "生成式 AI 使用聲明（詳見附錄 C-3）",
             size=11.5, color=BLUE, bold=True)
    add_bullets(slide, px + 0.16, 1.90, pw - 0.32, 4.68, [
        ("用途一：程式骨架", "Django 事件偵測與回饋功能、錯誤排查。"),
        ("用途二：查詢與圖表", "統計查詢與 Chart.js 圖表的範例寫法。"),
        ("用途三：版面文字", "簡報版面與文字潤飾（含本簡報產生器）。"),
        ("沒有做的事", "AI 未參與數據產生，也未代寫分析結論；數字一律由程式查 DB。"),
        ("人工覆核", "程式碼逐行閱讀、本機與 Render 實測、以 Admin 原始紀錄核對後才採用。"),
        ("衝突處理", "AI 建議與實測不符時一律以實測為準，並在報告註明差異。"),
    ], size=9.0, gap=7)
    add_notes(slide,
              "三句話收尾，並主動說明哪裡用了 AI、怎麼確認沒有亂寫。",
              "事件 N=%s、工作階段 %s、按讚率 %s；所有數字可回 /analytics/ 與 Admin 對帳。" % (
                  fmt_int(K["events_total"]), fmt_int(K["sessions_total"]), fmt_pct(K["like_rate"])),
              "資料進來前本簡報是草稿；12/4 凍結後重跑 scripts/hw2_stats.py 與本產生器即更新全部頁面。")
    return slide


def build_content_slides(prs, stats):
    slide_cover(prs, stats)
    slide_p02(prs, stats, 2)
    slide_p03(prs, stats, 3)
    slide_p04(prs, stats, 4)
    slide_p05(prs, stats, 5)
    slide_p06(prs, stats, 6)
    slide_p07(prs, stats, 7)
    slide_p08(prs, stats, 8)
    slide_p09(prs, stats, 9)
    slide_p10(prs, stats, 10)
    slide_p11(prs, stats, 11)
    slide_p12(prs, stats, 12)
    slide_p13(prs, stats, 13)
    slide_p14(prs, stats, 14)
    slide_p15(prs, stats, 15)
    slide_p16(prs, stats, 16)
    slide_p17(prs, stats, 17)
    slide_p18(prs, stats, 18)


# --------------------------------------------------------------------------- #
# 附錄 A：互訪佐證（讀 docs/HW2_VISIT_LOG.md 與 evidence/visit/Gxx/*.png）
# --------------------------------------------------------------------------- #

VISIT_LOG_PATH = ROOT / "docs" / "HW2_VISIT_LOG.md"
EVIDENCE_ROOT = ROOT / "evidence"
VISIT_GROUPS = [n for n in range(1, 20) if n != 13]
SLIDE_TITLE_LOG = []
_cur_slide = [None]  # 原生圖表需要「目前投影片」參照


def _md_table_rows(path, prefix):
    rows = []
    p = Path(path)
    if not p.exists():
        return rows
    for line in p.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("| " + prefix):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            rows.append(cells)
    return rows


def _group_no(text):
    m = re.search(r"(\d+)", str(text or ""))
    return int(m.group(1)) if m else None


def _trunc(text, limit):
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(s) <= limit:
        return s
    return s[: max(1, limit - 1)] + "…"


def _short_shots(text):
    """把「evidence/visit/Gxx/01-home.png、evidence/.../02-....png」縮成純檔名清單，
    避免表格欄位只顯示得到目錄前綴（12/3 排版自查發現）。"""
    raw = str(text or "").replace("、", "\n").replace("；", "\n")
    names = []
    for part in raw.split("\n"):
        part = part.strip()
        if not part:
            continue
        for token in re.split(r"[,，\s]+", part):
            token = token.strip()
            if not token:
                continue
            token = token.replace("evidence/visit/", "").replace("evidence/example-site/", "")
            if "/" in token:
                token = token.split("/")[-1]
            if token.lower().endswith(".png") or token:
                names.append(token)
    return "、".join(names)


def _visit_rows():
    return _md_table_rows(VISIT_LOG_PATH, "V")


def _example_rows():
    return _md_table_rows(VISIT_LOG_PATH, "B")


def _exception_rows():
    return _md_table_rows(VISIT_LOG_PATH, "E")


def _visit_shots(group_no):
    folder = EVIDENCE_ROOT / "visit" / ("G%02d" % group_no)
    if not folder.exists():
        return []
    return sorted(folder.glob("*.png"))


def _example_shots():
    folder = EVIDENCE_ROOT / "example-site"
    if not folder.exists():
        return []
    return sorted(folder.glob("*.png"))


def _inventory():
    groups = {}
    total = 0
    for num in VISIT_GROUPS:
        shots = _visit_shots(num)
        groups[num] = shots
        total += len(shots)
    return {
        "groups": groups,
        "groups_with_shots": sum(1 for shots in groups.values() if shots),
        "missing_groups": [num for num, shots in groups.items() if not shots],
        "shots_total": total,
        "example_shots": _example_shots(),
    }


def _find_visit_row(rows, group_no):
    for cells in rows:
        if _group_no(cells[3] if len(cells) > 3 else "") == group_no:
            return cells
    return None


def slide_appendix_a1(prs, stats, part, rows_slice):
    idx = len(prs.slides) + 1
    slide = slide_base(prs, idx, "附錄 A｜互訪佐證", "附錄 A-1 互訪總表（18/18 他組；%d/2）" % part,
                       kicker="A-1")
    rows = _visit_rows()
    inventory = _inventory()
    table_rows = []
    for cells in rows_slice:
        while len(cells) < 9:
            cells.append("")
        group_no = _group_no(cells[3])
        shot_count = len(inventory["groups"].get(group_no, []))
        table_rows.append([
            cells[0], _trunc(cells[1], 16), _trunc(cells[2], 15), cells[3],
            _trunc(cells[4], 13), _trunc(cells[5], 16), _trunc(cells[6], 14),
            "%d 張" % shot_count,
        ])
    add_table(slide, MX, 1.36, BODY_W, 4.62,
              ["編號", "日期時間", "操作者", "組別", "網站名稱", "實際操作功能", "回饋意見（摘要）", "截圖"],
              table_rows, [0.62, 1.28, 1.42, 0.72, 2.25, 2.6, 2.45, 0.85],
              font_size=7.2, header_size=7.6,
              align=[PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.CENTER,
                     PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.CENTER],
              compact=True, row_h=0.44)
    add_figure_caption(slide, MX, 6.06, BODY_W,
                       "來源：docs/HW2_VISIT_LOG.md 表 A-1（填寫中）｜互訪期間 2026-11-23–12-04｜"
                       "他組網址依課程要求不寫入任何檔案｜拍照清單：evidence/visit/Gxx/*.png｜"
                       "目前截圖 %d 張、已建檔 %d/18 組（12/3 09:00–12:00 互訪後補齊）" % (
                           inventory["shots_total"], inventory["groups_with_shots"]))
    add_notes(slide,
              "18 個他組網站是否都互訪完成、每組的佐證在哪。",
              "總表列 18 列（V001–V018）；回饋意見與截圖欄目前是 12/3 執行前的佔位，截圖已建檔 %d/18 組。" %
              inventory["groups_with_shots"],
              "12/3 執行後把 V 列補滿、截圖入庫，再用 scripts/check_evidence.py 驗檔名與重複。")
    return slide


def slide_appendix_a_detail(prs, stats, group_nums, part):
    idx = len(prs.slides) + 1
    label = "第 %d–%d 組" % (group_nums[0], group_nums[-1])
    slide = slide_base(prs, idx, "附錄 A｜互訪明細", "附錄 A-2～A-8 互訪明細：%s" % label,
                       kicker="A 明細 %d/6" % part)
    visit_rows = _visit_rows()
    for i, group_no in enumerate(group_nums):
        y = 1.38 + i * 1.74
        cells = _find_visit_row(visit_rows, group_no)
        cells = (cells + [""] * 9)[:9] if cells else [""] * 9
        shots = _visit_shots(group_no)
        # 左：紀錄
        add_rect(slide, MX, y, 6.32, 1.58, fill=LIGHT)
        add_rect(slide, MX, y, 0.06, 1.58, fill=ORANGE)
        add_text(slide, MX + 0.18, y + 0.10, 6.0, 0.28,
                 "第 %d 組｜%s" % (group_no, cells[4] or "（網站名稱待 log 補）"),
                 size=10.5, color=BLUE, bold=True)
        add_text(slide, MX + 0.18, y + 0.40, 6.0, 0.24,
                 "操作者：%s｜%s" % (cells[2] or "待填", cells[1] or "時間待填"),
                 size=8.4, color=MUTED)
        add_text(slide, MX + 0.18, y + 0.64, 6.0, 0.36,
                 "操作功能：%s" % _trunc(cells[5] or "（12/3 agent 實際操作後填寫）", 86),
                 size=7.9, color=INK, line_spacing=1.05)
        add_text(slide, MX + 0.18, y + 1.00, 6.0, 0.50,
                 "回饋意見：%s" % _trunc(cells[6] or "（agent 草擬、組員覆核定稿）", 124),
                 size=7.6, color=INK, line_spacing=1.05)
        # 右：兩張截圖（或佔位）
        px = MX + 6.48
        for slot in range(2):
            sx = px + slot * 2.88
            add_rect(slide, sx, y, 2.78, 1.48, fill=WHITE, line=BORDER, line_width=0.75)
            if slot < len(shots) and add_picture_fit(slide, shots[slot], sx + 0.03, y + 0.04, 2.72, 1.40):
                add_text(slide, sx, y + 1.48, 2.78, 0.10,
                         Path(shots[slot]).name, size=6, color=MUTED)
                continue
            placeholder_box(slide, sx + 0.04, y + 0.04, 2.70, 1.40, "截圖待補",
                            "evidence/visit/G%02d/0%d-*.png" % (group_no, slot + 1))
        add_text(slide, px, y + 1.50, 5.76, 0.10,
                 "截圖 %d/2 張" % min(len(shots), 2), size=6.4, color=MUTED, align=PP_ALIGN.RIGHT)
    add_figure_caption(slide, MX, 6.62, BODY_W,
                       "來源：docs/HW2_VISIT_LOG.md 表 A-1＋evidence/visit/Gxx/*.png｜"
                       "每筆至少 2 張（操作畫面＋回饋送出成功）｜截圖檔名規則見 evidence/README.md｜"
                       "缺件記在 A-9 例外說明，不刪列")
    add_notes(slide,
              "%s 這幾個網站實際操作了什麼、回饋寫了什麼、證據長什麼樣。" % label,
              "每組列操作者、時間、功能與回饋摘要，右側兩張截圖（目前為 12/3 前的佔位框）。",
              "12/3 操作後補截圖與回饋文字；組員逐列覆核後簽名負責。")
    return slide


def slide_appendix_a9(prs, stats):
    idx = len(prs.slides) + 1
    inventory = _inventory()
    slide = slide_base(prs, idx, "附錄 A｜例外說明", "附錄 A-9 例外說明與截圖盤點", kicker="A-9")
    add_text(slide, MX, 1.36, 6.9, 0.28, "例外紀錄（表 A-2）", size=11, color=BLUE, bold=True)
    rows = _exception_rows()
    table_rows = []
    for cells in rows:
        cells = (cells + [""] * 5)[:5]
        if not (cells[2].strip() or cells[3].strip()):
            continue
        # 卡片式呈現需要完整文字（12/3 排版自查：先截 30 字會讓「狀況」變成半句）；換行交給 PowerPoint。
        table_rows.append([cells[0], cells[1], cells[2], cells[3], cells[4]])
    if not table_rows:
        add_rect(slide, MX, 1.70, 6.9, 1.16, fill=LIGHT)
        add_text(slide, MX + 0.18, 1.80, 6.54, 0.98,
                 "**尚無例外紀錄（表 A-2，0 筆）**\n"
                 "網站掛掉時重試 2 次（間隔 10 分鐘）仍失敗，才截錯誤畫面並列例外；"
                 "12/3–12/4 若遇缺件或補拍，補在本表並註明時間，不刪列。",
                 size=9.2, color=INK, line_spacing=1.24)
    else:
        # 例外紀錄改用「卡片式」呈現（12/3 排版自查：5 欄表格在 7.2pt 下會把「狀況／處理」
        # 擠成 4–5 行並溢出列高，補齊欄更被壓成直排；改成左標籤＋整段文字後可讀性明顯較好）。
        for i, cells in enumerate(table_rows[:2]):
            cy = 1.70 + i * 1.86
            missing = str(cells[4] or "").replace("☐", "").strip()
            if missing.startswith("（") and missing.endswith("）"):
                missing = missing[1:-1]
            body = [
                ("狀況", cells[2] or "—"),
                ("處理", cells[3] or "—"),
                ("尚缺", missing or "無"),
            ]
            add_rect(slide, MX, cy, 6.9, 1.74, fill=LIGHT)
            add_rect(slide, MX, cy, 0.06, 1.74, fill=ORANGE)
            add_text(slide, MX + 0.18, cy + 0.10, 6.6, 0.26,
                     "%s｜%s" % (cells[0], cells[1]),
                     size=10, color=BLUE, bold=True)
            add_text(slide, MX + 0.18, cy + 0.40, 6.54, 1.24,
                     "狀況：%s\n處理：%s\n尚缺：%s" % (body[0][1], body[1][1], body[2][1]),
                     size=7.8, color=INK, line_spacing=1.18)
            add_text(slide, MX + 0.18, cy + 1.44, 6.5, 0.20,
                     "※ 表 A-2 完整敘述見 docs/HW2_VISIT_LOG.md；本頁為摘要。",
                     size=7.0, color=MUTED)
    add_text(slide, MX, 3.90, 6.9, 0.28, "缺件與到期處理", size=11, color=ORANGE, bold=True)
    add_bullets(slide, MX, 4.20, 6.9, 2.2, [
        ("目前缺件", "截圖 %d 張、已建檔 %d/18 組；缺件組別：%s。" % (
            inventory["shots_total"], inventory["groups_with_shots"],
            "、".join("第 %d 組" % n for n in inventory["missing_groups"][:10]) or "無")),
        ("補件時間", "12/3 09:00–12:00 互訪；12/4 23:59 前補齊，缺件列 A-9 並註明原因與時間。"),
        ("驗收指令", "python scripts/check_evidence.py；Get-FileHash -Algorithm SHA256 evidence\\visit\\*\\*.png 比對重複。"),
    ], size=8.8, gap=5)
    # 右側盤點
    px, pw = 7.72, 5.06
    add_rect(slide, px, 1.36, pw, 5.28, fill=LIGHT)
    add_rect(slide, px, 1.36, pw, 0.055, fill=BLUE)
    add_text(slide, px + 0.18, 1.50, pw - 0.36, 0.28, "佐證盤點（evidence/）", size=11, color=BLUE, bold=True)
    lines = []
    for num in VISIT_GROUPS:
        shots = inventory["groups"][num]
        lines.append("G%02d（第 %d 組）：%s" % (num, num, ("%d 張" % len(shots)) if shots else "待補"))
    add_text(slide, px + 0.18, 1.88, pw - 0.36, 0.26,
             "範例站 example-site：%d 張" % len(inventory["example_shots"]), size=8.6, color=ORANGE, bold=True)
    add_text(slide, px + 0.18, 2.18, pw - 0.36, 4.3,
             "\n".join(lines), size=7.6, color=INK, line_spacing=1.28)
    add_notes(slide,
              "有沒有缺件、缺哪幾組、什麼時候補。",
              "目前 evidence/visit 建檔 %d/18 組、共 %d 張截圖；範例站 %d 張（多數為 12/3 前佔位）。" % (
                  inventory["groups_with_shots"], inventory["shots_total"],
                  len(inventory["example_shots"])),
              "12/3 補件後重跑 check_evidence.py 與本簡報；缺件誠實列 A-9，不刪列不造假。")
    return slide


# --------------------------------------------------------------------------- #
# 附錄 B：課堂範例站
# --------------------------------------------------------------------------- #

def slide_appendix_b1(prs, stats):
    idx = len(prs.slides) + 1
    slide = slide_base(prs, idx, "附錄 B｜課堂範例站", "附錄 B-1 範例站操作（獨立計分，不與 A 共用截圖）",
                       kicker="B-1")
    rows = _example_rows()
    table_rows = []
    for cells in rows:
        cells = (cells + [""] * 6)[:6]
        table_rows.append([cells[0], _trunc(cells[1], 16), _trunc(cells[2], 15),
                           _trunc(cells[3], 22), _trunc(cells[4], 24),
                           _trunc(_short_shots(cells[5]), 40)])
    if not table_rows:
        table_rows = [["—", "待 12/3", "待 12/3", "首頁、學術論著、主持計畫、篩選", "待組員覆核", "待補"]]
    add_table(slide, MX, 1.36, BODY_W, 2.62,
              ["編號", "日期時間", "操作者", "操作頁面／功能", "回饋意見（摘要）", "佐證截圖"],
              table_rows, [0.6, 1.15, 1.45, 2.7, 3.3, 2.55], font_size=7.4, header_size=7.8,
              align=[PP_ALIGN.CENTER] + [PP_ALIGN.LEFT] * 5)
    shots = _example_shots()
    add_text(slide, MX, 4.12, BODY_W, 0.28,
             "範例站截圖（共 %d 張、2 位操作者；來源：https://my-campus-web.onrender.com）" % len(shots),
             size=10.5, color=BLUE, bold=True)
    prefer = ["01-home.png", "02-op-publications.png", "05-home-b.png", "08-feedback-b.png"]
    by_name = {p.name: p for p in shots}
    chosen = [by_name[n] for n in prefer if n in by_name]
    chosen += [p for p in shots if p not in chosen][: max(0, 4 - len(chosen))]
    labels = ["01-home.png", "02-op-publications.png", "03-op-chart.png", "04-feedback.png"]
    x = MX
    for i in range(4):
        shot = chosen[i] if i < len(chosen) else None
        label = shot.name if shot else labels[i]
        add_rect(slide, x, 4.44, 2.88, 1.72, fill=WHITE, line=BORDER, line_width=0.75)
        if shot and add_picture_fit(slide, shot, x + 0.03, 4.47, 2.82, 1.62):
            pass
        else:
            placeholder_box(slide, x + 0.04, 4.48, 2.80, 1.64, label, "evidence/example-site/" + label)
        add_text(slide, x, 6.18, 2.88, 0.2, "evidence/example-site/%s" % label,
                 size=6.4, color=MUTED, align=PP_ALIGN.CENTER)
        x += 2.98
    add_figure_caption(slide, MX, 6.42, BODY_W,
                       "來源：docs/HW2_VISIT_LOG.md 表 B-1＋evidence/example-site/*.png｜截圖需標「第 13 組」、"
                       "截圖為頁面視角、不含瀏覽器網址列（依 12/3 指示）｜與附錄 A 不得共用任何一張截圖")
    add_notes(slide,
              "課堂範例站的操作紀錄與佐證（附錄 B 獨立計分）。",
              "表 B-1 共 4 列、2 位操作者；截圖 %d 張（目前多為 12/3 前佔位）。" % len(shots),
              "12/3 實際操作後補截圖與回饋；與附錄 A 完全分開，不重複使用。")
    return slide


def slide_appendix_b2(prs, stats):
    idx = len(prs.slides) + 1
    slide = slide_base(prs, idx, "附錄 B｜課堂範例站", "附錄 B-2 範例站回饋與紀錄", kicker="B-2")
    rows = _example_rows()
    slide_rows = []
    for cells in rows:
        cells = (cells + [""] * 6)[:6]
        slide_rows.append([cells[0], _trunc(cells[3], 20), _trunc(cells[4], 96),
                           _trunc(_short_shots(cells[5]), 46)])
    if not slide_rows:
        slide_rows = [["—", "待 12/3", "待組員覆核", "待補"]]
    add_table(slide, MX, 1.36, BODY_W, 3.2,
              ["編號", "操作頁面／功能", "回饋意見（要具體：哪個畫面、哪個動作、建議怎麼改）", "佐證截圖"],
              slide_rows, [0.72, 2.5, 6.4, 2.6], font_size=8.0, header_size=8.4,
              align=[PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT])
    add_text(slide, MX, 4.74, BODY_W, 0.28, "回饋撰寫規範（組員覆核後簽名負責）", size=11,
             color=ORANGE, bold=True)
    add_bullets(slide, MX, 5.04, BODY_W, 1.42, [
        ("具體可操作", "指出哪個畫面、哪個動作、影響是什麼、建議怎麼改；不寫「還不錯」。"),
        ("可追溯", "每一列都對得到 evidence/example-site/ 的截圖；截圖時間須在 11/23–12/4。"),
        ("獨立不共用", "附錄 B 與附錄 A 不得共用截圖；範例站至少 2 位操作者、≥4 張截圖。"),
    ], size=9.0, gap=5)
    add_figure_caption(slide, MX, 6.44, BODY_W,
                       "來源：docs/HW2_VISIT_LOG.md 表 B-1｜擷取 %s｜回饋由 agent 草擬、組員逐列覆核定稿"
                       % stats["meta"]["generated_at_label"])
    add_notes(slide,
              "範例站的回饋寫得夠不夠具體、能不能對到截圖。",
              "表 B-1 共 %d 列（目前為 12/3 前的佔位）；回饋規範三條：具體、可追溯、不共用截圖。" % len(rows),
              "12/3 操作後由組員覆核文字並簽名；被問到佐證時直接翻 evidence/example-site/。")
    return slide


def slide_appendix_b3(prs, stats):
    idx = len(prs.slides) + 1
    inventory = _inventory()
    slide = slide_base(prs, idx, "附錄 B｜課堂範例站", "附錄 B-3 範例站心得（三點）", kicker="B-3")
    add_bullets(slide, MX, 1.44, 7.3, 4.4, [
        ("第一點｜任務動線", "範例站把「找資料 → 看內容 → 回饋」放在同一條動線上，值得我們對照自己的查詢→結果→訂票流程。"),
        ("第二點｜篩選與圖表", "篩選與圖表切換會即時反映結果；我們的結果頁篩選若被清掉，就是反向案例（P16 改法 2）。"),
        ("第三點｜回饋入口", "範例站回饋入口固定可見、送出後有明確回饋；我們的回饋若太深，會在 P14 的 like/dislike 缺席上看出來。"),
    ], size=10, gap=10)
    add_rect(slide, 8.05, 1.44, 4.73, 4.4, fill=LIGHT)
    add_rect(slide, 8.05, 1.44, 4.73, 0.055, fill=ORANGE)
    add_text(slide, 8.23, 1.58, 4.4, 0.28, "目前狀態", size=11, color=ORANGE, bold=True)
    add_bullets(slide, 8.21, 1.94, 4.42, 3.8, [
        ("操作紀錄", "%d 列（表 B-1；12/3 前為佔位）" % len(_example_rows())),
        ("截圖", "%d 張（目標 ≥4）" % len(inventory["example_shots"])),
        ("操作者", "目標 ≥2 位（曾宥綸、陳柏宏）"),
        ("心得", "12/3 實際操作後由組員補寫、覆核定稿"),
    ], size=9.2, gap=6)
    add_rect(slide, MX, 5.96, 7.3, 0.92, fill=WHITE, line=BORDER, radius=0.05)
    add_text(slide, MX + 0.16, 6.04, 7.0, 0.78,
             "**怎麼寫才不空泛：**每一點都要連到一個具體畫面與一張截圖；"
             "12/3 實際操作後由組員改寫成「看到什麼 → 對我們的意義 → 對應哪個改法」。",
             size=8.8, color=INK, line_spacing=1.2)
    add_notes(slide,
              "範例站對我們的設計有什麼啟發。",
              "三點心得對應我們的三個改法；目前範例站截圖 %d 張、操作紀錄 %d 列（12/3 前為佔位）。" % (
                  len(inventory["example_shots"]), len(_example_rows())),
              "12/3 實地操作後把心得改成有截圖支撐的版本；避免空泛評論。")
    return slide


# --------------------------------------------------------------------------- #
# 附錄 C：查詢口徑與 GenAI 聲明
# --------------------------------------------------------------------------- #

def _quota_notes_block(slide, x, y, w, h, notes, title, accent=BLUE, small=False):
    add_rect(slide, x, y, w, h, fill=LIGHT)
    add_rect(slide, x, y, w, 0.055, fill=accent)
    add_text(slide, x + 0.18, y + 0.10, w - 0.36, 0.28, title, size=10.5, color=accent, bold=True)
    box = slide.shapes.add_textbox(Inches(x + 0.18), Inches(y + 0.40), Inches(w - 0.36), Inches(h - 0.46))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.02)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.01)
    tf.margin_bottom = Inches(0.01)
    first = True
    for item in notes:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.space_after = Pt(2.0 if small else 3.0)
        p.line_spacing = 0.98
        r0 = p.add_run()
        r0.text = "● %s（%s）" % (item.get("label") or item.get("key"), item.get("key"))
        set_font(r0, size=7.2 if small else 7.5, bold=True, color=BLUE)
        if not small:
            r1 = p.add_run()
            r1.text = "\n　ORM：%s" % (item.get("orm") or "—")
            set_font(r1, size=6.2, color=MUTED)
        r2 = p.add_run()
        r2.text = "\n　SQL：%s" % (item.get("sql") or "—")
        set_font(r2, size=5.9 if small else 6.1, color=INK)
        r3 = p.add_run()
        r3.text = "\n　註：%s" % (item.get("note") or "—")
        set_font(r3, size=5.9 if small else 6.1, color=MUTED)
    return box


def slide_appendix_c1(prs, stats):
    idx = len(prs.slides) + 1
    slide = slide_base(prs, idx, "附錄 C｜查詢口徑", "附錄 C-1 查詢口徑與 SQL：KPI 與衍生指標", kicker="C-1")
    notes = stats.get("sql_notes", [])[:6]
    _quota_notes_block(slide, MX, 1.34, 8.0, 5.20, notes,
                       "KPI 口徑（口徑檔：build/hw2_stats.json）")
    add_rect(slide, 8.72, 1.34, 4.06, 5.20, fill=WHITE, line=BORDER, radius=0.05)
    add_text(slide, 8.90, 1.46, 3.7, 0.28, "對帳方式", size=10.5, color=ORANGE, bold=True)
    add_bullets(slide, 8.88, 1.82, 3.74, 4.7, [
        ("回 /analytics/ 數回", "同一支 railway/analytics.py 產生公開區；KPI 與圖同源。"),
        ("Admin 同條件", "用 Admin 篩 test_phase、event_type、page_id，人工數回至少 3 張圖。"),
        ("SQL 直查", "左欄 SQL 可直接貼進 Neon SQL Editor；表名取自 Django model meta。"),
        ("口徑檔", "所有數字與 N 都在 build/hw2_stats.json，簡報只讀不重算。"),
        ("資料凍結", "12/4 23:59 後重跑；報告註明擷取時間。"),
    ], size=8.8, gap=7)
    add_figure_caption(slide, MX, 6.72, BODY_W,
                       "來源：Neon production｜擷取 %s｜資料區間：%s｜口徑：docs/HW2_EVENT_CONTRACT.md §2–§4"
                       % (stats["meta"]["generated_at_label"], data_range_label(stats)))
    add_notes(slide,
              "每個數字從哪裡來、怎麼自己數回一遍。",
              "KPI 口徑列 6 項（事件、工作階段、讚倒讚、按讚率、回饋率），含 ORM 與 SQL 兩種寫法；目前 N=%s。" %
              fmt_int(stats["kpi"]["events_total"]),
              "被追問數字時直接翻這頁；SQL 可貼進 Neon 對帳，差一個條件就會對不上。")
    return slide


def slide_appendix_c2(prs, stats):
    idx = len(prs.slides) + 1
    slide = slide_base(prs, idx, "附錄 C｜查詢口徑", "附錄 C-2 查詢口徑與 SQL：圖表與交叉表", kicker="C-2")
    notes = stats.get("sql_notes", [])[6:]
    _quota_notes_block(slide, MX, 1.34, 8.0, 5.10, notes,
                       "FIG-1～FIG-6 與交叉表口徑（口徑檔：build/hw2_stats.json）", small=True)
    add_rect(slide, 8.72, 1.34, 4.06, 5.10, fill=WHITE, line=BORDER, radius=0.05)
    add_text(slide, 8.90, 1.46, 3.7, 0.28, "口徑三個必講", size=10.5, color=ORANGE, bold=True)
    add_bullets(slide, 8.88, 1.82, 3.74, 4.7, [
        ("缺資料不補 0", "FIG-5 平均可見時間只算有效 visible_ms；FIG-6 只列有回饋的頁。"),
        ("事件≠人", "FIG-2／FIG-4 是事件數；瀏覽次數只看 page_view。"),
        ("回饋不分 phase", "Feedback 無 test_phase，FIG-6 為全表統計。"),
        ("時區", "每日趨勢用 Asia/Taipei 的 occurred_at 日期。"),
        ("可重現", "排序規則固定（次數→頁名），重跑同一份資料結果一致。"),
    ], size=8.8, gap=7)
    add_figure_caption(slide, MX, 6.72, BODY_W,
                       "來源：Neon production｜擷取 %s｜資料區間：%s｜表名取自 UIEvent._meta.db_table／Feedback._meta.db_table"
                       % (stats["meta"]["generated_at_label"], data_range_label(stats)))
    add_notes(slide,
              "六張圖各自的分組條件與不能誤讀的地方。",
              "FIG-1～FIG-6 的口徑全列在左欄；目前有效停留 n=%s、回饋 %s 筆。" % (
                  fmt_int(stats["kpi"]["valid_page_duration_n"]), fmt_int(stats["kpi"]["feedback_total"])),
              "每張圖的 N 與來源都在圖說；被問到「這數字怎麼來」就翻這頁。")
    return slide


def slide_appendix_c3(prs, stats):
    idx = len(prs.slides) + 1
    slide = slide_base(prs, idx, "附錄 C｜GenAI 聲明", "附錄 C-3 生成式 AI 使用聲明與人工覆核", kicker="C-3")
    add_rect(slide, MX, 1.36, 7.55, 5.28, fill=LIGHT)
    add_rect(slide, MX, 1.36, 7.55, 0.055, fill=BLUE)
    add_text(slide, MX + 0.18, 1.50, 7.2, 0.28, "生成式 AI 使用聲明（依 docs/HW2_REPORT_PLAN.md §7）",
             size=11, color=BLUE, bold=True)
    statement = [
        "本報告使用生成式 AI（OpenCode 搭配 Claude、ChatGPT）協助三件事：一、Django 事件偵測與回饋功能的程式骨架與錯誤排查；"
        "二、統計查詢與 Chart.js 圖表的範例寫法；三、簡報版面與文字潤飾。",
        "所有統計數字均由本組自 Neon 資料庫實際查詢，或以本組統計頁產生，AI 未參與數據產生，也未代寫分析結論。",
        "AI 產出的程式碼由組員逐行閱讀、於本機與 Render 實測，並以 Django Admin 原始紀錄核對後才採用；"
        "查詢語句與擷取時間記錄於附錄 C。",
        "若 AI 建議與實測結果不符，一律以實測為準，並在報告中註明差異。",
        "本簡報產生器（build/report_hw2.py）亦由 AI 協助撰寫，只讀 build/hw2_stats.json，不重算、不生成任何數字。",
    ]
    box = slide.shapes.add_textbox(Inches(MX + 0.18), Inches(1.86), Inches(7.2), Inches(4.6))
    tf = box.text_frame
    tf.word_wrap = True
    for i, para in enumerate(statement):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(7)
        p.line_spacing = 1.16
        r = p.add_run()
        r.text = ("%d. " % (i + 1)) + para
        set_font(r, size=9.0, color=INK)
    # 人工覆核表
    px, pw = 8.28, 4.50
    add_text(slide, px, 1.36, pw, 0.28, "人工覆核清單", size=10.5, color=ORANGE, bold=True)
    rows = [
        ["功能程式碼", "AI 產骨架", "組員逐行閱讀＋實測＋Admin 核對"],
        ["查詢與圖表", "AI 給範例", "以 Neon 實查數字對帳（附錄 C-1/C-2）"],
        ["統計數字", "AI 不參與", "scripts/hw2_stats.py 直查 DB"],
        ["分析結論", "AI 不代寫", "組員依圖表討論後定稿"],
        ["簡報版面文字", "AI 協助", "組員逐頁覆核、排練時再修"],
    ]
    add_table(slide, px, 1.70, pw, 3.30, ["項目", "AI 的角色", "覆核方式"], rows,
              [1.05, 1.05, 2.4], font_size=7.4, header_size=7.6,
              align=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.LEFT])
    add_rect(slide, px, 5.22, pw, 1.42, fill=LIGHT)
    add_text(slide, px + 0.14, 5.30, pw - 0.28, 0.26, "一句話總結", size=9.5, color=BLUE, bold=True)
    add_text(slide, px + 0.14, 5.58, pw - 0.28, 1.0,
             "AI 用在寫程式與排版，不用在產生數字與結論；每個數字都能沿著「JSON → ORM／SQL → Admin」追回去。",
             size=8.4, color=INK, line_spacing=1.16)
    add_notes(slide,
              "哪裡用了 AI、怎麼確認沒有亂寫。",
              "AI 只用於程式骨架、查詢範例與版面；所有數字來自 Neon 實查，簡報不重算。",
              "被追問時先講「AI 未參與數據」，再翻附錄 C 的 SQL 與 Admin 對帳紀錄。")
    return slide


def build_appendix_a(prs, stats):
    rows = _visit_rows()
    while len(rows) < 18:
        rows.append(["V%03d" % (len(rows) + 1), "待 12/3", "待 12/3", "第 %d 組" % (len(rows) + 1),
                     "待補", "待 12/3", "待組員覆核", "待補", ""])
    slide_appendix_a1(prs, stats, 1, rows[:9])
    slide_appendix_a1(prs, stats, 2, rows[9:18])
    chunks = [[1, 2, 3], [4, 5, 6], [7, 8, 9], [10, 11, 12], [14, 15, 16], [17, 18, 19]]
    for i, chunk in enumerate(chunks, start=1):
        slide_appendix_a_detail(prs, stats, chunk, i)
    slide_appendix_a9(prs, stats)


def build_appendix_b(prs, stats):
    slide_appendix_b1(prs, stats)
    slide_appendix_b2(prs, stats)
    slide_appendix_b3(prs, stats)


def build_appendix_c(prs, stats):
    slide_appendix_c1(prs, stats)
    slide_appendix_c2(prs, stats)
    slide_appendix_c3(prs, stats)


# --------------------------------------------------------------------------- #
# 組裝、存檔與自檢
# --------------------------------------------------------------------------- #

def build_deck(stats):
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    _cur_slide[0] = None
    SLIDE_TITLE_LOG.clear()
    build_content_slides(prs, stats)
    build_appendix_a(prs, stats)
    build_appendix_b(prs, stats)
    build_appendix_c(prs, stats)
    return prs


def check_bounds(prs, tolerance_in=0.02):
    """程式檢查：所有 shape 的 left+width<=slide width、top+height<=slide height。"""
    tol = Emu(int(Inches(tolerance_in)))
    sw, sh = prs.slide_width, prs.slide_height
    violations = []
    for i, slide in enumerate(prs.slides, start=1):
        for shape in slide.shapes:
            try:
                left, top = shape.left, shape.top
                width, height = shape.width, shape.height
            except Exception:
                continue
            if None in (left, top, width, height):
                continue
            if left < -tol or top < -tol or (left + width) > (sw + tol) or (top + height) > (sh + tol):
                violations.append({
                    "slide": i,
                    "name": shape.name,
                    "left_in": round(left / 914400.0, 3),
                    "top_in": round(top / 914400.0, 3),
                    "right_in": round((left + width) / 914400.0, 3),
                    "bottom_in": round((top + height) / 914400.0, 3),
                })
    return violations


def verify_saved(path):
    """用 python-pptx 讀回：張數、標題、speaker notes、邊界。"""
    prs = Presentation(str(path))
    titles = []
    notes_missing = []
    for i, slide in enumerate(prs.slides, start=1):
        title = None
        for shape in slide.shapes:
            if shape.name == "SLIDE_TITLE" and shape.has_text_frame:
                title = shape.text_frame.text.strip().replace("\n", " ")
                break
        if not title:
            for shape in slide.shapes:
                if shape.has_text_frame and shape.text_frame.text.strip():
                    candidates = [p.text.strip() for p in shape.text_frame.paragraphs if p.text.strip()]
                    if candidates:
                        title = candidates[0]
                        break
        titles.append((i, title or "(無文字)"))
        if not slide.has_notes_slide or not slide.notes_slide.notes_text_frame.text.strip():
            notes_missing.append(i)
    violations = check_bounds(prs)
    return {
        "slide_count": len(prs.slides),
        "titles": titles,
        "notes_missing": notes_missing,
        "bounds_violations": violations,
    }


def print_verification(result):
    print("=" * 78)
    print("簡報自檢（python-pptx 讀回）")
    print("-" * 78)
    print("投影片張數：%d（預期 %d）" % (result["slide_count"], TOTAL_SLIDES))
    print("-" * 78)
    for idx, title in result["titles"]:
        print("  %02d. %s" % (idx, title))
    print("-" * 78)
    if result["notes_missing"]:
        print("缺少 speaker notes 的頁：%s" % result["notes_missing"])
    else:
        print("speaker notes：%d/%d 頁齊備" % (result["slide_count"], result["slide_count"]))
    if result["bounds_violations"]:
        print("邊界違規：%d 個 shape（left+width 或 top+height 超出投影片）" % len(result["bounds_violations"]))
        for item in result["bounds_violations"][:20]:
            print("   - 第 %s 頁 %s：left=%s top=%s right=%s bottom=%s" % (
                item["slide"], item["name"], item["left_in"], item["top_in"],
                item["right_in"], item["bottom_in"]))
    else:
        print("邊界檢查：PASS（所有 shape 都在 %sx%s 吋投影片內）" % (SLIDE_W, SLIDE_H))
    print("=" * 78)


def main(argv=None):
    parser = argparse.ArgumentParser(description="HW2 簡報產生器（只讀 hw2_stats.json）")
    parser.add_argument("--stats", default="build/hw2_stats.json", help="統計 JSON 路徑")
    parser.add_argument("--out", default="output/hw2/介面設計_HW2_使用者行為統計分析報告_第13組.pptx",
                        help="輸出 PPTX 路徑")
    parser.add_argument("--skip-bounds-check", action="store_true", help="略過邊界自檢")
    args = parser.parse_args(argv)

    stats = load_stats(args.stats)
    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)

    prs = build_deck(stats)
    if len(prs.slides) != TOTAL_SLIDES:
        print("警告：實際張數 %d 與預期 %d 不同（請同步更新 TOTAL_SLIDES）" % (
            len(prs.slides), TOTAL_SLIDES), file=sys.stderr)
    prs.save(str(out))
    print("已輸出：%s" % out)
    print("大小：%.1f KB" % (out.stat().st_size / 1024.0))
    print("資料來源：%s｜phase=%s｜擷取 %s｜事件 N=%s" % (
        stats["meta"]["source"], stats["meta"]["phase"], stats["meta"]["generated_at_label"],
        fmt_int(stats["kpi"]["events_total"])))

    if not args.skip_bounds_check:
        result = verify_saved(out)
        print_verification(result)
        if result["bounds_violations"] or result["notes_missing"]:
            return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("簡報產生失敗：%s" % exc, file=sys.stderr)
        traceback.print_exc()
        sys.exit(1)



