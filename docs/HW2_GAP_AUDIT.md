# 作業二技術落差稽核（HW2 Gap Audit）

- 稽核角色：唯讀稽核員（本文件是唯一產出，未修改任何應用程式碼）
- 稽核時間：2026-12-01｜專案：`E:\YunTech\三上\介面設計\hw1`｜分支 `main`（HEAD `f1cf0de`，工作區僅多出未追蹤文件）
- 稽核方法：讀 6 份設定檔＋14 個模板＋app.js／views／models／forms；實跑 6 條唯讀指令；對 Neon production 分支做唯讀 SQL；以 web_fetch 實測線上站台
- 結論：**環境與部署基礎幾乎全綠，但 HW2 三項關鍵前置（CSRF 通道、page_id／target_id 載體、資料隔離分支）目前都不成立**，屬「可補但必須先進 WS-0」的落差

## 1. 稽核結論（最關鍵落差）

| # | 落差 | 證據 | 影響 | 必修動作 |
|---|---|---|---|---|
| G1 | **匿名訪客沒有任何 CSRF token**，而事件收集主要來自匿名流量 | 實測 GET `/`、`/search/`、`/search/results/`、`/fares/`、`/status/` 全部 `csrftoken_cookie=False`；只有 `/accounts/login/` 為 True。`base.html` 的 `{% csrf_token %}` 只在「已登入」的登出表單內（L42–46） | `POST /api/events/` 若掛標準 CSRF 保護 → **匿名 100% 403**，含評分者驗收 | `base.html` 加 `<meta name="csrf-token" content="{{ csrf_token }}">`（一處生效 14 頁）；beacon 端點另用 `csrf_exempt`＋Origin 檢查 |
| G2 | **`sendBeacon` 無法帶自訂 header** | 既有程式為原生 JS，全站無 bundler、無 CDN | 不能送 `X-CSRFToken`；且 beacon body 非 form 格式 → `request.POST` 為空 | API 以 `json.loads(request.body)` 取 payload；或 beacon 送 urlencoded 內含 `csrfmiddlewaretoken` |
| G3 | **`chart_change` 在現有站台沒有落點** | 全站 grep `Chart`＝0；14 頁無任何圖表；WORKPLAN WS-4 寫「僅 staff 可看」 | 9 種事件無法在匿名線上示範 → 評分者缺帳密就少 1 種 | 公開一區圖表，或提供驗收帳密並寫入交付說明 |
| G4 | **可點元素幾乎沒有穩定 id**，target_id 無所依附 | 全站模板僅 18 個 `id`；導覽連結／`.task` 卡片／`.chip` 篩選／各頁送出鈕全部無 id 與 name | target_id 只能靠 text 猜；要補 `data-track` 得動 14 個模板 | tracker 用 `data-track ‖ id ‖ name ‖ 正規化文字` 三層 fallback；只對少數歧義元素補 data 屬性 |
| G5 | **Neon 只有 `production` 一個分支** | `list_branches` → 僅 `production`（`br-muddy-term-aopwmx01`，default）；專案 `wild-shape-74199559` | 計畫 D7 的 `hw2-dev` 隔離不存在，測試資料會直接進 production | 先建分支（寫入操作，需授權）或退而用 `ui_version`／`test_phase` 標記並在報告揭露 |
| G6 | **`form_invalid`／`filter_change` 語意與現有 DOM 不合** | `passenger/login/signup` 表單有 `novalidate` → 原生 `invalid` 事件不觸發；results 篩選是 `<a class="chip">`（整頁導覽）而非 `<select>` | 事件定義若照字面實作會漏記或誤記 | `form_invalid` 改以「伺服器回傳的 `.field__err/.errorlist` 存在」或 submit 攔截判定；`filter_change` 明確涵蓋 chip 導覽與 select |

## 2. 環境與指令實測

