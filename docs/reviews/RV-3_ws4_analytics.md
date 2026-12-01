# RV-3 交叉審查：WS-4／/analytics/ 統計視覺化（非作者）

- 審查者：ws2-tracker（WS-2 Builder，**非 WS-4 作者**）｜審查日期：2026-12-01｜全程唯讀（未修改任何程式檔）
- 受審檔案：`railway/analytics.py`（554 行）、`railway/analytics_views.py`（152 行）、`templates/railway/analytics.html`（299 行）、`static/js/analytics.js`（416 行）、`railway/tests_analytics.py`（437 行）、`static/vendor/chart.umd.min.js`（205,399 bytes）
- 對照基準：`docs/HW2_EVENT_CONTRACT.md` v1.1 §2／§3／§7、`docs/HW2_REPORT_PLAN.md` §1（判讀紀律）與 §3（圖表清單／追溯三規則）、`docs/HW2_GAP_AUDIT.md` R11／R12
- 依 Lead 指示：本輪**不編輯** `docs/HW2_REVIEW.md`（由 Lead 彙整），結果只寫在本檔。實測截圖：`build/dev-shots/rv3-analytics-dev.png`、`build/dev-shots/rv3-analytics-empty.png`

## 1. 驗收指令與結果

| 指令／方法 | 實際輸出 |
|---|---|
| `.venv\\Scripts\\python.exe manage.py test railway.tests_analytics --keepdb` | **Ran 32 tests in 62.551s ／ OK**（exit 0；stderr 只有預期的 Forbidden／Method Not Allowed／Bad Request 紀錄） |
| Django test client（shell，唯讀 SELECT）`GET /analytics/?phase=all` | **200**；5 個 canvas id 齊全；`<meta name="page-id" content="analytics">`、`data-track-enabled="1"`；**無** staff 完整區、**無** export 連結；「工作階段 ≠ 人數」「缺資料不補 0」文案存在 |
| 同上：識別碼／原文洩漏抽查 | production 現有 62 筆事件的 **62 個 event_id、62 個 session_id 值皆未出現**在公開 HTML；當下 Feedback 0 筆，**無意見原文**；`json_script` 內容 keys＝`daily／durations／empty／eventTypes／feedback／pages／phase`，**無 session_id／event_id／sessions_total** |
| 同上：權限 | 匿名 `?export=csv` → **403**、`?export=xlsx` → **403**（權限先於格式判定）；staff 專屬行為（CSV BOM、JSON 匯出、未知格式 400、staff 區列表）由 32 測試覆蓋（見 §2 第 8 項） |
| 同上：數字對帳（ORM 獨立重算） | KPI 事件數＝`UIEvent.filter(test_phase=...).count()`；KPI 工作階段＝`values('session_id').distinct().count()`；FIG-1／FIG-2／FIG-3 的 N 總和＝KPI-1；FIG-4 以 `visible_ms>0` 獨立重算每頁平均與 n，**與 build_report() 完全一致**；phase 切換 real／dev／acceptance／all＝0／62／0／62（當下） |
| 瀏覽器實測（固定 tab、`ego_script`＋`page.evaluate`，避免與其他 agent 搶 tab） | Chart.js **4.4.1** 由 `/static/vendor/chart.umd.min.js` 載入（205,399 bytes；頁面 script 只有 app.js／tracker.js／feedback.js／vendor／analytics.js，**無外部 CDN**）；5 張圖實際建立：`dailyEventsChart:line`、`eventTypeChart:bar`、`pageChart:bar`、`durationChart:bar`、`feedbackChart:hidden`（無回饋資料時該卡自動收合）；FIG-1 切換鈕實點：`line → bar`、aria-pressed `false→true`；`/analytics/` 的 payload 實測送出 `button_click`＋`chart_change`（見 N2） |
| 靜態檢查 | `templates/` 只有 `analytics.html` 引用 vendor；`templates/base.html` 無 Chart；chart.umd.min.js 內只有授權／文件 URL（jsdelivr 說明、chartjs.org、color 套件 README），無執行時 CDN；檔案尾有 `//# sourceMappingURL=chart.umd.js.map` 但 **map 檔不存在**（見 N5） |

## 2. 逐項對照表（Lead 指定 8 項）

