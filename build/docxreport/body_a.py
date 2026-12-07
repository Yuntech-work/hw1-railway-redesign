# -*- coding: utf-8 -*-
"""正文第 1～3 章：背景、系統設計、資料蒐集結果。"""
from __future__ import annotations

from pathlib import Path

from . import kit as K


def ch1(doc, d):
    meta, k = d.meta, d.kpi
    K.h1(doc, "研究背景與報告範圍", number="1", new_page=True)

    K.h2(doc, "課程要求與本報告的定位", number="1.1")
    K.body(doc, (
        "作業二接續期中的重新設計成果，要求各組在自家網站上真的「埋」觀測：記錄使用者在頁面上做了什麼、"
        "收集滿意度回饋、把資料寫進資料庫，再用統計圖表回答「使用者怎麼用這個網站」。"
        "Week 13 教材以 77 頁說明事件偵測與視覺化的做法，並要求留下三樣可檢查的證據："
        "一筆能追回原始紀錄的事件或回饋、一張能解釋統計口徑的圖、一項可以再驗證的改善假設。"
        "評分分為功能 25 分（偵測 10、回饋 5、資料庫 10）、互訪 15 分、統計 20 分（整理 5、視覺 10、分析 5）、"
        "範例站 10 分與簡報 30 分（內容 10、版面 5、上台 15）。"
    ))
    K.body(doc, (
        "本報告是這份作業的書面版本：內容與 33 頁文件版簡報一致，並補上簡報受限於版面而只能點到的說明；"
        "上台用的 28 頁投影版另存，重點在一頁一主張與口語節奏。三個版本共用同一份凍結數字"
        f"（build/hw2_stats.json，擷取 {d.capture_label}），任何一份重跑都必須三份一起更新，避免數字各說各話。"
    ))

    rows = [
        ["本報告（書面版）", "系統設計、資料結果、六張圖表、交叉解讀、改善與驗證、附錄佐證", "統計－整理 5／分析 5"],
        ["文件版簡報（33 頁）", "與本報告同批數字；不克上台時的書面審閱版本", "簡報－內容 10"],
        ["投影版簡報（28 頁）", "一頁一主張、字級放大、講者備註；Week 14 上台與問答翻頁", "簡報－版面 5／上台 15"],
        ["統計頁 /analytics/", "四項 KPI 與六個圖表區塊，與報告共用同一支查詢程式", "統計－視覺 10"],
        ["事件與回饋功能", "9 種事件、回饋 API、Neon 落地、Admin 唯讀", "功能－偵測 10／回饋 5／DB 10"],
        ["附錄 A、B", "18 組互訪 44 張截圖；課堂範例站 4 筆操作、8 張截圖", "互訪 15／範例 10"],
    ]
    K.caption_table(doc, "1-1", "作業二交付物與評分項對照")
    K.add_table(doc, ["交付物", "內容", "對應評分"], rows, [3.6, 9.6, 3.9], font=9, header_font=9)

    K.h2(doc, "網站定位與目標使用者", number="1.2")
    K.body(doc, (
        "本組題目為「臺鐵乘車資訊服務重新設計」。臺鐵官方網站的問題不在資訊不足，而在資訊分散："
        "時刻查詢、票價、訂票、取票分屬不同入口與不同視覺語言，使用者常要來回切換才能完成一次訂票。"
        "重新設計的目標因此不是「做得更漂亮」，而是把查詢、比較、訂票、取票收斂成一條可預期的單一路徑，"
        "並在每個關鍵步驟保留上下文（例如從結果頁進入訂票後，返回時條件不應被清空）。"
    ))
    K.body(doc, (
        "目標使用者設定為四類：每日通勤、需要快速比較班次的上班族；一年數次返鄉、對票種與優惠不熟的旅客；"
        "第一次訂票、需要引導的學生；以及需要大字模式與清楚對比的長輩。期中已完成六個主要功能："
        "時刻查詢、班次比較、票價與優惠、訂票流程（選車廂、選票種、乘客資料、完成）、取票與電子票、服務狀態，"
        "並以 Django 5.2、Neon PostgreSQL 18 與 Render 部署上線；作業二並未重做這些頁面，而是在其上加入觀測層。"
    ))
    K.figure(doc, K.ASSETS / "impl" / "01-home-guest.png", 15.2, "1-1",
             "重新設計後的首頁（未登入）：單一查詢卡、六個主要功能入口與服務狀態摘要，已去識別。",
             source="assets/impl/01-home-guest.png（期中成果，已去識別）")

    K.h2(doc, "從期中到作業二：只加觀測，不動版面", number="1.3")
    K.body(doc, (
        "作業二的工程原則是「加觀測、不改版面」。前端只在共用版型加掛一支追蹤腳本與回饋元件，"
        "既有頁面的 markup 只補 data-track 屬性；後端新增事件接收端點、回饋 API 與統計頁，"
        "不動原有的查詢與訂票邏輯。這樣做的好處是：期中已驗收的流程不會因為加追蹤而回歸，"
        "而且事件與畫面對得上——使用者看到的按鈕，就是事件裡的 target_id。"
    ))
    K.body(doc, (
        "為了避免測試資料污染統計，事件帶有兩個標記：ui_version 區分介面版本（本次全數為 hw2-v1），"
        "test_phase 區分開發（dev）、驗收（acceptance）與真實（real）階段，統計預設只取 real。"
        "另外提供 ?track=0 完全停用追蹤、?track=debug 僅在 DEBUG 或 staff 身分下輸出即時事件，"
        "讓展示與除錯不會反過來製造假資料。"
    ))

    K.h2(doc, "資料來源與可追溯性", number="1.4")
    K.body(doc, (
        f"本報告的每一個數字只有一條產生路徑：scripts/hw2_stats.py 以 Django ORM 直接查詢 Neon production，"
        f"輸出 build/hw2_stats.json（本次於 {d.capture_label} 產生並凍結）；"
        f"報告與簡報只讀這個檔，不在排版時重算。統計頁 /analytics/ 由同一支 railway/analytics.py 產生，"
        f"因此「報告上的圖」與「網站上的圖」同源；若兩者不一致，就是其中一邊讀到了不同階段的資料。"
    ))
    K.body(doc, (
        "第二層追溯是 Django Admin：每一筆事件都有 event_id 唯一鍵、session_id、seq 與 occurred_at，"
        "可以用 Admin 依 test_phase、event_type、page_id 篩選後人工數回，核對圖上的數字。"
        "報告至少抽查三張圖做同條件數回（見 5.4），SQL 與口徑集中寫在附錄 C，"
        "讓沒有參與開發的人也能自己重跑一次。"
    ))
    K.callout(doc, "口徑先講清楚", [
        f"資料區間：{d.date_label}；階段：{d.phase_label}（test_phase = real）；版本：hw2-v1。",
        f"事件 {d.num(k['events_total'])} 筆、工作階段 {k['sessions_total']} 個（工作階段≠人數）、回饋 {k['feedback_total']} 筆、有效停留 {k['valid_page_duration_n']} 筆。",
        "四項 KPI 與六張圖表都以此為分母；缺資料的頁面留白，不以 0 代替。",
    ])