| 指令／檢查 | 結果 | 證據 | 備註 |
|---|---|---|---|
| `.venv\Scripts\python.exe --version` | ✅ 可執行 | Python 3.11.15 | `render.yaml` 指定 3.11.9，本機 3.11.15 相容 |
| `node --version` | ✅ 可執行 | v24.15.0 | `package.json` 無 engines 限制 |
| `manage.py check` | ✅ 可執行 | `System check identified no issues (0 silenced).` exit 0 | — |
| `manage.py showmigrations --plan` | ✅ 可執行 | 19 筆全部 `[X]`，含 `railway.0001_initial` | 證明 Neon 連線正常 |
| `manage.py makemigrations --check --dry-run` | ✅ 可執行 | `No changes detected` exit 0 | 無 migration 漂移；WS-0 加模型後這條會轉紅，屬預期 |
| `manage.py collectstatic --noinput --dry-run -v 0` | ✅ 可執行（dry-run） | exit 0、無輸出 | **未跑真 collectstatic**（會寫 `staticfiles/`） |
| `manage.py check --deploy`（DEBUG=0） | ✅ 可執行，3 warnings | W004 HSTS、W008 SSL redirect、W009 SECRET_KEY 偏短 | W009 為本機假值；Render 用 `generateValue`，非上線缺陷 |
| `node scripts/py.mjs manage.py check` | ✅ 可執行 | 包裝器正確挑到 `.venv` | `npm run build` 前半段可跑 |
| Neon 唯讀連線 | ✅ 成功 | PostgreSQL **18.7**；DB `neondb`／user `neondb_owner`；host `ep-crimson-wildflower-aouyf9jn-pooler.c-2.ap-southeast-1.aws.neon.tech` | 走 **-pooler**，故 `DISABLE_SERVER_SIDE_CURSORS=True` 正確 |
| DB 容量與連線 | ✅ 正常 | 10 MB；`max_connections=901`；當下 13 連線；`conn_max_age=60`（Render 設 0） | 免費 0.25 CU 足夠；事件寫入不會撞連線上限 |
| DB 既有表 | ✅ 無 HW2 相關表 | 22 張 `public` 表；`tablename ILIKE '%event%' OR '%feedback%'` → **0 筆** | 確認 UIEvent／Feedback 確實不存在 |
| DB 測試能力 | ✅ 具備 | `rolcreatedb=True`（`neondb_owner`）；`test_neondb` **已存在** | `npm test`（`--keepdb`）具備前提，但本次未執行（會寫 DB） |
| DB 時區 | ⚠ 注意 | `TimeZone = UTC`；Django `TIME_ZONE=Asia/Taipei`＋`USE_TZ=True` | `occurred_at` 存 UTC；前端必須送帶 `Z`／offset 的 ISO8601，否則 naive datetime 警告 |
| `requirements.txt` | ✅ 無需新增 | Django 5.2.18、psycopg2-binary、dj-database-url、python-dotenv、whitenoise 6.12、gunicorn 23、qrcode 8.2 | HW2 事件／回饋／圖表皆不需新 Python 依賴；Chart.js 走 vendored |
| `render.yaml` | ✅ 無需修改 | `buildCommand` 已含 `collectstatic`＋`migrate`＋`seed_demo`；`healthCheckPath: /healthz/`；`CSRF_TRUSTED_ORIGINS=https://*.onrender.com`；`ALLOWED_HOSTS=.onrender.com` | 新 migration 會隨部署自動套用 |
| `seed_demo` 冪等性 | ✅ 安全 | 以 `update_or_create` 為主，demo 訂單有 `order_no__startswith="T-DEMO"` 守衛（L334） | 每次部署重跑不會灌爆資料 |
| `scripts/py.mjs` | ✅ 可執行 | 依序找 `.venv/Scripts/python.exe` → PATH | — |

## 3. 線上站台實測（2026-12-01）

| 端點 | 結果 | 證據 |
|---|---|---|
| `GET /healthz/` | ✅ **200** | `{"status": "ok", "database": "ok"}`（34 bytes） |
| `GET /` | ✅ **200** | 9,417 bytes；`<title>首頁｜臺鐵乘車資訊服務</title>` |
| 冷啟動 | ⚠ 免費方案實測 **約 60 秒** | 第 1–3 輪（間隔 20s）皆 503 `Render - Application loading`，第 4 輪才 200 | 
| 觀察 | 部署中／休眠時 Render 回「自家」503 頁，**不是** Django 的 500 | 自動化驗收或截圖腳本必須內建重試，勿把 503 誤判成網站壞掉 |

