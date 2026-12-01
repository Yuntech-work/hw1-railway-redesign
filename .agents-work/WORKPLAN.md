# 介面設計 HW2（第 13 組臺鐵 Redesign）— 多智能體工作計畫

> 本文件是本專案 AI agent 協作的唯一事實來源。開始任何開發或修改前先讀完；里程碑完成、範圍變更或計畫調整後，執行 `/agents-work update` 更新，並在「變更紀錄」追加一筆。
>
> 最後更新：2026-12-01 22:45 ｜ 模式：update ｜ 目前 phase：P2（平行開發） ｜ 狀態：WS-0 完成、WS-1～WS-4 進行中、12/3 互訪已排程

## 1. 專案快照

- 目標：在期中專題網站（臺鐵乘車資訊服務 redesign）加入使用者行為偵測、使用者回饋、Neon 落地與統計視覺化，並產出作業二成果簡報。
- 型態：既有 codebase 增量（Django 5.2 + Neon PostgreSQL 18 + Render，前端原生 HTML/CSS/JS）
- 主要入口：`manage.py`、`railway/`（Django app）、`templates/`、`static/`、`config/`
- 工作目錄：`E:\YunTech\三上\介面設計\hw1`
- 需求與計畫：`sources/hw2/作業二(2).pptx`、`docs/plans/hw2.md`（Plan baseline）、`docs/HW2_ANALYSIS.md`

### 驗證指令（每條都要有依據，來源見右欄）

| 用途 | 指令 | 來源 | 狀態 |
|---|---|---|---|
| 環境自檢 | `.venv\Scripts\python.exe manage.py check` | Django 標準 | 可執行 |
| 建置（check＋collectstatic） | `npm run build` | `package.json` scripts.build | 可執行（會寫 `staticfiles/`） |
| 單元測試（全部） | `npm test` | `package.json` scripts.test | 需 DATABASE_URL；會寫 `test_neondb`（已存在）；稽核未執行 |
| 只跑單一測試模組 | `.venv\Scripts\python.exe manage.py test railway.tests_tracking` | Django 慣例（新模組將建立） | M2 後可用 |
| Migration 漂移檢查 | `.venv\Scripts\python.exe manage.py makemigrations --check --dry-run` | Django 標準 | 可執行（唯讀） |
| 端到端 smoke | `.venv\Scripts\python.exe scripts\smoke_test.py` | 既有腳本（README） | 需先 `npm start`；會建立真實訂單寫 production；稽核未執行 |
| 靜態檔預檢 | `.venv\Scripts\python.exe manage.py collectstatic --noinput --dry-run` | Django 標準 | 可執行（稽核實測 exit 0） |
| 前端語法檢查 | `node --check static/js/tracker.js` | Node 內建 | 檔案建立後可用 |
| 簡報產生 | `.venv\Scripts\python.exe build\report_hw2.py` | 新腳本（M5 建立） | M5 後可用 |

## 2. Plan baseline

- 來源：`docs/plans/hw2.md`（v1，2026-12-01，**待使用者確認**）
- 目標與成功標準：9 種事件＋回饋＋Neon 落地（25）、統計視覺化可追溯（20）、互訪與範例站佐證（25）、成果簡報與上台（30），12/6 繳交
- 範圍：見計畫 §2（只增量，不重寫網站）
- 里程碑：M0 計畫（12/1）→ M1 地基（12/1–2）→ M2 平行開發（12/2–3）→ M3 部署上線收資料（12/3）→ M4 互訪佐證截止（12/4）→ M5 簡報與審查（12/5）→ M6 繳交（12/6）
- 關鍵決策：D1 課堂事件契約、D2 `?track=` 參數、D3 context processor 決定 page_id、D4 sendBeacon＋event_id 去重、D7 Neon 分支隔離或 `test_phase` 標記（待授權）、D8 圖表以 `/analytics/` 截圖、D9 python-pptx 產生器、D11 匿名 CSRF 通道、D12 公開唯讀 analytics 區
- 主要風險：互訪與資料蒐集是關鍵路徑、Render 冷啟動／自動部署未接通、19 組網址機密、測試資料污染、多 agent 同檔衝突
- 已決議（2026-12-01 使用者核准）：① 計畫核准 ② 授權建立 Neon `hw2-dev` 分支 ③ 互訪改由 **4 個瀏覽器 subagent 於 12/3 執行**（組員覆核回饋） ④ PPT 由 python-pptx 程式產生

