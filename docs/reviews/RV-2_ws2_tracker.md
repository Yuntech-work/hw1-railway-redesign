# RV-2 交叉審查：WS-2 前端事件追蹤（static/js/tracker.js）

- 審查者：ws1-api（WS-1 Builder，**非 WS-2 作者**）｜審查日期：2026-12-01
- 受審檔案：`static/js/tracker.js`（937 行／37,672 bytes，審查全程唯讀，未修改）
- 對照基準：`docs/HW2_EVENT_CONTRACT.md` v1.1 §1、§2、§4、§7、§8；`templates/base.html` 的 meta；`railway/tracking_api.py` 的 `_is_beacon()`／`PAGE_IDS`
- 依 Lead 指示：本輪不編輯 `docs/HW2_REVIEW.md`（由 Lead 彙整），審查結果只寫在本檔。

## 1. 驗收指令與結果

| 指令 | 實際輸出／結果 |
|---|---|
| `node --check static/js/tracker.js` | **exit 0**（無語法錯誤；37,672 bytes／937 行） |
| `.venv\Scripts\python.exe manage.py test railway.tests_tracking.EventApiBeaconTests --keepdb` | **Ran 10 tests / OK**；其中 `test_beacon_allowed_event_is_saved` 送 tracker 實際使用的 `Content-Type: text/plain;charset=UTF-8`＋`Origin: http://testserver`＋`event_type=page_duration` → **200**、DB 寫入 1 筆 |
| `.venv\Scripts\python.exe manage.py test railway.tests_tracking --keepdb`（WS-1 全套，引用先前結果） | **44 tests OK**（beacon 正反例、nav_click via beacon 允許、無 Origin→403、`_is_beacon` 判定等） |
| 後端白名單實測 `tracking_api.PAGE_IDS` | `[analytics, carriage, compare, complete, fares, home, login, my_bookings, passenger, profile, results, search, signup, status, ticket, unknown]`——由 `context_processors.PAGE_ID_MAP` 衍生，契約 v1.1 新增的 `analytics` 自動同步 |

## 2. 逐項對照表（10 項）

