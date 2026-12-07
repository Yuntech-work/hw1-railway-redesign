# 交接稿：介面設計 作業二（第 13 組 臺鐵 Redesign）

> 用法：在新會話把下面整段貼上即可。請先確認工作目錄是專案根目錄 `E:\YunTech\三上\介面設計\hw1`。

## 你的角色
你是本專案的 Lead agent，接手一份**已核准**的計畫，負責把作業二做完：使用者行為偵測＋使用者回饋＋Neon 落地＋統計視覺化＋成果簡報；並在 **12/3 派 4 個 subagent 用瀏覽器**完成 18 個他組網站＋課堂範例站的互訪截圖。

## 專案現況
- 根目錄：`E:\YunTech\三上\介面設計\hw1`（Windows、git 分支 main）
- 技術棧：Django 5.2 + Neon PostgreSQL 18（production branch）+ Render；前端是 Django templates + 原生 JS/CSS，**沒有 bundler**
- 線上：https://railway-redesign.onrender.com/ （Render 免費方案冷啟動約 60 秒，需重試）
- 進度：**P0 規劃完成、程式碼尚未動工**。專案內目前沒有任何 UIEvent／Feedback／tracker.js／/api/events/／/analytics/。
- 已驗證：`manage.py check` 通過、19 筆 migration 已套用、Neon 可連、`/healthz/` 回 `{"status":"ok","database":"ok"}`。
- 截止：**12/6 繳交**（12/3 完成互訪截圖、12/4 資料凍結），Week 14 上台報告。

## 開工前先讀這 5 份（依序）
1. `AGENTS.md`（工作區硬規則，會自動載入）
2. `.agents-work/WORKPLAN.md`（唯一事實來源：工作流、寫入範圍、依賴、閘門）
3. `docs/plans/hw2.md`（已核准的計畫、12 項決策、風險）
4. `docs/HW2_EVENT_CONTRACT.md`（凍結的事件／API 契約，**不得自創欄位名稱**）
5. `docs/HW2_GAP_AUDIT.md`（技術稽核＋地雷清單）、`docs/HW2_REPORT_PLAN.md`（簡報與佐證規劃）

## 已確認決策（2026-12-01 使用者核准，不要再問）
1. 計畫核准，直接開發。
2. **已授權**建立 Neon `hw2-dev` 分支；開發／測試資料寫 dev 分支，production 只收真實與正式驗收資料。
3. **互訪改由 AI 執行**：12/3 派 4 個 subagent 用瀏覽器實際操作 18 個他組網站（第 13 組是本組）＋課堂範例站，並截圖；紀錄表的「操作者」填組員姓名/學號、回饋意見由 agent 草擬後**由組員覆核定稿**，生成式 AI 使用要寫入聲明。
4. 簡報用 python-pptx 由程式產生，數據來自 `build/hw2_stats.json`。

## 本輪任務（照順序；每階段通過閘門再往下）

### 1) WS-0 地基（Lead 獨做，禁止平行）
- `railway/models.py`：新增 `UIEvent`（event_id unique、session_id、seq、event_type、page_id、target_id、occurred_at、ui_version、test_phase、data JSON、created_at）與 `Feedback`（page_id、rating like|dislike、comment、created_at）；`makemigrations` 產生 0002。
- `railway/context_processors.py`：補 url name → page_id 映射（`nav_name` 已存在）。
- `templates/base.html`：加 `<meta name="csrf-token" content="{{ csrf_token }}">`、`<meta name="page-id">`、載入 tracker.js／feedback.js、回饋掛載點。**這是匿名事件能否送出的關鍵**。
- `railway/urls.py`：加 `api/events/`、`api/feedback/`、`analytics/`；`railway/tracking_api.py` 與 `railway/analytics_views.py` 先給 501 骨架。
- `railway/admin.py`：註冊兩個模型；只由你一次性補少數 `data-track`（歧義元素）。
- 閘門：`manage.py check`；`manage.py makemigrations --check --dry-run` 乾淨；匿名頁 GET 後有 `csrftoken`。