## 3. Workstreams

> 寫入範圍互斥；共用／高衝突檔案只由單一 owner 修改。角色只有 Lead／Builder／Reviewer。

| ID | 目標 / 交付物 | 寫入範圍 | 讀取依賴 | blocked_by | 驗收 | Owner |
|---|---|---|---|---|---|---|
| WS-0 | 地基：資料模型＋migration、事件契約、page_id 對應、base 模板（csrf-token／page-id meta、掛載點）、target_id 凍結清單、路由、Admin | `railway/models.py`、`railway/migrations/`、`railway/urls.py`、`railway/admin.py`、`railway/context_processors.py`、`templates/base.html`、`templates/railway/*.html`（僅限補 `data-track`，由 Lead 一次批量）、`railway/tracking_api.py`（501 骨架）、`railway/analytics_views.py`（501 骨架）、`docs/HW2_EVENT_CONTRACT.md` | 計畫、`docs/HW2_GAP_AUDIT.md` | — | `manage.py check`＋`makemigrations --check --dry-run` 通過；匿名頁 GET 有 `csrftoken`；契約凍結 | Lead |
| WS-1 | 事件與回饋 API：驗證、去重、400/200、CSRF | `railway/tracking_api.py`、`railway/tests_tracking.py` | WS-0 契約 | WS-0 | `manage.py test railway.tests_tracking` | Builder |
| WS-2 | 前端事件追蹤：9 事件、page_view、可見時間、除錯面板、JSON 匯出 | `static/js/tracker.js`（**不改 templates**） | WS-0 契約（target_id 凍結清單）、`templates/base.html` meta | WS-0 | `node --check`＋9 事件瀏覽器清單 | Builder |
| WS-3 | 回饋 UI：讚／倒讚＋意見、無障礙、失敗保留輸入 | `static/js/feedback.js`、`static/css/feedback.css`、`templates/partials/_feedback.html` | WS-0 掛載點 | WS-0 | `node --check`＋4 情境瀏覽器清單 | Builder |
| WS-4 | 統計聚合＋`/analytics/` 視覺化（公開唯讀區＋staff 完整區；KPI、5 圖、匯出） | `railway/analytics.py`、`railway/analytics_views.py`、`templates/railway/analytics.html`、`static/js/analytics.js`、`static/vendor/chart.umd.min.js`、`railway/tests_analytics.py` | WS-1 資料 | WS-1 | `manage.py test railway.tests_analytics`＋數字與 SQL 一致 | Builder |
| WS-5 | 統計匯出＋簡報產生器（正文＋附錄 A/B） | `scripts/hw2_stats.py`、`build/report_hw2.py`、`build/hw2_stats.json`、`assets/hw2/`、`output/` | WS-4、`docs/HW2_REPORT_PLAN.md` | WS-4 | 產生成功＋`office_render` 檢查無破版 | Builder |
| WS-6 | 互訪與範例站佐證：**12/3 由 4 個瀏覽器 subagent 執行 18 組＋範例站**，截圖入庫、寫紀錄列；組員覆核回饋 | `evidence/`、`docs/HW2_VISIT_LOG.md`、`scripts/check_evidence.py` | 作業二 pptx 內 19 組清單（機密） | — | `python scripts/check_evidence.py` 全綠 | Lead＋4 subagent＋組員 |
| RV-1 | 獨立審查：規格符合度、隱私、範圍、回歸 | `docs/HW2_REVIEW.md`（其餘唯讀） | 全部 | WS-1..WS-5 | 審查表＋blocking 清零 | Reviewer |