## 4. url name → page_id 對照表（建議凍結進 `HW2_EVENT_CONTRACT.md`）

`railway/context_processors.py` L20 已提供 `nav_name = request.resolver_match.url_name`，是全站唯一現成的 page_id 來源（**不需新寫對應邏輯**）。

| url name | 路徑 | 建議 page_id | 需登入 | 模板 |
|---|---|---|---|---|
| home | `/` | `home` | 否 | home.html |
| search | `/search/` | `search` | 否 | search.html |
| results | `/search/results/` | `results` | 否 | results.html |
| compare | `/compare/?ids=` | `compare` | 否 | compare.html｜**無 `ids` 或 <2 筆會 302 回 results**，page_view 不可假設一定渲染 |
| fares | `/fares/` | `fares` | 否 | fares.html |
| booking_carriage | `/booking/<pk>/carriage/` | `carriage` | **是** | carriage.html |
| booking_ticket | `/booking/<pk>/ticket/` | `ticket` | **是** | ticket.html |
| booking_passenger | `/booking/<pk>/passenger/` | `passenger` | **是** | passenger.html |
| booking_complete | `/booking/complete/<order_no>/` | `complete` | **是** | complete.html |
| status | `/status/` | `status` | 否 | status.html |
| my_bookings | `/my/bookings/` | `my_bookings` | **是** | my_bookings.html |
| profile | `/my/profile/` | `profile` | **是** | profile.html |
| login | `/accounts/login/` | `login` | 否 | login.html |
| signup | `/accounts/signup/` | `signup` | 否 | signup.html |
| health／station_search／booking_qr／cancel_booking／logout | `/healthz/`、`/api/stations/`、`*.svg`、POST | **排除，不追蹤** | — | — |

> 匿名可達頁僅 7 個（home／search／results／compare／fares／status／login／signup），因此「9 種事件匿名可示範」是硬約束。

## 5. 各頁既有可當 target_id 的元素（實際 id／name／class）

| 頁面 | 既有穩定 id | 既有 name | 無 id 但常用元素（class） |
|---|---|---|---|
| base.html（全域） | `fs-toggle`、`backtop` | — | `.brand`、`.nav a`×5、`.tool`（登入／註冊／會員）、`form[action=logout] button` |
| home | `q-from`、`q-to`、`q-date`、`q-ticket`（`#stations-home` datalist） | `from`、`to`、`date`、`ticket_type` | `a.task.task--accent`（訂票）、`a.task`×2、`btn--accent btn--lg btn--block`（送出，無 id） |
| search | `from`、`to`、`swap-stations`、`date`、`tz1`、`tz2`、`ticket_type` | `from`、`to`、`date`、`start`、`end`、`ticket_type` | 送出鈕 `btn--accent btn--lg`（無 id） |
| results | `compare-form`、`compare-submit` | `ids`（checkbox×N） | `a.chip`（車種／有優惠票／有座位／可攜帶寵物／清除）、`a.btn--quiet`（依出發時間／依票價）、訂票 `a`（`booking_carriage`） |
| compare | — | — | `a.btn--block`（`booking_carriage`）、返回 results |
| fares | `fare-from`、`fare-to` | `from`、`to` | 送出鈕 `btn--secondary btn--block` |
| carriage | — | `carriage_id`（radio×N） | 送出鈕 `btn--accent btn--lg`、`.plan[data-selected]` |
| ticket | `passenger_count` | `ticket_type`（radio）、`passenger_count`、`e_ticket`、`terms` | 送出鈕（無 id）、`.plan[data-selected]` |
| passenger | Django 自動 `id_form-0-name`／`id_form-0-id_number`／…／`id_form-0-email` | `payment_method`（radio）、`form-TOTAL_FORMS` 等 | 送出鈕（無 id）；**form 帶 `novalidate`** |
| complete | — | — | `a[href*=qr.svg]`（新視窗）、`button[onclick*=print]`、`a`（我的訂票／再查／首頁） |
| status | — | — | `button[onclick*=reload]`、`a.btn--primary`（重新查詢）、服務資訊卡片 |
| my_bookings | — | — | `a.chip`（全部／已付款／已取消／待付款）、取消表單 `button`、`a`（查看訂單） |
| profile | Django 自動 `id_last_name`／`id_first_name`／`id_email`／`id_phone`／`id_birth_date`／`id_number`／`id_preferred_font_scale` | — | 儲存鈕、`a`（返回我的訂票） |
| login | Django 自動 `id_username`／`id_password` | `next` | 送出鈕；**有 `csrf_token`、每頁都有** |
| signup | Django 自動 `id_username`／`id_email`／`id_phone`／`id_first_name`／`id_password1`／`id_password2` | — | 送出鈕；**有 `csrf_token`** |

