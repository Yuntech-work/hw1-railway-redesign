# 作業二開發計畫｜使用者行為偵測、回饋與統計視覺化

- 版本：v1.1 ｜ 日期：2026-12-01 ｜ 狀態：**已核准（2026-12-01）**，進入 M1 開發
- 需求來源：`sources/hw2/作業二(2).pptx`（12 頁）、`介面設計_Week10.pptx`、`介面設計 Week11｜行為紀錄的雲端資料流程(1).pptx`、`使用者行為偵測資料統計可視化.pptx`
- 本組：第 13 組「臺鐵乘車資訊服務重新設計」，線上 https://railway-redesign.onrender.com/
- 既有基礎：Django 5.2 + Neon PostgreSQL 18 + Render；12 個功能頁、會員與訂票流程、Admin、smoke test 已完成

## 1. 目標與成功標準

| ID | 目標 | 對應評分 | 成功標準 |
|---|---|---|---|
| G1 | 線上網站可偵測 9 種使用者行為事件並寫入 Neon，且可讀回驗證 | 偵測 10 + DB/部署 10 | 同一 event_id 在 API 回應、Django Shell、Neon SQL 三處對得起來 |
| G2 | 每頁具備按讚／倒讚＋文字意見回饋，資料落地 | 回饋功能 5 | 讚、倒讚、空白、超長四種情境都驗收，DB 有紀錄 |
| G3 | 用真實蒐集資料做統計分析與資料視覺化，數值可追溯 | 統計視覺化 20 | 每張圖表都能追到一句 SQL／一個 /analytics/ 區塊 |
| G4 | 完成 19 組網站互訪＋課堂範例網站體驗，佐證完整 | 互訪 15 + 範例 10 | 附錄 A/B 每筆都有紀錄表欄位與截圖編號，截圖可對回線上畫面 |
| G5 | 產出成果簡報（正文＋附錄 A/B）並可上台報告 | 簡報與上台 30 | 簡報大綱逐項對應評分細項；渲染檢查無破版；15 分鐘講稿可走完 |

**總成功標準**：100 分評分表的每一列都有可指出的證據（線上功能／截圖／圖表／簡報頁），且 12/6 前準時繳交。

## 2. 範圍

**In scope**
- 事件偵測前端模組（9 種事件、page_view、可見時間）、除錯面板與 JSON 匯出
- 事件 API 與回饋 API（含必填欄位驗證、event_id 去重、CSRF）
- 資料模型 `UIEvent`、`Feedback` 與 migration
- 回饋 UI（按讚／倒讚＋意見表單，每頁可掛載）
- 統計聚合與 `/analytics/` 視覺化頁（Chart.js 本地檔；公開唯讀區＋staff 完整區）
- 統計匯出（JSON／表格）與簡報產生器（python-pptx）
- 互訪佐證流程、紀錄表、附錄彙整
- 部署、線上驗收、文件與審查

**Out of scope**
- 重寫或改版既有網站（課堂明確要求沿用期中專題網站）
- 改動既有訂票／會員／付款流程的商業邏輯
- 串接外部分析服務（GA4、PostHog、Sentry 等）
- 真實金流、原生 App、多語系
- 用假資料或捏造數據充當蒐集結果

## 3. 里程碑（今天 12/1，互訪 12/4 截止，12/6 繳交）

| ID | 日期 | 交付物 | 驗收 |
|---|---|---|---|
| M0 | 12/1 | 本計畫、`.agents-work/WORKPLAN.md`、事件契約文件 | 使用者確認本計畫 |
| M1 | 12/1–12/2 | 模型＋migration、page_id 對應、base 模板（csrf-token／page-id meta、掛載點）、target_id 凍結清單、路由骨架（回 501） | `manage.py check`、`makemigrations --check` 通過；匿名頁 GET 後有 `csrftoken` |
| M2 | 12/2–12/3 | 事件 API、tracker.js、回饋 UI、analytics 頁（4 條工作流並行） | 各工作流局部測試＋本機 9 事件驗收 |
| M3 | 12/3 | Render 部署＋線上驗收＋開始蒐集真實資料 | 線上 9 事件＋回饋＋analytics 全通過 |
| M4 | 12/3–12/4 | 4 個瀏覽器 subagent 完成 18 組互訪＋範例站佐證；組員覆核回饋；12/4 資料凍結 | 附錄 A/B 筆數與欄位完整、截圖可追溯 |
| M5 | 12/5 | 統計圖表、PPT 產生、附錄、獨立審查 | PPT 渲染檢查＋評分表逐項對照 |
| M6 | 12/6 | 繳交 | 檔名、頁數、附錄、連結皆正確 |

> 關鍵路徑是 **M4 互訪佐證**（人類執行、12/4 硬截止）與 **M3 上線收資料**；兩者不能等程式全部完成才開始。

## 4. 關鍵決策