### 完成定義（DoD）

- **WS-0**：新增 `UIEvent`／`Feedback` 模型與 migration；`docs/HW2_EVENT_CONTRACT.md` 定義 9 種事件、page_id 對照、target_id 命名、data 欄位與錯誤碼；`base.html` 有 `<meta name="page-id">`、`<meta name="csrf-token">`、tracker／feedback 掛載點；`urls.py` 三條路由可解析。交接：契約文件＋模型欄位表。
- **WS-1**：六個必填欄位缺一即 400；`event_id` 重複不新增；回饋 rating 枚舉／意見 1–2000 字；成功回 `{success:true,id}`；測試涵蓋正反例。交接：API 路徑與錯誤碼表。
- **WS-2**：9 種事件在本機可產生並送達 API；`pagehide` 時 page_duration 不遺失；搜尋只記長度與筆數；`?track=0` 完全停用；除錯面板可看事件表與匯出 JSON。交接：事件清單截圖。
- **WS-3**：每頁可回饋；送出中停用、成功顯示 id、失敗保留輸入；鍵盤可操作、有 aria-live 狀態。交接：四情境截圖。
- **WS-4**：KPI＋四類圖表；每張圖下方標註資料區間與樣本數；另有表格與 CSV/JSON 匯出；僅 staff 可看。交接：`build/hw2_stats.json`。
- **WS-5**：簡報正文 14–18 頁＋附錄 A/B；每頁對應評分細項；圖片來源可追溯 `evidence/` 或 `assets/hw2/`。交接：`output/*.pptx`。
- **WS-6**：19 組＋範例站每筆都有紀錄表列與截圖；檔名規則一致；無重複截圖；不含他人機密網址。交接：`docs/HW2_VISIT_LOG.md`。

## 4. 高衝突檔案與順序

| 檔案 / 目錄 | 為什麼衝突 | 單一 owner | 修改時機 |
|---|---|---|---|
| `railway/models.py`、`railway/migrations/` | schema 共用，改動不可平行 | Lead | 僅 P1（之後變更需 Lead 仲裁＋新 migration） |
| `railway/urls.py` | 所有路由註冊點 | Lead | 僅 P1（新路由先申請） |
| `templates/base.html` | 所有頁面共用外殼、script 載入順序 | Lead | 僅 P1 |
| `railway/context_processors.py` | page_id 對應表，前後端都要讀 | Lead | 僅 P1 |
| `railway/tracking_api.py`、`railway/analytics_views.py` | 骨架由 Lead 給，實作轉交 | Lead→WS-1／WS-4 | P1 交棒後不得再改 |
| `staticfiles/`、`static/` 收集目錄 | collectstatic 產物 | Lead | 只在 P3 整合時執行 |
| `requirements.txt`、`package-lock.json`、`render.yaml` | 依賴與部署設定 | Lead | 需要時提請，禁止各 workstream 自行修改 |
| `output/` | 交付物 | WS-5 | M5 |

## 5. 協作協定（本案）

