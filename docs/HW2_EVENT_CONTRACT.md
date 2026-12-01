# HW2 事件契約（凍結版 v1）

> 這份文件是前端 tracker、後端 API、analytics 與簡報的共同語言。**凍結後只能由 Lead 變更**；任何欄位或事件名稱的改動都要同步 WORKPLAN 變更紀錄與受影響 workstream。
> 依據：Week10／Week11 教材規格，不自創名稱。

## 1. 事件封包（所有事件共用）

| 欄位 | 型別 | 必填 | 說明 |
|---|---|---|---|
| `event_id` | string(uuid4) | ✅ | 單筆事件唯一碼；DB 唯一鍵，重送不新增 |
| `session_id` | string(uuid4) | ✅ | 一次「開始測試」到「停止」的階段；同分頁跨頁沿用 |
| `seq` | int | ✅ | 同 session 內遞增（1,2,3…），由前台 `sessionStorage` 維護 |
| `event_type` | string | ✅ | 只能取 §2 的 9 個值之一 |
| `page_id` | string | ✅ | 只能取 §3 白名單 |
| `target_id` | string | ⬜ | 被操作的元件代碼；空字串代表無特定元件 |
| `occurred_at` | string(ISO8601) | ✅ | 操作發生時間，含時區（例：`2026-12-03T14:05:11.482+08:00`） |
| `ui_version` | string | ⬜ | 介面版本，例：`hw2-v1` |
| `test_phase` | string | ⬜ | `dev`／`acceptance`／`real`（區分測試與真實資料） |
| `data` | object | ⬜ | 事件附加資料，見 §2；上限 2 KB |

對應 Django 模型 `UIEvent`：上述欄位＋`id`（PK）＋`created_at`（auto_now_add）。

## 2. 九種事件與 data 欄位

| event_type | 何時送出 | data 欄位 |
|---|---|---|
| `page_view` | 追蹤啟用時記一次；跨頁載入時記目的頁 | `{}`（page_id 即目的頁） |
| `nav_click` | 點導覽列連結／首頁卡片進入其他頁 | `{}`；target_id 區分入口（§4） |
| `button_click` | 主要動作按鈕（送出、匯出、切換大字等） | `{}` |
| `search` | 搜尋輸入停止 500ms 後（中文組字完成才算） | `{keyword_length:int, result_count:int}` **不得存原文** |
| `filter_change` | 篩選 select 變更並完成畫面更新後 | `{selected_<field>:string, result_count:int}` |
| `chart_change` | 圖表型態切換後 | `{selected_chart:string}` |
| `page_duration` | 頁面隱藏／pagehide／停止追蹤時結算 | `{visible_ms:int, reason:"hidden" \| "pagehide" \| "stop"}` |
| `form_invalid` | 表單原生驗證失敗（捕獲階段 invalid） | `{field:string, reason:"value_missing" \| "type_mismatch" \| "pattern_mismatch"}` |
| `form_validated` | 前端驗證通過（阻止真的送出，若為真表單則照原流程） | `{}` |

規則：
- `page_duration` 用 `performance.now()` 計算同一文件內差值，分段累計；單位毫秒整數。
- 一次 `search` 只送一筆（debounce 500ms），不得每個字都送。
- 所有 data 值不得包含 Email、姓名、學號、搜尋原文等個資。

## 3. page_id 白名單（依 Django url name）

| url name | page_id | 頁面 |
|---|---|---|
| home | `home` | 首頁 |
| search | `search` | 查詢表單 |
| results | `results` | 查詢結果／篩選 |
| compare | `compare` | 班次比較 |
| fares | `fares` | 票價與優惠 |
| booking_carriage | `carriage` | 選車廂 |
| booking_ticket | `ticket` | 選票種 |
| booking_passenger | `passenger` | 乘客資料 |
| booking_complete | `complete` | 訂票完成 |
| status | `status` | 服務狀態 |
| my_bookings | `my_bookings` | 我的訂單 |
| profile | `profile` | 會員資料 |
| login / signup | `login` / `signup` | 登入／註冊 |
| analytics | `analytics` | 行為統計（公開唯讀；`chart_change` 的落點，2026-12-01 由 WS-2 發現缺口後補列） |

> `railway/context_processors.py` 已提供 `nav_name = request.resolver_match.url_name`（稽核確認），只需補映射表，注入 `<meta name="page-id" content="...">` 與回饋掛載點的 `data-page-id`。**模板不手寫 page_id。**
> 排除不追蹤：`health`、`station_search`、`booking_qr`、`cancel_booking`、`logout`；未列出者回 `unknown`。
> 2026-12-01 契約變更（v1.1）：新增 `analytics` page_id，理由是 D12 公開唯讀統計區是 `chart_change` 唯一落點；後端 `PAGE_IDS` 由 `context_processors.PAGE_ID_MAP` 衍生，自動同步。
> `compare` 在沒有 `ids` 或不足 2 筆時會 302 回 `results`，**只在成功 render 時記 page_view**。

## 4. target_id 命名規則