| # | 審查項 | 結果與證據 | 判定 |
|---|---|---|---|
| 1 | KPI 4 項口徑 | 事件總筆數＝`Count('id')`（analytics.py L174-182），卡片註「COUNT(*) UIEvent｜單位：筆」；工作階段＝`Count('session_id', distinct=True)`，卡片註「COUNT(DISTINCT session_id)｜工作階段 ≠ 人數」（analytics.py L177、template L111-115）；讚／倒讚＝Feedback rating 計數，**分母＝like＋dislike**（model 的 RATING_CHOICES 只有 like／dislike，故 total 等值）；按讚率另立第 5 張卡，`like÷feedback_total`、無回饋時顯示「—」不是 0%（analytics.py L185-200、template L126-130）。規則式摘要另附「3 讚／4 筆回饋，分母＝讚＋倒讚」與分母文字（analytics.py L444-462） | ✅ |
| 2 | FIG-1～FIG-5 分組維度／補 0 規則／FIG-4 有效值 | FIG-1：`TruncDate(occurred_at)`＋`Count('id')`，只列有資料日期、**不補 0**（analytics.py L213-237，圖說明示）；FIG-2：group by event_type，契約 9 種固定順序、**缺的補 0**，合計＝KPI-1（L244-255）；FIG-3（pageChart）：group by page_id、中文頁名、只列有資料頁面（不補 0，L262-273）；FIG-4：**只取 event_type=page_duration**，`parse_visible_ms()` 排除 bool／0／負數／非數字／缺 key，平均÷1000 取一位小數，**缺資料頁面不補 0**（L280-323，圖說模板 L193-197）；FIG-5：Feedback `page_id × rating` 分組，分母＝各頁 like＋dislike，只列有回饋頁面（L330-355）。**顯示精度問題見 N1** | ✅（N1） |
| 3 | 每張圖卡是否標來源／資料區間／N／單位／口徑；是否把事件數寫成人數 | 5 張卡的 `.chart-caption` 實測都含四要素＋口徑短句：FIG-1「來源：Neon production／本頁 /analytics/｜資料區間…｜N=74 筆事件｜單位：筆／日｜口徑：TruncDate…不補 0」、FIG-2「N=74 筆事件｜單位：筆｜口徑：…合計＝KPI-1」、FIG-3「N=74 筆事件／6 個頁面｜…是事件數不是瀏覽次數、更不是人數」、FIG-4「有效 n=31 筆（6 頁）｜單位：秒｜…缺資料的頁面不補 0」、FIG-5「N=0 筆回饋（0 頁）｜…回饋表沒有 test_phase，phase 篩選不套用」（template L148-152／163-167／178-182／193-197／208-212）。KPI 卡另有單位／口徑小字；全頁沒有把事件數寫成使用人數的句子，反而在 KPI-2、FIG-3、判讀提醒重複聲明 | ✅ |
| 4 | 公開唯讀區隱私；staff 區與匯出權限；CSV BOM；未知格式 400 | 公開頁（匿名）無意見原文、無 session_id／event_id **值**（隱私聲明文字提及欄位名不算外洩，實測 62 組值均未出現）；staff 區塊整段包在 `{% if is_staff_viewer %}`，`feedback_rows` 只在 staff 分支查詢（analytics_views.py L146-148），匿名 response 完全不含；匯出在 `if export:` 先驗 `request.user.is_staff`，匿名／一般會員 403、未知格式（staff）400（L122-130；測試 `test_staff_unknown_export_format_is_400`）；CSV 以 `\ufeff` 開頭、`text/csv; charset=utf-8`、`attachment`（L58-80；測試驗 BOM 與內容）；所有 response 皆 `Cache-Control: no-store`（L79／112／151） | ✅ |
| 5 | chart_change 落點（5 canvas id、FIG-1 切換鈕屬性、analytics.js 真的切換） | canvas id 精確為 `dailyEventsChart／eventTypeChart／pageChart／durationChart／feedbackChart`（template L145／160／175／190／205，analytics.js CANVAS_IDS L28）；FIG-1 兩顆鈕 `data-chart-switch="events_line"／"events_bar"`、`data-track="chart_analytics"`、初始 `aria-pressed` true／false（template L139-140）；analytics.js 點擊後同時更新同組 `aria-pressed`、切 `chart.config.type`、更新 canvas `aria-label`（analytics.js L181-215、L369-390），**瀏覽器實測 line→bar 成功**；`/analytics/` 已是 page_id=analytics 且 track_enabled=1，tracker 實測送出 `chart_change{selected_chart:"events_bar"}`、target_id=`chart_analytics`（符合契約 §4 的 `chart_<page_id>`）。**同一次點擊另送一筆 button_click，見 N2** | ✅（N2） |
| 6 | Chart.js vendored、無 CDN、只在 analytics 頁載入 | `static/vendor/chart.umd.min.js` 205,399 bytes、Chart.js 4.4.1；檔案內 URL 只有授權說明（chartjs.org／jsdelivr SRI 文件／color README），**無 CDN 載入**；`templates/railway/analytics.html` 的 `{% block extra_js %}` 載入 vendor＋analytics.js（L296-299）；`base.html` 與其他模板 grep 無 chart 引用；瀏覽器實測頁面 script 清單只有本地 5 個檔（GAP_AUDIT R11 已解） | ✅（N5） |
| 7 | 空資料（N=0）不破版；phase 篩選是否影響所有圖與 KPI | 空資料：template 有頁級 `data-analytics-empty`（L93-101）＋每卡 `is-empty`／`.chart-empty`，JS 以 `hasSeries()` 對每張圖個別收合並顯示「尚無資料（N=0）」（analytics.js L49-63／148-150 等）；瀏覽器實測 `?phase=real`（事件 0 筆）：FIG-1～FIG-4 都顯示「尚無資料（N=0）」且 canvas 隱藏、FIG-5 因當下有 1 筆回饋而正常繪製、KPI 0／0／1／0／100.0%，版面無破版（截圖 rv3-analytics-empty.png）。phase 篩選正確作用於 **KPI-1／KPI-2、FIG-1～FIG-4**（`event_queryset(phase)`，analytics.py L156-162）；**Feedback 沒有 test_phase 欄位，KPI-3/4、按讚率與 FIG-5 一律全表**，這點在 FIG-5 圖說與判讀提醒明示（template L211／L243）。**頁級「尚無資料」只在事件＋回饋皆 0 時出現，事件 0 但有回饋時只有各卡提示，見 N4** | ✅（N3／N4） |
| 8 | 測試是否覆蓋 1–7；有無遺漏重要口徑 | 32 tests 覆蓋：契約 9 種順序（L92-107）、page 標籤（L109-114）、visible_ms 解析正反例（L116-124）、phase 收斂（L126-130）、KPI 數字與無回饋時 rate=None（L133-147）、FIG-1 分組與 dev 排除（L150-161）、FIG-2 九列補 0 且合計＝KPI-1（L164-180）、FIG-3 不補 0（L183-196）、FIG-4 只算有效值且字串也接受（L199-221）、FIG-5 分母與 phase 不作用（L224-239）、資料區間（L242-259）、摘要規則與樣本不足（L262-287）、phase 過濾（L290-298）、chart payload 不含識別欄位（L301-309）、公開頁內容與隱私（L312-352）、空資料（L354-364）、非法 phase（L366-370）、POST 405（L372-374）、匯出權限／BOM／JSON／未知格式 400／staff 列表（L377-437）。**缺口**：未斷言 `data-chart-switch／data-track` 屬性與 FIG-4 捨入邊界（見 N6） | ✅（N6） |

