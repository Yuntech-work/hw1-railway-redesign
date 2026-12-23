# 介面設計 HW2（第 13 組臺鐵 Redesign）— 多智能體工作計畫

> 本文件是本專案 AI agent 協作的唯一事實來源。開始任何開發或修改前先讀完；里程碑完成、範圍變更或計畫調整後，執行 `/agents-work update` 更新，並在「變更紀錄」追加一筆。
>
> 最後更新：2026-12-04 22:15 ｜ 模式：update ｜ 目前 phase：P4→定稿 ｜ 狀態：WS-0～WS-6／RV-1 完成、12/4 收尾（清理／重算／截圖／簡報／PDF／commit）完成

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
| WS-6 互訪佐證 | **done（2026-12-03 23:05）：18／18 組＋範例站，52 張截圖、SHA256 無重複、scripts/check_evidence.py PASS；例外 1 筆（G18 首頁即登入牆，partial，表 A-2 E001）；回饋已於 12/3 23:35 由四位組員逐列覆核** | Lead＋4 subagent＋組員 | 2026-12-03 23:05 |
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

1. **12/4 收尾已完成**：清理 0 筆 → `hw2_stats.py --phase real`（N=455／19 sessions／6 回饋／6 讚 0 倒讚）→ 重拍 `assets/hw2/fig1,fig2,fig4,fig5,fig6`（1560px 寬、含 KPI＋對應卡、左上角註記 22:06）→ `report_hw2.py` 產 33 頁 PPTX → PowerPoint COM 出 33 頁 960×540pt PDF → `check_evidence.py` PASS。fig3 無對應卡片，維持無檔（報告 P11 用原生圖表）。
2. **待使用者動作**：課程平台上傳／提交請使用者本人按；22:00 後若仍有他組來訪，資料會再變，需重跑 stats → 截圖 → report → PDF 才算新定稿。
3. 12/5 評分表逐列對照＋上台排練；12/6 繳交 `output/介面設計_HW2_使用者行為統計分析報告_第13組.pptx/.pdf`。
4. 若 12/5 前有新增真實資料：先跑清理想 dry-run，再依序 stats → 截圖 → report → PDF → check_evidence → commit/push。
5. Render 部署仍須使用者手動按；agent 無部署密鑰。

### 已知風險 / 阻塞

- ~~`.env.local` 被 CC Safety Net 封鎖~~ → **已解決（2026-12-02 00:35）**：使用者自行補上 `HW2_DEV_DATABASE_URL`，Lead 驗證 dev 分支可連、migration 已套、與 production 隔離；本機開發改用 `$env:HW2_USE_DEV_DB='1'`，production 只收真實與正式驗收資料。
- **Git push 憑證未驗證**：`git ls-remote` 可讀（repo 公開），但 push 需要寫入權限；P3 部署前必須確認 `git push origin main` 成功，否則 Render 手動部署拿不到新 commit。
- ~~互訪佐證是關鍵路徑（12/4 硬截止）~~ → **12/3 22:43–23:05 已完成 18／18（52 張截圖，check_evidence PASS）**；剩下組員覆核（docs/HW2_VISIT_REVIEW.md，12/4 12:00 前）。
- **真實資料量偏少（12/3 23:40 purge 後）**：real 事件 167→**70 筆／5 sessions**（單一 session 佔 53 筆＝76%，分佈極偏）；feedback 13→**2 筆**（皆真實：第 3、4 組，compare 頁）。12/4 需請他組持續來訪，目標 sessions ≥15，否則簡報 N 會很小。
- **Render 自動部署未接通**：部署需使用者手動按；agent 無部署密鑰。
- **production 用 manifest 靜態檔 storage**：新增 `static/**` 後必跑 `npm run build`＋打線上頁面；本機 DEBUG 不會報錯。
- **匿名事件 403 已解**（WS-0 實測匿名頁 `csrf_meta/cookie` 皆有）；beacon 端點仍須驗 Origin（WS-1）。
- **時間**：12/1 起算 6 天；WS-5 簡報不可等 P3 才開始（WS-4 完成即啟動）。

## 8. 變更紀錄