def ch2(doc, d):
    k = d.kpi
    K.h1(doc, "系統設計：觀測功能的實作", number="2", new_page=True)

    K.h2(doc, "觀測架構總覽", number="2.1")
    K.body(doc, (
        "整個系統可以拆成五步：使用者瀏覽網站、查詢與訂票、按讚或留言；系統把瀏覽、點擊、停留與回饋寫入雲端資料庫，"
        "再從同一份資料產生統計頁與報告。前三步是使用者的動作，後兩步是系統自動處理，"
        "這個分界很重要：報告只解讀「系統記到什麼」，不假設使用者「心裡想什麼」。"
    ))
    K.figure(doc, K.ASSETS / "hw2" / "arch1-system-flow.png", 15.6, "2-1",
             "觀測架構：使用者端三步（瀏覽、查詢訂票、按讚留言）與系統端兩步（寫入資料庫、統計與報告），全程匿名。",
             source="assets/hw2/arch1-system-flow.png（自製 draw.io，2026-12-04）")
    K.body(doc, (
        "前端使用一支獨立腳本，事件以 navigator.sendBeacon 送出，瀏覽器不支援時退回 fetch 加 keepalive，"
        "確保使用者關閉分頁時最後一筆停留事件仍能離開瀏覽器。每個事件攜帶 uuid4 產生的 event_id，"
        "後端以唯一鍵去重：同一筆重送會回報 duplicated，不會產生第二列，這是「數字不會被自己刷高」的第一道防線。"
    ))
    K.body(doc, (
        "後端端點檢查六個必填欄位、event_type 必須在 9 種之內、page_id 必須落在白名單、data 不得超過 2 KB，"
        "任一條件不符回 400 並記錄原因。寫入後由 Django Admin 提供唯讀檢視；統計頁 /analytics/ 只開放 staff，"
        "公開區不顯示任何一筆原始事件或回饋原文。"
    ))

    K.h2(doc, "事件模型：9 種事件、6 個必填欄位、13 頁白名單", number="2.2")
    K.body(doc, (
        "事件契約凍結為 v1（docs/HW2_EVENT_CONTRACT.md），分三族：瀏覽導覽（page_view、nav_click、button_click）、"
        "查詢篩選（search、filter_change、chart_change）、表單與停留（page_duration、form_invalid、form_validated）。"
        "與教材示範站的差別在於 page_id：教材用 home／publications／projects，本組換成臺鐵流程的 13 個頁面。"
    ))
    rows = [
        ["瀏覽導覽", "頁面瀏覽", "頁面載入或跨頁載入時，記目的頁", "{}"],
        ["瀏覽導覽", "導覽點擊", "點導覽列連結或首頁卡片進入其他頁", "{}（target_id 區分入口）"],
        ["瀏覽導覽", "按鈕點擊", "主要動作按鈕：送出、匯出、切換大字等", "{}（target_id）"],
        ["查詢篩選", "搜尋", "停止輸入 500 ms 後送一次（中文組字完成才算）", "keyword_length、result_count（不存原文）"],
        ["查詢篩選", "篩選變更", "篩選 select 變更並完成畫面更新後", "selected_<field>、result_count"],
        ["查詢篩選", "圖表切換", "圖表型態切換後（含 /analytics/ 公開區）", "selected_chart"],
        ["表單與停留", "頁面停留", "頁面隱藏、pagehide 或停止追蹤時結算", "visible_ms、reason"],
        ["表單與停留", "表單驗證失敗", "表單原生驗證失敗（捕獲階段 invalid）", "field、reason"],
        ["表單與停留", "表單驗證通過", "前端驗證通過（此時才真的送出）", "{}"],
    ]
    K.caption_table(doc, "2-1", "九種事件、送出時機與 data 欄位")
    K.add_table(doc, ["族群", "事件", "何時送出", "data 欄位（不存個資）"], rows,
                [2.5, 2.9, 6.1, 5.4], font=8.6, header_font=8.8, center_cols=())
    K.body(doc, "六個必填欄位缺一即回 400，另有三個選填欄位與一個自由欄位：", indent=True)
    for text in [
        "**必填**：event_id（uuid4，唯一）、session_id（工作階段）、seq（同 session 遞增）、event_type（9 取 1）、page_id（白名單）、occurred_at（含時區）。",
        "**選填**：target_id（入口或元素識別）、ui_version（本次全為 hw2-v1）、test_phase（dev／acceptance／real）。",
        "**data**：依事件型別帶對應鍵值，上限 2 KB；search 只記 keyword_length 與 result_count，不存搜尋原文。",
        "**page_id 白名單 13 頁**：首頁、查詢、查詢結果、班次比較、票價、選車廂、選票種、乘客資料、訂票完成、服務狀態、我的訂單、會員資料、登入／註冊；未列頁面回 other。",
    ]:
        K.bullet(doc, text)
    K.body(doc, (
        "之所以堅持白名單而不是自由字串，是為了讓統計不必再清洗：group by page_id 就能直接對應中文頁名，"
        "也不會因為前端拼錯字而多出「未識別頁面」。唯一的例外是 /analytics/ 本身，以 analytics 記錄，"
        "避免統計頁的瀏覽被算進被統計的頁面。"
    ))

    K.h2(doc, "停留時間怎麼量：分段累計到有效 n", number="2.3")
    K.body(doc, (
        "停留時間是最容易被誤讀的指標。本組不用「載入到卸載」的牆上時鐘，而是以 performance.now() 分段累計："
        "頁面可見時起算，切到背景（visibilitychange → hidden）暫停，回到前景續計，"
        "在 pagehide、hidden 或停止追蹤時結算，送出 page_duration 與 visible_ms（整數毫秒）。"
        "這樣切到別的視窗看資料再回來，停留時間不會被虛胖。"
    ))
    for i, text in enumerate([
        "**起算**：頁面載入完成且為可見狀態時，記下 performance.now() 的起點。",
        "**分段累計**：visibilitychange 時，hidden 暫停碼錶、visible 繼續累加，允許多次切換。",
        "**結算送出**：pagehide、hidden 或停止追蹤（?track=0、登出）時結算一筆 page_duration。",
        "**附帶 data**：visible_ms（整數毫秒）與 reason（pagehide／hidden／stop），供判斷是否為離頁漏收。",
        "**有效性檢查**：visible_ms 需可轉正整數才納入平均；0、負數、缺欄位、布林一律視為無效、略過不補。",
    ], 1):
        K.numbered(doc, i, text)
    K.figure(doc, K.ASSETS / "hw2" / "admin-page-duration.png", 14.4, "2-2",
             "Django Admin 的事件清單：以事件類型「頁面停留」篩選（43 筆），點進單筆可核對 visible_ms 與 reason。",
             source=f"{d.meta['source']}｜Admin｜擷取 {d.capture_label}")
    K.body(doc, (
        "追回一筆的方式是：用 event_id 在 Admin 或 Neon 找到同一筆 page_duration，核對 visible_ms 與 reason 是否合理，"
        "再看同一 session 的前後 seq 是否連續。這個動作在 5.4 的對帳流程會再做一次，"
        "目的是證明「圖上的平均」真的由這些原始列算出來，而不是另一套公式。"
    ))

    K.h2(doc, "回饋功能：兩種訊號，同一套頁面座標", number="2.4")
    K.body(doc, (
        "事件回答「做了什麼」，回饋回答「感受如何」，兩者都綁 page_id，才能在 4.5 對照。"
        "回饋元件固定出現在每頁底部：讚／倒讚兩顆按鈕加一個可選的文字框（1–2000 字），"
        "可以只投票不留言；送出成功回傳 {success: true, id}，畫面顯示感謝與流水號，方便日後回查。"
    ))
    for text in [
        "**綁定 page_id**：與事件共用同一套白名單，因此「查詢結果頁被按了幾個讚」與「查詢結果頁有幾筆事件」可以直接並排。",
        "**失敗不清空**：驗證失敗或網路錯誤都保留已輸入內容，按鈕恢復可按、可直接重試，避免使用者打了一段話卻被吃掉。",
        "**無障礙**：鍵盤可操作、狀態以 aria-live 播報、大字模式與 390 px 手機寬度不破版。",
        "**Admin 唯讀**：後台只看不改；公開區不出現任何意見原文（契約 §7）。",
    ]:
        K.bullet(doc, text)
    K.figure_pair(doc, [
        (K.ASSETS / "hw2" / "feedback-form.png", "回饋表單"),
        (K.ASSETS / "hw2" / "feedback-success.png", "送出成功"),
    ], 8.3)
    K.caption_figure(doc, "2-3", "前台回饋元件：讚／倒讚、1–2000 字文字框，以及送出成功後的流水號",
                     source=f"assets/hw2/feedback-form.png、feedback-success.png｜{d.meta['source']}")
    K.body(doc, (
        "回饋的樣本一定比事件小：使用者願意投票的比例本來就低，因此 4.5 的圖一定附分母，"
        "且單頁 n<3 只描述、不比較。這也是為什麼報告不把「按讚率 100%」寫成「使用者很滿意」——"
        "分母只有 6 筆，能說的只是「本次樣本中沒有出現倒讚」。"
    ))

    K.h2(doc, "隱私邊界與資料最小化", number="2.5")
    K.body(doc, (
        "本組在設計事件時先決定「不記什麼」：不記搜尋原文（只記長度與結果筆數）、不記姓名、學號、Email、IP，"
        "也不碰訂票個資。session_id 是隨機產生的匿名識別，只用來把同一段操作串起來，無法回推個人。"
        "事件端點只接受白名單頁面與固定事件型別，自由欄位限制 2 KB，降低被塞入敏感內容的風險。"
    ))
    K.body(doc, (
        "控制權留給使用者與管理者：任何人可在網址加上 ?track=0 完全停用追蹤；除錯輸出的 ?track=debug 只在 DEBUG 或 staff 身分下有效；"
        "統計頁僅 staff 可讀；Admin 對事件與回饋都是唯讀。他組網站的網址依課程要求不寫入任何檔案，"
        "附錄 A 只保留組別與網站名稱，公開版截圖的網址列另行打碼。"
    ))

    K.h2(doc, "統計頁與資料落地", number="2.6")
    K.body(doc, (
        "/analytics/ 是本組的「儀表板」，也是報告圖表的來源。頁面上的每個區塊由後端以 json_script 傳入 labels 與 values，"
        "前端以 Chart.js 繪製，因此同一份資料可以切換圖表型態（折線／長條），這個切換本身也會產生 chart_change 事件。"
        "六個區塊與報告章節的對應如下表。"
    ))
    rows = [
        ["每日操作趨勢", "dailyEventsChart", "occurred_at 的台北日期（TruncDate）", "4.1"],
        ["事件類型排行", "eventTypeChart", "event_type，9 種固定順序", "4.2"],
        ["各頁面使用情況", "pageChart", "page_id 轉中文頁名", "4.3"],
        ["各頁面平均可見時間", "durationChart", "page_duration 且 visible_ms 可轉正整數，平均÷1000", "4.4"],
        ["各頁面回饋比較", "feedbackChart", "Feedback 的 page_id × rating（like／dislike）", "4.5"],
        ["入口與導覽排行（選配）", "—（SQL 表格）", "nav_click × target_id，前 8 名＋其他", "4.6"],
    ]
    K.caption_table(doc, "2-2", "統計頁區塊、canvas 變數與報告對應章節")
    K.add_table(doc, ["區塊", "canvas 變數", "分組口徑", "本報告"], rows,
                [4.4, 3.4, 7.3, 1.9], font=8.8, header_font=8.8, center_cols=(1, 3))
    K.body(doc, (
        "統計頁只讀 production、不做寫入，也不提供下載原始列；需要逐筆核對時走 Django Admin。"
        "這樣的權限切分讓「公開展示」與「原始資料」分開：訪客看得到趨勢，看不到任何一筆可識別的操作紀錄。"
    ))
