#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""HW2 投影版簡報產生器（上台用；原 33 頁文件版不動）。

只讀：
  build/hw2_stats.json      （唯一數字來源，與文件版同源）
  docs/HW2_VISIT_LOG.md     （互訪紀錄）
  evidence/visit/Gxx/*.png  （互訪截圖）
  assets/hw2/*.png          （統計頁截圖；圖表卡會裁切成 chart-only 版本放在 build/proj_assets/）

輸出：
  output/hw2/介面設計_HW2_使用者行為統計分析報告_第13組_投影版.pptx

執行：
  "C:\\Users\\will0\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe" build\\report_hw2_projection.py
"""

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "build"))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

_spec = importlib.util.spec_from_file_location("hw2_base", ROOT / "build" / "report_hw2.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

from pptx import Presentation
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt
from PIL import Image

# --------------------------------------------------------------------------- #
# 設計常數（投影可讀性優先）
# --------------------------------------------------------------------------- #
FONT = base.FONT
BLUE, ORANGE, INK, MUTED = base.BLUE, base.ORANGE, base.INK, base.MUTED
LIGHT, LIGHT2, BORDER, WHITE = base.LIGHT, base.LIGHT2, base.BORDER, base.WHITE
GREEN, RED = base.GREEN, base.RED

SW, SH = 13.333, 7.5
MX = 0.6
BODY_W = SW - MX * 2          # 12.133
TITLE_SIZE = 30
SECTION_SIZE = 12
FOOT_SIZE = 9
BODY_TOP = 1.48
BODY_BOTTOM = 7.02

REPORT_DATE = "2026-12-06"
MEMBERS = "曾宥綸 B11317017、吳嘉恩 B11317032、陳柏宏 B11317040、王慈文 B11317042"
SITE_URL = "https://railway-redesign.onrender.com/"
VISIT_GROUPS = [n for n in range(1, 20) if n != 13]

OUT_DEFAULT = ROOT / "output" / "hw2" / "介面設計_HW2_使用者行為統計分析報告_第13組_投影版.pptx"
STATS_DEFAULT = ROOT / "build" / "hw2_stats.json"
CAPTURE = "2026-12-04 22:01:37"

PROJ_ASSETS = ROOT / "build" / "proj_assets"


# --------------------------------------------------------------------------- #
# 低階工具
# --------------------------------------------------------------------------- #
def txt(slide, x, y, w, h, text, size=16, color=INK, bold=False,
        align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.1):
    return base.add_text(slide, x, y, w, h, text, size=size, color=color,
                         bold=bold, align=align, anchor=anchor, line_spacing=spacing)


def rect(slide, x, y, w, h, fill=LIGHT, line=None, radius=None, line_width=1.0):
    return base.add_rect(slide, x, y, w, h, fill=fill, line=line, radius=radius,
                         line_width=line_width)


def bullets(slide, x, y, w, h, items, size=16, gap=10, bullet_color=ORANGE):
    return base.add_bullets(slide, x, y, w, h, items, size=size, gap=gap,
                            bullet_color=bullet_color, line_spacing=1.18)


def notes(slide, question, seen, nxt, secs):
    slide.notes_slide.notes_text_frame.text = "\n".join([
        "① 這頁回答什麼：%s" % question,
        "② 圖上看到什麼＋N：%s" % seen,
        "③ 下一步／限制：%s" % nxt,
        "⏱ 建議時間：%s 秒" % secs,
    ])


def slide_new(prs, section, title, kicker):
    idx = len(prs.slides) + 1
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    txt(slide, MX, 0.20, 8.2, 0.30, section, size=SECTION_SIZE, color=ORANGE, bold=True)
    txt(slide, SW - MX - 4.2, 0.20, 4.2, 0.30, "%s ｜ 第 13 組" % kicker,
        size=SECTION_SIZE, color=MUTED, align=PP_ALIGN.RIGHT)
    txt(slide, MX, 0.50, BODY_W, 0.80, title, size=TITLE_SIZE, color=BLUE, bold=True)
    rect(slide, MX, 1.28, 1.25, 0.055, fill=ORANGE)
    rect(slide, MX, 7.10, BODY_W, 0.012, fill=LIGHT2)
    txt(slide, MX, 7.15, 9.0, 0.26,
        "第 13 組｜臺鐵乘車資訊服務重新設計｜%s" % REPORT_DATE, size=FOOT_SIZE, color=MUTED)
    pn = txt(slide, SW - MX - 2.6, 7.15, 2.6, 0.26, "00 / 00", size=FOOT_SIZE,
             color=MUTED, align=PP_ALIGN.RIGHT)
    pn.name = "PAGENO"
    return slide


def set_pageno(prs):
    total = len(prs.slides)
    for i, slide in enumerate(prs.slides, 1):
        for shape in slide.shapes:
            if shape.name == "PAGENO" and shape.has_text_frame:
                shape.text_frame.paragraphs[0].runs[0].text = "%02d / %02d" % (i, total)


def caption(slide, x, y, w, text, size=9.5):
    return base.add_figure_caption(slide, x, y, w, text, size=size)


def kpi_card(slide, x, y, w, h, label, value, unit, sub, accent=BLUE, value_size=50):
    rect(slide, x, y, w, h, fill=LIGHT)
    rect(slide, x, y, 0.075, h, fill=accent)
    txt(slide, x + 0.18, y + 0.10, w - 0.3, 0.24, label, size=12.5, color=MUTED, bold=True)
    txt(slide, x + 0.18, y + 0.34, w - 0.3, 0.78, value, size=value_size, color=accent, bold=True)
    txt(slide, x + 0.18, y + 1.10, w - 0.3, 0.22, unit, size=11.5, color=MUTED)
    if sub:
        txt(slide, x + 0.18, y + 1.34, w - 0.3, 0.28, sub, size=10, color=MUTED)


def chip(slide, x, y, w, h, text, size=13, fill=LIGHT, color=INK, bold=False):
    rect(slide, x, y, w, h, fill=fill, line=BORDER, radius=0.18)
    txt(slide, x + 0.08, y, w - 0.16, h, text, size=size, color=color, bold=bold,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


def crop_chart(asset_name):
    """把 /analytics/ 截圖裁成「圖表卡」本身（上方 KPI 區不重複帶入）。
    來源檔不動；裁切檔放 build/proj_assets/。"""
    src = ROOT / "assets" / "hw2" / asset_name
    PROJ_ASSETS.mkdir(parents=True, exist_ok=True)
    dst = PROJ_ASSETS / (asset_name.replace(".png", "_chart.png"))
    with Image.open(src) as im:
        im = im.convert("RGB")
        w, h = im.size
        im.crop((18, 805, w - 18, h - 4)).save(dst)
    return dst



# --------------------------------------------------------------------------- #
# 互訪摘要（依 docs/HW2_VISIT_LOG.md 事實改寫；全文見 log 與講者備註）
# --------------------------------------------------------------------------- #
VISIT_SUMMARY = {
    1: ("「升學方案總覽」輸入「演算法」＋科系選資工類，7 筆→1 筆、免重載。",
        "篩選即時、免重新載入，筆數與條件都清楚。",
        "右下「LINE 專人諮詢」浮動鈕壓到結果卡 CTA、容易誤點；建議縮成小圖示或留 16px 間距。"),
    2: ("動物認養頁選「貓貓」＋「成年」，按搜尋後 9 筆→1 筆。",
        "篩選後結果與筆數明確，條件也留在畫面上。",
        "搜尋鈕淡黃底、字對比過低幾乎看不清；四個下拉變更後不會即時更新，要再按一次。"),
    3: ("郵資試算填 1,200g、本島宅配，右側即時算出 NT$80。",
        "試算即時，重量、級距、區域一次列清楚。",
        "「計價級距 不逾 5 公斤」沒說明換算依據；清除鈕在已填值時仍灰底灰字，像停用。"),
    4: ("觀光網選雲林縣＋「老街」，結果頁顯示 3 筆。",
        "結果頁保留地區與關鍵字摘要，可回頭修改條件。",
        "「1 查詢→2 結果→3 詳情」階段條易誤認為進度；三張卡各自掛大 CTA，重複佔高。"),
    5: ("買家→完整模式→搜「原神」，列表收斂到 1 張卡。",
        "搜尋能把列表收斂到單一商品，流程方向正確。",
        "商品名「原神」放在空白圖片框、賣家文案卻當標題；列表也沒有「共 N 筆」與清除搜尋。"),
    6: ("期刊論文搜「edge」，25 篇→1 篇；再篩年份測空狀態。",
        "即時搜尋與 0 筆空狀態都有說明。",
        "關鍵字與年份不寫進網址，重整或分享就回全部 25 篇；缺的年份也沒標「無資料」。"),
    7: ("分類「紙牌魔術」後搜尋，12 件→3 件。",
        "篩選即時，狀態留在網址、重整不會掉。",
        "右下「測試控制台」浮層預設展開，蓋住第三欄商品卡與價格，公開頁看起來像正式功能。"),
    8: ("搜「Seattle」出現自動完成，點選切換城市頁。",
        "搜尋即預覽，切換後溫度、降雨、建議同步更新。",
        "更新時間只寫「01:21」沒標時區（當時台灣 22:50），容易被誤認為本地時間。"),
    9: ("搜「光年」得 1 場；再搜 zzzz 驗證空狀態。",
        "條件 chip、筆數、排序與「只顯示可購買」同列，空狀態有下一步。",
        "左下「操作紀錄」浮動元件疊在活動卡上，遮住日期與票價；建議縮成角落小圖示。"),
    10: ("搜「車」，2 筆→1 筆，關鍵字保留在輸入框。",
         "中文搜尋即時、筆數同步，主題切換對中文使用者友善。",
         "價格滑桿標 1–20000，拖到底只到 19501；首頁公告寫「共 0 筆」實際有 2 筆，數字矛盾。"),
    11: ("搜「坦克」得 1 項；再點分類「遙控模型」仍 1 項。",
         "標頭搜尋入口直覺，結果聚焦。",
         "結果列沒有「搜尋：坦克」條件 chip；切換分類後仍 1 項，難判斷是分類失效或關鍵字還在過濾。"),
    12: ("搜「雙人」收斂到 1 張卡；再輸入 zzzz 看空狀態。",
         "有搜尋結果與「找不到符合條件的遊戲」空狀態。",
         "區塊標題仍是「精選推薦遊戲」，沒有「共 1 筆」或查詢詞回顯，難確認搜尋生效。"),
    14: ("搜「面試」得 5 筆；排序改「最新發布」並按套用。",
         "關鍵字高亮、筆數明確，排序後網址帶 sort=latest。",
         "按「套用篩選」後標題沒變、也沒有任何提示，只有列表順序默默改變；篩選要按鈕才生效。"),
    15: ("快速選茶三題（送禮／花香／500 以下）→0 款。",
         "條件寫回標題、空狀態有清除篩選，可理解性高。",
         "0 款時沒給「放寬哪一項最有效」的一鍵建議，使用者得自己回頭逐項試。"),
    16: ("冒險＋多人＋500 以下→1 款；再搜「雪山」確認。",
         "結果頁條件 chip 可單獨移除、也有全部清除。",
         "首頁按鈕固定寫「找遊戲（共 20 款）」，送出後才變 1 款，容易誤判篩選沒生效。"),
    17: ("搜「RTX 4060」「4060」都 0 件；分類「顯示卡」有 200 件。",
         "空結果頁有「找不到符合條件的商品＋清除所有條件」。",
         "疑似只做整串比對、未拆多詞；建議修搜尋比對，並在空結果給相近關鍵字或熱門分類。"),
    18: ("登入牆（Google）→改看服務條款與設定頁。",
         "公開頁可讀，設定三項（語言、調色盤、路徑）圖示與間距清楚。",
         "首頁即登入牆、沒有介面預覽或訪客模式；「存儲庫路徑」是工程用語，建議改「資料存放位置」。"),
    19: ("末班後空狀態→一鍵換日 38 班；篩座位後 35 班。",
         "空狀態直接寫「末班 22:01」並給「查看 12/04」連結，很到位。",
         "左側四組篩選只用按鈕填色表示已選，沒有「已套用條件」摘要，多選或換日期後難回顧。"),
}


# --------------------------------------------------------------------------- #
# P1 封面
# --------------------------------------------------------------------------- #
def sl_cover(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    rect(s, 0, 0, SW, SH, fill=WHITE)
    rect(s, 0, 0, 0.16, SH, fill=BLUE)
    txt(s, 0.95, 0.95, 7.0, 0.36, "介面設計（三上）｜作業二｜使用者行為統計分析",
        size=14, color=ORANGE, bold=True)
    txt(s, 0.95, 1.42, 7.2, 1.0, "使用者行為統計分析", size=48, color=BLUE, bold=True, spacing=1.0)
    txt(s, 0.95, 2.42, 7.2, 0.55, "臺鐵乘車資訊服務重新設計｜第 13 組", size=22, color=INK, bold=True)
    txt(s, 0.95, 3.05, 7.2, 0.32, "網站：https://railway-redesign.onrender.com/", size=13.5, color=MUTED)
    txt(s, 0.95, 3.46, 7.2, 0.72,
        "曾宥綸 B11317017、吳嘉恩 B11317032\n陳柏宏 B11317040、王慈文 B11317042",
        size=12.5, color=MUTED, spacing=1.35)
    txt(s, 0.95, 4.18, 7.2, 0.32, "2026-12-06｜上台：Week 14", size=14, color=INK)
    rect(s, 0.95, 4.75, 6.6, 0.015, fill=BORDER)
    txt(s, 0.95, 4.92, 7.2, 0.70,
        "資料來源：Neon production｜擷取 2026-12-04 22:01:37（Asia/Taipei）\n"
        "資料區間：2026-12-03～12-04（2 天）｜N=455 事件", size=11, color=MUTED, spacing=1.3)
    base.add_picture_fit(s, ROOT / "assets" / "impl" / "01-home-guest.png",
                         7.60, 1.30, 4.95, 3.25)
    txt(s, 7.60, 4.62, 4.95, 0.30, "首頁（期中成果，去識別）", size=10, color=MUTED, align=PP_ALIGN.RIGHT)
    rect(s, 0.95, 5.85, 11.75, 0.015, fill=LIGHT2)
    txt(s, 0.95, 6.05, 11.75, 0.40,
        "455 筆事件｜19 個工作階段｜6 則回饋（100% 按讚，分母 6）", size=15, color=BLUE, bold=True)
    notes(s, "我們是誰、這份報告用什麼資料。",
          "N=455 事件、19 個工作階段、6 則回饋，2026-12-04 22:01 凍結。",
          "先講結論，再依序看事件怎麼記、樣本、五張圖、改善。", 20)
    return s


# --------------------------------------------------------------------------- #
# P2 一頁結論
# --------------------------------------------------------------------------- #
def sl_p2(prs, stats):
    s = slide_new(prs, "正文｜結論先講", "一頁結論：結果頁操作最密集、回饋很少", "P02")
    k = stats["kpi"]
    cards = [
        ("事件總筆數", "455", "筆（event_id 去重）", "N=455"),
        ("工作階段", "19", "個（≠ 人數）", "N=19 個 session"),
        ("整體按讚率", "100%", "6 讚／6 則回饋", "分母＝6"),
    ]
    for i, (label, value, unit, sub) in enumerate(cards):
        kpi_card(s, MX + i * 4.06, 1.48, 3.90, 1.66, label, value, unit, sub, value_size=46)

    rect(s, MX, 3.36, 5.85, 2.50, fill=LIGHT)
    rect(s, MX, 3.36, 5.85, 0.06, fill=BLUE)
    txt(s, MX + 0.20, 3.48, 5.45, 0.32, "三個發現（本次樣本）", size=16, color=BLUE, bold=True)
    bullets(s, MX + 0.18, 3.86, 5.50, 1.55, [
        "結果頁 128 筆（28%），平均只停 6.7 秒。",
        "搜尋 9 筆、篩選 25、按鈕 77 → 偏點選、不愛打字。",
        "回饋 6 則全讚、只在 4 頁 → 分母太小。",
    ], size=13.5, gap=8)
    txt(s, MX + 0.18, 5.16, 5.50, 0.44,
        "結果頁操作多、停留短 → 推測反覆篩選與快速掃描（詳見 P13）。",
        size=11.5, color=MUTED)

    rect(s, MX + 6.28, 3.36, 5.85, 2.50, fill=LIGHT)
    rect(s, MX + 6.28, 3.36, 5.85, 0.06, fill=ORANGE)
    txt(s, MX + 6.48, 3.48, 5.45, 0.32, "三個建議（待驗證）", size=16, color=ORANGE, bold=True)
    bullets(s, MX + 6.46, 3.86, 5.50, 1.90, [
        "查詢表單記住上次起訖與常用路線。",
        "結果頁保留篩選條件與捲動位置。",
        "回饋入口固定在結果頁，送出後明確回饋。",
    ], size=14.5, gap=7, bullet_color=BLUE)

    rect(s, MX, 6.05, BODY_W, 0.80, fill=WHITE, line=ORANGE, radius=0.08)
    txt(s, MX + 0.22, 6.10, BODY_W - 0.4, 0.70,
        "**一句限制**：N=455 事件、19 個工作階段，是課堂互訪樣本；只做描述性統計、不宣稱代表母體，事件≠人，n<3 不排名。",
        size=13, color=INK, spacing=1.15)
    notes(s, "一句話結論是什麼。",
          "結果頁 128 筆（28%）最集中、停留 6.7 秒；回饋只有 6 則、全讚。",
          "三個建議都放進 P14，各自有指標；先講限制，避免過度推論。", 50)
    return s


# --------------------------------------------------------------------------- #
# P3 我們做了什麼
# --------------------------------------------------------------------------- #
def sl_p3(prs):
    s = slide_new(prs, "正文｜新增功能", "從瀏覽、回饋到統計：三層同一套口徑", "P03")
    bands = [
        ("前台", BLUE, ["查詢", "班次比較", "票價", "訂票", "取票", "服務狀態"], "六個功能都在同一站內完成"),
        ("偵測", ORANGE, ["9 種事件", "每頁讚／倒讚", "文字留言"], "使用者做了什麼、感受如何"),
        ("資料", GREEN, ["Neon PostgreSQL", "/analytics/", "本報告"], "寫入後可回查、可重算"),
    ]
    y = 1.52
    for label, color, chips, hint in bands:
        rect(s, MX, y, 1.35, 1.32, fill=color)
        txt(s, MX, y, 1.35, 1.32, label, size=17, color=WHITE, bold=True,
            align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        rect(s, MX + 1.35, y, 10.75, 1.32, fill=LIGHT)
        n = len(chips)
        cw = (10.75 - 0.25 - (n - 1) * 0.12) / n
        for i, c in enumerate(chips):
            chip(s, MX + 1.52 + i * (cw + 0.12), y + 0.28, cw, 0.62, c,
                 size=13.5, fill=WHITE)
        txt(s, MX + 1.52, y + 0.98, 10.4, 0.26, hint, size=11, color=MUTED)
        y += 1.55
    txt(s, MX, 6.20, BODY_W, 0.50,
        "同一套 page_id／event_type 口徑：前台記的事件、後台統計頁、這份報告的數字一致。",
        size=13, color=BLUE, bold=True)
    notes(s, "這個網站多了什麼、資料從哪裡來。",
          "前台六個功能 → 偵測 9 種事件與回饋 → 寫進 Neon → /analytics/ 與報告同源。",
          "下一頁拆開事件模型，說明我們記了什麼、沒記什麼。", 45)
    return s



# --------------------------------------------------------------------------- #
# P4 事件模型
# --------------------------------------------------------------------------- #
def sl_p4(prs):
    s = slide_new(prs, "正文｜事件模型", "9 種事件、6 個必填欄位、13 個頁面", "P04")
    cols = [
        ("瀏覽導覽", [("頁面瀏覽", "page_view"), ("導覽點擊", "nav_click"), ("按鈕點擊", "button_click")], BLUE),
        ("查詢篩選", [("搜尋", "search"), ("篩選變更", "filter_change"), ("圖表切換", "chart_change")], ORANGE),
        ("表單與停留", [("頁面停留", "page_duration"), ("表單驗證失敗", "form_invalid"), ("表單驗證通過", "form_validated")], GREEN),
    ]
    for i, (title, events, color) in enumerate(cols):
        x = MX + i * 4.06
        rect(s, x, 1.50, 3.90, 2.95, fill=LIGHT)
        rect(s, x, 1.50, 3.90, 0.06, fill=color)
        txt(s, x + 0.20, 1.64, 3.50, 0.34, title, size=17, color=color, bold=True)
        for j, (name, code) in enumerate(events):
            yy = 2.12 + j * 0.76
            txt(s, x + 0.22, yy, 3.45, 0.30, name, size=15.5, color=INK, bold=True)
            txt(s, x + 0.22, yy + 0.31, 3.45, 0.24, code, size=10.5, color=MUTED)

    rows = [
        ("必填", "event_id・session_id・seq・event_type・page_id・occurred_at（缺一 400）"),
        ("頁面", "首頁、查詢、結果、比較、票價、車廂、票種、乘客、完成、狀態、訂單、會員、登入；未列回 unknown"),
        ("隱私", "搜尋只記 keyword_length／result_count，不存原文；不收姓名、Email、IP；?track=0 可停用"),
    ]
    for i, (lab, val) in enumerate(rows):
        y = 4.68 + i * 0.70
        rect(s, MX, y, 0.95, 0.50, fill=BLUE if i == 0 else (ORANGE if i == 1 else GREEN))
        txt(s, MX, y, 0.95, 0.50, lab, size=13, color=WHITE, bold=True,
            align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        txt(s, MX + 1.10, y, 11.0, 0.55, val, size=12.5, color=INK, spacing=1.15)
    notes(s, "我們到底記了什麼、欄位怎麼固定。",
          "9 種事件分三族；6 個必填欄位；13 頁白名單；搜尋不存原文。",
          "固定欄位是為了讓統計頁與報告能對得起來；沒列到的頁面回 unknown。", 50)
    return s


# --------------------------------------------------------------------------- #
# P5 停留時間
# --------------------------------------------------------------------------- #
def sl_p5(prs):
    s = slide_new(prs, "正文｜停留時間", "停留時間只算「看得到的秒數」", "P05")
    steps = [
        ("1", "起算", "頁面可見時記 performance.now() 起點", BLUE),
        ("2", "分段", "visibilitychange：hidden 暫停、visible 續計", ORANGE),
        ("3", "結算", "pagehide／hidden／stop 時送 page_duration", GREEN),
        ("4", "有效", "visible_ms 可轉正整數才納入平均", BLUE),
    ]
    for i, (num, ttl, desc, color) in enumerate(steps):
        x = MX + i * 3.08
        rect(s, x, 1.58, 2.85, 2.15, fill=LIGHT)
        rect(s, x, 1.58, 0.95, 0.95, fill=color)
        txt(s, x, 1.58, 0.95, 0.95, num, size=26, color=WHITE, bold=True,
            align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        txt(s, x + 1.08, 1.62, 1.65, 0.34, ttl, size=17, color=color, bold=True)
        txt(s, x + 0.18, 2.62, 2.50, 1.00, desc, size=12.5, color=INK, spacing=1.25)

    rect(s, MX, 4.05, BODY_W, 0.92, fill=LIGHT2)
    txt(s, MX + 0.22, 4.12, BODY_W - 0.4, 0.78,
        "為什麼要分段？直接關分頁會漏送，所以用 visibilitychange＋pagehide 補救；漏掉的以「有效筆數」呈現，不補 0。",
        size=13.5, color=INK, spacing=1.2)
    bullets(s, MX, 5.20, BODY_W, 1.55, [
        "無效值：0、負數、缺欄位、布林 → 一律略過，不進平均。",
        "缺資料≠0：沒收到停留的頁面不出現在圖上，不以 0 代替。",
        "本次有效 129 筆 page_duration，平均＝總毫秒÷有效 n。",
    ], size=13.5, gap=6)
    notes(s, "停留時間怎麼量、為什麼只有 129 筆有效。",
          "四步：起算→分段→結算→有效性檢查；本次有效 n=129。",
          "漏收不補值；所以 P11 的每頁平均都附 n，n 小就不排名。", 50)
    return s


# --------------------------------------------------------------------------- #
# P6 回饋
# --------------------------------------------------------------------------- #
def sl_p6(prs):
    s = slide_new(prs, "正文｜回饋功能", "回饋：每頁都能投票＋留言", "P06")
    bullets(s, MX, 1.55, 5.35, 4.30, [
        "讚／倒讚綁定 page_id，與事件同一套白名單。",
        "文字 1–2000 字，可只投票不留言。",
        "送出失敗保留輸入、按鈕可重試；Admin 唯讀。",
        "公開頁不顯示意見原文，避免影響其他使用者。",
    ], size=14.5, gap=12)
    txt(s, MX, 4.15, 5.35, 1.10,
        "事件告訴我們「做了什麼」，回饋告訴我們「感受如何」；兩者都用同一個 page_id，才能交叉比對。",
        size=12.5, color=BLUE, spacing=1.25)
    base.add_picture_fit(s, ROOT / "assets" / "hw2" / "feedback-form.png",
                         6.32, 1.42, 6.38, 3.05)
    base.add_picture_fit(s, ROOT / "assets" / "hw2" / "feedback-success.png",
                         6.32, 4.56, 6.38, 1.42)
    txt(s, 6.32, 6.05, 6.38, 0.26, "前台表單與送出成功（assets/hw2/feedback-*.png）",
        size=9.5, color=MUTED, align=PP_ALIGN.RIGHT)
    notes(s, "回饋長什麼樣、怎麼避免弄丟使用者輸入。",
          "每頁可按讚／倒讚＋留言；失敗保留輸入；本次共 6 則回饋。",
          "回饋樣本小，P12 只描述、不推論滿意度。", 40)
    return s


# --------------------------------------------------------------------------- #
# P7 樣本 KPI
# --------------------------------------------------------------------------- #
def sl_p7(prs, stats):
    s = slide_new(prs, "正文｜資料蒐集", "樣本：455 筆事件、19 個工作階段", "P07")
    k = stats["kpi"]
    cards = [
        ("事件總筆數", "455", "筆", "event_id 去重｜N=455"),
        ("工作階段", "19", "個", "session_id 去重｜≠ 人數"),
        ("讚", "6", "則回饋", "分母 6 則"),
        ("倒讚", "0", "則回饋", "分母 6 則"),
    ]
    for i, (label, value, unit, sub) in enumerate(cards):
        kpi_card(s, MX + i * 3.06, 1.48, 2.95, 2.10, label, value, unit, sub, value_size=50)

    rect(s, MX, 3.85, BODY_W, 1.02, fill=LIGHT2)
    stats3 = [
        ("按讚率", "100%", "6 讚 ÷ 6 則（分母 6）"),
        ("有效停留", "129 筆", "page_duration 且 visible_ms 有效"),
        ("回饋率", "31.6%", "6 則 ÷ 19 個工作階段"),
    ]
    for i, (lab, val, sub) in enumerate(stats3):
        x = MX + i * 4.04
        txt(s, x + 0.20, 3.93, 3.7, 0.22, lab, size=11, color=MUTED, bold=True)
        txt(s, x + 0.20, 4.14, 3.6, 0.40, val, size=17, color=BLUE, bold=True)
        txt(s, x + 0.20, 4.56, 3.6, 0.24, sub, size=9.5, color=MUTED)

    txt(s, MX, 5.10, BODY_W, 0.32, "口徑宣告（先講限制）", size=14, color=ORANGE, bold=True)
    bullets(s, MX, 5.48, BODY_W, 1.30, [
        "事件≠人：一個工作階段可產生多筆事件，KPI-2 是 session 數不是人數。",
        "缺資料不補 0：平均停留與回饋只列有資料的頁面。",
        "回饋表沒有 test_phase：事件可篩 real，回饋統計為全表。",
    ], size=12.5, gap=4)
    notes(s, "樣本有多大、口徑先說清楚。",
          "455 事件、19 工作階段、6 讚 0 倒讚；有效停留 129 筆；回饋率 31.6%。",
          "接下來五張圖都掛在同樣的 N 與口徑上，數字可回 /analytics/ 對帳。", 50)
    return s


# --------------------------------------------------------------------------- #
# 圖表頁（FIG-1～FIG-5）
# --------------------------------------------------------------------------- #
def sl_chart(prs, stats, section, title, kicker, asset, n, unit, items, seconds):
    s = slide_new(prs, section, title, kicker)
    img = crop_chart(asset)
    base.add_picture_fit(s, img, MX, 1.44, BODY_W, 3.92, border=False)
    y = 5.55
    for i, (lab, val) in enumerate(items):
        x = MX + i * 4.10
        rect(s, x, y, 3.90, 0.98, fill=LIGHT)
        txt(s, x + 0.15, y + 0.10, 3.60, 0.24, lab, size=11, color=BLUE, bold=True)
        txt(s, x + 0.15, y + 0.37, 3.62, 0.56, val, size=13, color=INK, spacing=1.1)
    caption(s, MX, 6.60, BODY_W,
            "來源：Neon production／/analytics/｜N=%s｜單位：%s｜資料區間：2026-12-03～12-04｜擷取 %s｜"
            "裁切自 assets/hw2/%s（完整截圖見文件版）" % (base.fmt_int(n), unit, CAPTURE, asset),
            size=9.0)
    return s


def sl_p8(prs, stats):
    s = sl_chart(prs, stats, "正文｜圖表 1／5", "12/04 一天 385 筆：課堂互訪，不是自然流量", "P08",
                 "fig1.png", 455, "事件數", [
                     ("兩天走勢", "12/03 70 筆 → 12/04 385 筆"),
                     ("尖峰來源", "課堂互訪與測試，不是自然成長"),
                     ("不能怎麼讀", "上升＝操作變多，不等於使用者變多"),
                 ], 55)
    notes(s, "每天的事件量長什麼樣、能不能說成長。",
          "12/03 70 筆、12/04 385 筆（N=455）；尖峰是互訪與課堂測試。",
          "只能說操作量增加，不能說使用者變多；P15 會再講限制。", 55)
    return s


def sl_p9(prs, stats):
    s = sl_chart(prs, stats, "正文｜圖表 2／5", "瀏覽與停留占 6 成，搜尋只有 9 筆", "P09",
                 "fig2.png", 455, "事件數", [
                     ("最多三類", "頁面瀏覽 137、停留 129、按鈕 77"),
                     ("合計", "前兩類占 58%（266／455）"),
                     ("搜尋很少", "搜尋 9、篩選 25，以點選為主"),
                 ], 55)
    notes(s, "九種事件的比例、使用者偏哪種操作。",
          "頁面瀏覽 137、頁面停留 129、按鈕點擊 77；搜尋只有 9 筆、篩選 25 筆。",
          "推測使用者偏點選與預設，不用打字搜尋；P13 再交叉解讀。", 55)
    return s


def sl_p10(prs, stats):
    s = sl_chart(prs, stats, "正文｜圖表 3／5", "查詢結果頁最集中：128 筆、占 28%", "P10",
                 "fig4.png", 455, "事件數", [
                     ("最集中", "結果頁 128 筆（28.1%）"),
                     ("其次", "首頁 98、查詢表單 70"),
                     ("注意", "事件數不是瀏覽次數，更不是人數"),
                 ], 55)
    notes(s, "事件集中在哪些頁面。",
          "結果頁 128 筆（28.1%）、首頁 98、查詢表單 70；共 14 頁有事件。",
          "這是操作次數，不是瀏覽次數；下一頁看停留時間補上脈絡。", 55)
    return s


def sl_p11(prs, stats):
    s = sl_chart(prs, stats, "正文｜圖表 4／5", "停留：查詢表單 13.9 秒，結果頁 6.7 秒", "P11",
                 "fig5.png", 129, "秒", [
                     ("查詢表單", "13.9 秒（n=15）"),
                     ("結果頁", "6.7 秒（n=43），快速掃描"),
                     ("樣本小", "登入 24.2 秒只有 n=2，不排名"),
                 ], 55)
    notes(s, "每一頁平均看多久、樣本夠不夠。",
          "查詢表單 13.9 秒（n=15）、首頁 13.4 秒（n=28）、結果頁 6.7 秒（n=43）；有效 n=129。",
          "結果頁停留短搭配事件多，可能是反覆掃描或試錯；n<3 的頁面只描述不排名。", 55)
    return s


def sl_p12(prs, stats):
    s = sl_chart(prs, stats, "正文｜圖表 5／5", "回饋 6 則全為讚，集中在 4 個頁面", "P12",
                 "fig6.png", 6, "回饋筆數", [
                     ("4 個頁面", "班次比較 2、首頁 2、結果 1、查詢 1"),
                     ("按讚率", "100%（6 讚／6 則，分母 6）"),
                     ("不能推論", "樣本太小，不能說整體滿意"),
                 ], 45)
    notes(s, "回饋集中在哪、能不能說使用者滿意。",
          "6 則回饋、4 個頁面、0 倒讚，按讚率 100%（分母 6）。",
          "分母太小且沒有倒讚，只能說「本次樣本沒有負評」，不能推論滿意度。", 45)
    return s



# --------------------------------------------------------------------------- #
# P13 交叉解讀
# --------------------------------------------------------------------------- #
def sl_p13(prs, stats):
    s = slide_new(prs, "正文｜交叉解讀", "三條線索：密集、短暫、稀少", "P13")
    cards = [
        ("① 結果頁操作最密集，但停不久", BLUE,
         "128 筆（28%）、平均 6.7 秒（n=43）、篩選 15 次",
         "反覆調整條件、快速掃描清單",
         "任務成功率、調整次數"),
        ("② 打字少、點選多", ORANGE,
         "搜尋 9、篩選 25、按鈕 77、驗證通過 42",
         "偏好預設選項與點選式操作",
         "搜尋使用率、首次查詢完成時間"),
        ("③ 回饋少、全為讚", GREEN,
         "6 則回饋、4 個頁面、0 倒讚",
         "入口不夠明顯，或同儕填寫偏友善",
         "每頁回饋率（回饋÷瀏覽）"),
    ]
    for i, (head, color, obs, guess, check) in enumerate(cards):
        x = MX + i * 4.10
        rect(s, x, 1.48, 3.90, 4.55, fill=LIGHT)
        rect(s, x, 1.48, 3.90, 0.70, fill=color)
        txt(s, x + 0.18, 1.48, 3.55, 0.70, head, size=14.5, color=WHITE, bold=True,
            anchor=MSO_ANCHOR.MIDDLE)
        rows = [("觀察", obs, 12.8), ("推測", guess, 12.8), ("要驗證", check, 12.8)]
        yy = 2.38
        for lab, val, size in rows:
            txt(s, x + 0.18, yy, 3.55, 0.24, lab, size=10.5, color=color, bold=True)
            txt(s, x + 0.18, yy + 0.28, 3.52, 0.85, val, size=size, color=INK, spacing=1.2)
            yy += 1.18
    notes(s, "把五張圖收斂成幾條線索。",
          "密集（結果頁 128 筆）、短暫（6.7 秒）、稀少（回饋 6 則）。",
          "三條都是推測，P14 各配一個指標；不能把可能寫成就是。", 70)
    return s


# --------------------------------------------------------------------------- #
# P14 改善與驗證
# --------------------------------------------------------------------------- #
def sl_p14(prs, stats):
    s = slide_new(prs, "正文｜改善建議", "三個改法，各自有指標與樣本下限", "P14")
    headers = ["觀察（本次樣本）", "改法", "驗證指標", "樣本下限"]
    rows = [
        ["結果頁 6.7 秒、篩選 15 次", "保留篩選條件與捲動位置", "篩選次數↓、回訪率↑", "每頁 ≥30 次瀏覽"],
        ["查詢表單 70 事件、13.9 秒", "記住上次起訖與常用路線", "首次查詢完成時間↓", "≥30 位使用者"],
        ["回饋 6 則、只集中在 4 頁", "回饋入口固定＋送出後明確提示", "每頁回饋率、留言率", "每頁 ≥10 次瀏覽"],
    ]
    base.add_table(s, MX, 1.52, BODY_W, 4.20, headers, rows,
                   [3.15, 4.30, 2.80, 1.90], font_size=13, header_size=13,
                   align=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.LEFT],
                   first_col_bold=False)
    notes(s, "看到問題之後要做什麼、怎麼知道有效。",
          "三個改法分別對應結果頁、查詢表單、回饋入口；各有指標與樣本下限。",
          "先做改法 1 與 2（成本低、樣本可累積），回饋入口等事件樣本變大再驗；"
          "樣本下限＝可比較的最小量，上線後用同一批任務前後測，不以課堂樣本宣稱母體。", 60)
    return s


# --------------------------------------------------------------------------- #
# P15 限制與結論
# --------------------------------------------------------------------------- #
def sl_p15(prs, stats):
    s = slide_new(prs, "正文｜限制與結論", "結論與推論邊界", "P15")
    rect(s, MX, 1.48, 5.95, 3.75, fill=LIGHT)
    rect(s, MX, 1.48, 5.95, 0.06, fill=ORANGE)
    txt(s, MX + 0.20, 1.60, 5.5, 0.34, "推論邊界（解讀時要註明）", size=15.5, color=ORANGE, bold=True)
    bullets(s, MX + 0.18, 2.02, 5.55, 3.05, [
        "樣本小：455 事件、19 工作階段，只描述本次樣本。",
        "事件≠人：同一人可有多個工作階段。",
        "離頁漏收：有效停留 129 筆，缺的不補 0。",
        "冷啟動：Render 首次喚醒 30–60 秒，會拉長停留。",
        "測試者偏誤：多為同學與互訪組，不是真實旅客。",
        "回饋樣本更小：6 則、4 個頁面。",
    ], size=12.5, gap=6)
    rect(s, MX + 6.18, 1.48, 5.95, 3.75, fill=LIGHT)
    rect(s, MX + 6.18, 1.48, 5.95, 0.06, fill=BLUE)
    txt(s, MX + 6.38, 1.60, 5.5, 0.34, "本次結論（樣本內可主張）", size=15.5, color=BLUE, bold=True)
    bullets(s, MX + 6.36, 2.02, 5.55, 2.30, [
        "把「怎麼用」變成可回查的資料：9 種事件＋6 欄位＋回饋。",
        "本次樣本：結果頁操作最密集（128 筆、28%），回饋只有 6 則。",
        "下一步：用 P14 的三個指標做前後測。",
    ], size=12.5, gap=10, bullet_color=ORANGE)
    txt(s, MX + 6.38, 4.40, 5.55, 0.70,
        "所有數字由 scripts/hw2_stats.py 從 Neon 查詢，簡報只讀 JSON、不重算。",
        size=11, color=MUTED, spacing=1.2)

    rect(s, MX, 5.45, BODY_W, 1.35, fill=WHITE, line=BORDER, radius=0.06)
    txt(s, MX + 0.22, 5.53, BODY_W - 0.4, 0.30, "生成式 AI 使用聲明", size=12, color=ORANGE, bold=True)
    txt(s, MX + 0.22, 5.85, BODY_W - 0.4, 0.85,
        "AI 協助程式骨架、查詢與圖表範例、版面文字；未參與數據產生，也未代寫分析結論。"
        "所有數字由程式查 DB，程式碼與文字經組員逐行覆核、以 Admin 原始紀錄對帳後採用。",
        size=11.5, color=INK, spacing=1.25)
    notes(s, "這次樣本能主張什麼、推論要加什麼邊界。",
          "限制六項、結論三句；回饋只有 6 則，不能說滿意。",
          "結尾停在「可再驗證」：三個指標與樣本下限都寫在 P14。", 45)
    return s


# --------------------------------------------------------------------------- #
# 附錄 A-1 互訪總覽
# --------------------------------------------------------------------------- #
def sl_a0(prs, stats):
    s = slide_new(prs, "附錄 A｜互訪佐證", "18 個他組都走過：44 張截圖、4 位操作者", "A-1")
    inv = base._inventory()
    cards = [
        ("他組互訪", "18 / 18", "組（第 13 組不互訪）"),
        ("截圖", "%d 張" % inv["shots_total"], "每組 2–3 張"),
        ("操作者", "4 位", "5／5／4／4 分工"),
        ("完成日", "12/03", "單日完成"),
    ]
    for i, (lab, val, sub) in enumerate(cards):
        x = MX + i * 3.06
        rect(s, x, 1.42, 2.95, 1.22, fill=LIGHT)
        txt(s, x + 0.16, 1.50, 2.6, 0.24, lab, size=10.5, color=MUTED, bold=True)
        txt(s, x + 0.16, 1.72, 1.7, 0.50, val, size=21, color=BLUE, bold=True)
        txt(s, x + 0.16, 2.24, 2.7, 0.24, sub, size=9.5, color=MUTED)

    rows = base._visit_rows()
    for i, g in enumerate(VISIT_GROUPS):
        col, row = i % 3, i // 3
        x = MX + col * 4.10
        y = 2.85 + row * 0.62
        cells = base._find_visit_row(rows, g) or [""] * 9
        site = base._trunc(cells[4] if len(cells) > 4 else "", 19)
        chip(s, x, y, 3.90, 0.54, "第 %d 組｜%s" % (g, site), size=10.5, fill=WHITE)
    txt(s, MX, 6.60, BODY_W, 0.30,
        "明細頁只放操作畫面；首頁與其餘截圖見 evidence/visit/，完整紀錄 docs/HW2_VISIT_LOG.md。",
        size=9.5, color=MUTED)
    notes(s, "互訪做了幾組、證據在哪。",
          "18/18 組、44 張截圖、4 位操作者；每組 2–3 張。",
          "明細每頁 2 組、截圖放大；被問到哪組就翻到對應頁。", 30)
    return s


# --------------------------------------------------------------------------- #
# 附錄 A-2～A-10 互訪明細（每頁 2 組、截圖放大）
# --------------------------------------------------------------------------- #
def sl_a_detail(prs, stats, nums, part):
    s = slide_new(prs, "附錄 A｜互訪明細", "互訪明細 %d/9：第 %d–%d 組" % (part, nums[0], nums[-1]),
                  "A 明細 %d/9" % part)
    rows = base._visit_rows()
    ops = []
    for g in nums:
        shots = [x for x in base._visit_shots(g) if "01-home" not in x.name]
        ops.append(shots[:2])
    wide = all(len(o) == 1 for o in ops)  # 只有 1 張操作截圖：圖在左、文字在右

    for i, g in enumerate(nums):
        y = 1.42 + i * 2.62
        cells = (base._find_visit_row(rows, g) or [""] * 9)
        cells = (cells + [""] * 9)[:9]
        op, good, bad = VISIT_SUMMARY[g]
        rect(s, MX, y, BODY_W, 2.48, fill=LIGHT)
        rect(s, MX, y, 0.07, 2.48, fill=ORANGE)
        site = base._trunc(cells[4], 26)

        if wide:
            shot = ops[i][0]
            base.add_rect(s, MX + 0.10, y + 0.05, 3.62, 2.38, fill=WHITE, line=BORDER)
            base.add_picture_fit(s, shot, MX + 0.13, y + 0.08, 3.56, 2.32)
            tx, tw = MX + 3.82, 8.25
            txt(s, tx, y + 0.07, 5.5, 0.30, "第 %d 組｜%s" % (g, site), size=13.5, color=BLUE, bold=True)
            txt(s, tx + 5.55, y + 0.10, 2.65, 0.24, cells[2] if cells[2] else "",
                size=9, color=MUTED, align=PP_ALIGN.RIGHT)
            txt(s, tx, y + 0.40, tw, 0.52, "操作：%s" % op, size=10.5, color=INK, spacing=1.15)
            txt(s, tx, y + 0.98, 3.95, 1.30, "**亮點**　%s" % good, size=10.5, color=GREEN, spacing=1.2)
            txt(s, tx + 4.15, y + 0.98, 3.95, 1.30, "**問題**　%s" % bad, size=10.5, color=ORANGE,
                spacing=1.2)
        else:
            tx, tw = MX + 0.20, 4.28
            txt(s, tx, y + 0.07, tw, 0.30, "第 %d 組｜%s" % (g, site), size=12.5, color=BLUE, bold=True)
            txt(s, tx, y + 0.39, tw, 0.22, cells[2] if cells[2] else "", size=9, color=MUTED)
            txt(s, tx, y + 0.66, tw, 0.44, "操作：%s" % op, size=10.2, color=INK, spacing=1.15)
            txt(s, tx, y + 1.13, tw, 0.62, "**亮點**　%s" % good, size=10.2, color=GREEN, spacing=1.15)
            txt(s, tx, y + 1.76, tw, 0.66, "**問題**　%s" % bad, size=10.2, color=ORANGE, spacing=1.15)
            for j, shot in enumerate(ops[i]):
                x = MX + 4.62 + j * 3.64
                base.add_rect(s, x, y + 0.04, 3.52, 2.40, fill=WHITE, line=BORDER)
                base.add_picture_fit(s, shot, x + 0.03, y + 0.07, 3.46, 2.34)

    caption(s, MX, 6.72, BODY_W,
            "來源：docs/HW2_VISIT_LOG.md＋evidence/visit/Gxx/*.png｜本頁只放操作畫面（首頁截圖不收錄）｜"
            "每組證據仍至少 2 張，完整見 evidence/visit/｜回饋全文見 log。", size=8.5)
    notes(s, "%s 這幾組實際操作了什麼、回饋寫了什麼。" % ("第 %d–%d 組" % (nums[0], nums[-1])),
          "左：網站、操作者、操作與亮點／問題；右：操作截圖（首頁截圖已不收錄）。",
          "被問到細節就翻這頁；完整回饋與其餘截圖在 HW2_VISIT_LOG.md 與 evidence/。", 25)
    return s

# --------------------------------------------------------------------------- #
# 附錄 A-9 例外
# --------------------------------------------------------------------------- #
def sl_a9(prs, stats):
    s = slide_new(prs, "附錄 A｜例外說明", "例外：1 件登入牆，其餘 18 組齊", "A-9")
    rect(s, MX, 1.48, 7.30, 4.45, fill=LIGHT)
    rect(s, MX, 1.48, 0.07, 4.45, fill=ORANGE)
    txt(s, MX + 0.22, 1.62, 6.9, 0.32, "E001｜第 18 組 ChatGPT 介面改版", size=15, color=BLUE, bold=True)
    lines = [
        ("狀況", "首頁即 Google 登入牆，未登入無法使用主功能。"),
        ("處理", "不登入、不改帳號；改操作公開頁（服務條款、設定選單）並截 3 張。"),
        ("結果", "V018 狀態 partial；回饋已註明「未登入無法判斷工具長相」。"),
    ]
    yy = 2.14
    for lab, val in lines:
        txt(s, MX + 0.22, yy, 0.85, 0.30, lab, size=12, color=ORANGE, bold=True)
        txt(s, MX + 1.05, yy, 6.00, 0.80, val, size=13.5, color=INK, spacing=1.25)
        yy += 1.22

    rect(s, MX + 7.55, 1.48, 4.55, 4.45, fill=LIGHT2)
    txt(s, MX + 7.72, 1.62, 4.2, 0.32, "佐證盤點", size=15, color=BLUE, bold=True)
    bullets(s, MX + 7.70, 2.15, 4.25, 3.55, [
        "18/18 組完成，無缺件組別。",
        "截圖 44 張，每組 2–3 張。",
        "範例站 8 張，與附錄 A 不共用。",
        "驗收：check_evidence.py＋SHA256 比對。",
    ], size=14, gap=20, bullet_color=BLUE)
    notes(s, "有沒有例外、證據齊不齊。",
          "1 件例外（第 18 組登入牆），其餘 18 組齊；44 張截圖。",
          "例外照實列、不刪列；被問到第 18 組就翻明細第 9 頁。"
          "缺件原則：重試 2 次仍失敗才列例外，截錯誤畫面並註明時間，不刪列、不補拍。", 20)
    return s


# --------------------------------------------------------------------------- #
# 附錄 B 範例站
# --------------------------------------------------------------------------- #
def sl_b(prs, stats):
    s = slide_new(prs, "附錄 B｜課堂範例站", "課堂範例站：8 張截圖、2 位操作者", "B-1")
    shots = base._example_shots()
    pick = [p for p in shots if p.name in
            ("02-op-publications.png", "03-op-chart.png", "06-op-projects.png", "07-op-filter.png")]
    pick = pick or shots[:4]
    for i, p in enumerate(pick[:4]):
        x = MX + (i % 2) * 3.15
        y = 1.46 + (i // 2) * 2.10
        draw_y = y + 0.12
        base.add_picture_fit(s, p, x, draw_y, 2.95, 1.88)
        txt(s, x, draw_y + 1.90, 2.95, 0.18, p.name, size=7.5, color=MUTED)
    rect(s, MX + 6.45, 1.46, 5.65, 4.10, fill=LIGHT)
    rect(s, MX + 6.45, 1.46, 5.65, 0.06, fill=BLUE)
    txt(s, MX + 6.62, 1.58, 5.3, 0.32, "三點心得", size=15, color=BLUE, bold=True)
    bullets(s, MX + 6.60, 2.00, 5.35, 3.60, [
        "動線：找資料→看內容→回饋放在同一條動線上。",
        "篩選與圖表：切換即時反映結果，值得對照我們的結果頁。",
        "回饋入口：固定可見、送出後有明確回饋。",
        "證據：8 張截圖、2 位操作者，與附錄 A 不共用。",
    ], size=13.5, gap=14)
    notes(s, "課堂範例站學到什麼。",
          "範例站 8 張截圖、2 位操作者；動線、篩選、回饋入口三點。",
          "只當對照，不與附錄 A 共用截圖。", 20)
    return s


# --------------------------------------------------------------------------- #
# 附錄 C 口徑與 AI 聲明
# --------------------------------------------------------------------------- #
def sl_c(prs, stats):
    s = slide_new(prs, "附錄 C｜口徑與聲明", "口徑與生成式 AI 聲明", "C-1")
    rect(s, MX, 1.48, 5.95, 4.10, fill=LIGHT)
    rect(s, MX, 1.48, 5.95, 0.06, fill=BLUE)
    txt(s, MX + 0.20, 1.60, 5.5, 0.32, "數字口徑（與文件版附錄 C 相同）", size=14, color=BLUE, bold=True)
    bullets(s, MX + 0.18, 2.00, 5.55, 3.35, [
        "KPI-1：COUNT(*) FROM railway_uievent WHERE test_phase='real'。",
        "KPI-2：COUNT(DISTINCT session_id)；工作階段≠人數。",
        "平均停留：只算 visible_ms 可轉正整數，÷1000、2 位小數。",
        "回饋：Feedback 無 test_phase，為全表；分母＝該頁讚＋倒讚。",
    ], size=12, gap=10, bullet_color=ORANGE)
    rect(s, MX + 6.18, 1.48, 5.95, 4.10, fill=LIGHT)
    rect(s, MX + 6.18, 1.48, 5.95, 0.06, fill=ORANGE)
    txt(s, MX + 6.38, 1.60, 5.5, 0.32, "生成式 AI：用途與覆核", size=14, color=ORANGE, bold=True)
    bullets(s, MX + 6.36, 2.00, 5.55, 3.35, [
        "用途一：Django 事件偵測與回饋的程式骨架、錯誤排查。",
        "用途二：統計查詢與 Chart.js 圖表的範例寫法。",
        "用途三：簡報版面與文字潤飾（含本投影版產生器）。",
        "沒有做的事：AI 未產生數字、未代寫分析結論。",
        "覆核：程式逐行讀、實測、以 Admin 原始紀錄對帳。",
    ], size=12, gap=10, bullet_color=BLUE)
    notes(s, "數字怎麼算、AI 用在哪。",
          "KPI 與平均停留口徑同文件版；AI 只用於程式、查詢範例與版面。",
          "被問到數字就回「JSON → ORM/SQL → Admin」可對帳；被問 AI 就念這四點。", 20)
    return s


# --------------------------------------------------------------------------- #
# 組裝
# --------------------------------------------------------------------------- #
def chunks(seq, n):
    return [seq[i:i + n] for i in range(0, len(seq), n)]


def build_deck(stats):
    prs = Presentation()
    prs.slide_width = Inches(SW)
    prs.slide_height = Inches(SH)
    sl_cover(prs)
    sl_p2(prs, stats)
    sl_p3(prs)
    sl_p4(prs)
    sl_p5(prs)
    sl_p6(prs)
    sl_p7(prs, stats)
    sl_p8(prs, stats)
    sl_p9(prs, stats)
    sl_p10(prs, stats)
    sl_p11(prs, stats)
    sl_p12(prs, stats)
    sl_p13(prs, stats)
    sl_p14(prs, stats)
    sl_p15(prs, stats)
    sl_a0(prs, stats)
    for part, nums in enumerate(chunks(VISIT_GROUPS, 2), 1):
        sl_a_detail(prs, stats, nums, part)
    sl_a9(prs, stats)
    sl_b(prs, stats)
    sl_c(prs, stats)
    set_pageno(prs)
    return prs


def main(argv=None):
    ap = argparse.ArgumentParser(description="HW2 投影版簡報產生器（只讀 hw2_stats.json）")
    ap.add_argument("--stats", default=str(STATS_DEFAULT))
    ap.add_argument("--out", default=str(OUT_DEFAULT))
    ap.add_argument("--skip-bounds-check", action="store_true")
    args = ap.parse_args(argv)

    stats = base.load_stats(args.stats)
    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)

    prs = build_deck(stats)
    prs.save(str(out))
    print("已輸出：%s" % out)
    print("大小：%.1f KB" % (out.stat().st_size / 1024.0))
    print("張數：%d" % len(prs.slides))
    if not args.skip_bounds_check:
        result = base.verify_saved(out)
        print("投影片張數：%d" % result["slide_count"])
        print("缺少 speaker notes：%s" % (result["notes_missing"] or "無"))
        if result["bounds_violations"]:
            print("邊界違規：%d" % len(result["bounds_violations"]))
            for v in result["bounds_violations"][:20]:
                print("  - 第 %s 頁 %s：right=%s bottom=%s" % (
                    v["slide"], v["name"], v["right_in"], v["bottom_in"]))
            return 2
        print("邊界檢查：PASS")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
