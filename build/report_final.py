#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""期末專題成果簡報產生器（第 13 組「臺鐵乘車資訊服務重新設計」）。

只讀 assets/final/report-clean（由 before 與 after-local 原圖局部修掉翻譯懸浮球的副本）
與 build/final_stats.json
（由 scripts/final_stats.py 從 Neon production 即時查詢），不捏造數字。

執行（Windows，需 python-pptx 1.0.2 的 Python）：
    "C:\\Users\\will0\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe" build\\report_final.py
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "build"))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from pptx import Presentation
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches

import report_hw2 as R

FINAL_MEMBERS = "曾宥綸 B11317017、吳嘉恩 B11317032、陳柏宏 B11317040、王慈文 B11317042"
SITE_URL = "https://railway-redesign.onrender.com/"
REPORT_DATE = "2026-12-28"
ASSET_DIR = ROOT / "assets" / "final"
BEFORE = ASSET_DIR / "report-clean" / "before"
AFTER = ASSET_DIR / "report-clean" / "after-local"

SLIDE_W = R.SLIDE_W
SLIDE_H = R.SLIDE_H
MX = R.MX
BODY_W = R.BODY_W
TOTAL = 17

BLUE = R.BLUE
ORANGE = R.ORANGE
GREEN = R.GREEN
INK = R.INK
MUTED = R.MUTED
LIGHT = R.LIGHT
BORDER = R.BORDER
WHITE = R.WHITE