## 3. Blocking 問題

**無（0 項）。** 8 項指定檢查全部符合凍結契約與 REPORT_PLAN §1／§3；32 tests 全綠、實測頁面 200、隱私與權限無漏洞。

## 4. 非 blocking 觀察（7 項，不影響 PASS）

| # | 觀察 | 影響 | 建議 |
|---|---|---|---|
| N1 | **FIG-4 以「秒、一位小數」輸出**，`avg_seconds` 四捨五入後可能是 0.0，但有效 n>0。production 現況即可重現：查詢結果頁 avg 0.0 秒、n=3（durationChart 仍繪出 0 秒長條，tooltip 顯示「0 秒（有效 n=3）」）；若某階段所有頁面平均都 <0.05 秒，analytics.js 的 `hasSeries()`（只認 >0）會把整張圖判成空，顯示「尚無有效停留時間資料（N=0）」而圖說同時寫 n=25，自相矛盾（analytics.py L311、analytics.js L65-71／278-284） | 只在平均 <0.05 秒時發生（自動化載入、快速切分頁較常見；真人多半是秒級），但目前 dev 資料已可看到 0 秒長條 | 建議改送毫秒（或保留 2–3 位小數）給圖表，並以 `n>0` 判斷是否為空，不要用「數值 >0」；圖說仍可顯示一位小數 |
| N2 | **一次圖表切換會同時送 button_click 與 chart_change**：analytics.html 的切換鈕是 `<button>`＋`data-track="chart_analytics"`，tracker 的 button_click 規則會命中（只排除 `.nav`／`.appfoot`／`a.task`），實測點一次「長條圖」→ tracker 記錄 `button_click{target=chart_analytics}` ＋ `chart_change{selected_chart=events_bar}`（同一個 target）。button_click 的 target 也因 data-track 以 `chart_` 開頭而未加 `btn_` 前綴（契約 §4 期望 `btn_<動作>`） | FIG-2 的 button_click、FIG-3 的 analytics 頁事件數會被圖表切換墊高；PPT 若把 button_click 當「主要動作按鈕」次數會失真 | 最乾淨是 WS-2 在 button_click handler 排除 `[data-chart-switch]`（1 行；本輪依指示不改程式，等 Lead 裁決）；或報告註明「button_click 含圖表切換鈕」 |
| N3 | **phase 不作用於回饋類數字**（Feedback 無 test_phase）：KPI-3／KPI-4／按讚率／FIG-5 永遠是全表；FIG-5 圖說與「判讀提醒」有寫，但 KPI-3／KPI-4 卡片本身只註「Feedback rating=like」 | 切到 `phase=real` 時可能出現「事件 0 筆、讚 1、按讚率 100%」，讀者若沒看到下方提醒會誤會成 real 階段回饋 | 建議在 KPI-3／KPI-4 的 note 加「（全表，不受 phase 影響）」，或在 KPI 區加一個小 badge |
| N4 | 頁級「尚無資料」提示條件是 `has_data = 有事件 or 有回饋`（analytics.py L507、template L93-101） | 事件 0 但有回饋時不顯示頁級提示，只靠各卡「尚無資料」；實測 `phase=real`（事件 0、回饋 1）就是這個狀態 | 可接受（各卡已各自提示）；若希望更清楚，頁級提示可改成「本階段事件 0 筆」的獨立提示 |
| N5 | vendored Chart.js 檔尾保留 `//# sourceMappingURL=chart.umd.js.map`，但 `static/vendor/chart.umd.js.map` **不存在** | 只有開 devtools 時會多一個 404，不影響繪圖與使用者 | 交付前可刪掉該行或補 map；非必要 |
| N6 | 測試缺口：①沒有斷言 FIG-1 切換鈕的 `data-chart-switch／data-track`（chart_change 落點屬性）；②沒有覆蓋 FIG-4 的 0.0 秒／全部 <0.05 秒邊界；③沒有斷言 KPI 卡的 phase 註記（N3）；④沒有斷言 `Cache-Control: no-store` | 未來改模板屬性可能悄悄讓 chart_change 失效（tracker 依賴這些屬性）；N1 的邊界沒有回歸測試 | 建議補 3–4 個測試（屬性存在、avg<0.05 的 payload 精度、無 phase 的 KPI 文案、no-store） |
| N7 | 圖表編號與 `docs/HW2_REPORT_PLAN.md` §3 不一致：頁面用 FIG-1～FIG-5＝daily／event_type／page／duration／feedback；報告規劃 §3 是 FIG-1 每日、FIG-2 類型、**FIG-3 入口／導覽排行（選配）**、FIG-4 頁面、FIG-5 停留、FIG-6 回饋，且入口排行（nav_click × target_id）在 /analytics/ 未實作 | 簡報／圖說若照報告規劃引用 FIG-4／FIG-6 會對錯圖；入口排行缺少落點（§9 備案允許改用 SQL 表格，圖說標實際來源） | 建議 Lead 在報告規劃 §3 直接改成頁面版 1–5 編號，或明列對照；入口排行若要放 P11，用 SQL 表格並標來源，不要假裝是儀表板 |

