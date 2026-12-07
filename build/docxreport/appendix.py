# -*- coding: utf-8 -*-
"""附錄 A（互訪佐證）、B（課堂範例站）、C（查詢口徑與 SQL）。"""
from __future__ import annotations

from docx.shared import Pt

from . import kit as K
from .data import shot_label


def appendix_a(doc, d):
    K.h1(doc, "附錄 A｜互訪佐證", new_page=True)
    K.body(doc, (
        "附錄 A 是作業二「互訪」評分的證據。第 13 組為本組，不需互訪；其餘 18 組於 2026-12-03 由四位組員分配，"
        "以 AI 瀏覽器 agent 依 runbook 實際操作、組員在旁確認並截圖，每組留下 2–3 張（合計 44 張），"
        "操作流程與回饋寫進 docs/HW2_VISIT_LOG.md。"
        "回饋一律要求指出「哪個畫面、哪個動作、影響是什麼、建議怎麼改」，不寫「還不錯」。"
    ))
    K.body(doc, (
        "他組網站網址依課程要求不寫入任何檔案，因此本附錄只保留組別與網站名稱；公開展示版的截圖網址列另行打碼，"
        "課程平台繳交版保留完整畫面。表 A-1 為總表，A-2 為各組操作畫面，A-9 說明例外與截圖盤點。"
    ))

    K.h2(doc, "互訪總表（18 組）", number="A-1")
    K.body(doc, (
        "下表依編號排序，欄位與 docs/HW2_VISIT_LOG.md 表 A-1 一致；「操作者」記錄該次互訪的負責組員，"
        "實際操作由 AI 瀏覽器 agent 執行、組員在旁確認；「佐證截圖」欄對應 evidence/visit/ 下的資料夾，每列至少 2 張。"
        "操作時間集中在 22:43–23:05，主要是因為多數站台部署在 Render 免費方案，需先等待冷啟動；"
        "回饋文字由 AI 依操作過程草擬、四位組員於 2026-12-03 23:35 逐列覆核（0 筆修改）。"
    ))

    K.landscape_section(doc)
    K.caption_table(doc, "A-1", "各組網站互訪紀錄（18 組、44 張截圖）")
    rows = []
    for row in d.visit:
        shots = [s for s in row["佐證截圖檔名"].split("、") if s.strip()]
        rows.append([
            row["編號"], row["日期時間"], row["操作者（姓名／學號）"], row["互訪組別"],
            row["網站名稱"], row["實際操作的功能"], row["回饋意見"], f"{len(shots)} 張",
        ])
    K.add_table(doc, ["編號", "日期時間", "操作者", "組別", "網站名稱", "實際操作的功能", "回饋意見", "截圖"],
                rows, [1.1, 2.4, 2.9, 1.5, 4.2, 6.2, 6.6, 1.1],
                font=7.4, header_font=7.6, center_cols=(0, 3, 7))
    note = doc.add_paragraph()
    note.paragraph_format.space_before = Pt(4)
    note.paragraph_format.space_after = Pt(2)
    note.paragraph_format.line_spacing = 1.2
    K.add_rich(note, (
        "註：來源 docs/HW2_VISIT_LOG.md 表 A-1；互訪期間 2026-11-23–12-04（實際操作 2026-12-03 22:43–23:05，Asia/Taipei）；"
        "截圖為瀏覽器頁面視角 1264×805、未經裁切；他組網址依課程要求不寫入任何檔案。"
    ), size=8, color=K.MUTED)
    K.portrait_section(doc)

    K.h2(doc, "互訪明細：各組操作畫面", number="A-2")
    K.body(doc, (
        "以下依組別列出操作畫面，順序與資料夾檔名一致（01-home 為進入首頁、其後為實際操作或結果頁）。"
        "完整操作流程與回饋原文見表 A-1；照片為原始截圖縮圖，原始檔在 evidence/visit/Gxx/。"
    ))
    for i, g in enumerate(d.groups, 1):
        row = g["row"]
        K.h3(doc, f"A-2.{i}　{row['互訪組別']}｜{row['網站名稱']}")
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.25
        p.paragraph_format.keep_with_next = True
        K.add_rich(p, (
            f"操作者：{row['操作者（姓名／學號）']}｜時間：{row['日期時間']}｜"
            f"截圖 {len(g['files'])} 張（evidence/visit/{g['folder']}）"
            + ("｜狀態：partial（見 A-9）" if "partial" in row.get("備註", "") else "")
        ), size=8.5, color=K.MUTED)
        items = [(f, f"{f.stem}｜{shot_label(f.stem)}") for f in g["files"]]
        K.grid_images(doc, items, 5.5, per_row=3, caption_size=7.5)

    K.h2(doc, "例外說明與截圖盤點", number="A-9")
    K.body(doc, (
        "18 組中只有 1 組遇到無法操作主功能的情況，其餘皆完成至少一次主要流程。"
        "例外依規則記錄、不刪列，並在該列的備註標記 partial。"
    ))
    rows = []
    for row in d.exceptions:
        rows.append([row["編號"], row["組別"], row["狀況（含時間）"], row["處理方式"], row["是否補齊"]])
    K.caption_table(doc, "A-2", "例外與補件紀錄")
    K.add_table(doc, ["編號", "組別", "狀況（含時間）", "處理方式", "是否補齊"], rows,
                [1.0, 1.5, 5.8, 7.0, 1.7], font=8.2, header_font=8.4, center_cols=(0, 1, 4))
    K.body(doc, "截圖盤點與驗收：", indent=True)
    for text in [
        "**完成度**：18／18 組完成（第 1–19 組，不含本組第 13 組）；每組 2–3 張，互訪合計 44 張。",
        "**範例站**：附錄 B 另有 8 張，與附錄 A 完全不共用；兩者合計 52 張。",
        "**驗重**：Get-FileHash -Algorithm SHA256 比對全資料夾，52 張全數不重複。",
        "**命名與數量**：scripts/check_evidence.py 檢查通過（18 個他組資料夾＋example-site、檔名全數合規）。",
        "**冷啟動**：多數站台首次請求為 Render 喚醒畫面，依 runbook 間隔 20 秒重試，本次全部在 4 次內載入，無 503 失敗案例。",
    ]:
        K.bullet(doc, text)