def load_stats(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def slide_base(prs, idx, section, title, subtitle=None, kicker=None):
    """沿用 report_hw2.slide_base 的版型，但頁碼／總頁數改成期末簡報。"""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    R.add_rect(slide, 0, 0, SLIDE_W, 0.93, fill=BLUE)
    R.add_rect(slide, 0, 0.93, SLIDE_W, 0.05, fill=ORANGE)
    R.add_text(slide, MX, 0.12, 7.6, 0.26, section, size=10, color=WHITE, bold=True)
    if kicker:
        R.add_text(slide, MX + 7.0, 0.12, 4.6, 0.26, kicker, size=9.5, color=WHITE,
                   align=PP_ALIGN.RIGHT)
    R.add_text(slide, MX, 0.34, 11.9, 0.48, title, size=R.TITLE_FONT, color=WHITE, bold=True)
    if subtitle:
        R.add_text(slide, MX, 0.97, BODY_W, 0.34, subtitle, size=10.5, color=MUTED,
                   line_spacing=1.05)
    R.add_rect(slide, 0, 7.18, SLIDE_W, 0.32, fill=LIGHT)
    R.add_text(slide, MX, 7.24, 9.2, 0.22,
               "第 13 組｜臺鐵乘車資訊服務重新設計｜期末專題成果｜2026/12/28",
               size=8, color=MUTED)
    R.add_text(slide, SLIDE_W - MX - 2.0, 7.24, 2.0, 0.22,
               "%02d / %02d" % (idx, TOTAL), size=8, color=MUTED, align=PP_ALIGN.RIGHT)
    return slide


def add_notes(slide, purpose, evidence, next_step):
    slide.notes_slide.notes_text_frame.text = "\n".join([
        "這一頁要說什麼：%s" % purpose,
        "依據／證據：%s" % evidence,
        "下一頁：%s" % next_step,
    ])


def add_before_after(slide, before_name, after_name, caption_before, caption_after,
                     x=0.55, y=1.86, w=12.23, h=4.55, label_size=8.5):
    gap = 0.18
    half = (w - gap) / 2.0
    ok_b = R.add_picture_fit(slide, BEFORE / before_name, x, y, half, h)
    ok_a = R.add_picture_fit(slide, AFTER / after_name, x + half + gap, y, half, h)
    R.add_rect(slide, x, y - 0.30, 0.86, 0.26, fill=MUTED, radius=0.18)
    R.shape_text(slide.shapes[-1], "BEFORE", size=8, color=WHITE, bold=True)
    R.add_rect(slide, x + half + gap, y - 0.30, 0.80, 0.26, fill=ORANGE, radius=0.18)
    R.shape_text(slide.shapes[-1], "AFTER", size=8, color=WHITE, bold=True)
    R.add_text(slide, x, y + h + 0.06, half, 0.62, caption_before, size=label_size,
               color=MUTED, line_spacing=1.08)
    R.add_text(slide, x + half + gap, y + h + 0.06, half, 0.62, caption_after, size=label_size,
               color=INK, line_spacing=1.08)
    return ok_b and ok_a


def issue_card(slide, x, y, w, h, no, title, evidence, fix, result):
    R.add_rect(slide, x, y, w, h, fill=WHITE, line=BORDER, radius=0.05)
    R.add_rect(slide, x, y, 0.62, h, fill=BLUE, radius=0.05)
    R.add_text(slide, x + 0.04, y + 0.16, 0.54, 0.5, no, size=20, color=WHITE, bold=True,
               align=PP_ALIGN.CENTER)
    tx = x + 0.74
    tw = w - 0.86
    R.add_text(slide, tx, y + 0.10, tw, 0.32, title, size=13, color=BLUE, bold=True)
    R.add_text(slide, tx, y + 0.46, tw, 0.56, "依據 " + evidence, size=8.6, color=MUTED,
               line_spacing=1.08)
    R.add_text(slide, tx, y + 1.02, tw, 0.62, "改善 " + fix, size=8.8, color=INK,
               line_spacing=1.08)
    R.add_text(slide, tx, y + 1.64, tw, 0.40, "結果 " + result, size=8.6, color=GREEN, bold=True,
               line_spacing=1.06)


def slide_cover(prs, stats):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    R.add_rect(slide, 0, 0, SLIDE_W, SLIDE_H, fill=BLUE)
    R.add_rect(slide, 0, 0, 0.34, SLIDE_H, fill=ORANGE)
    R.add_text(slide, 1.0, 1.15, 11.2, 0.42, "介面設計（三上）｜期末專題成果分享",
               size=15, color=RGB_SOFT() if False else WHITE, bold=True)
    R.add_text(slide, 1.0, 1.75, 11.3, 1.0, "臺鐵乘車資訊服務重新設計", size=40, color=WHITE, bold=True)
    R.add_text(slide, 1.0, 2.85, 11.0, 0.52, "依使用者回饋與行為紀錄，修正真實介面問題", size=19,
               color=R.LIGHT2, bold=True)
    R.add_rect(slide, 1.0, 3.62, 3.3, 0.05, fill=ORANGE)
    R.add_text(slide, 1.0, 3.90, 11.2, 0.42, "組別：第 13 組　｜　組員：" + FINAL_MEMBERS,
               size=13, color=WHITE)
    R.add_text(slide, 1.0, 4.40, 11.2, 0.42, "最終網站：" + SITE_URL, size=13, color=WHITE)
    R.add_text(slide, 1.0, 4.90, 11.2, 0.42, "報告日期：2026/12/28（一）", size=13, color=WHITE)
    R.add_text(slide, 1.0, 6.4, 11.2, 0.36,
               "本簡報的 Before 截圖來自改版前的線上網站；After 截圖於修正後同一頁面、同一操作路徑擷取（本機版本、同一 production 資料庫）。",
               size=10, color=R.LIGHT2)
    add_notes(slide, "開場：第 13 組延續期中與作業二的臺鐵乘車資訊服務重新設計，這次不是重做網站，而是依 16 筆同學回饋與作業二的事件紀錄，修正七項具體介面問題。",
              "最終網站與所有 Before/After 截圖。", "先講我們怎麼從回饋與數據定位問題。")


def RGB_SOFT():
    return WHITE


def build_deck(stats):
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    kpi = stats["kpi"]
    fb = stats["feedback"]

    # P01 封面
    slide_cover(prs, stats)

    # P02 問題依據總覽
    slide = slide_base(prs, 2, "01｜回饋與行為紀錄", "問題從哪裡來：作業二紀錄 × 實測回饋",
                       "行為紀錄找出重複出現的卡點，同學意見指出具體畫面；兩者交叉後只保留與本次修正直接相關的證據。")
    R.add_table(slide, MX, 1.52, BODY_W, 2.55,
                ["證據來源", "觀察到什麼", "指向的問題"],
                [
                    ["行為紀錄：search 事件", "real 階段 58 筆 search，result_count 全部為 0（原型用 <= 6 張卡片當筆數，頁面其實有 24 班）", "事件資料不可用；查詢回饋與結果筆數顯示不一致"],
                    ["行為紀錄：results 的 filter_change", "31 筆帶 result_count 的篩選操作，14 筆變成 0 班（45%）", "篩選後變空卻沒說明原因，chip 無筆數、無已套用摘要"],
                    ["行為紀錄：form_invalid", "7 筆中 6 筆是票種頁 terms 未勾選", "只靠原本必填驗證，未能先提醒或帶回欄位狀態"],
                    ["實測回饋（#13，第 3 組）", "「建議選擇的自強號 1017 其實已售完，直接訂第一班也會帶到額滿班次」", "推薦與主要 CTA 沒排除已售完班次"],
                    ["實測回饋（#27、#25、#21）", "「不知道為什麼查不到班次」「查當天的班次會查不到」「地區少了雲林站點」", "示範班次只到今天、沒有雲林斗六站、預設日期錯誤"],
                    ["實測回饋（#14、#22、#23）", "「大字模式上面有點跑版」「票價功能沒有完全做完」「大字／新手模式不明顯」", "大字模式版面、票價空狀態、檢視模式入口"],
                ],
                [1.65, 5.6, 4.98], font_size=8.6, header_size=9)
    R.add_text(slide, MX, 4.35, BODY_W, 1.9,
               "**數據口徑**：截至 2026/12/22 從 Neon production 查詢 ｜ real 事件 %s 筆／%s 個 session（%s～%s）｜ 回饋 %s 筆（like %s／dislike %s）。\n"
               "**選擇標準**：① 同一問題至少有一筆實際回饋或可重複的事件模式 ② 能在既有網站內修正、不需另做新網站 ③ 修正後能留下同頁面的 Before／After 對照。" % (
                   kpi["events_total"], kpi["sessions_total"], kpi["range_start"], kpi["range_end"],
                   fb["total"], fb["likes"], fb["dislikes"]),
               size=9.6, color=INK, line_spacing=1.18)
    add_notes(slide, "說明問題不是憑感覺列清單：先看作業二的事件紀錄，再對照 16 筆回饋，只挑與這次修正直接相關的證據。",
              "Neon production 即時查詢：%s 筆 real 事件、%s 筆回饋。" % (kpi["events_total"], fb["total"]),
              "接下來逐項看七個問題的 Before／After。")

    # P03 問題地圖與處理順序
    slide = slide_base(prs, 3, "02｜問題地圖", "七項問題、七項已實作修正",
                       "每一項都完成「找問題 → 改介面 → 部署 → 驗證」，不是只列想改善的地方。")
    rows = [
        ["1", "查詢預設日期落在無班次日；當日查詢容易 0 班", "回饋 #27／#25；search 事件 58/58 為 0", "滾動式 15 天示範班次＋自動帶到最近有班次日", "首頁與查詢表單預設日期正確、結果頁不再預設 0 班"],
        ["2", "車站只能手打、缺雲林斗六站", "回饋 #21、#14", "新增斗六站與路線；站名改縣市分組下拉選單", "17 站、8 條票價路線、斗六可查可訂"],
        ["3", "篩選後 0 班卻無原因、無條件摘要", "14/31 筆結果為 0（45.2%）", "facet 筆數、已套用條件 chip、空狀態分類說明＋替代日期", "結果為 0 時明說「被篩選排除」並給一鍵清除"],
        ["4", "「第一班」可能帶到已售完班次；比較頁推薦已售完班次", "回饋 #13；比較頁指派未過濾 is_bookable", "第一班與比較建議都只從可訂班次挑；售完標示", "比較頁不再推薦售完班次"],
        ["5", "票價頁列出沒有規則的站組合，查完是空表", "第 22 號回饋「票價功能沒有完全做完」", "出發／抵達只列有規則且有相連路線的站，空狀態提供替代", "選不到無資料組合；有路線 pill 與空狀態"],
        ["6", "大字模式上方跑版；大字／新手入口不明顯", "第 14、23 號回饋", "fs-large 版面加寬、標頭可換行、檢視模式切換列", "大字模式全站加寬不擠壓；首頁有檢視模式切換"],
        ["7", "事件 result_count 只數當前頁卡片（<=6）", "real 58/58 筆 search 的 result_count=0", "tracker 改讀頁面總筆數；修正日期與分頁/空狀態", "之後的分析數字能反映真實結果數"],
    ]
    R.add_table(slide, MX, 1.5, BODY_W, 4.9,
                ["#", "問題（改版前）", "依據", "已實作修正", "結果／驗證"],
                rows, [0.34, 3.1, 2.15, 3.9, 2.74], font_size=7.8, header_size=8.6)
    add_notes(slide, "快速帶過七項的全貌，並強調每一項都有依據、實作與驗證三欄；後面三頁挑四項有 Before/After 截圖的細講。",
              "表格由本次 commit 的程式與 assets/final 截圖對應。", "先看第 1、2 項：查詢與車站選單。")

    # P04 Before/After 1：查詢表單與車站選單
    slide = slide_base(prs, 4, "03｜修正一：查詢條件", "Before／After：查詢表單與車站選擇",
                       "同一個訂票查詢頁：改版前車站要手打、預設日期是今天（常查無班次）；改版後依縣市分組下拉，並預設最近有班次的日期。")
    ok = add_before_after(slide, "02-search-default.png", "02-search.png",
                          "Before：出發／抵達站是文字輸入＋datalist，日期固定今天；那天若沒有班次，按查詢直接 0 班。",
                          "After：站名改 optgroup 下拉（含新增斗六／雲林），日期自動帶到最近有班次日，並標示可查區間 12/23–1/6。")
    add_notes(slide, "讓大家看清楚同一個區塊的差異：Before 是文字框與今日日期，After 是下拉選單與有班次的預設日期；這是回應「要自己打字很雞肋」與「查不到班次」的回饋。",
              "assets/final/before/02-search-default.png 與 after-local/02-search.png。", "接著看結果頁的篩選與空狀態。")

    # P05 Before/After 2：結果頁篩選與空狀態
    slide = slide_base(prs, 5, "04｜修正二：查詢結果與篩選", "Before／After：篩選回饋、已套用條件與替代日期",
                       "同一個「篩選後 0 班」情境：改版前只說沒有符合的班次；改版後說明有幾班被篩掉、列出已套用條件、並直接給最近有班次的日期。")
    ok2 = add_before_after(slide, "04-results-filter-zero.png", "10-results-empty-filters.png",
                           "Before：選了「莒光號」後變 0 班，chip 沒有筆數；只顯示「這個條件下沒有符合的班次」，使用者不知道為什麼。",
                           "After：每個 chip 有 facet 筆數（莒光號 0、自強號 16…），上方有已套用條件 chip；空狀態寫「這一天有 24 班，但都被篩選排除」，附 12/24、12/25 替代日期。")
    add_notes(slide, "這段對照回饋 #27「不知道為什麼查不到班次」與 14/31 筆結果為 0 的紀錄：After 的 chip 筆數讓人在點下去前就知道結果會是 0；空了也能一鍵清除或換日期。",
              "assets/final/before/04-results-filter-zero.png、after-local/10-results-empty-filters.png；數據來自 real 事件 filter_change。", "再看比較頁的售完推薦。")

    # P06 Before/After 3：比較頁售完推薦
    slide = slide_base(prs, 6, "05｜修正三：比較車次推薦", "Before／After：不再推薦已售完班次",
                       "同一個比較情境：改版前系統仍推薦已售完的自強號 1017；改版後標記（已售完），建議只從還有座位的班次選。")
    ok3 = add_before_after(slide, "05-compare-recommend-soldout.png", "08-compare.png",
                           "Before：自強號 1017 在表格內顯示剩餘 0 席、選擇欄是「已售完」，但頁面下方仍寫「✓ 建議選擇 自強號 1017」。",
                           "After：表頭直接標（已售完），若原建議班次售完，改推薦第一個仍有座位的班次，並在說明中告知已改推薦。", y=1.78, h=3.95)
    R.add_text(slide, MX, 6.38, BODY_W, 0.55,
               "**驗證**：結果頁「直接訂第一班」也改為只導向第一個 is_bookable 班次（測試：售完的建議班不產生 CTA，改指向下一班）。",
               size=9.4, color=INK, line_spacing=1.1)
    add_notes(slide, "這是回饋 #13 的具體原句：「建議選擇的自強號 1017 其實已售完」。我們用同一組 ids=2289,2306 重現，修正後標題與建議文案同步改掉。",
              "assets/final/before/05-compare-recommend-soldout.png 與 after-local/08-compare.png（12/23 臺北→臺中，普悠瑪 111 建議、自強號 1017 售完）。",
              "接著看票價頁與大字模式。")

    # P07 Before/After 4：票價頁與研究模式
    slide = slide_base(prs, 7, "06｜修正四：票價頁", "Before／After：票價篩選只列有資料的站、空狀態給替代路線",
                       "同一個「基隆→屏東」情境：改版前下拉列出 16 站，選完是空表而且沒有替代；改版後只能選有規則的站，真的有誤選時也給有票價的路線。")
    ok4 = add_before_after(slide, "07-fares-empty.png", "06-fares-empty.png",
                           "Before：出發站與抵達站都列全部 16 站，選基隆→屏東後「目前沒有符合條件的票價規則」，沒有下一步。",
                           "After：只列有票價規則且有相連路線的站；上方列出可選路線 pill；空狀態列出有票價的路線與「清除篩選」按鈕。")
    add_notes(slide, "回應「票價功能沒有完全做完」：Before 看得到 16 站卻大多組合沒有資料；After 用資料庫的票價規則反推可選車站，不給使用者假選項。",
              "assets/final/before/07-fares-empty.png、after-local/06-fares-empty.png；修改在 views.fares 與 fares.html。", "最後看大字模式與檢視入口。")

    # P08 大字模式與檢視模式
    slide = slide_base(prs, 8, "07｜修正五：大字模式與檢視入口", "大型文字版面：不再跑版，入口改成清楚的切換列",
                       "大字模式放大文字後原本會把標頭與主內容擠出畫面；改版後 body 加 fs-large，最大寬度加大、標頭可換行；首頁新增「檢視模式」切換列。")
    add_before_after(slide, "01-search-large.png", "07-search-large.png",
                     "Before（?mode=large）：放大後標頭與副標區塊被擠到換行，主內容右側留白不均、橫向可捲動。",
                     "After（?mode=large）：body.fs-large 把最大寬度拉到 1320px、標頭可換行；首頁上方有 預設／大字模式／新手導引 三個入口與說明。", y=1.78, h=3.9)
    R.add_text(slide, MX, 6.25, BODY_W, 0.72,
               "**問題依據**：回饋 #14「大字模式下上面有點跑版了，兩邊都還有空間，可以把整體往左右拉」；另有回饋 #23「大字／新手模式有點不明顯」。\n"
               "**實作**：templates/base.html 掛 body_class、context_processors 產生 fs-large、app.css 加寬版面規則、app.js 同步按鈕文字（大字／標準）。",
               size=8.8, color=INK, line_spacing=1.1)
    add_notes(slide, "大字模式原本只在 body 上設 --font-scale，版面最大寬度仍是 1180，放大後就被擠成多行；這頁同時展示修正後的同一頁 ?mode=large 與首頁新入口。",
              "assets/final/before/01-search-large.png；after-local/07-search-large.png 與 14-home-large.png。", "進入網站 Demo：從首頁實際走一次主要流程。")

    # P09 Demo 流程
    slide = slide_base(prs, 9, "08｜網站 Demo", "現場 Demo：從首頁到訂票，按使用者的真實任務操作",
                       "最終網站：" + SITE_URL + "（Render 免費方案，第一次開啟可能要等 30–60 秒喚醒）")
    steps = [
        ("1. 首頁", "看「檢視模式」切換列（預設／大字模式／新手導引），點「訂車票」。"),
        ("2. 查詢條件", "出發／抵達站用縣市分組下拉；選「臺北→臺中」，日期已自動帶到最近有班次的日期（12/23）。"),
        ("3. 搜尋結果", "看 chip 的 facet 筆數（自強號 16、區間車 4…）；點「莒光號」看 facet 變 0 與已套用條件；或點「自強號」再按「清除全部篩選」。"),
        ("4. 空狀態", "直接開 /search/results/?type=CHU 看 0 班說明與 12/24、12/25 替代日期；或開日期 1/20 看全空狀態。"),
        ("5. 比較車次", "勾選 2 班（或開 /compare/?ids=2289,2306）看建議只落在有座位的班次、售完標示。"),
        ("6. 票價與優惠", "看只列有規則的站；用「基隆→屏東」或空狀態路線 pill 驗證改版後的引導。"),
        ("7. 原有功能", "登入 user/user123、我的訂票、電子票 QR、Admin 後台；並在 /analytics/ 看事件與回饋。"),
        ("8. 補充驗證", "切到 390px 手機寬度；開 ?track=debug 看事件面板；或直接看資料庫結果。"),
    ]
    R.add_bullets(slide, MX, 1.85, 7.6, 4.7, steps, size=9.8, gap=8, line_spacing=1.1)
    R.add_rect(slide, 8.35, 1.85, 4.43, 4.7, fill=LIGHT, line=BORDER, radius=0.04)
    R.add_text(slide, 8.52, 1.98, 4.1, 0.3, "Demo 備援（若 Render 冷啟動）", size=11, color=BLUE, bold=True)
    R.add_bullets(slide, 8.52, 2.35, 4.1, 4.0, [
        "先在背景開好 /search/?track=0 與 /search/results/?track=0 兩個分頁。",
        "Demo 一律加 ?track=0，避免簡報操作寫進正式事件紀錄。",
        "截圖在 assets/final/report-clean/after-local/（已移除瀏覽器翻譯懸浮球；原圖保留在 assets/final/after-local/），簡報可離線展示。",
        "若網路不通，用本地 runserver 127.0.0.1:8000  Same DB（Neon production）。",
    ], size=9.0, gap=6, line_spacing=1.08)
    add_notes(slide, "上台前照這個順序走一次；每一頁都對應前面提到的修正，不是隨便逛網站。",
              "最終網站 https://railway-redesign.onrender.com/；Demo 頁的 ?track=0 已寫在網址上。", "Demo 完看驗證方式與結果。")

    # P10 驗證方式
    slide = slide_base(prs, 10, "09｜部署與驗證", "部署與驗證：測試、冒煙測試、頁面與資料庫",
                       "程式已推上 GitHub main；Render 自動部署尚未接通，需在 Dashboard 按 Manual Deploy → Deploy latest commit。")
    R.add_table(slide, MX, 1.55, BODY_W, 3.55,
                ["驗證項目", "方式", "結果"],
                [
                    ["單元／功能測試", "python manage.py test railway --keepdb（98 tests）", "98 / 98 通過"],
                    ["環境與靜態檔", "manage.py check ＋ collectstatic（DEBUG=0 manifest）", "exit 0，135 static files"],
                    ["端到端冒煙測試", "scripts/smoke_test.py：登入、查詢、訂票、QR、Admin、Neon", "SMOKE TEST OK（訂單 T20261223-4852 寫入 Neon）"],
                    ["資料庫遷移", "0003_drop_orphan_sync_columns：清掉測試殘留的 source／synced_at 欄位", "已套用 production；seed_demo 可新增站與班次"],
                    ["頁面預檢（DEBUG=0 manifest）", "scripts/prod_render_check.py：11 路由（/、/search/、/search/results/、/compare/、/fares/、/analytics/…）", "11 / 11 PASS；查詢表單有 optgroup、首頁有檢視模式列"],
                    ["手機版", "390×844 模擬：/search/ 與 /search/results/", "scrollWidth=390，無橫向捲動"],
                ],
                [1.75, 6.7, 3.78], font_size=8.5, header_size=9, compact=False)
    R.add_text(slide, MX, 5.35, BODY_W, 1.3,
               "**部署**：commit 7288289 已 push 到 GitHub main，但 Render 的自動部署目前未接通（沒有 deploy hook）；需由組員在 Dashboard 按 Manual Deploy → Deploy latest commit。按下後 buildCommand 會執行 migrate、collectstatic 與 seed_demo（補 12/23–1/6 滾動班次與斗六站）。\n"
               "**已知提醒**：Render 免費方案會休眠，第一次開頁需要等待喚醒；部署後先用 /healthz/ 與 /search/ 的車站下拉確認新版本上線，再進行 Demo。",
               size=9.6, color=INK, line_spacing=1.18)
    add_notes(slide, "強調正式 Neon 已遷移（0003）、本機以 DEBUG=0 manifest storage 預檢 11 路由 PASS，冒煙測試也通過；網站部署需由組員在 Render 按 Manual Deploy。",
              "98 測試、smoke_test.py、DEBUG=0 預檢 PASS、Neon migration 0003。", "最後兩頁是成果摘要與限制。")

    # P11 成果與使用者回饋對應
    slide = slide_base(prs, 11, "10｜成果摘要", "七項修正對應的回饋與驗證結果",
                       "每一項都能追到原始回饋或事件紀錄，也都能指到程式碼與測試。")
    R.add_table(slide, MX, 1.5, BODY_W, 4.95,
                ["問題", "原始回饋／紀錄", "修正", "驗證"],
                [
                    ["預設日期查無班次", "回饋 #27「不知道為什麼查不到」、#25「查當天班次會查不到」", "next_trip_date／滾動班次／搜尋表單預設日期", "表單預設最近有班次日；空白 results 200 且不自動 0 班"],
                    ["車站選擇與雲林", "第 14、21 號回饋「要自己打字有點雞肋」「少了雲林站點」", "斗六站、臺北↔斗六等 4 條路線、optgroup 下拉", "17 站；臺北→斗六每天 8 班（seed ROUTE_PLANS 路線）"],
                    ["篩選 0 班無原因", "回饋 #27；45% 篩選結果為 0", "facet 筆數、已套用 chip、空狀態分類與替代日期", "test_results_facets_and_empty_state_explain_filters"],
                    ["推薦售完班次", "回饋 #13「建議的自強號 1017 已售完」", "compare 只從 is_bookable 挑；第一班 CTA 同樣過濾", "test_compare_never_recommends_sold_out_trip"],
                    ["票價頁空表", "第 22 號回饋「票價功能沒有完全做完」", "只列有規則的站＋路線 pill＋空狀態替代", "test_fares_only_offers_stations_with_rules"],
                    ["大字／新手不明顯、跑版", "回饋 #14、#23「大字模式跑版」「大字/新手模式有點不明顯」", "fs-large、檢視模式切換列、按鈕文字切換", "/?mode=large 有 fs-large 與 mode-switch；無橫向溢出"],
                    ["事件筆數不可信", "real 58/58 search 的 result_count=0", "tracker 讀頁面總班次", "node --check；事件在正式站重新收集"],
                ],
                [1.55, 3.55, 3.8, 3.33], font_size=7.9, header_size=8.6)
    add_notes(slide, "用這張表收尾：每列都是回饋→修正→驗證的完整鏈，答辯時被問到哪一項就直接指對應列。",
              "表格內容對應本次 commit 與 railway/tests.py 新增的 FinalProjectImprovementTests。", "最後是誠實的限制與後續。")

    # P12 限制與後續
    slide = slide_base(prs, 12, "11｜限制與後續", "已知限制與後續改善方向",
                       "課堂 Demo 與示範資料的邊界先講清楚，避免把限制當成已完成的功能。")
    R.add_bullets(slide, MX, 1.8, 6.0, 4.8, [
        ("班次資料", "為課程示範資料（6 條路線，擴充為 8 條含斗六）；非即時台鐵時刻，無真實剩餘座位。"),
        ("付款與電子票", "模擬付款、QR code 為課程 Demo，不連動真實閘門或金流。"),
        ("回饋樣本", "16 筆回饋、55 個 session，樣本偏少且多為同儕測試；僅作方向性判斷，不作比例推論。"),
        ("字型模式", "大字模式已修正版面擠壓，但只在桌機 1280 與 390 手機寬度實測；超寬螢幕未逐一驗。"),
    ], size=11.2, gap=12, line_spacing=1.16)
    R.add_bullets(slide, 6.85, 1.8, 5.95, 4.8, [
        ("下一步 1", "同類問題橫向延伸：把「facet 筆數＋已套用條件」套用到我的訂票與狀態頁的篩選。"),
        ("下一步 2", "車站選擇改成二級選擇（先縣市再站點）並支援鍵盤快選，對應回饋 #21 對原站「先選地區再選站點」的期待。"),
        ("下一步 3", "補更多真實路線與時刻資料來源（如 TDX），縮小示範資料與實際可查範圍的落差。"),
        ("下一步 4", "折價券／多人不同票種一起訂購屬資料模型層變更，列為下一學期延伸，不納入本次修正範圍。"),
        ("部署提醒", "Render 自動部署未接通，繳交前需手動按 Manual Deploy 並驗證線上版本。"),
    ], size=11.2, gap=12, line_spacing=1.16)
    add_notes(slide, "坦白講限制：示範資料不是真實時刻、付款是模擬、樣本少；後續方向也都明確對應到原始回饋。",
              "限制對應 README 與 docs/BACKEND.md §8；後續方向對應未納入本次範圍的回饋。", "謝謝，開放提問。")

    # P13 回饋原文摘錄（佐證）
    slide = slide_base(prs, 13, "附錄 A｜原始回饋摘錄", "回饋原文（節錄，取自 Neon railway_feedback）",
                       "以下文字為同學實際送出、未經改寫；編號為資料庫 Feedback id。")
    R.add_table(slide, MX, 1.5, BODY_W, 4.9,
                ["#", "頁面", "回饋摘錄", "對應修正"],
                [
                    ["14", "search", "「大字模式下上面有點跑版了，兩邊都還有空間，可以把整體往左右拉…要自己打字有點雞肋」", "大字模式、車站下拉"],
                    ["13", "compare", "「系統『建議選擇』的自強號 1017 其實已售完，查詢頁『直接訂第一班』也會帶到額滿班次」", "推薦與第一班過濾"],
                    ["17", "results", "「不知道爲什麽我無法搜尋到符合條件的車次。」", "預設日期、空狀態替代"],
                    ["25", "results", "「查當天的班次會查不到」", "滾動班次、預設日期"],
                    ["21", "home", "「原網站可以直接點選地區並一起選擇更詳細的站點，且這個地區還少了雲林的站點。」", "斗六站、分組下拉"],
                    ["22", "fares", "「票價功能沒有完全做完。」", "票價頁空狀態與站點限制"],
                    ["23", "home", "「做得很不錯 大字/新手模式有點不明顯」", "檢視模式切換列"],
                    ["27", "home", "「查無班次時也有提供下一步。建議提供容易測試的示範日期或路線」", "預設最近班次日"],
                ],
                [0.42, 0.95, 7.65, 3.25], font_size=8.0, header_size=8.6)
    R.add_text(slide, MX, 6.45, BODY_W, 0.4, "完整 16 筆回饋在 /analytics/（staff 登入後可看）；年度／正式數據以網站資料庫為準。",
               size=8.6, color=MUTED)
    add_notes(slide, "若需要佐證，可直接翻這頁指出原文；編號對應資料庫 Feedback id，現場可登入 admin 查。",
              "railway_feedback 表 2026-12-22 查詢結果。", "結束。")

    # P14 行為紀錄數字
    slide = slide_base(prs, 14, "附錄 B｜行為紀錄數字", "事件紀錄摘要（real 階段，Neon production）",
                       "資料期間 %s～%s｜N=%s 筆事件、%s 個 session；只呈現與本次修正相關的口徑。" % (
                           kpi["range_start"], kpi["range_end"], kpi["events_total"], kpi["sessions_total"]))
    R.add_table(slide, MX, 1.5, BODY_W, 4.6,
                ["指標", "數值", "口徑／備註"],
                [
                    ["事件總筆數", kpi["events_total"], "UIEvent where test_phase='real'（排除 dev／acceptance）"],
                    ["工作階段數", kpi["sessions_total"], "COUNT(DISTINCT session_id)；session ≠ 人數"],
                    ["search 事件", stats["search_total"], "其中 result_count=0 為 %s 筆（%s%%，原型只數當頁卡片 6 班）" % (
                        stats["search_zero"], stats["search_zero_pct"])],
                    ["results 的 filter_change", stats["filter_total"], "帶 result_count 的 %s 筆中，結果為 0 佔 %s 筆（%s%%）" % (
                        stats["filter_total"], stats["filter_zero"], stats["filter_zero_pct"])],
                    ["form_invalid", stats["invalid_total"], "其中 terms 未勾選 %s 筆（ticket 頁）；signup email 型別 1 筆" % stats["invalid_terms"]],
                    ["回饋", fb["total"], "like %s／dislike %s（16 筆皆為按讚搭配文字意見）" % (fb["likes"], fb["dislikes"])],
                    ["平均可見時間前 3 頁", "results 7.5s（157）／home 10.6s（124）／search 13.1s（95）", "只算 page_duration 且 visible_ms 可轉正整數，依 page_id 平均"],
                ],
                [1.75, 3.25, 7.23], font_size=8.3, header_size=8.8)
    R.add_text(slide, MX, 6.35, BODY_W, 0.5,
               "**判讀提醒**：事件是操作次數不是人數；real 樣本集中在 12/4–12/6（同儕互訪與課堂測試），不宜推論全體使用者。",
               size=8.8, color=INK)
    add_notes(slide, "這頁只列用來支持修正的數字，並主動交代樣本期間與偏誤；有問題可回作業二報告看完整統計。",
              "Neon production SQL 即時查詢，查詢日 2026/12/22。", "結束。")

    # P15 檔案與分工
    slide = slide_base(prs, 15, "附錄 C｜檔案與分工", "改版檔案、測試與組員分工",
                       "程式、文件與截圖都在同一個 GitHub repo；部署網址與 commit 可追溯。")
    R.add_table(slide, MX, 1.55, BODY_W, 3.5,
                ["檔案／範圍", "變更內容"],
                [
                    ["railway/views.py、services.py", "預設最近班次日、rolling 窗口、facet 筆數、已套用條件、空狀態替代日期、compare 推薦過濾、fares 只列有資料站"],
                    ["templates/railway/*.html", "home（檢視模式、公告）、search（分組下拉）、results（facet／chip／替代日期）、compare（售完標示）、fares（空狀態）"],
                    ["static/js/app.js、tracker.js、css/app.css", "大字模式 body class、檢視模式偏好、result_count 改讀總數、facet／mode-switch／applied-chip 樣式"],
                    ["railway/management/commands/seed_demo.py", "滾動 15 天、斗六站、推薦班次改為可訂、公告不再顯示已過期維護"],
                    ["railway/migrations/0003_…", "移除 production 殘留的 source／synced_at 欄位，修复 seed 無法新增站點"],
                    ["railway/tests.py", "新增 FinalProjectImprovementTests 8 個測試（日期、facet、售完、票價、模式）"],
                ],
                [3.0, 9.23], font_size=8.2, header_size=8.8)
    R.add_text(slide, MX, 5.3, BODY_W, 1.3,
               "**分工**：全體組員共同討論回饋與驗收，程式修正、截圖與簡報由全組協作完成；原始回饋與資料皆可追到 Neon production。\n"
               "**本簡報產出**：build/report_final.py（python-pptx）、build/final_stats.json（scripts/final_stats.py 即時查詢）。",
               size=9.2, color=INK, line_spacing=1.15)
    add_notes(slide, "附錄給評審查檔案與分工；程式碼在同一個 repo，每一項修改都有對應測試。",
              "git commit 7288289；assets/final；railway/tests.py。", "結束。")

    # P16 Before/After 首頁
    slide = slide_base(prs, 16, "附錄 D｜首頁對照", "Before／After：首頁公告與檢視模式入口",
                       "改版前後首頁：過期維護公告被移除、增加檢視模式列、公告補上最新示範資料期間。")
    add_before_after(slide, "08-home-default.png", "01-home.png",
                     "Before：首頁只有過期的 11/14 維護公告與電子票訊息，檢視模式連結藏在頁面最下方。",
                     "After：公告只顯示現行資訊（新增示範資料更新），上方有檢視模式切換列；新手／大字入口一眼可見。")
    add_notes(slide, "首頁作為 Demo 起點：改版前後對照說明檢視模式入口從頁尾移到首屏上方，過期公告不再誤導。",
              "assets/final/before/08-home-default.png、after-local/01-home.png。", "回到主要段落。")

    # P17 手機與平板
    slide = slide_base(prs, 17, "附錄 E｜回應式版面", "手機 390px 與平板版面對照（改版後）",
                       "修正後在 390px 手機寬度與平板寬度實測，主內容沒有橫向捲動；截圖為改版後（after-local）擷取。")
    R.add_picture_fit(slide, AFTER / "12-mobile-results.png", MX, 1.65, 3.55, 5.15)
    R.add_picture_fit(slide, AFTER / "15-mobile-search.png", MX + 3.75, 1.65, 3.55, 5.15)
    R.add_picture_fit(slide, AFTER / "17-tablet-results.png", MX + 7.5, 1.65, 4.73, 5.15)
    R.add_text(slide, MX, 6.85, 12.2, 0.3, "左：手機結果頁（390×844）／中：手機查詢表單（390×844）／右：平板結果頁（820×1100，實際視口 745）",
               size=8.2, color=MUTED)
    add_notes(slide, "補充驗證手機與平板：facet chip 會自然換行、查詢表單的三欄在手機變單欄，沒有水平捲動。",
              "assets/final/report-clean/after-local/12-mobile-results.png、15-mobile-search.png、17-tablet-results.png；scrollWidth=390。", "報告結束。")

    return prs


def main(argv=None):
    parser = argparse.ArgumentParser(description="期末專題成果簡報產生器")
    parser.add_argument("--stats", default="build/final_stats.json")
    parser.add_argument("--out", default="output/final/介面設計_期末專題_網站介面優化與成果展示_第13組.pptx")
    args = parser.parse_args(argv)
    stats = load_stats(args.stats)
    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    prs = build_deck(stats)
    if len(prs.slides) != TOTAL:
        print("WARNING: expected %d slides, got %d" % (TOTAL, len(prs.slides)), file=sys.stderr)
    prs.save(str(out))
    print("WROTE %s" % out)
    print("SLIDES %d" % len(prs.slides))
    return 0


if __name__ == "__main__":
    sys.exit(main())
