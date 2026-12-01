# 作業二｜12/3 互訪執行 Runbook（WS-6）

> 執行時間：2026-12-03 09:00–12:00（Asia/Taipei）｜定時任務：`schedule-ee761342-8875-415b-9977-1e550ae77323`
> 目標：18 個他組網站（不含第 13 組本組）＋課堂範例站，每組至少 2 張真實操作截圖＋1 列互訪紀錄。
> **鐵則：他組網址只從 `sources/hw2/作業二(2).pptx` 第 4–5 頁讀取，只在記憶體使用，禁止寫進任何 repo 檔案、log、訊息、截圖文字或外部服務。**

## 0. 前置（09:00 前）

1. 確認站台可連：本組 https://railway-redesign.onrender.com/healthz/ 回 ok（冷啟動最多重試 4 次、間隔 20 秒）。
2. 確認 `evidence/visit/G01..G19`（無 G13）與 `evidence/example-site/` 存在。
3. 確認 `docs/HW2_VISIT_LOG.md` 的分配表（5/5/4/4）與 18 列已在。
4. **網址只由各 subagent 自行讀取**：每個 subagent 用內建 Python（python-pptx）讀 `sources/hw2/作業二(2).pptx` 第 4–5 頁，取出自己負責組別的網址並只在記憶體使用。Lead **不要**把網址貼進 subagent 的 prompt、訊息或任何檔案（避免進 transcript／版控）。

## 1. 分配（4 個瀏覽器 subagent，各自獨立 ego space／分頁）

> 每個 subagent 的 prompt 只寫「你負責第 N 組（Gxx），網址請自行從 sources/hw2/作業二(2).pptx 第 4–5 頁讀取，只在記憶體使用」。

| Subagent | 操作者 | 負責組別 | 截圖資料夾 |
|---|---|---|---|
| visit-a | 曾宥綸／B11317017 | 第 1–5 組 | `evidence/visit/G01..G05` |
| visit-b | 吳嘉恩／B11317032 | 第 6–10 組 | `evidence/visit/G06..G10` |
| visit-c | 陳柏宏／B11317040 | 第 11、12、14、15 組 | `evidence/visit/G11,G12,G14,G15` |
| visit-d | 王慈文／B11317042 | 第 16–19 組 | `evidence/visit/G16..G19` |
| visit-a＋visit-c | 曾宥綸＋陳柏宏 | 課堂範例站 | `evidence/example-site` |

## 2. 每組操作流程（每個 subagent 對每一組）

1. `ego_tabs open` 新分頁（避免與其他 agent 搶 tab）→ `ego_navigate` 到該組首頁。
2. 若 503／連線錯誤：等 20 秒重試，最多 3 次；仍失敗 → 截 1 張錯誤畫面 → 記入 `docs/HW2_VISIT_LOG.md` 表 A-2 例外（不刪列）。
3. `ego_snapshot` 看語意樹 → 實際操作 1 個主要功能（搜尋／篩選／表單／登入／切換／列表），不要只停在首頁。
4. 截圖（`ego_screenshot`，viewport 至少 1280×720；含網址列與系統時間）：
   - `01-home.png`：首頁
   - `02-op-<功能>.png`：實際操作後的畫面（例如 `02-op-search.png`、`02-op-filter.png`）
   - 建議第 3 張：`03-feedback-form.png` 或 `03-op-detail.png`
5. 觀察並草擬 1 條**具體**回饋（指出哪個畫面、哪個動作、建議怎麼改），不寫「還不錯」。
6. 立刻更新 `docs/HW2_VISIT_LOG.md` 對應列的：日期時間、實際操作、回饋意見（標「待組員覆核」）、截圖檔名；操作者欄已填好不要改。
7. 收工檢查：檔名全小寫半形、不含中文與網址；同一張截圖不得重複使用。

## 3. 範例站（附錄 B，獨立）

- 網址：`https://my-campus-web.onrender.com`（可寫進檔案，非機密）。
- 由 visit-a 與 visit-c 各操作 1 輪、各 2 張截圖：首頁／學術論著／主持計畫／搜尋或圖表切換／回饋送出。
- 檔名：`evidence/example-site/01-home.png`、`02-op-publications.png`、…；不得與附錄 A 共用截圖。

## 4. 收尾（12:00 前）

1. `.venv\Scripts\python.exe scripts\check_evidence.py` → 0 FAIL（18 組各 ≥2 張、example-site ≥4 張、無重複 hash、VISIT_LOG 18＋2 列）。
2. 用 `Get-FileHash -Algorithm SHA256 evidence\visit\*\*.png` 抽查重複。
3. 回報：完成組數／總組數、缺件清單、表 A-2 例外、總截圖張數。
4. 把截圖與紀錄列交給組員逐列覆核回饋文字（12/3 下午～12/4 上午），12/4 23:59 資料凍結。

## 5. 失敗處理

| 狀況 | 處理 |
|---|---|
| 503 冷啟動 | 20 秒後重試，最多 3 次；第 4 次仍失敗 → 截錯誤畫面＋例外表 |
| 站台需要登入／註冊 | 不註冊；只操作公開可達頁面，回饋註明「需登入才能使用 X」 |
| 人機驗證／CAPTCHA | 標記例外，換下一組，不嘗試繞過 |
| 頁面為 canvas／圖片 | 用 `ego_screenshot` 存證，語意樹為空不影響 |
| 截圖重複（hash 相同） | 重拍不同功能頁，不可改檔名了事 |