def appendix_b(doc, d):
    K.h1(doc, "附錄 B｜課堂範例站", new_page=True)
    K.body(doc, (
        "附錄 B 記錄本組操作課程示範站（https://my-campus-web.onrender.com）的過程，獨立計分、"
        "與附錄 A 不共用任何截圖。操作於 2026-12-03 22:57–23:01，由曾宥綸與陳柏宏以 AI 瀏覽器 agent 執行、"
        "並在旁確認畫面，涵蓋首頁、學術論著、主持計畫、圖表切換與回饋送出，共 8 張截圖。"
    ))

    K.h2(doc, "操作紀錄", number="B-1")
    rows = []
    for row in d.example:
        rows.append([row["編號"], row["日期時間"], row["操作者（姓名／學號）"], row["操作頁面／功能"]])
    K.caption_table(doc, "B-1", "範例站操作紀錄（4 筆、2 位操作者）")
    K.add_table(doc, ["編號", "日期時間", "操作者", "操作頁面／功能"], rows,
                [1.2, 2.2, 3.2, 10.3], font=8.4, header_font=8.6, center_cols=(0,))

    K.h2(doc, "回饋內容", number="B-2")
    K.body(doc, (
        "四筆回饋都指向具體畫面與動作，並給出可執行的建議；文字由 AI 依實際操作草擬，組員逐列覆核後定稿。"
    ))
    rows = []
    for row in d.example:
        rows.append([row["編號"], row["回饋意見（具體）"]])
    K.caption_table(doc, "B-2", "範例站回饋意見（要具體：哪個畫面、哪個動作、建議怎麼改）")
    K.add_table(doc, ["編號", "回饋意見"], rows, [1.3, 15.6], font=8.2, header_font=8.4, center_cols=(0,))
    K.body(doc, "撰寫規範（組員覆核後簽名負責）：", indent=True)
    for text in [
        "**具體可操作**：指出哪個畫面、哪個動作、影響是什麼、建議怎麼改；不寫「還不錯」。",
        "**可追溯**：每一列都對得到 evidence/example-site/ 的截圖；截圖時間落在 11/23–12/4。",
        "**獨立不共用**：附錄 B 與附錄 A 不得共用截圖；範例站至少 2 位操作者、≥4 張截圖。",
    ]:
        K.bullet(doc, text)

    K.h2(doc, "範例站截圖", number="B-3")
    items = [(f, f"{f.stem}｜{shot_label(f.stem)}") for f in d.example_shots]
    K.grid_images(doc, items, 5.5, per_row=3, caption_size=7.5)
    K.body(doc, "三點心得（每點都要連到一個實際畫面）：", indent=True)
    for text in [
        "**任務動線**：範例站把「找資料 → 看內容 → 回饋」放在同一條動線上，值得對照本組的查詢→結果→訂票流程。",
        "**篩選與圖表**：範例站的篩選與圖表切換會即時反映結果；本組結果頁的篩選若被清掉，就是反向案例（改法 2）。",
        "**回饋入口**：範例站的回饋入口固定可見、送出後有明確回饋；本組若把入口藏太深，會在回饋筆數上看出來。",
    ]:
        K.bullet(doc, text)