| # | 審查項 | 結果 | 證據（tracker.js 行號） | 判定 |
|---|---|---|---|---|
| 1 | 9 種 `event_type` 是否都能產生；payload 欄位是否完全一致 | 9 種都有觸發點；payload 只有契約 §1 的欄位名稱（6 必填＋`target_id`／`ui_version`／`test_phase`／`data`），無自創欄位 | page_view L906；nav_click L776；button_click L787；search L565；filter_change L814（select）／L829（chip）；chart_change L836／L843；page_duration L424；form_invalid L488；form_validated L502；payload 組裝 L194-208 | ✅ |
| 2 | `page_view` 是否每 document 只 1 筆；`?track=0` 是否零初始化／零請求 | 每 document 1 筆；`?track=0` 在所有 storage／listener／fetch 之前就 return → 零請求、連 page_view 都不送 | page_view 只在 `boot()` 送一次 L906；重複載入由 `window.__HW2_TRACKER_INIT__` 擋 L68-69（base.html L140 只載入一次）；`?track=0` L52-55 直接 return；另 meta `track-enabled!=1` L58-61、page_id=unknown L65 也不初始化 | ✅ |
| 3 | `page_duration`：performance.now 分段累計、hidden→visible 復原、同 document 1 筆、reason 列舉 | 全部符合：`performance.now()` 起停錶分段累加；hidden 停錶、visible 復原；`durationSent` 保證單筆；reason 只用 hidden／pagehide／stop；`visible_ms` 取整數 | `nowMs()` L407-409；`startClock`/`stopClock` L410-418；`sendDuration` L420-428（`durationSent` L421、整數 L425、reason L426）；visibilitychange L871-882；pagehide L884-886；BFCache pageshow L888-891；stop L431 | ✅ |
| 4 | beacon：Blob type 是否 text/plain（必須）、判定是否與後端 `_is_beacon` 一致、chips／nav_click 是否走 beacon | Blob 為 `text/plain;charset=UTF-8`；後端 `_is_beacon()` 取 `request.content_type == "text/plain"`（Django 已剝掉 charset）→ 兩端一致；nav_click、chip filter_change、page_duration 皆 `leave:true` 走 beacon；sendBeacon 不可用時退回 fetch keepalive＋`X-CSRFToken` | Blob L246；`beaconSend` L241-251；`leave` 分支 L229-233；nav_click L776；chip L829；page_duration L427；fetch fallback L260-281；後端 `_is_beacon` `railway/tracking_api.py` L111-115；E2E 200 見 §1 | ✅ |
| 5 | `search` 是否只送 `keyword_length`／`result_count`、不送原文；中文組字是否等 compositionend | 只送長度與筆數，絕不送原文；500ms debounce；組字期間不送、`compositionend` 後才排程；空字串不記 | L559-568（資料僅 `keyword_length`＋`result_count`）；debounce L554-570；compositionstart／end L791-798；input 事件另檢查 `event.isComposing` L799-804；空字串 L560 | ✅ |
| 6 | 隱私：Email／姓名／學號／搜尋原文；data 是否可能 >2KB | 無任何個資或搜尋原文；`.value` 只用於搜尋長度與 select 選項值（非自由文字）；data 無前端 2KB 顯式檢查，但所有 data 由固定 key＋≤40 字截斷構成（最大約 100 bytes），無超限路徑 | payload 固定欄位 L194-208；`.value` 僅 L559、L813、L844；target_id 來源 data-track／id／name／正規化靜態文字 L155-168；全檔 grep 無 email／姓名／學號字樣 | ✅（詳 N4） |
| 7 | `?track=debug` 面板是否只在 meta track-debug=1 才有；匯出 JSON 欄位是否可接受（不得含搜尋原文） | 面板需 meta `track-debug=1` **且** URL `?track=debug` 兩者兼具；meta 由 context processor 只在 DEBUG／staff 給 1。面板只在 debugMode 建立；所有顯示值 `escapeHtml`。匯出含 payload 全部欄位（event_id／session_id／event_type／page_id／target_id／seq／occurred_at／ui_version／test_phase／data＋status／recorded_at），無原文與個資 | 閘門 L71-72；面板建立 L621-622／L682-683；escapeHtml L596-600、渲染 L692-703；匯出 L715-746（欄位清單 L717-731） | ✅ |
| 8 | 追蹤失敗是否全部 try/catch、不影響原站；重試佇列是否最多 3 次同一 event_id | 所有 listener 經 `safe()`；傳送／storage／面板／匯出全部 try/catch；全檔無 `preventDefault`／`stopPropagation`／`alert`／`console.error`，不改變原站行為。同一 event_id 最多重試 3 次，退避 1s→2s→4s，4xx 不重試，佇列上限 50 | `safe()` L44-48；storage fallback L81-92；`MAX_ATTEMPTS=3` L26；`bumpAttempt` 達 3 次 dropped L320-335、退避 L330；4xx 不重送 L270-274；佇列上限 L294；grep 無 preventDefault/stopPropagation/alert/console.error | ✅ |
| 9 | base.html 的 meta 與 tracker 讀取是否一致 | 8 個 meta 一一對應：csrf-token／page-id／ui-version／test-phase／track-debug／track-enabled／events-api／feedback-api；tracker 讀前 7 個（feedback-api 屬 feedback.js），另有 body data-page-id／data-track-enabled fallback | base.html L10-17；tracker L57（page-id）、L58（track-enabled）、L71（track-debug）、L73（events-api）、L74（ui-version）、L75（test-phase）、L211（csrf-token） | ✅ |
| 10 | 實測 `node --check`＋Django test client 模擬 beacon POST | `node --check` exit 0；以 tracker 相同的 text/plain beacon（Origin http://testserver、page_duration）→ API **200** 且入庫 1 筆；WS-1 全套 44 tests OK | 見 §1 指令與輸出 | ✅ |

## 3. Blocking 問題

**無（0 項）。** 9 種事件、payload 欄位、CSRF／beacon 通道、隱私與停用機制均符合凍結契約。