- **任務生命週期**：`list → get → claim(帶目前 revision) → 實作 → 自我驗收 → complete`；受阻時回報並 release 或 reopen，不要放著卡住。
- **寫入紀律**：只寫自己 workstream 的路徑；讀別人範圍可以，要改就發訊息給 owner 或 Lead，不自行擴大範圍。
- **通訊**：只有「需要對方動作」才發訊息；不輪詢、不重複催。回報固定格式：① 改了哪些檔 ② 跑了哪些驗證與結果 ③ 阻塞 ④ 下一步。
- **審查**：每個 workstream 由非作者審查（diff＋驗收指令輸出）；blocking 問題必修，非 blocking 記入 WORKPLAN 風險。
- **同步點**：契約變更、schema 變更、`urls.py`／`base.html` 變更、依賴升級、phase 切換——一律先找 Lead。
- **等待**：等工作時不要 sleep/poll，直接結束該回合，讓完成通知喚醒。
- **能力現況**：已啟用 Agent Teams 任務板（task-1～task-4）。Builder：ws1-api（WS-1）、ws2-tracker（WS-2）、ws3-feedback（WS-3）、ws4-analytics（WS-4）。Reviewer 於 WS 完成後指派非作者。
- **組員名單（2026-12-01 使用者提供）**：曾宥綸 B11317017、吳嘉恩 B11317032、陳柏宏 B11317040、王慈文 B11317042（互訪紀錄「操作者」欄位用）。
- **硬禁止**：不改 `sources/`；不 `git commit` 機密（19 組網址、`.env.local`）；不捏造事件或統計數字；不重寫網站；不並行跑 migration／collectstatic；不對 production DB 跑破壞性 SQL；不把任何密鑰寫進 repo；**任何 workstream 不得修改 `templates/railway/*.html`**（只有 Lead 在 WS-0 一次批量補 `data-track`）。

## 6. 開發流程與閘門

| Phase | 進入條件 | 可平行工作 | 退出閘門（指令＋標準） | 負責 |
|---|---|---|---|---|
| P0 Baseline | 計畫待確認 | — | 本文件＋`docs/plans/hw2.md` 完成並自檢；使用者核准 | Lead |
| P1 Foundation | P0 核准 | 不並行 | `manage.py check` 通過；`makemigrations --check --dry-run` 無漂移；契約凍結 | Lead |
| P2 Parallel build | P1 退出 | WS-1、WS-2、WS-3 並行（WS-4 等 WS-1；WS-5 等 WS-4） | 每個 WS 的局部驗收指令全綠 | Builders |
| P3 Integration | WS-1..WS-4 完成 | 有限（僅 Lead 修整合） | `npm run build` → `npm test` → `scripts\smoke_test.py` → 線上 9 事件＋回饋＋analytics 驗收 | Lead |
| P4 Hardening | P3 退出 | WS-5、WS-6、RV-1 | PPT `office_render` 無破版；`check_evidence.py` 全綠；RV-1 無 blocking；評分表逐列打勾 | Lead＋Reviewer |

## 7. 目前狀態

| 項目 | 狀態 | 負責 | 最後更新 |
|---|---|---|---|
| P0 Baseline | done（2026-12-01 核准） | Lead | 2026-12-01 |
| 技術落差稽核 | done（`docs/HW2_GAP_AUDIT.md`） | audit | 2026-12-01 |
| 簡報／佐證規劃 | done（`docs/HW2_REPORT_PLAN.md`） | report | 2026-12-01 |
| **WS-0 地基** | **done（閘門 PASS：check＋無 migration 漂移＋匿名頁 csrf_meta/page_meta/cookie 全有）** | Lead | 2026-12-01 |
| Neon `hw2-dev` 分支 | **ready**（`br-green-boat-aoyyjb10`，host `ep-calm-hall-aoku4y99-pooler`）；使用者已於 `.env.local` 補 `HW2_DEV_DATABASE_URL`，Lead 驗證：連線成功、`0002_feedback_uievent` 已套、隔離正確（dev 0 筆 / production 142 筆）、`ws0_gate.py` PASS、dev 寫入→刪除測試 OK。用法：`$env:HW2_USE_DEV_DB='1'` | Lead | 2026-12-02 00:35 |
| WS-1 事件／回饋 API | **done（44 tests OK，Lead 複跑確認；審查 PASS）**、task-1 completed | ws1-api | 2026-12-01 23:15 |
| WS-2 前端追蹤 | **done（node --check OK、9 事件瀏覽器實測、RV-2 PASS 0 blocking）；task-2 completed** | ws2-tracker | 2026-12-01 23:10 |
| WS-3 回饋 UI | **done（node --check OK、四情境＋真實 API 200、Lead 實測 Feedback #1）；task-3 completed** | ws3-feedback | 2026-12-01 23:30 |
| WS-4 統計視覺化 | **done（32 tests OK，Lead 複跑確認）；Chart.js v4.4.1 vendored（205,399 bytes，無 CDN）；task-4 completed** | ws4-analytics | 2026-12-01 23:10 |
| WS-5 統計匯出＋簡報 | **done（v2）：33 頁 PPTX＋PDF、8 張真實截圖、表格緊湊化、字色修正、圖說標「截圖階段」；33/33 自檢 PASS、bounds PASS、200 DPI 抽查 P9/P13/P15/A-1 無破版。12/3–12/4 資料進來後重跑即可（先 stats → 再截圖 → 再產生）** | ws5-report | 2026-12-02 00:12 |
| WS-6 互訪佐證 | **已排程**：`schedule-ee761342-8875-415b-9977-1e550ae77323` → 2026-12-03 09:00（Asia/Taipei）自動觸發本 session；evidence 目錄 G01–G19（無 G13）＋example-site 已建 | Lead＋4 subagent＋組員 | 2026-12-01 |
| RV-1 獨立審查 | **done：WS-1 PASS／WS-2 PASS(RV-2)／WS-3 PASS(RV-4)／WS-4 PASS(RV-3)；0 blocking，非 blocking 已修或列入報告限制** | Lead＋3 位非作者 | 2026-12-01 23:45 |
| P3 整合 | **done（線上驗收 PASS）**：`77d9a6a` 部署成功（首次 build 因 Chart.js `sourceMappingURL` 失敗，已修）；`scripts/acceptance_check.py --phase acceptance` → 9 事件 200、去重、回饋四情境、`/analytics/` 200、Neon 讀回 9/9；assets/hw2 8 張截圖已補、PPT 33 頁重出 | Lead | 2026-12-01 23:58 |

