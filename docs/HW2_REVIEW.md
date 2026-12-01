# 作業二｜RV-1 獨立審查紀錄

- 審查者：Lead（非各 WS 作者）＋（WS 完成後由另一 Builder 交叉審查）
- 審查標準：`docs/HW2_EVENT_CONTRACT.md`（凍結契約）、`docs/HW2_GAP_AUDIT.md`（地雷）、WORKPLAN 各 WS 的 DoD
- 狀態：進行中（隨 WS 完成逐項補）

## 審查表

| WS | 作者 | 驗收指令與結果 | Blocking | 非 Blocking（已接受） | 結論 |
|---|---|---|---|---|---|
| WS-2 前端追蹤 | ws2-tracker | `node --check static/js/tracker.js` exit 0；`manage.py test railway.tests_tracking.EventApiBeaconTests --keepdb` → 10 tests OK；beacon E2E（text/plain＋Origin）→ 200 入庫；Lead 瀏覽器實測 page_view／nav_click／search（keyword_length 2、無原文）／chart_change／`?track=0` 零請求 | 0 | 8 項（N1 form_validated 對回饋表單多記一筆、N2 visible_ms 以第一次 hidden 為結算點、N3 chip filter_change 用中文正規化 key、N4 data 2KB 無顯式檢查但結構上限約 100B、N5 search 同簽章去重、N6 debug records 無上限、N7 佇列遇 4xx 丟棄、N8 beacon 依賴 Origin 且加 Referrer-Policy 需重驗） | **PASS（RV-2）** |
| WS-3 回饋 UI | ws3-feedback | `node --check static/js/feedback.js` exit 0；RV-4 實測四情境（讚／倒讚真實 200、空白／超長前端擋下）、失敗保留輸入、Tab 順序、375px 與大字無溢出、無 JS 時保持 hidden | 0（RV-4） | ① `?track=0` 仍顯示回饋區（視為主動提交，契約 §8 只規範事件）② partial 重複載入 feedback.css（Lead 已修：移除 partial 的 link、base 統一載入）③ textarea focus-visible 已補（RV-4 N2）④ 同一頁重整可重複投票（產品取捨，列入報告限制）⑤ tracker 會多記一筆 form_validated（WS-2 已知） | **PASS（RV-4）** |
| WS-4 統計視覺化 | ws4-analytics | `manage.py test railway.tests_analytics --keepdb` → 32 tests OK（Lead＋RV-3 各重跑一次）；`GET /analytics/?phase=all` 200、5 canvas 齊、匿名無 staff 區；隱私：公開 HTML 不含任何 event_id／session_id 值；匿名 `?export=csv` → 403；KPI 與 ORM 獨立重算一致；Chart.js 4.4.1 本地載入、無 CDN | 0（RV-3） | N1 FIG-4 秒一位小數 <0.05 會變 0.0 且空資料判定誤判（已派修）／N2 圖表切換鈕多送 button_click（已派 WS-2 修）／N3 回饋 KPI 未註明不受 phase 影響（已派修）／N4 頁級空狀態條件／N5 sourceMappingURL（**已修**：Render build 曾因 `chart.umd.js.map` 缺失失敗，已移除檔尾 ref 並以 DEBUG=0 collectstatic 驗證）／N6 測試缺口（已補）／N7 FIG 編號與報告規劃不一致（WS-5 對齊） | **PASS（RV-3；N1 FIG-4 2 位小數＋n>0 判定、N3 KPI 註記已修，33 tests OK）** |
| WS-0 地基 | Lead | `manage.py check` exit 0；`makemigrations --check --dry-run` No changes；`scripts/ws0_gate.py` PASS（6 匿名頁 csrf_meta/page_meta/cookie 全有） | 無 | settings.py 新增 `HW2_USE_DEV_DB` 開關（D7 分支隔離，預設關閉，不影響 production） | **PASS** |
| WS-1 事件／回饋 API | ws1-api | `manage.py test railway.tests_tracking --keepdb` → **44 tests OK**（Lead 兩次重跑確認：修正前 42、修正後 44） | 無（原 1 項已修正：`/api/feedback/` CSRF 失敗改回 JSON `csrf_failed`，保護強度不變並補 3 個測試） | ① beacon 白名單含 `nav_click`（WS-2 離頁導覽需要，裁決保留）② `_origin_allowed` 依契約接受 `ALLOWED_HOSTS` 的 `.onrender.com` 萬用字元（僅事件寫入、無資料外洩）③ `method_not_allowed` 為契約建議值外的自訂碼 | **PASS** |

## 交叉審查檔案

- RV-2（WS-2 tracker）：`docs/reviews/RV-2_ws2_tracker.md`
- RV-3（WS-4 analytics）：`docs/reviews/RV-3_ws4_analytics.md`
- RV-4（WS-3 feedback）：`docs/reviews/RV-4_ws3_feedback.md`

## 契約符合度檢查（WS-1 逐節）

| 契約節 | 要求 | 實作 | 結果 |
|---|---|---|---|
| §1 | 6 必填＋4 選填欄位名稱 | 完全一致，無自創欄位 | ✅ |
| §2 | 9 種 event_type 白名單 | 取 `UIEvent.EVENT_TYPE_CHOICES` | ✅ |
| §3 | page_id 白名單 13＋unknown | 取 `context_processors.PAGE_ID_MAP`（與前台 meta 同源）＋unknown | ✅ |
| §5.2–5.4 | 一般 fetch 驗 CSRF；beacon `csrf_exempt`＋驗 Origin＋縮小事件白名單 | `_check_csrf()`＋`_is_beacon()`＋`_origin_allowed()` | ✅ |
| §6 | 200/400/403/405、`{success,message,code}`、`event_id` 重送回 200 duplicated=true | 全部實作；`transaction.atomic`＋`IntegrityError` 收斂競態；兩端點 CSRF 失敗皆 JSON | ✅ |
| §1 | `occurred_at` 必帶時區、DB 存 UTC | `parse_datetime`＋tzinfo 檢查＋`astimezone(utc)` | ✅ |
| §2 | `data` ≤ 2 KB | `json.dumps(ensure_ascii=False)` utf-8 位元組計 | ✅ |
| §7 | 不存個資、搜尋原文 | 只驗證欄位，不寫 log | ✅ |