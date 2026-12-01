#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""WS-5 簡報產生器：把 build/hw2_stats.json 變成作業二成果簡報（正文 18 頁＋附錄 A/B/C）。

執行（Windows，專案根目錄，用已裝 python-pptx 1.0.2 的內建 Python）：
    "C:\\Users\\will0\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe" build\\report_hw2.py

可選參數：
    --stats build/hw2_stats.json     數字來源（唯一，不重算）
    --out   output\\介面設計_HW2_使用者行為統計分析報告_第13組.pptx
    --skip-bounds-check              略過投影片邊界自檢（不建議）

設計原則：
1. 只讀 build/hw2_stats.json、docs/HW2_VISIT_LOG.md、evidence/、assets/hw2/；不連網、不重算統計。
2. 沒有資料不留假數字：一律「尚無資料（N=0）」＋「資料待 12/3–12/4 蒐集後重跑」。
3. 每張圖／KPI 都有圖說：來源、資料區間、N、單位、擷取時間。
4. 每頁 speaker notes 三句：①回答什麼問題 ②圖上看到什麼＋N ③所以下一步做什麼。
5. 圖表優先用 assets/hw2/figN.png（Lead 部署後補截圖），缺圖才用 python-pptx 原生 chart 依 JSON 畫。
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
INK = RGBColor(0x1F, 0x29, 0x33)        # 主要文字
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
              align=None, cell_colors=None, header_align=PP_ALIGN.CENTER):
    n_rows = len(rows) + 1
    n_cols = len(headers)
    shape = slide.shapes.add_table(n_rows, n_cols, Inches(x), Inches(y),
                                   Inches(w), Inches(h))
    table = shape.table
    # 關掉預設樣式干擾
    try:
        table.first_row = False
        table.horz_banding = False
        table.vert_banding = False
    except Exception:
        pass
    total_w = sum(col_widths)
    for idx, cw in enumerate(col_widths):
        table.columns[idx].width = Emu(int(Inches(w) * (cw / total_w)))
    heights = row_heights or [h / float(n_rows)] * n_rows
    scale = h / float(sum(heights))
    for idx, rh in enumerate(heights):
        table.rows[idx].height = Emu(int(Inches(rh * scale)))
    for c, head in enumerate(headers):
        _fill_cell(table.cell(0, c), head, header_size, header_color, True,
                   header_fill, header_align)
    for r, row in enumerate(rows, start=1):
        fill_color = WHITE if (r % 2 == 1 or not band) else LIGHT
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


def _fill_cell(cell, text, size, color, bold, fill_color, align):
    cell.fill.solid()
    cell.fill.fore_color.rgb = fill_color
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
    add_text(slide, MX, 0.52, BODY_W, 0.68, title, size=TITLE_FONT, color=BLUE, bold=True)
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


# [[CHUNK_B]]