> 建議 target_id 規則：`el.dataset.track || el.id || el.name || 正規化文字（去掉「✕」「必填」）`，並在契約文件列出凍結清單。真正需要補 `data-track` 的只有 `.chip`（4 個篩選＋4 個訂單狀態）與各頁送出鈕。

## 6. 逐檔變更清單（含建議單一擁有者與衝突風險）

| 檔案 | 動作 | 內容 | 建議擁有者 | 衝突風險 |
|---|---|---|---|---|
| `railway/models.py` | 改 | `UIEvent`（6 必填＋target_id／ui_version／test_phase／data JSONB）、`Feedback`（page_id／rating／comment／created_at）；`event_id` 加 `unique` | **Lead** | **極高**——schema 唯一入口，任何平行改動都會撞 migration |
| `railway/migrations/0002_*.py` | 新增 | 對應上表 | **Lead** | **極高**——多人同時產生會多頭 |
| `railway/admin.py` | 改 | 註冊兩個新模型（唯讀＋篩選） | Lead | 中 |
| `railway/urls.py` | 改 | 新增 `api/events/`、`api/feedback/`、`analytics/` 三條 | **Lead** | **極高**——所有路由註冊點 |
| `railway/context_processors.py` | 改 | 匯出 `page_id`（由 `nav_name` 映射；未列入者給 `unknown`） | **Lead** | **極高**——每頁都吃 |
| `templates/base.html` | 改 | `<meta name="page-id">`、`<meta name="csrf-token">`、載入 tracker.js／feedback.js（＋analytics 只在該頁載 chart.js）、回饋掛載點 | **Lead** | **極高**——14 頁共用外殼；script 順序錯會讓 9 事件全掛 |
| `railway/tracking_api.py` | 新增 | 事件／回饋端點：驗證、`event_id` 去重、400/200、CSRF 策略 | WS-1 | 低（但需 Lead 先在 urls 註冊） |
| `railway/tests_tracking.py` | 新增 | 六欄位缺一→400、重送不新增、rating 枚舉、comment 1–2000 | WS-1 | 低 |
| `railway/analytics.py` | 新增 | 各頁操作次數、功能使用次數、平均 visible_ms、回饋統計聚合 | WS-4 | 低 |
| `railway/analytics_views.py` | 新增 | `/analytics/` 視圖（建議 staff 或 `?token=` 兩種保護擇一） | WS-4 | 低 |
| `railway/tests_analytics.py` | 新增 | 聚合數字對照 | WS-4 | 低 |
| `templates/railway/analytics.html` | 新增 | KPI＋4 類圖表（繼承 base.html） | WS-4 | 低 |
| `templates/partials/_feedback.html` | 新增 | 讚／倒讚＋意見表單（`templates/partials/` 目前不存在，需新建） | WS-3 | 低 |
| `static/js/tracker.js` | 新增 | 9 事件、`performance.now`＋`visibilitychange/pagehide` 記 `visible_ms`、JSON 匯出、`?track=0/debug` | WS-2 | 低 |
| `static/js/feedback.js`、`static/css/feedback.css` | 新增 | 送出狀態、失敗保留輸入、`aria-live` | WS-3 | 低 |
| `static/vendor/chart.umd.min.js` | 新增 | Chart.js UMD（`static/vendor/` 目前不存在）；**不可用 CDN**（全站模板／static 無任何外部 URL） | WS-4 | 低 |
| `templates/railway/*.html`（14 個） | 原則上**不改** | 若堅持補 `data-track` 才改 | **不要分散給 WS-2／WS-3**；若必須改，由 Lead 一次性批量 | **極高**——三個 workstream 同時改必衝 |
| `config/settings.py` | 建議**不改** | CSRF 用 meta/裝飾器解決即可；`CSRF_COOKIE_HTTPONLY=False` 已就緒 | Lead | 中 |
| `requirements.txt`／`package.json`／`render.yaml` | **不改** | 無新依賴；部署設定已完備 | Lead | 低 |