### 互訪分配（2026-12-03 09:00–12:00，5/5/4/4）

| 操作者 | 組別 | evidence |
|---|---|---|
| 曾宥綸／B11317017 | G01–G05（第 1–5 組） | `evidence/visit/G01..G05/` |
| 吳嘉恩／B11317032 | G06–G10（第 6–10 組） | `evidence/visit/G06..G10/` |
| 陳柏宏／B11317040 | G11、G12、G14、G15（第 11、12、14、15 組） | `evidence/visit/G11,G12,G14,G15/` |
| 王慈文／B11317042 | G16–G19（第 16–19 組） | `evidence/visit/G16..G19/` |
| 曾宥綸＋陳柏宏 | 課堂範例站 `https://my-campus-web.onrender.com`（≥4 張截圖） | `evidence/example-site/` |

### P3 線上驗收結果（2026-12-01 23:5x）
- commit `77d9a6a` 部署成功；Render 首次 build 失敗原因＝vendored Chart.js 檔尾 `sourceMappingURL` 指向不存在的 map（RV-3 N5），移除後 `DEBUG=0 collectstatic` 378 post-processed、`scripts/prod_render_check.py` 11 路由全 200。
- `acceptance_check.py --phase acceptance`：9 種事件全 200、重送回 200 duplicated=true、回饋讚/倒讚 200、空白/超長 400、`/analytics/` 200、Neon 讀回 9/9 同一 event_id。
- `assets/hw2/` 已補：fig1/fig2/fig4/fig5/fig6（`?phase=real&track=0` 截圖，N 與 hw2_stats.json 一致）、admin-page-duration、admin-uievent-detail、feedback-form、feedback-success。
- 待辦：12/3 互訪 → 12/4 凍結前 `purge_test_feedback.py`＋`purge_test_events.py --before 2026-12-03T00:00+08:00` → 重跑 stats/report（截圖順序：先 stats 再截圖，避免 N 漂移）。

### 下一步（3–7 條）