> 補充：先前 WS-1 審查曾提出「tracker.js 的 `sendBeacon` 用 `Blob({type: application/json})` 會被後端當一般 fetch 而 403」的風險，WS-2 已修正為 `text/plain;charset=UTF-8`（L246），並以與 tracker 完全相同的 content type 實測 200（§1），該風險已解除。

## 4. 非 blocking 觀察（8 項，不影響 PASS）

| # | 觀察 | 影響 | 建議 |
|---|---|---|---|
| N1 | `form_validated` 會對 HW2 回饋表單多記一筆：feedback.js 在 submit 時 `preventDefault()` 改走 XHR（`static/js/feedback.js` L204-205），但 tracker 的 capture-phase submit 監聽先執行且 `checkValidity()` 通過 → 送 `form_validated`（L856-867） | `form_validated` 次數略高於真正「表單送出」；不涉隱私與契約欄位 | 統計報告註明；或日後由 WS-2 在 submit handler 排除 `[data-feedback-form]` |
| N2 | `visible_ms` 以「第一次隱藏超過 1 秒」或 pagehide／stop 為結算點，之後切回可見的時間不再累計（`startClock` 受 `durationSent` 限制，L411／L421） | 頻繁切分頁的使用者 `visible_ms` 會低估；符合「同一 document 只 1 筆」的規格 | 報告或 analytics 頁註明結算規則（第一次隱藏即結算） |
| N3 | chip `filter_change` 使用中文正規化標籤：target_id `filter_依出發時間_results`、data key `selected_依出發時間`（L824-829） | 屬 §4 允許的「正規化文字 fallback」，但聚合分組要用中文 key（與 §4 英文範例不同） | analytics／報告以實際 target_id 分組，不需改碼 |
| N4 | tracker 端沒有 data 2KB 顯式上限（後端 `payload_too_large` 有硬擋） | 目前所有 data 由固定 key＋≤40 字截斷構成（最大約 100 bytes），無超限路徑 | 未來新增事件時維持同樣的截斷紀律 |
| N5 | `search` 以「page_id｜欄位｜keyword_length」簽章在 1.5 秒內去重（L561-564） | 同欄位、同長度在 1.5 秒內的重複搜尋會被略過（刻意防抖） | 可接受；`search` 只記長度與筆數已符合契約 |
| N6 | debug 面板的 `records` 陣列隨 session 成長（渲染只取最後 80 筆、佇列上限 50，L294／L692） | 長時間開著 debug 面板的記憶體用量無上限 | 僅除錯使用者受限，交付前不需處理 |
| N7 | 佇列事件遇 4xx 直接丟棄（L384-386），含 CSRF token 失效造成的 403 | 重新登入／cookie 輪替後，舊佇列事件會 lost 而非換 token 重送 | 符合契約「最多 3 次重試」，可接受 |
| N8 | beacon 端到端仍依賴後端 Origin／Referer 白名單；目前 base.html 未設 `Referrer-Policy`，實測同源 beacon 帶 Origin 可通過 | 若日後在 settings／proxy 加上 `Referrer-Policy: no-referrer` 或瀏覽器不送 Origin，beacon 會 403 `bad_origin` | 列入部署檢查：加 security header 後要重驗 beacon 通道（亦適用於之後的 CSRF_TRUSTED_ORIGINS 變更） |

## 5. 結論

- **PASS：0 blocking／8 non-blocking（皆為已知取捨或後續維護注意）**
- 不需修改 `static/js/tracker.js`；本輪未修改任何程式檔，也未編輯 `docs/HW2_REVIEW.md`。
- 建議 Lead 彙整時：① 將 N1、N2 寫進統計報告的資料說明；② 將 N4、N8 列入 P4 維護注意；③ WS-2 的 `analytics` page_id 缺口已由契約 v1.1 補列，後端 `PAGE_IDS` 自動同步（§1 實測）。
- 可匿名示範的 9 種事件落點確認：`chart_change` 唯一落點 `/analytics/` 已是 `page_id=analytics` 且 `track_enabled=1`，契約、context processor、後端白名單三者一致。
