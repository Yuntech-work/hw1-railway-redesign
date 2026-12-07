# -*- coding: utf-8 -*-
"""封面、摘要、目錄與閱讀說明。"""
from __future__ import annotations

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

from . import kit as K


def _center(doc, text, size, color=K.INK, bold=False, before=0, after=0):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = 1.25
    K.add_rich(p, text, size=size, color=color, bold=bold)
    return p


def cover(doc, d):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.space_before = Pt(40)

    _center(doc, "國立雲林科技大學　介面設計課程", 11, K.MUTED, before=26, after=4)
    _center(doc, "作業二報告", 12, K.ORANGE, bold=True, after=10)
    _center(doc, "使用者行為統計分析報告", 24, K.BRAND, bold=True, after=6)

    rule = doc.add_paragraph()
    rule.paragraph_format.space_before = Pt(2)
    rule.paragraph_format.space_after = Pt(10)
    K._p_border(rule, "bottom", "0B4F8F", 18, 6)

    _center(doc, "臺鐵乘車資訊服務重新設計｜從事件偵測到統計解讀", 13, K.INK, after=4)
    _center(doc, "第 13 組", 12, K.BRAND, bold=True, after=16)
    _center(doc, f"資料來源：{d.meta['source']}｜擷取 {d.capture_label}｜資料區間：{d.date_label}", 9, K.MUTED, after=2)
    _center(doc, f"事件 N={d.num(d.kpi['events_total'])} 筆｜工作階段 {d.kpi['sessions_total']} 個（≠人數）｜回饋 {d.kpi['feedback_total']} 筆", 9, K.MUTED, after=22)

    rows = [
        ["組別", "第 13 組", "組員", "曾宥綸、吳嘉恩、陳柏宏、王慈文"],
        ["學號", "B11317017、B11317032\nB11317040、B11317042", "繳交日期", "2026 年 12 月 6 日"],
        ["成果網站", "https://railway-redesign.onrender.com/", "統計頁", "/analytics/（僅 staff 可讀）"],
        ["報告版本", "書面版 v1.0（內容同 33 頁文件版）", "上台", "Week 14（12/14 當週）15 分鐘＋問答"],
    ]
    K.add_table(doc, ["項目", "內容", "項目", "內容"], rows,
                [2.4, 6.0, 2.4, 6.3], font=9, header_font=9,
                center_cols=(0, 2), bold_first=True, zebra=False, note=None)

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(26)
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    for i, line in enumerate([
        "本報告為作業二的書面版本，內容與 33 頁文件版簡報一致；上台投影版（28 頁）另存，供 Week 14 報告與問答使用。",
        "全文數字由 scripts/hw2_stats.py 直接查詢 Neon production 後凍結於 build/hw2_stats.json，報告只讀不重算；圖說與表格註明來源、擷取時間與 N。",
        "他組網站網址依課程要求不寫入任何檔案，附錄 A 只保留組別與網站名稱。",
    ]):
        pp = doc.add_paragraph()
        pp.paragraph_format.left_indent = Cm(1.1)
        pp.paragraph_format.right_indent = Cm(1.1)
        pp.paragraph_format.space_after = Pt(2)
        pp.paragraph_format.line_spacing = 1.3
        K.add_rich(pp, line, size=8.5, color=K.MUTED)