## 5. 其他備註（非缺陷）

- 公開頁面文字有「不含任何…session_id 或 event_id」的**聲明字樣**（template L74-77），這是隱私宣告而不是欄位值；實測 62 個 event_id／session_id 值皆未出現，測試也只驗值（`test_public_page_has_no_identifiers_or_comment_text`）。
- 審查期間 production 資料仍在變動（其他 WS 正在蒐集測試資料：本輪觀察到 dev 事件從 62 → 74 筆、Feedback 從 0 → 1 筆，皆為 `test_phase=dev` 事件／WS-3 實測回饋），因此本檔的即時數字只用來驗口徑與對帳，不是交付數字；PPT 取數前請凍結並註明擷取時間。
- 本審查以匿名身分實測公開頁與匯出 403；staff 區（意見列表、CSV BOM、JSON、未知格式 400）以 32 個測試覆蓋，未在 production 以 staff 登入實測（避免寫入 session 列）。
- 瀏覽器實測時 tracker 在 `/analytics/` 正常初始化（page_id=analytics、track_enabled=1），確認 WS-2 先前回報的 `chart_change` 無落點缺口已由契約 v1.1 補列 `analytics` 解決。

## 6. 結論

- **PASS：0 blocking／7 non-blocking。** KPI 四項口徑、五張圖分組與補 0 規則、圖卡四要素、公開／staff 分層與匯出權限、chart_change 落點、Chart.js vendored、空資料與 phase 篩選皆符合 `docs/HW2_REPORT_PLAN.md` §1／§3 與事件契約 §7。
- 最需要 Lead 裁決的兩項：**N2（一次切換送兩種事件，影響 button_click 口徑）** 與 **N1（FIG-4 0.0 秒與全 0 時誤判空資料）**；兩者都不影響目前 32 tests 與公開頁 200，但會影響 PPT 數字解讀，建議在 12/4 取數前處理。
- 本輪未修改任何程式檔，也未編輯 `docs/HW2_REVIEW.md`。