| ID | 決策 | 理由 |
|---|---|---|
| D1 | 事件契約完全沿用課堂規格：9 種 `event_type`、6 個必填欄位（event_id、session_id、seq、event_type、page_id、occurred_at）＋ `target_id`／`ui_version`／`test_phase`／`data` | 評分會對照教材，自創欄位名稱會被視為未依規格 |
| D2 | 追蹤預設啟用；`?track=0` 停用；`?track=debug` 開除錯面板（事件表＋JSON 匯出） | 真實網站需長期收集，同時保留課堂示範與佐證能力 |
| D3 | `page_id` 由既有 `railway/context_processors.py` 的 `nav_name` 映射（該檔已提供，只補映射表），模板不手寫 | 避免 14 個模板各自維護、漏頁 |
| D4 | 離頁事件用 `navigator.sendBeacon`（退回 `fetch keepalive`）；`event_id` 建唯一鍵去重 | `pagehide` 時一般 fetch 會被取消，是 page_duration 最常見的漏記原因 |
| D5 | 不儲存搜尋原文、不存個資；意見 ≤2000 字；API 端長度與枚舉驗證 | 隱私＋課堂 Week10 明確要求只存長度與筆數 |
| D6 | 視覺化用 Chart.js **本地 vendored 檔**＋伺服器端聚合 | 不依賴 CDN、離線與 Render 冷啟動都不破圖 |
| D7 | **已授權建立 Neon `hw2-dev` 分支**（2026-12-01）：開發與測試資料寫 dev 分支；production 只收真實與正式驗收資料，仍以 `ui_version`／`test_phase` 標記 | 稽核確認原本只有 production；分支隔離避免測試資料污染正式統計 |
| D8 | 報告圖表＝`/analytics/` 區塊元素截圖＋SQL 匯出的表格，不引入 matplotlib | 圖與線上完全一致，數值可追溯，少一個依賴 |
| D9 | 簡報由 `build/report_hw2.py`（python-pptx）產生，資料讀 `build/hw2_stats.json` | 可重跑、改資料不必重排版面 |
| D10 | **互訪改由 AI 執行（2026-12-01 決議）**：12/3 派 4 個 subagent 以瀏覽器實際操作 18 個他組網站＋課堂範例站並截圖；操作者欄位填組員姓名/學號，回饋意見由 agent 草擬、組員覆核定稿，並寫入生成式 AI 使用聲明 | 課程要求「操作者姓名或學號」與具體回饋；AI 只做操作與草擬，人負責覆核與署名 |
| D11 | 匿名事件通道：`base.html` 輸出 `<meta name="csrf-token">`，fetch 帶 `X-CSRFToken`；離頁 beacon 走 `csrf_exempt` 端點＋`Origin` 白名單 | 稽核實測匿名頁**沒有** `csrftoken` cookie，標準 CSRF 保護會讓匿名事件 100% 403 |
| D12 | `/analytics/` 公開一區唯讀聚合圖表（不含意見原文），完整版（含意見列表）限 staff | `chart_change` 在現有站台沒有圖表落點；公開區讓匿名評分者也能驗收第 9 種事件 |

## 5. 限制與風險

| # | 風險 | 影響 | 對策 |
|---|---|---|---|
| R1 | 時間只剩 6 天，互訪 12/4 截止 | 少一項 15 分＋範例 10 分 | 互訪今天（12/1）就開始，由人類並行於程式開發 |
| R2 | 沒有真實資料就沒有統計與簡報 | 統計視覺化 20 分空談 | 12/3 必須上線，當天請同學／組員實測一輪 |
| R3 | 19 組網址屬課堂機密 | 違反課程要求、影響他人 | 網址只存私有清單，不進 git、不貼外部服務、截圖避免露出他人網址 |
| R4 | Render 免費方案冷啟動、自動部署未接通 | 驗收卡住 | 驗收前先喚醒；部署由人工觸發並確認 commit 一致 |
| R5 | 測試與正式資料混雜 | 統計數字失真 | D7 分支隔離＋`ui_version` 標記＋報告揭露樣本 |
| R6 | 學術倫理 | 重做風險 | 不捏造任何數據；截圖必須是真實操作；附生成式 AI 使用聲明 |
| R7 | 多 agent 同檔衝突 | 覆蓋彼此修改 | 契約先行、單一寫入者、寫入範圍互斥（見 WORKPLAN） |
| R8 | 匿名 CSRF 通道不存在（稽核實測） | 事件全 403、前端靜默失敗 | D11：meta token＋beacon 端點 Origin 檢查；WS-0 就修 |
| R9 | production 用 `CompressedManifestStaticFilesStorage` | 新增 `tracker.js`／`chart.umd.min.js` 忘記 `collectstatic` → 線上 500，本機不報錯 | 每次新增 static 檔後跑 `npm run build` 並打線上頁面 |
| R10 | 可點元素幾乎沒有 id／name | target_id 抓不到穩定值 | 契約定 fallback 鏈（`data-track` → `id` → `name` → 正規化文字）；只由 Lead 在 WS-0 少量補 `data-track` |
| R11 | `GET /compare/` 無 `ids` 會 302 回 results | compare 的 page_view 可能永遠 0 | 契約明訂只在成功 render 時記 page_view |

## 6. 驗收方式

1. **本機**：`manage.py check`、`manage.py test railway`、`npm run build`、`scripts/smoke_test.py`
2. **線上**：9 種事件逐項操作並截圖；Neon SQL 讀回同一 event_id；回饋四情境；`/analytics/` 數字與 SQL 一致
3. **交付**：PPT 以 `office_render` 檢查無破版；附錄 A/B 每筆可對回紀錄表；以評分表逐列打勾

## 7. 交付物清單

| 類別 | 檔案 |
|---|---|
| 程式 | `railway/models.py`、`railway/migrations/0002_*.py`、`railway/tracking_api.py`、`railway/analytics_views.py`、`railway/analytics.py`、`static/js/tracker.js`、`static/js/feedback.js`、`templates/partials/_feedback.html`、`templates/railway/analytics.html`、`static/vendor/chart.umd.min.js` |
| 文件 | `docs/HW2_ANALYSIS.md`、`docs/HW2_EVENT_CONTRACT.md`、`docs/HW2_VISIT_LOG.md`、`docs/HW2_REPORT_PLAN.md`、`.agents-work/WORKPLAN.md` |
| 佐證 | `evidence/visit/G01..G19/`、`evidence/example-site/` |
| 交付 | `output/hw2/介面設計_HW2_使用者行為統計分析報告_第13組.pptx`／`.pdf`（文件版；同目錄另有投影版與書面報告） |