def abstract(doc, d):
    k, r = d.kpi, d.rules
    K.h1(doc, "摘要", new_page=True)
    K.body(doc, (
        "本報告說明第 13 組「臺鐵乘車資訊服務重新設計」在期中成果上新增的使用者行為觀測與統計功能，"
        "並以 2026-12-03 至 2026-12-04 的線上真實資料，呈現四項 KPI、六張統計圖表與三條交叉解讀線索。"
        "作業二要求的不只是「有圖」，而是每個數字都能沿著「統計檔 → 查詢 → Neon 原始紀錄」追回去，"
        "因此報告先交代事件模型與量測方式，再給結果與解讀，最後才談改善建議。"
    ))
    K.body(doc, (
        "方法上，系統以 9 種事件型別（瀏覽導覽、查詢篩選、表單與停留三族）與 6 個必填欄位記錄操作，"
        "page_id 採 13 頁白名單；停留時間以 performance.now() 分段累計，於 visibilitychange、pagehide 或停止追蹤時結算，"
        "只取可轉正整數的 visible_ms 進入平均；回饋為讚／倒讚加 1–2000 字文字，與事件共用同一套 page_id。"
        "事件寫入 Neon PostgreSQL 後，統計頁與本報告共用同一支查詢程式，數字由 scripts/hw2_stats.py 產出 "
        "build/hw2_stats.json 並凍結。"
    ))
    K.body(doc, (
        f"結果方面，本次凍結樣本為事件 {r['top_page']['n']} 筆、工作階段 {k['sessions_total']} 個（≠人數）、"
        f"回饋 {k['feedback_total']} 筆（讚 {k['likes']}／倒讚 {k['dislikes']}，整體按讚率 {d.dec(k['like_rate'])}%，分母 {k['like_rate_denominator']}）、"
        f"有效停留 {k['valid_page_duration_n']} 筆。事件最多的是「{r['top_page']['label_value']}」"
        f"（{r['top_page']['count']} 筆，占 {d.dec(r['top_page']['share_pct'])}%）；"
        f"平均可見時間最長為「{r['longest_duration']['label_value']}」{d.dec(r['longest_duration']['avg_seconds'], 2)} 秒，"
        f"但有效樣本僅 n={r['longest_duration']['n']}，依規則不排名。"
    ))
    K.body(doc, (
        "解讀上，本報告把五張統計圖收斂成三條線索（查詢反覆試錯、結果頁難回到原狀態、錯誤訊息不可讀），"
        "每條線索都分開寫「觀察」與「推測」，並提出三個待驗證的改法（查詢頁預設常用起訖、結果頁保留篩選與位置、"
        "錯誤訊息寫「怎麼改」）與對應的驗收指標。限制包括：課堂互訪樣本僅 2 天、直接關分頁可能漏收停留事件、"
        "Render 免費方案冷啟動會拉長停留、受測者多為同學而非真實旅客；因此全文只做描述性統計，不宣稱代表母體。"
    ))
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.35
    r1 = p.add_run("關鍵詞：")
    K.set_run_font(r1, size=9.5, color=K.BRAND, bold=True)
    K.add_rich(p, "使用者行為偵測、事件契約、停留時間、滿意度回饋、描述性統計、Django、Neon PostgreSQL、Render", size=9.5)


def toc(doc, d):
    K.h1(doc, "目錄", new_page=True)
    rows = [
        ["1", "研究背景與報告範圍", "課程要求、網站定位與目標使用者、期中到作業二的演進、資料來源與可追溯性"],
        ["2", "系統設計：觀測功能的實作", "觀測架構、事件模型、停留時間量測、回饋功能、隱私邊界、統計頁"],
        ["3", "資料蒐集結果", "四項 KPI、樣本期間、階段與版本分布、口徑宣告、教材三樣證據對照"],
        ["4", "統計圖表與觀察", "每日趨勢、事件類型、頁面操作、平均可見時間、回饋比較、入口排行、文字回饋"],
        ["5", "交叉解讀與改善建議", "三條線索、規則式摘要、三個改法與優先序、驗證計畫、限制與風險"],
        ["6", "結論與生成式 AI 聲明", "三句總結、資料可追溯宣告、AI 使用範圍與人工覆核"],
        ["A", "附錄 A｜互訪佐證", "18 組互訪總表、44 張操作截圖明細、例外與截圖盤點"],
        ["B", "附錄 B｜課堂範例站", "4 筆操作紀錄、回饋內容、8 張截圖與三點心得"],
        ["C", "附錄 C｜查詢口徑與 SQL", "KPI 與圖表的 ORM／SQL、口徑宣告、報告產生器與 AI 使用範圍"],
    ]
    table = K.add_table(doc, ["章", "章名", "內容摘要"], rows, [1.3, 5.3, 10.5],
                        font=9, header_font=9, center_cols=(0,), zebra=True, note=None)
    for ri in range(1, len(rows) + 1):
        cell = table.cell(ri, 0)
        color = K.ORANGE if rows[ri - 1][0] in ("A", "B", "C") else K.BRAND
        for p in cell.paragraphs:
            for run in p.runs:
                run.font.color.rgb = color
                run.font.bold = True
        cell2 = table.cell(ri, 1)
        for p in cell2.paragraphs:
            for run in p.runs:
                run.font.bold = True

    K.blank(doc, 4)
    K.callout(doc, "閱讀說明", [
        "一、本報告的「圖 x-x」為 /analytics/ 統計頁或系統畫面擷取；「表 x-x」為整理後的資料與規格。圖說末行註明來源、擷取時間與 N。",
        "二、事件數不等於使用人數：同一工作階段（session_id）可產生多筆事件；正文一律寫「事件」或「工作階段」，不寫「使用者」。",
        "三、缺資料不補 0：平均可見時間只算有效 visible_ms；沒有資料的頁面留白並標有效 n，不以 0 秒代替，也不合併頁面。",
        f"四、樣本規模：N={d.num(d.kpi['events_total'])} 筆事件、{d.kpi['sessions_total']} 個工作階段（{d.date_label}），為課堂互訪樣本，只做描述性統計；n<3 的頁面只描述、不排名優劣。",
        "五、他組網站網址依課程要求不寫入任何檔案，附錄 A 只保留組別與網站名稱；公開展示版截圖的網址列一律打碼。",
    ])