- 導覽：`nav_<目的頁>`（例：`nav_search`、`nav_fares`）
- 首頁卡片／入口：`card_<目的>`（例：`card_booking`）
- 按鈕：`btn_<動作>`（例：`btn_submit_search`、`btn_export_json`、`btn_font_toggle`）
- 搜尋框：`search_<page_id>`
- 篩選：`filter_<欄位>_<page_id>`（例：`filter_date_results`、`filter_train_type_results`）
- 圖表：`chart_<page_id>`
- 表單：`form_<用途>`；欄位：`field_<欄位>`
- 同一目的地若有多入口，**必須用不同 target_id**（導覽列 vs 卡片），才能還原使用者選了哪個入口。
- **取值 fallback 鏈**（因全站只有 18 個穩定 id）：`el.dataset.track` → `el.id` → `el.name` → 正規化文字（去符號、去「必填」、截 24 字）。
- 只有真正歧義的元素才補 `data-track`（`.chip` 篩選、`.task` 卡片、各頁送出鈕），且**由 Lead 在 WS-0 一次性批量補**，平行 workstream 不得改 `templates/railway/*.html`。
- 已凍結的關鍵對照：首頁搜尋 `q-from/q-to/q-date/q-ticket`、結果頁 `compare-form/compare-submit`＋`a.chip`、票價 `fare-from/fare-to`、車廂 `carriage_id`、票種 `passenger_count`、會員 `id_last_name` 等 Django 自動 id。

## 5. CSRF 與匿名通道（稽核新增，必須遵守）

1. 現況：匿名頁（home／search／results／compare／fares／status）**不會產生 `csrftoken` cookie**，只有登入後頁面與 login／signup 的 `{% csrf_token %}` 會。標準 CSRF 保護會讓匿名事件 100% 403。
2. `base.html` 加入 `<meta name="csrf-token" content="{{ csrf_token }}">`（配 `@ensure_csrf_cookie` 或既有 `{% csrf_token %}` 即可讓 cookie 落地；一處生效 14 頁）。
3. 一般事件：`fetch` 帶 `X-CSRFToken`，維持 `@csrf_protect`。
4. 離頁 beacon：`navigator.sendBeacon` **無法帶自訂 header**，改走 `@csrf_exempt` 的同一端點；後端**必須**驗 `Origin`／`Referer` 在白名單（`ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS`）內，並限 `event_type` 白名單與 payload 大小，否則等於開放匿名寫入。
5. `occurred_at` 必須帶時區（`Z` 或 `+08:00`）；DB 存 UTC，Django `TIMEZONE=Asia/Taipei`＋`USE_TZ=True`。

## 6. 後端 API 契約

### POST `/api/events/`

- 請求：`Content-Type: application/json`，header `X-CSRFToken`（cookie `csrftoken`，需 `@ensure_csrf_cookie`）
- 200：`{"success": true, "message": "...", "id": 123, "duplicated": false}`
- 200（重送同一 event_id）：`{"success": true, "id": <既有 id>, "duplicated": true}`（不新增）
- 400：JSON 格式錯誤／非物件／缺必填／event_type 不在白名單／page_id 不在白名單／data 超過 2 KB
- 403：CSRF 失敗；405：非 POST
- 錯誤格式一律：`{"success": false, "message": "<可讀原因>", "code": "<機器可讀代碼>"}`
- code 建議值：`invalid_json`、`not_object`、`missing_field:<name>`、`unknown_event_type`、`unknown_page_id`、`payload_too_large`、`csrf_failed`

### POST `/api/feedback/`

- 請求：`{page_id, rating:"like"|"dislike", comment}`
- 200：`{"success": true, "message": "感謝你的回饋", "id": 45}`
- 400：`unknown_page_id`／`invalid_rating`／`empty_comment`／`comment_too_long`（>2000 字）
- 成功寫入 `Feedback(page_id, rating, comment, created_at)`；comment 去頭尾空白後長度 1–2000。

## 7. 隱私與界線

1. 不存搜尋原文、Email、姓名、學號、身分證、手機。
2. `/analytics/` 分兩層：**公開唯讀聚合區**（KPI 與 5 張圖，不含任何意見原文、無個資）＋**staff 完整區**（含意見列表與匯出）。公開區同時作為 `chart_change` 事件的落點與匿名驗收依據。
3. 公開區不得顯示 session_id、event_id 等可識別欄位。
4. 19 組互訪網址不得寫入程式、文件、commit 或任何外部服務。
5. 測試資料以 `test_phase` 標記，報告需說明資料來源與樣本數。
6. 前台提供 `?track=0` 停用追蹤（受測者知情同意）；`?track=debug` 開除錯面板（僅 staff／DEBUG）。

## 8. 前端傳送規則

- 一般事件：`fetch` 送出，失敗進重試佇列（最多 3 次，指數退避）。
- 離頁事件（`pagehide`／`visibilitychange → hidden`）：`navigator.sendBeacon`；不支援時用 `fetch(..., {keepalive: true})`。
- 佇列以 `sessionStorage` 持久化，重送沿用同一 `event_id`（後端去重）。
- `?track=0` 時不初始化、不送任何事件（連 page_view 都不送）。
- 不可因為追蹤失敗而阻斷原網站功能（所有呼叫包 try/catch）。