def appendix_c(doc, d):
    K.h1(doc, "附錄 C｜查詢口徑與 SQL", new_page=True)
    K.body(doc, (
        "附錄 C 把報告用到的每一個數字，對應到 Django ORM 與可直接貼進 Neon SQL Editor 的查詢。"
        "口徑檔為 build/hw2_stats.json；表名取自 UIEvent._meta.db_table 與 Feedback._meta.db_table，"
        "階段篩選一律為 test_phase = 'real'（Feedback 無此欄位）。"
    ))

    K.h2(doc, "KPI 與衍生指標", number="C-1")
    rows = [
        ["KPI-1 事件總筆數", "UIEvent.objects.filter(test_phase='real').count()",
         "SELECT COUNT(*) FROM railway_uievent WHERE test_phase = 'real';",
         "event_id 一列一筆；重送回報 duplicated，不新增列"],
        ["KPI-2 工作階段數", "filter(test_phase='real').aggregate(Count('session_id', distinct=True))",
         "SELECT COUNT(DISTINCT session_id) FROM railway_uievent WHERE test_phase = 'real';",
         "工作階段≠人數；同一 session 可跨頁產生多筆事件"],
        ["KPI-3／4 讚與倒讚", "Feedback.objects.aggregate(Count('id', filter=Q(rating='like')), …)",
         "SELECT rating, COUNT(*) FROM railway_feedback GROUP BY rating;",
         "Feedback 無 test_phase；phase 篩選不作用於回饋（全表）"],
        ["整體按讚率", "likes / (like + dislike)",
         "SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE rating='like') / NULLIF(COUNT(*),0), 1) FROM railway_feedback;",
         "分母＝讚＋倒讚；分母 0 回 None，不是 0%"],
        ["回饋率（衍生）", "feedback_total / sessions_total",
         "SELECT (SELECT COUNT(*) FROM railway_feedback)::numeric / NULLIF((SELECT COUNT(DISTINCT session_id) FROM railway_uievent WHERE test_phase='real'),0);",
         "衍生指標；分子全表、分母 real 階段，口徑已揭露"],
        ["FIG-1 每日趨勢", "annotate(day=TruncDate('occurred_at')).values('day').annotate(Count('id'))",
         "SELECT (occurred_at AT TIME ZONE 'Asia/Taipei')::date AS day, COUNT(*) FROM railway_uievent WHERE test_phase='real' GROUP BY 1 ORDER BY 1;",
         "只列有事件的日期，不補 0；時區 Asia/Taipei"],
    ]
    K.caption_table(doc, "C-1", "KPI 與衍生指標的 ORM／SQL 與口徑")
    K.add_table(doc, ["指標", "ORM", "SQL", "註"], rows, [3.0, 4.2, 6.4, 3.3],
                font=7.2, header_font=7.6)

    K.h2(doc, "圖表與交叉表", number="C-2")
    rows = [
        ["FIG-2 事件類型", "values('event_type').annotate(Count('id'))",
         "SELECT event_type, COUNT(*) FROM railway_uievent WHERE test_phase='real' GROUP BY event_type;",
         "順序凍結為契約 §2 的 9 種；總和＝KPI-1"],
        ["FIG-4 各頁面次數", "values('page_id').annotate(Count('id')).order_by('-id__count')",
         "SELECT page_id, COUNT(*) FROM railway_uievent WHERE test_phase='real' GROUP BY page_id ORDER BY 2 DESC;",
         "事件數不是瀏覽次數；未列白名單者顯示「未識別頁面（id）」"],
        ["FIG-3 入口排行（選配）", "filter(event_type='nav_click').values('target_id').annotate(Count('id'))",
         "SELECT target_id, COUNT(*) FROM railway_uievent WHERE event_type='nav_click' AND test_phase='real' GROUP BY target_id ORDER BY 2 DESC LIMIT 8;",
         "只算 nav_click；第 9 名以後合併為「其他」"],
        ["FIG-5 平均可見時間", "values('page_id').annotate(Avg('visible_ms'))（先濾有效值）",
         "SELECT page_id, AVG(((data->>'visible_ms')::numeric)/1000.0) FROM railway_uievent WHERE event_type='page_duration' AND test_phase='real' AND (data->>'visible_ms') ~ '^[0-9]+$' AND (data->>'visible_ms')::int > 0 GROUP BY page_id;",
         "只算可轉正整數的 visible_ms；無效值略過、不補 0；逐頁標有效 n"],
        ["FIG-6 回饋比較", "Feedback.objects.values('page_id', 'rating').annotate(Count('id'))",
         "SELECT page_id, rating, COUNT(*) FROM railway_feedback GROUP BY page_id, rating;",
         "分母＝該頁 like＋dislike；phase 不作用"],
        ["頁面×事件交叉表", "values('page_id', 'event_type').annotate(Count('id'))",
         "SELECT page_id, event_type, COUNT(*) FROM railway_uievent WHERE test_phase='real' GROUP BY page_id, event_type;",
         "一筆事件只落在一個 event_type；列總和＝FIG-4"],
        ["test_phase 分布", "values('test_phase').annotate(Count('id'))",
         "SELECT COALESCE(NULLIF(test_phase,''),'empty'), COUNT(*) FROM railway_uievent GROUP BY 1;",
         "空字串代表未標記階段；total 為全表筆數"],
    ]
    K.caption_table(doc, "C-2", "圖表與交叉表的 ORM／SQL 與口徑")
    K.add_table(doc, ["圖表", "ORM", "SQL", "註"], rows, [3.0, 4.0, 7.0, 3.3],
                font=6.9, header_font=7.4)

    K.h2(doc, "口徑三個必講與對帳方式", number="C-3")
    for text in [
        "**缺資料不補 0**：FIG-5 只算有效 visible_ms；FIG-6 只列有回饋的頁面。",
        "**事件≠人**：FIG-2／FIG-4 是事件數；瀏覽次數只看 page_view。",
        "**回饋不分 phase**：Feedback 沒有 test_phase 欄位，FIG-6 為全表統計，圖說一律標明。",
        "**可重現**：排序規則固定（次數→頁名），重跑同一份資料結果一致；時區固定 Asia/Taipei。",
    ]:
        K.bullet(doc, text)
    K.body(doc, "對帳方式：", indent=True)
    for text in [
        "**回 /analytics/ 數回**：同一支 railway/analytics.py 產生公開區，KPI 與圖同源。",
        "**Admin 同條件**：用 Admin 篩 test_phase、event_type、page_id，人工數回至少 3 張圖。",
        "**SQL 直查**：表 C-1、C-2 的 SQL 可直接貼進 Neon SQL Editor 重跑。",
        "**資料凍結**：12/4 23:59 後重跑 scripts/hw2_stats.py，三個版本的數字一起更新。",
    ]:
        K.bullet(doc, text)

    K.h2(doc, "報告產生器與 AI 使用範圍", number="C-4")
    K.body(doc, (
        "本報告由 build/report_hw2_docx.py 產生（排版工具箱在 build/docxreport/），它只讀 build/hw2_stats.json、"
        "docs/HW2_VISIT_LOG.md 與 evidence/ 的截圖清單，不重算任何數字；文件版簡報由 build/report_hw2.py、"
        "投影版由 build/report_hw2_projection.py 產生，三者共用同一份凍結檔。換句話說，"
        "若統計檔更新，三個產生器必須一起重跑，否則版本之間會出現數字不一致。"
    ))
    rows = [
        ["build/report_hw2.py", "文件版簡報（33 頁 .pptx）", "build/hw2_stats.json、docs/HW2_VISIT_LOG.md、assets/hw2/"],
        ["build/report_hw2_projection.py", "投影版簡報（28 頁 .pptx）", "同上＋build/proj_assets/（圖表卡裁切）"],
        ["build/report_hw2_docx.py", "本報告（.docx／.pdf）", "同上＋evidence/ 截圖清單（附錄 A、B）"],
    ]
    K.caption_table(doc, "C-3", "三個報告產生器、輸出與唯讀輸入")
    K.add_table(doc, ["產生器", "輸出", "唯讀輸入"], rows, [5.6, 4.2, 7.0], font=7.8, header_font=8.2)
    K.body(doc, (
        "AI 在本報告中的角色限於程式骨架、查詢與圖表範例、版面與文字潤飾；統計數字由程式直查資料庫，"
        "分析結論由組員依圖表討論後定稿。所有 AI 產出的程式碼都經組員逐行閱讀、本機與 Render 實測、"
        "並以 Admin 原始紀錄核對後才採用；若 AI 建議與實測不符，一律以實測為準並在報告註明差異（見 6.3 與表 6-1）。"
    ))
