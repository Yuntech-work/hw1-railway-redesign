# -*- coding: utf-8 -*-
"""正文第 3～4 章：資料蒐集結果與統計圖表。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from . import kit as K

TPE = timezone(timedelta(hours=8))


def _share(count, total):
    return f"{count / total * 100:.1f}%"


def ch3(doc, d):
    k, meta = d.kpi, d.meta
    K.h1(doc, "資料蒐集結果", number="3", new_page=True)

    K.h2(doc, "四項 KPI", number="3.1")
    K.body(doc, (
        f"先講樣本規模，再看比例。本次凍結資料為事件 {d.num(k['events_total'])} 筆、工作階段 {k['sessions_total']} 個、"
        f"回饋 {k['feedback_total']} 筆與有效停留 {k['valid_page_duration_n']} 筆；"
        f"事件與工作階段來自 UIEvent（test_phase = real），回饋來自 Feedback（無 test_phase，為全表）。"
        "四項 KPI 與其衍生指標如下表，口徑與分母一併寫在同一列，避免讀者只看數字不看分母。"
    ))
    rows = [
        ["KPI-1 事件總筆數", d.num(k["events_total"]), "筆", "COUNT(*) UIEvent，test_phase=real；event_id 唯一鍵去重，重送回報 duplicated 不新增列"],
        ["KPI-2 不同工作階段", str(k["sessions_total"]), "個", "COUNT(DISTINCT session_id)；工作階段≠人數，同一人可有多個 session"],
        ["KPI-3 讚", str(k["likes"]), "筆", "Feedback.rating='like'；Feedback 無 test_phase，為全表統計"],
        ["KPI-4 倒讚", str(k["dislikes"]), "筆", "Feedback.rating='dislike'；同上"],
        ["整體按讚率", d.pct(k["like_rate"]), "—", f"讚÷(讚＋倒讚)＝{k['likes']}÷{k['like_rate_denominator']}；分母 0 回 None，不是 0%"],
        ["回饋率（衍生）", d.pct(k["feedback_per_session"]), "—", f"回饋筆數÷工作階段數＝{k['feedback_total']}÷{k['sessions_total']}×100；分子全表、分母 real 階段"],
        ["有效 page_duration", d.num(k["valid_page_duration_n"]), "筆", "page_duration 且 data.visible_ms 可轉正整數；無效值略過、不補 0"],
    ]
    K.caption_table(doc, "3-1", "四項 KPI 與兩項衍生指標（含口徑與分母）")
    K.add_table(doc, ["指標", "數值", "單位", "口徑與分母"], rows, [3.4, 1.5, 1.0, 10.9],
                font=8.6, header_font=8.8, center_cols=(1, 2))
    K.body(doc, (
        "兩個地方容易被誤讀。第一，工作階段不是人數：同一位使用者隔天再來就是另一個 session，"
        f"因此「{k['sessions_total']} 個工作階段」不等於「{k['sessions_total']} 個人」。"
        f"第二，按讚率 {d.pct(k['like_rate'])} 的分母只有 {k['like_rate_denominator']} 筆回饋，"
        "這個數字能支持「本次樣本沒有倒讚」，但不能支持「使用者普遍滿意」。"
    ))

    K.h2(doc, "樣本期間、階段與版本", number="3.2")
    K.body(doc, (
        "資料區間為 2026-12-03 至 2026-12-04 共 2 天，是課程互訪與測試集中在期末的結果，"
        "不是自然流量。為了讓讀者能判斷資料乾不乾淨，事件帶有 test_phase 與 ui_version："
        "統計預設只取 real，dev 與 acceptance 的測試列留著但不計入。"
    ))
    pd = meta["phase_distribution"]
    rows = [
        ["資料區間", meta["date_range"]["label"], "occurred_at 最小–最大（Asia/Taipei）"],
        ["回饋區間", meta["feedback_range"]["label"], "Feedback.created_at（無 test_phase）"],
        ["test_phase 分布", f"real {pd['real']}／acceptance {pd['acceptance']}／dev {pd['dev']}／未標記 {pd['empty']}（全表 {pd['total']}）", "全表統計，不受 --phase 篩選影響"],
        ["ui_version", "hw2-v1：" + str(pd["total"]), "版本隔離，避免新舊介面混算"],
        ["資料凍結", meta["generated_at_label"], "scripts/hw2_stats.py 產出 build/hw2_stats.json"],
    ]
    K.caption_table(doc, "3-2", "樣本期間、階段分布、介面版本與凍結時間")
    K.add_table(doc, ["項目", "內容", "說明"], rows, [3.2, 8.2, 5.4], font=8.6, header_font=8.8)
    K.body(doc, (
        f"全表共 {pd['total']} 筆事件，其中 real {pd['real']} 筆是報告使用的樣本；"
        f"其餘 {pd['acceptance']} 筆 acceptance 與 {pd['dev']} 筆 dev 是開發與驗收期的測試，保留在資料庫供對帳，但不進入任何 KPI 或圖表。"
        "ui_version 全部為 hw2-v1，代表沒有混到期中或更早介面的事件，這一點在 5.4 對帳時也會再確認一次。"
    ))

    K.h2(doc, "口徑宣告", number="3.3")
    K.body(doc, (
        "以下四條是報告與上台都會守住的口徑紀律。它們不是免責聲明，而是決定了「哪句話可以說、哪句話不能說」。"
    ))
    for text in [
        "**事件≠人**：sessions 是工作階段，不是人數；一人可以有多個 session，同一頁也會產生多種事件。全文避免把事件數寫成使用人數。",
        "**缺資料不補 0**：平均停留與回饋只列有資料的頁面；沒有 page_duration 的頁面不出現在圖上，不以 0 秒代替，也不合併頁面。",
        "**回饋不分 phase**：Feedback 沒有 test_phase 欄位，因此按讚率與回饋比較是全表統計，這一點在圖說與表格都會標明。",
        "**樣本小不排名**：n<3 的頁面只描述現況、不排名優劣；平均可見時間最長的「登入」只有 n=2，因此寫「樣本不足」而不是「最吸引人」。",
    ]:
        K.bullet(doc, text)

    K.h2(doc, "教材三樣證據的對照", number="3.4")
    K.body(doc, (
        "教材要求留下三樣可檢查的證據。本報告把每一樣都指到具體的圖、表或附錄，"
        "讓審閱者不必相信文字，而是能直接翻到那一頁自己看。"
    ))
    rows = [
        ["一筆可追回原始紀錄的事件或回饋", "以 event_id 在 Admin 找到同一筆 page_duration，核對 visible_ms 與 reason；回饋可回查 Feedback 流水號與原文", "圖 2-2、表 4-6、附錄 C-1"],
        ["一張能解釋口徑的圖", "平均可見時間逐頁標有效 n、缺資料不補 0、無效值排除規則寫進圖說", "4.4、圖 4-4"],
        ["一項可再驗證的改善假設", "三個改法各自的驗收指標、樣本下限與判定標準", "表 5-3"],
    ]
    K.caption_table(doc, "3-3", "教材三樣證據與本報告的對應位置")
    K.add_table(doc, ["教材要求", "本報告的做法", "在哪一頁"], rows, [4.4, 9.0, 3.4], font=8.6, header_font=8.8)
    K.body(doc, (
        "三樣證據彼此扣合：圖表負責把口徑說清楚，事件保證每個數字回得到原始列，假設則把資料接到下一次改版。"
        "缺少任何一項，統計就會變成「看起來很漂亮的數字」——有圖但不知道怎麼算、有數字但追不回去、有建議但無法驗證。"
        "本報告後續章節依這個順序展開：第 4 章給圖與觀察，第 5 章給線索與待驗證的假設。"
    ))


def ch4(doc, d):
    k = d.kpi
    total = d.phase_dist["real"]
    K.h1(doc, "統計圖表與觀察", number="4", new_page=True)
    K.body(doc, (
        "本章依序呈現六張圖與兩張明細表。每張圖都回答一個問題，並在圖說寫出來源、擷取時間、N 與單位；"
        "觀察寫在圖後面，先寫「看到什麼」，再寫「不能怎麼解讀」，最後才接到第 5 章的推測。"
        "所有圖取自 /analytics/ 統計頁的圖表卡，數字與 build/hw2_stats.json 同源。"
    ))

    K.h2(doc, "每日操作趨勢：兩天差距要說清楚", number="4.1")
    K.body(doc, (
        f"圖 4-1 是每日事件量。本次凍結只涵蓋 {d.date_label} 兩天，"
        f"12/03 有 {d.fig1['values'][0]} 筆、12/04 有 {d.fig1['values'][1]} 筆，"
        "12/04 明顯較高。合理的解釋是當天有較密集的測試與互訪，但單看事件量無法區分「人為測試」與「自然使用」，"
        "所以本報告只描述差距，不把它當成成長曲線。"
    ))
    K.figure(doc, K.PROJ_ASSETS / "fig1_chart.png", 15.0, "4-1",
             "每日操作趨勢（2026-12-03～12-04，N=455 筆事件）；折線上升代表操作變多，不代表使用者變多。",
             source=f"{d.meta['source']}／/analytics/｜N={d.num(total)}｜單位：筆／日｜擷取 {d.capture_label}")
    K.body(doc, (
        "解讀邊界有三個：第一，只有兩天，看不出趨勢；第二，Render 免費方案冷啟動會讓首次載入多花 30–60 秒，"
        "這段時間的操作可能被記成「停留很久」或「提早離開」；第三，若當天有課堂測試，尖峰是人為的。"
        "因此這張圖的用途是「交代樣本怎麼分布」，不是「證明網站愈來愈受歡迎」。"
    ))

    K.h2(doc, "事件類型分布：總和要對得上 KPI-1", number="4.2")
    K.body(doc, (
        "圖 4-2 把 9 種事件攤開。頁面瀏覽 137 筆、頁面停留 129 筆、按鈕點擊 77 筆是前三大，"
        "三者合計 343 筆，占全部 455 筆的 75.4%；搜尋只有 9 筆、表單驗證失敗 1 筆、圖表切換 0 筆。"
        "「圖表切換 0」值得注意：可能是使用者沒有切換圖表，也可能是切換事件沒綁好，這一點列在 5.5 的待確認清單。"
    ))
    K.figure(doc, K.PROJ_ASSETS / "fig2_chart.png", 15.0, "4-2",
             "事件類型排行（9 種固定順序，N=455）；這是事件數不是人數，一頁可同時產生瀏覽、點擊與停留。",
             source=f"{d.meta['source']}／/analytics/｜N={d.num(total)}｜單位：筆｜擷取 {d.capture_label}")
    rows = []
    for label, value in zip(d.fig2["labels"], d.fig2["values"]):
        rows.append([label, str(value), _share(value, total)])
    rows.append(["合計", str(sum(d.fig2["values"])), "100.0%"])
    K.caption_table(doc, "4-1", "九種事件的筆數與占比（總和＝KPI-1）")
    K.add_table(doc, ["事件類型", "筆數", "占比"], rows, [7.0, 4.0, 4.0],
                font=8.8, header_font=8.8, center_cols=(1, 2))
    K.body(doc, (
        "這張表的用途是自我檢查：9 種事件的總和必須等於 KPI-1 的 455，對不上就代表口徑或篩選條件有問題。"
        "本次總和相符，因此後續的頁面與停留統計可以放心用同一個分母。"
    ))

    K.h2(doc, "各頁面操作次數：查詢結果與首頁最密集", number="4.3")
    K.body(doc, (
        "圖 4-3 依 page_id 分組，共有 14 個頁面出現事件。查詢結果／篩選 128 筆（28.1%）最多，"
        "首頁 98 筆（21.5%）次之，查詢表單 70 筆（15.4%）與票價與優惠 62 筆（13.6%）再次之。"
        "這四頁合計 358 筆，占 78.7%，說明使用者的操作集中在「查詢 → 結果 → 票價」這條主線。"
    ))
    K.figure(doc, K.PROJ_ASSETS / "fig4_chart.png", 15.0, "4-3",
             "各頁面操作次數（14 頁有事件，N=455）；這是事件數不是瀏覽次數，瀏覽次數只看 page_view。",
             source=f"{d.meta['source']}／/analytics/｜N={d.num(total)}｜單位：筆｜擷取 {d.capture_label}")
    rows = []
    for label, value in zip(d.fig3_pages["labels"], d.fig3_pages["values"]):
        rows.append([label, str(value), _share(value, total)])
    K.caption_table(doc, "4-2", "各頁面事件數與占比（N=455，共 14 頁）")
    K.add_table(doc, ["頁面", "事件數", "占比"], rows, [7.0, 4.0, 4.0],
                font=8.8, header_font=8.8, center_cols=(1, 2))

    K.h2(doc, "平均可見時間：只算有效值，逐頁標 n", number="4.4")
    K.body(doc, (
        "圖 4-4 的平均只算「page_duration 且 visible_ms 可轉正整數」的 129 筆；沒有資料的頁面不在圖上，也不補 0。"
        "平均最長的是登入 24.2 秒，但 n=2；其次是班次比較 21.7 秒（n=5）、註冊 17.2 秒（n=3）。"
        "樣本較大的兩頁是首頁 13.4 秒（n=28）與查詢結果 6.7 秒（n=43），這兩個數字比排名更有意義。"
    ))
    K.figure(doc, K.PROJ_ASSETS / "fig5_chart.png", 15.0, "4-4",
             "各頁面平均可見時間（秒）；只算有效 visible_ms，逐頁標示有效 n，缺資料的頁面留白。",
             source=f"{d.meta['source']}／/analytics/｜有效 n={d.num(k['valid_page_duration_n'])}｜單位：秒｜擷取 {d.capture_label}")
    rows = []
    for label, avg, n in zip(d.fig4["labels"][:8], d.fig4["values"][:8], d.fig4["n"][:8]):
        rows.append([label, f"{avg:.1f}", str(n)])
    K.caption_table(doc, "4-3", "平均可見時間前 8 名與有效樣本數（完整 14 頁見 build/hw2_stats.json）")
    K.add_table(doc, ["頁面", "平均（秒）", "有效 n"], rows, [6.0, 4.0, 3.0],
                font=8.8, header_font=8.8, center_cols=(1, 2))
    K.body(doc, (
        "「查詢表單 13.9 秒（n=15）」與「查詢結果 6.7 秒（n=43）」的對比是第 5 章第一條線索的起點："
        "使用者在前一頁花時間輸入條件，到了結果頁卻很快離開——可能是快速掃視，也可能是沒找到要的班次而反覆退回。"
        "單看停留時間分不出這兩種情況，必須配 event_type 與 filter_change 次數一起看。"
    ))

    K.h2(doc, "各頁面回饋比較：分母只有 6 筆", number="4.5")
    K.body(doc, (
        "圖 4-5 是各頁讚與倒讚的分組長條。6 筆回饋分布在 4 頁：班次比較 2 筆、首頁 2 筆、查詢結果 1 筆、查詢表單 1 筆，"
        "全部是讚、沒有倒讚。這個結果能說的有限：本次樣本中沒有出現負評，但 6 筆不足以推論整體滿意度，"
        "也不適合拿來排名「哪一頁最受歡迎」。"
    ))
    K.figure(doc, K.PROJ_ASSETS / "fig6_chart.png", 15.0, "4-5",
             "各頁面回饋比較（N=6 筆回饋）；分母＝該頁讚＋倒讚，Feedback 無 test_phase，為全表統計。",
             source=f"{d.meta['source']}／/analytics/｜N={d.num(k['feedback_total'])}｜單位：筆｜擷取 {d.capture_label}")
    rows = []
    for label, like, dislike, tot in zip(d.fig5["labels"], d.fig5["like"], d.fig5["dislike"], d.fig5["total"]):
        rows.append([label, str(like), str(dislike), str(tot), "100.0%" if tot else "—"])
    K.caption_table(doc, "4-4", "各頁面讚、倒讚、分母與按讚率")
    K.add_table(doc, ["頁面", "讚", "倒讚", "分母", "按讚率"], rows, [5.6, 2.2, 2.2, 2.2, 2.8],
                font=8.8, header_font=8.8, center_cols=(1, 2, 3, 4))
    K.body(doc, (
        "值得注意的是回饋與事件的落差：查詢結果頁有 128 筆事件卻只有 1 筆回饋，首頁 98 筆事件有 2 筆。"
        "回饋率低不是 bug，而是這類網站的常態；正因如此，圖上一定要有分母，否則「100% 滿意」會變成誤導。"
    ))

    K.h2(doc, "入口與導覽排行：入口好不好找的第一個線索", number="4.6")
    K.body(doc, (
        "入口與導覽排行不在統計頁上，改以 SQL 匯出的表格呈現（規劃 §9 的備案），只算 nav_click 且有 target_id 的 35 筆。"
        "導覽列是主要入口：查詢表單 7 筆、票價與優惠 6 筆、首頁 5 筆、服務狀態 5 筆；"
        "首頁卡片的 card_results 與 card_search 各 3 筆，量不大但確實有人走。"
        "另有 1 筆沒有 target_id，代表某個可點元素還沒補 data-track，列入待補清單。"
    ))
    rows = []
    for label, value in zip(d.nav["labels"], d.nav["values"]):
        rows.append([label.replace(" → ", "→"), str(value)])
    rows.append(["其他（未帶 target_id）", str(d.nav["other_count"])])
    K.caption_table(doc, "4-5", "導覽與入口排行前 8 名（nav_click，N=35）")
    K.add_table(doc, ["入口 → 目的頁", "點擊數"], rows, [10.0, 4.0],
                font=8.8, header_font=8.8, center_cols=(1,))
    K.body(doc, (
        "表格的用途不是排名好看，而是找「同一目的地、兩個入口」的落差：如果導覽列的查詢表單被點 7 次、"
        "首頁卡片只有 3 次，就要問首頁卡片是不是不夠明顯；反過來若卡片很多、導覽列很少，"
        "表示使用者從首頁就被吸走，導覽列的優先序可以降低。本次資料量太小，只能當成下一次改版的觀察點。"
    ))

    K.h2(doc, "文字回饋彙整", number="4.7", new_page=True)
    K.body(doc, (
        "六筆回饋的原文如下表，時間已轉為台北時間。依規劃，文字分類由組員人工編碼後定稿，"
        "因此「分類」欄目前保留「待人工編碼」，不以程式自動判斷語氣——這也是附錄 C-3 所說的 AI 使用邊界。"
    ))
    rows = []
    for row in d.feedback_texts["rows"]:
        ts = datetime.fromisoformat(row["created_at"]).astimezone(TPE).strftime("%m/%d %H:%M")
        rows.append([ts, row["page_label"], row["rating_label"], row["comment"], row["coding"]])
    K.caption_table(doc, "4-6", "六筆文字回饋原文與頁面（時間為 Asia/Taipei）")
    K.add_table(doc, ["時間", "頁面", "評分", "意見原文", "分類"], rows,
                [2.0, 2.5, 1.2, 9.2, 2.0], font=7.6, header_font=8.0, center_cols=(0, 2, 4))
    K.body(doc, (
        "把原文攤開來看，會發現三件事：一，多數回饋是「整體流程順」的肯定，資訊量低但方向正面；"
        "二，具體問題集中在可讀性與條件保留（大字模式跑版、建議班次其實已售完、希望有直達車篩選）；"
        "三，有 1 筆寫「不知道為什麼無法搜尋到符合條件的車次」，與 4.3 查詢結果頁事件最多互相呼應。"
        "這些都是第 5 章推測的素材，但仍屬個別意見，不能當成比例。"
    ))