## 7. 風險與地雷（依爆炸半徑排序）

| # | 地雷 | 為何會炸 | 對策 |
|---|---|---|---|
| R1 | 匿名無 `csrftoken`（G1/G2） | 事件 API 一律 403，且因為是 `fetch`／beacon，前端可能靜默失敗 | `base.html` 加 `csrf-token` meta；beacon 用 `csrf_exempt`＋驗 `Origin` |
| R2 | **`CompressedManifestStaticFilesStorage`（DEBUG=0）** | 新增 `tracker.js`／`chart.umd.min.js` 若忘記 `collectstatic`，模板 `{% static %}` 直接 **500**；但本機 `DEBUG=1` 用普通 storage **完全不會報錯** | 部署後必打線上頁面；本機用 `collectstatic --dry-run` 預檢 |
| R3 | `GET /compare/` 無 `ids` → **302** | page_view 掛在導覽「時刻查詢」實際會到 results；compare 的 page_view 可能永遠 0 | 契約明訂 compare 只在成功 render 時記 |
| R4 | 測試資料混入 production（G5） | 免費方案只有一個分支；19 組互訪＋驗收資料會與真實統計同一張表 | 先建 `hw2-dev` 分支（需授權）；否則 `ui_version`／`test_phase` 必填並在報告揭露樣本 |
| R5 | Render 冷啟動 ~60s | 驗收／截圖腳本把 503 誤判成壞站；互訪時第一筆直接失敗 | 任何線上檢查內建 3 次以上重試；互訪前先喚醒 |
| R6 | `occurred_at` 時區 | DB 是 UTC，前端若送 naive 時間 → Django warning／排序錯亂 | 契約要求 ISO8601 帶 `Z`；API 端用 `parse_datetime` 並轉 `timezone.utc` |
| R7 | `event_id` 未設唯一鍵 | 離頁 beacon＋retry 會重複寫入，統計次數虛高 | DB `unique=True`＋`get_or_create` 式去重（回應仍回同一 id） |
| R8 | 每頁回饋重複送出 | 同一人連按讚會灌票 | 以 `(session_id, page_id)` upsert 或前端鎖定 |
| R9 | Neon 連線策略 | `conn_max_age=60`（本機）／Render 設 0；pooler 已開 `DISABLE_SERVER_SIDE_CURSORS` | 維持 Render `DB_CONN_MAX_AGE=0`，勿提高 |
| R10 | `sendBeacon` 內容型別 | beacon 送 `text/plain`／Blob → Django `request.POST` 為空、CSRF 抓不到 | API 讀 `request.body` 解析 JSON；CSRF 走 exempt |
| R11 | Chart.js 需 vendored（G3） | 無 bundler、無 CDN、`static/vendor/` 不存在 → 需手動放入 UMD 檔並 commit | 放 `static/vendor/chart.umd.min.js`，只在 analytics 頁載入 |
| R12 | `?track=debug` 面板公開 | 除錯面板若上線，等於對外洩漏事件內容 | 只在 `DEBUG` 或 `?track=debug`＋staff 時顯示 |

## 8. 驗證指令清單（只列本專案真的有的）