1. WS-1～WS-4 平行完成（in progress）→ Lead 逐項跑驗收指令（test／node --check／頁面 Zoo）與非作者交叉審查。
2. WS-1 完成後：E2E 以 `HW2_TEST_PHASE=dev` 本機驗 9 事件＋回饋四情境；再跑 `npm run build`（Lead 唯一可執行）確認 manifest storage 不會 500。
3. WS-4 完成後：派 WS-5（`scripts/hw2_stats.py`＋`build/report_hw2.py`）做統計匯出與 PPT 產生器（12/5 前出草稿）。
4. **P3 部署**：commit＋push（`origin/main`）→ 通知使用者按 Render Deploy → 線上驗收 9 事件＋回饋＋/analytics/＋Neon 讀回同一 event_id。
5. 12/3 09:00 定時任務自動執行互訪；12/3 下午～12/4 上午組員覆核回饋文字、補件；12/4 23:59 資料凍結。
6. 12/4 凍結後：`purge_test_feedback.py --yes`、`purge_test_events.py --before 2026-12-03T00:00+08:00 --yes` → `hw2_stats.py --phase real` → 截 `assets/hw2`（`?phase=real&track=0`）→ `report_hw2.py` → `office_convert` 出 PDF → commit。
7. 12/5 評分表逐列對照＋排練；12/6 繳交（檔名 `介面設計_HW2_使用者行為統計分析報告_第13組.pptx/.pdf`）。

### 已知風險 / 阻塞

- ~~`.env.local` 被 CC Safety Net 封鎖~~ → **已解決（2026-12-02 00:35）**：使用者自行補上 `HW2_DEV_DATABASE_URL`，Lead 驗證 dev 分支可連、migration 已套、與 production 隔離；本機開發改用 `$env:HW2_USE_DEV_DB='1'`，production 只收真實與正式驗收資料。
- **Git push 憑證未驗證**：`git ls-remote` 可讀（repo 公開），但 push 需要寫入權限；P3 部署前必須確認 `git push origin main` 成功，否則 Render 手動部署拿不到新 commit。
- **互訪佐證是關鍵路徑**（12/4 硬截止）：已排程 12/3 09:00；若目標站冷啟動失敗，走例外表 A-2，不刪列。
- **Render 自動部署未接通**：部署需使用者手動按；agent 無部署密鑰。
- **production 用 manifest 靜態檔 storage**：新增 `static/**` 後必跑 `npm run build`＋打線上頁面；本機 DEBUG 不會報錯。
- **匿名事件 403 已解**（WS-0 實測匿名頁 `csrf_meta/cookie` 皆有）；beacon 端點仍須驗 Origin（WS-1）。
- **時間**：12/1 起算 6 天；WS-5 簡報不可等 P3 才開始（WS-4 完成即啟動）。

## 8. 變更紀錄

- 2026-12-01：init — 依 `docs/plans/hw2.md` 建立協作計畫（init）。
- 2026-12-01：update — 使用者核准計畫、授權 Neon `hw2-dev` 分支、互訪改為 12/3 由 4 個瀏覽器 subagent 執行、PPT 由程式產生；P0→P1（update）。
- 2026-12-01：update — 併入技術稽核結論（匿名 CSRF 缺失、manifest storage、Neon 單分支、target_id 無 id、chart_change 無落點），WS-0 擴充 base.html／target_id 清單，新增 D11／D12 與風險項（update）。
- 2026-12-01 22:45：**P1→P2**。WS-0 完成（UIEvent／Feedback 模型＋migration 0002、page_id 映射、base.html 的 csrf/page-id/ui-version/test-phase/track-debug/events-api/feedback-api meta、feedback 掛載點與 partial placeholder、urls 三條路由、501 骨架、Admin 唯讀註冊）；`scripts/ws0_gate.py` PASS；migration 0002 已套 production。建立 Team 任務 task-1～task-4 並派出 4 位 Builder（ws1-api／ws2-tracker／ws3-feedback／ws4-analytics）。建立 Neon `hw2-dev` 分支（br-green-boat-aoyyjb10）與 12/3 09:00 定時任務。使用者提供組員名單與 12/3 0900–1200 互訪時段（update）。