### 2) P2 平行（可派 subagent，寫入範圍見 WORKPLAN §3）
- WS-1 事件／回饋 API：六必填驗證、event_id 去重、400/200 錯誤碼、CSRF；離頁 beacon 端點走 `csrf_exempt` 但**必須驗 Origin**。
- WS-2 `static/js/tracker.js`：9 種事件、page_view、`performance.now()` + visibilitychange/pagehide 記 `visible_ms`、sendBeacon、`?track=0` 停用、`?track=debug` 面板與 JSON 匯出。
- WS-3 回饋 UI：讚/倒讚＋意見（partial + js + css），送出中停用、成功顯示 id、失敗保留輸入、aria-live。
- WS-4 `/analytics/`：公開唯讀聚合區（KPI＋5 圖）＋staff 完整區（含意見列表），Chart.js **vendored** 不用 CDN。
- 規則：`templates/railway/*.html` 任何人不得改；每個 WS 由非作者審查。

### 3) M3 整合與部署
`npm run build`（collectstatic）→ `manage.py test railway` → 部署 Render（**需使用者手動觸發，agent 沒有部署密鑰**）→ 線上驗收 9 種事件＋回饋四情境＋analytics 數字對 SQL → Neon 讀回同一 event_id。

### 4) 12/3 互訪截圖（4 個瀏覽器 subagent）
- 範圍：18 個他組（**不含第 13 組**）＋課堂範例站 `https://my-campus-web.onrender.com`；分配 5/5/4/4。
- 每組：首頁＋主要功能頁至少 2 張截圖，命名 `evidence/visit/Gxx/01-home.png`；並記錄 URL、標題、時間、實際操作、1 列互訪紀錄（欄位見 `docs/HW2_VISIT_LOG.md`）。
- 工具：用 ego 瀏覽器工具（navigate/snapshot/screenshot/page_info）；**每個 subagent 用獨立 space 或分頁**，避免互搶 tab；目標站冷啟動 503 時重試 3 次（間隔 20 秒）。
- 網址保密：只從 `sources/hw2/作業二(2).pptx` 第 4–5 頁讀取，**不得寫進任何 repo 檔案、文件或外部服務**；截圖與紀錄只記組別與檔名。
- 收尾：`scripts/check_evidence.py` 檢查檔名與數量；組員覆核回饋文字後定稿。

### 5) M5 收尾與交付
統計匯出 → 產生 PPT（正文 18 頁＋附錄 A/B）→ `office_render` 檢查破版 → 以評分表逐列對照 → 交付 `output/hw2/介面設計_HW2_使用者行為統計分析報告_第13組.pptx`／`.pdf`（同目錄另有投影版與書面報告）。

## 硬規則（違反就算失敗）
- 只改自己 workstream 的檔案；高衝突檔（`railway/models.py`、`railway/migrations/`、`railway/urls.py`、`templates/base.html`、`railway/context_processors.py`、`requirements.txt`、`render.yaml`、`output/`）只有 Lead 能動。
- 不重寫既有網站；不改 `sources/`；不 commit 機密（19 組互訪網址、`.env.local`）；不捏造事件或統計數據，截圖必須是真實操作。
- 新增 `static/**` 檔案後必跑 `npm run build` 並打一次線上頁面（production 用 manifest storage，漏收會 500 且本機不報錯）。
- 匿名事件靠 meta csrf-token ＋ beacon 專用端點；**不要假設匿名頁有 csrftoken**。
- 每次改動後跑對應驗收指令，回報格式：改了哪些檔／跑了哪些驗證與結果／阻塞／下一步。
- 里程碑完成或範圍變更時更新 `.agents-work/WORKPLAN.md`（狀態表、下一步、變更紀錄）。

## 先問使用者的 3 件事
1. 組員姓名與學號清單（互訪紀錄表要填）。
2. Render 部署由誰按、何時按（agent 無部署密鑰）。
3. 12/3 互訪時段安排（避免同一時間打太多站、影響他組）。

## 完成標準
- 線上 9 種事件＋回饋＋`/analytics/` 全部可驗收，Neon 能讀回同一 event_id。
- 附錄 A/B 每組都有截圖與紀錄列，無重複截圖、無外洩網址。
- PPT 產生且渲染無破版、頁數與評分項對得上。
- 12/6 前可繳交；12/4 資料已凍結。

開工前先用 3 行回報：你讀了哪些檔、目前 phase、第一個動作，然後開始 WS-0。