| 指令 | 現在可跑？ | 說明 |
|---|---|---|
| `.venv\Scripts\python.exe manage.py check` | ✅ 現在可跑（已實測 exit 0） | 任何改動後第一關 |
| `.venv\Scripts\python.exe manage.py showmigrations --plan` | ✅ 現在可跑（已實測） | 確認 migration 是否已套用到 Neon |
| `.venv\Scripts\python.exe manage.py makemigrations --check --dry-run` | ✅ 現在可跑（已實測 `No changes detected`） | WS-0 後應短暫轉紅，commit migration 後須回綠 |
| `.venv\Scripts\python.exe manage.py collectstatic --noinput --dry-run` | ✅ 現在可跑（已實測） | 真正的 `npm run build` 會寫 `staticfiles/`，屬產生檔（gitignored） |
| `npm run build` | ⚠ 可跑，但**會寫** `staticfiles/` | ＝ `check`＋`collectstatic`；本次只用 `--dry-run` 驗證 |
| `npm test` | ⚠ 需環境變數（`DATABASE_URL`，本機由載入的 env 檔提供）＋**會寫 `test_neondb`** | `test_neondb` 已存在、`neondb_owner` 有 CREATEDB，前置條件成立；本次未執行 |
| `.venv\Scripts\python.exe manage.py test railway.tests_tracking` | ⛔ 需先建立該檔（WS-1） | 目前不存在 |
| `.venv\Scripts\python.exe scripts\smoke_test.py` | ⛔ 需先 `npm start` 起本機伺服器，且**會實際建立訂單**（寫 production DB） | 本次未執行 |
| `.venv\Scripts\python.exe manage.py check --deploy` | ✅ 現在可跑（3 warnings） | 交付前看一眼即可 |
| `node --check static/js/tracker.js` | ⛔ 檔案尚未建立（WS-2） | 建檔後即可用 |
| `manage.py migrate` | ⛔ 會寫 DB，本次未執行；**只在新 migration 就緒後跑** | Render 部署時會自動跑 |

## 9. 未驗證項目（本次明確沒做，勿當成已通過）

| # | 項目 | 原因 | 建議由誰驗 |
|---|---|---|---|
| U1 | `npm test`／`manage.py test` 實際結果 | 會建立／寫入 `test_neondb`，屬寫 DB 操作 | Lead 在 WS-1 完成後跑 |
| U2 | `scripts/smoke_test.py` 端到端結果 | 需本機 `runserver`，且會建立真實訂單寫 production | Lead 於 P3 整合 |
| U3 | 完整 `npm run build`（真 collectstatic） | 會寫 `staticfiles/`；只跑了 `--dry-run` | Lead 於 P3 |
| U4 | Render 上實際部署的 commit 是否 = 本機 `main` `f1cf0de` | 未查 Render dashboard／Deploy Hook（`docs/TODO.md` 記載自動部署尚未接通） | Lead |
| U5 | Chart.js 具體版本與檔案完整性 | `static/vendor/` 尚不存在，未取得檔案 | WS-4 |
| U6 | Neon `hw2-dev` 分支建立與連線 | 需寫入操作（建立分支），本次只做唯讀查詢；**目前確認不存在** | 需使用者授權後由 Lead 執行 |
| U7 | 事件／回饋 API 的 200／400 實測 | 端點尚不存在 | WS-1 |
| U8 | `/api/stations/` autocomplete 互動 | 未在瀏覽器實際操作 | WS-2 順帶確認 |
| U9 | 大字模式（`?mode=large`／`preferred_font_scale`）與行動版對追蹤／回饋 UI 的影響 | 未做瀏覽器／裝置測試 | WS-3 |
| U10 | `{% static %}` 於 production manifest 下新增檔案的實際行為 | 需部署後才能驗；本機 `DEBUG=1` 不觸發 manifest 檢查 | Lead 於 P3 部署後 |

## 10. 建議的下一步（順序不可換）

1. **WS-0 先解 G1／G2／G4**：`base.html` 加 `csrf-token`／`page-id` meta 與 tracker 掛載點；`context_processors` 凍結 page_id 表；`target_id` 規則寫進 `HW2_EVENT_CONTRACT.md`。
2. **同批決定 G5**：建 `hw2-dev` 分支（需授權）或拍板用 `ui_version` 標記並寫入報告。
3. **G3 提前拍板**：analytics 是否公開一區圖表（影響匿名能否示範 `chart_change`）。
4. WS-1／WS-2／WS-3 才可平行；`templates/railway/*.html` 一律不交給平行 workstream。