- 2026-12-01：init — 依 `docs/plans/hw2.md` 建立協作計畫（init）。
- 2026-12-01：update — 使用者核准計畫、授權 Neon `hw2-dev` 分支、互訪改為 12/3 由 4 個瀏覽器 subagent 執行、PPT 由程式產生；P0→P1（update）。
- 2026-12-01：update — 併入技術稽核結論（匿名 CSRF 缺失、manifest storage、Neon 單分支、target_id 無 id、chart_change 無落點），WS-0 擴充 base.html／target_id 清單，新增 D11／D12 與風險項（update）。
- 2026-12-01 22:45：**P1→P2**。WS-0 完成（UIEvent／Feedback 模型＋migration 0002、page_id 映射、base.html 的 csrf/page-id/ui-version/test-phase/track-debug/events-api/feedback-api meta、feedback 掛載點與 partial placeholder、urls 三條路由、501 骨架、Admin 唯讀註冊）；`scripts/ws0_gate.py` PASS；migration 0002 已套 production。建立 Team 任務 task-1～task-4 並派出 4 位 Builder（ws1-api／ws2-tracker／ws3-feedback／ws4-analytics）。建立 Neon `hw2-dev` 分支（br-green-boat-aoyyjb10）與 12/3 09:00 定時任務。使用者提供組員名單與 12/3 0900–1200 互訪時段（update）。
- 2026-12-03 23:05：**WS-6 執行完成（18／18）**。4 個瀏覽器 subagent（visit-a～d）各自用獨立 ego task space，自 pptx 第 4–5 頁讀取網址、只在記憶體使用；18 組＋範例站共 52 張截圖入庫、check_evidence.py PASS、VISIT_LOG 表 A-1 18 列／表 B-1 4 列／A-2 E001 已填；G18 為登入牆記 partial。回饋待組員逐列覆核（update）。
- 2026-12-03 23:40：組員覆核全數通過（0 修改，VISIT_LOG 移除待覆核標記、新增 docs/HW2_VISIT_REVIEW.md）；依使用者授權執行資料清理：7 筆 E2E／驗收回饋＋2 筆測試留言（#10「哈哈」、#11「67 67 67 !!!」）＋97 筆 12/1–12/2 real 事件已刪除，剩 real 70 筆／5 sessions、feedback 4 筆；12/3 09:00 定時任務延遲至 22:43 才執行（機器未開機），已於當晚完成（update）。
- 2026-12-03 23:50：依組員授權刪除 RV-4 交叉審查測試回饋 #4／#5，production feedback 剩 2 筆真實回饋（第 3、4 組）；real 事件維持 70 筆／5 sessions，等 12/4 他組來訪（update）。
- 2026-12-03 23:47：**簡報試排（附錄 A/B 實裝）**。report_hw2.py 重跑後 18 組截圖自動進附錄 A-2～A-8、範例站 4 張進 B-1；33 頁、邊界 PASS。修 3 項：①B-1 縮圖標籤改用真實檔名（原寫死 03-op-search／04-feedback-done，實際為 03-op-chart／04-feedback）並改挑 01／02／05／08 兩位操作者 ②A-9 例外表欄寬、字級、列高（原「補齊」欄被擠成直排）③KPI 回饋率公式補 ×100。**未覆蓋 output/ 正式檔**，待 12/4 凍結後 stats→report→PDF 一次產出（update）。
- 2026-12-04：**P4 改用 ARCH-1 draw.io 系統資料流圖（簡化版）**。新增 `assets/hw2/arch1-system-flow.drawio`／`.png`（5 步：瀏覽→查詢／訂票→按讚／留言→寫入資料庫→統計與報告；給不熟悉專案的人看），另存完整技術版 `arch1-system-flow-detail.drawio`／`.png` 備查；`build/report_hw2.py` P4 改嵌入簡化版，找不到 PNG 時 fallback 回原方塊圖；33 頁不變、bounds PASS，P4 已用 1920×1080 渲染檢查。同步更新 `assets/hw2/README.md`、`docs/HW2_REPORT_PLAN.md`（變更紀錄）。
- 2026-12-03 23:56：**排版草稿 PDF 產出（給組員看排版）**。依使用者指示修掉試排自查發現的 4 個版面問題：①附錄 A 卡片文字上限 44／58 → 86／124 字（原本回饋意見被截成半句）②A-9 例外紀錄由 5 欄表格改為卡片式（原「狀況／處理」擠成 4–5 行溢出列高、「補齊」欄被壓成直排）③B-1／B-2 佐證欄改顯示檔名（原本只看到 `evidence/example-si…` 前綴）④A-9 的 ☐ 改為「尚缺：」標籤。`build/report_hw2.py` 新增 `_short_shots()`。草稿：`output/_draft/HW2_報告_排版草稿_20261203.pdf`（33 頁、2.1 MB、16:9，內容為 12/3 23:43 資料 N=70），**output/ 正式檔仍未覆蓋**；`output/_draft/` 於 12/4 產生正式檔後刪除、不進 commit（update）。
- 2026-12-05：**新增書面版 Word 報告（45 頁）**。依使用者指示把 33 頁文件版改寫成書面報告：`build/report_hw2_docx.py`＋`build/docxreport/`（kit／data／front／body／appendix），只讀 `build/hw2_stats.json`、`docs/HW2_VISIT_LOG.md`、`assets/`、`evidence/`，不重算數字；PDF 由 Word COM 匯出。輸出 `output/介面設計_HW2_使用者行為統計分析報告_第13組_書面報告.docx`／`.pdf`。內容與 33 頁版同源，但把投影片語句改寫成連續敘述，附錄 A-1 改橫向總表、A-2 併收 44 張截圖、附錄 C 補 SQL 與產生器表；線索 3 依樣本量改寫為「失敗樣本僅 1 筆、不足以下結論，改法降 P2」。`docs/HW2_REPORT_PLAN.md` 新增 §11（update）。
- 2026-12-04 22:15：**12/4 正式收尾（P4→定稿）**。清理：測試標記回饋 0 筆（總回饋 6）、12/3 前 real 事件 0 筆（real 總 455），dry-run 執行前後皆 0 筆。最終 KPI：real 事件 455 筆／19 sessions／回饋 6 筆（6 讚、0 倒讚、按讚率 100.0%）、有效 page_duration n=129；fig2 九類為頁面瀏覽 137／導覽點擊 35／按鈕點擊 77／搜尋 9／篩選變更 25／圖表切換 0／頁面停留 129／表單驗證失敗 1／通過 42；fig3 nav_click 35（前四 7／6／5／5）；fig4 各頁有效 n：results 43、home 28、search 15、fares 15、status 7、compare 5、my_bookings 5、signup 3、login 2、ticket 2、carriage 1、passenger 1、profile 1、complete 1。重拍 `assets/hw2/fig1,fig2,fig4,fig5,fig6`（1560×1268–1314、含 KPI 與對應圖表卡、左上角「第 13 組｜擷取 2026-12-04 22:06｜/analytics/」），fig3 保持無檔；admin-page-duration／feedback-form／feedback-success 三張 UI 佐證未動。產出 `output/介面設計_HW2_使用者行為統計分析報告_第13組.pptx`（9.3 MB）與 `.pdf`（2.7 MB）：33 頁、33/33 備忘稿、bounds PASS、A-2～A-8 共 36 張截圖（18 組×2）、A-9 有 E001、B-1 4 張；PDF 33 頁、960×540pt。`check_evidence.py` PASS（52 張未動）；`output/_draft/` 已刪除；HW2_VISIT_LOG 今日無新互訪故未改。commit：9ba6184d5deaf495eb97aba91d96becd52cd0969（本筆收尾；hash 由後續 docs commit 補記）（update）。
- 2026-12-07：**成品路徑統一**。HW2 三份成品（文件版／投影版／書面版）集中到 `output/hw2/`；`build/report_hw2.py`（`--out` 預設）、`build/report_hw2_projection.py`（`OUT_DEFAULT`）、`build/report_hw2_docx.py`（`OUT`）與 `docs/HW2_REPORT_PLAN.md` §10／§11、`docs/plans/hw2.md`、`docs/HW2_HANDOFF.md` 的路徑同步改為 `output/hw2/`，避免重跑寫回 `output/` 根目錄而分岔（update）。
- 2026-12-22：**期末專題網站修正與成果簡報（P5→定稿）**。依使用者回饋（16 筆）與作業二事件紀錄修正七項：滾動 15 天班次＋最近有班次日預設、新增斗六站與分組下拉、結果頁 facet 筆數／已套用條件／空狀態替代日期、第一班與比較頁排除售完班次、票價頁只列有資料站與空狀態、大字模式 fs-large 與首頁檢視模式列、tracker result_count 改讀總數；新增 migration 0003 清掉 production 遺留欄位並跑 seed_demo（17 站、3120 班次、推薦班次）；98 tests OK、DEBUG=0 11 路由 PASS、smoke_test OK；新增 build/report_final.py、scripts/final_stats.py、output/final/*.pptx|pdf、assets/final/before|after-local 與 docs/FINAL_PROJECT.md；commit 7288289、13334b9、bb6a610 已 push（Render 自動部署未接通，需手動 Manual Deploy）。
- 2026-12-22：**期末簡報截圖去翻譯懸浮球並重出簡報**。新增 `build/retouch_final.py`、`build/final_retouch_plan.md`、`assets/final/report-clean/`（15 張報告用圖，12 張已局部修掉瀏覽器擴充翻譯懸浮球，原圖保留）；`build/report_final.py` 改讀 `report-clean/`；重出 `output/final/*.pptx|pdf`（15 張媒體全數對應 clean 圖）；`docs/FINAL_PROJECT.md` 補註。commit b99c476。
