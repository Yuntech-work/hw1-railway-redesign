# AGENTS.md

## 專案

介面設計（三上）作業專案：第 13 組「臺鐵乘車資訊服務重新設計」。
技術棧：Django 5.2 + Neon PostgreSQL 18 + Render；前端 Django templates + 原生 HTML/CSS/JS。
入口：`manage.py`、`railway/`（app）、`templates/`、`static/`、`config/`。
必讀：`README.md`、`docs/BACKEND.md`、`docs/plans/hw2.md`。

## 常用指令

- 環境自檢：`.venv\Scripts\python.exe manage.py check`
- 建置：`npm run build`（check + collectstatic）
- 測試：`npm test` ｜ 單一測試：`.venv\Scripts\python.exe manage.py test railway.tests_tracking`
- 端到端：`.venv\Scripts\python.exe scripts\smoke_test.py`

## Multi-agent work

- 多智能體協作計畫在 `.agents-work/WORKPLAN.md`；開始任何開發或修改前先讀它，只在自己 workstream 的寫入範圍內工作。
- 共用/高衝突檔案（`railway/models.py`、`railway/migrations/`、`railway/urls.py`、`templates/base.html`、`railway/context_processors.py`、`requirements.txt`、`render.yaml`、`package-lock.json`、`output/`）只由指定 owner 修改，其他 workstream 要改先找 Lead。
- 里程碑完成、範圍變更或計畫調整後，執行 `/agents-work update` 更新 WORKPLAN，並在「變更紀錄」追加一筆。
- 需要跨 workstream 的變更，先提出給 Lead，不要自行擴大範圍。
- 硬禁止：不改 `sources/`；不提交機密（19 組互訪網址、`.env.local`）；不捏造事件或統計數據；不重寫既有網站；不修改 `templates/railway/*.html`（只有 Lead 在 WS-0 一次性補 `data-track`）。
- 靜態檔：新增 `static/**` 檔案後必須跑 `npm run build`（collectstatic），並打一次線上頁面；production 用 manifest storage，漏收會直接 500 且本機不會報錯。
- 匿名 CSRF：事件通道靠 `base.html` 的 `<meta name="csrf-token">` 與 beacon 專用 `csrf_exempt` 端點（須驗 `Origin`），不要假設匿名頁有 `csrftoken` cookie。
