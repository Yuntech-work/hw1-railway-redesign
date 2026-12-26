# 期末專題｜網站介面優化與成果展示（第 13 組）

> 對應 `sources/期末專題說明.pptx`：延續既有網站、依使用者回饋實際修正、保留 Before/After 對照、部署驗證。
> 最終網站：https://railway-redesign.onrender.com/ ｜ 簡報：`output/final/`

## 1. 成果檔案

| 內容 | 路徑 |
|---|---|
| 成果簡報（PPTX，17 頁） | `output/final/介面設計_期末專題_網站介面優化與成果展示_第13組.pptx` |
| 成果簡報 PDF | `output/final/介面設計_期末專題_網站介面優化與成果展示_第13組.pdf` |
| 簡報主本與樣式基準 | `output/final/railway-final-report-deck.html`（17 頁）；中文 PPTX/PDF 由此渲染輸出（整頁圖版 PPTX＋HTML 列印 PDF）。`build/report_final.py` 為舊版 python-pptx 產生器（藍底版型），不再是樣式來源 |
| 統計來源 | `build/final_stats.json`（`scripts/final_stats.py` 從 Neon production 即時查詢） |
| 改版前截圖 | `assets/final/before/`（改版前線上網站）；簡報用圖在 `assets/final/report-clean/before/` |
| 改版後截圖 | `assets/final/after-local/`（修正後本機、同一 production 資料庫）；簡報用圖在 `assets/final/report-clean/after-local/` |

> 註：原始截圖右上角帶有瀏覽器擴充功能（翻譯懸浮球），並非網站本身元件。簡報用圖 `assets/final/report-clean/` 已局部修掉該懸浮球，其餘內容與原圖一致；原圖保留在 `assets/final/before/`、`assets/final/after-local/`。修圖腳本：`build/retouch_final.py`。

重新產生：

內容與樣式一律以 HTML 主本為準；修改文字或圖片後重新輸出：

```text
1) 改 output/final/railway-final-report-deck.html（必要時同步 output/final/assets/ 圖片）
2) PDF：以瀏覽器列印 HTML（@media print，17 頁）→ railway-final-report-deck.pdf 與中文檔名 PDF 兩份相同內容
3) PPTX：HTML 逐頁以 1920×1080 渲染成圖，組裝成整頁圖版 railway-final-report-deck.pptx 與中文檔名 PPTX 兩份相同內容
```

## 2. 問題依據｜回饋 × 行為紀錄

行為紀錄取自 Neon production `railway_uievent`（test_phase=real，資料期間 2026/12/03–12/07，N=1879 筆、55 個 session）；回饋取自 `railway_feedback`（16 筆，皆 like 並附文字意見）。只挑與本次修正直接相關的證據：

| # | 問題 | 依據 | 修正 | 驗證 |
|---|---|---|---|---|
| 1 | 查詢預設日期落在沒有班次的日子；當天查詢容易 0 班 | 回饋 #17「不知道為什麼我無法搜尋到符合條件的車次」、#25「查當天的班次會查不到」、#27；seed 只建到今天為止的 15 天 | `services.next_trip_date`、`search_window` 滾動 15 天；搜尋表單預設最近有班次的日期；未帶日期直接 200 並自動填日期 | 表單預設 12/23；`/search/results/` 空白查詢 200 且「共 24 班」 |
| 2 | 車站只能手動輸入、缺雲林斗六站 | 回饋 #21「原網站可以直接點選地區並一起選擇更詳細的站點，且這個地區還少了雲林的站點」、#14「要自己打字有點雞肋」 | seed 新增斗六站（雲林縣）與臺北↔斗六等 4 條路線；search／home 改縣市分組 `<optgroup>` 下拉，保留交換站 | 17 站、8 條票價路線；臺北→斗六每天 8 班 |
| 3 | 篩選後變 0 班卻無原因、無已套用條件、無替代日期 | 回饋 #27；real `filter_change`（results）31 筆中 14 筆 result_count=0（45.2%） | facet 筆數（每顆 chip 顯示該條件下筆數）、已套用條件 chip（可單獨移除）、空狀態區分「這天有 N 班但被篩選排除」、給最近有班次的日期 | `test_results_facets_and_empty_state_explain_filters`；截圖 `10-results-empty-filters.png` |
| 4 | 「直接訂第一班」與比較頁建議可能落到已售完班次 | 回饋 #13「系統建議選擇的自強號 1017 其實已售完，查詢頁直接訂第一班也會帶到額滿班次」 | `results` 只挑 `is_bookable` 當第一班；`compare` 只從 `is_recommended and is_bookable` 挑，否則改推薦第一個有座位班次，售完標示 | `test_compare_never_recommends_sold_out_trip`、`test_results_first_bookable_skips_sold_out_trip` |
| 5 | 票價頁列出沒有規則的站組合，查完是空表且無替代 | 回饋 #22「票價功能沒有完全做完」 | `fares` 只列有規則的上／下游站；有選出發站時抵達站只留相連站；空狀態列出有票價的路線 pill 與清除篩選 | `test_fares_only_offers_stations_with_rules` |
| 6 | 大字模式版面跑版（上方擠壓、右側留白、橫向可捲）；大字／新手模式入口不明顯 | 回饋 #14「大字模式下上面有點跑版了，兩邊都還有空間，可以把整體往左右拉」、#23「大字/新手模式有點不明顯」 | `body.fs-large` 加寬（1320px、標頭可換行、grid 加寬）；`app.js` 同步按鈕文字（大字／標準）與全站偏好；首頁新增「檢視模式」切換列（預設／大字模式／新手導引） | `test_home_mode_switch_and_body_class`；390px 與 745px 實測無橫向捲動 |
| 7 | 事件 `result_count` 只數當頁卡片（≤6），正式資料 58/58 筆 search 皆為 0 | real `search` 事件 58 筆、result_count=0 佔 100%（頁面實際 24 班） | `tracker.js` 的 `resultCount()` 改讀「符合條件的車次（N）」／「共 N 班」，讀不到才退回數卡片 | `node --check`；新事件將反映真實筆數（舊資料不受影響） |

## 3. 部署與驗證

- 單元測試：`manage.py test railway --keepdb` → **98 tests OK**（含新增 `FinalProjectImprovementTests` 8 個）
- 建置：`npm run build`（check + collectstatic）→ exit 0
- production manifest 預檢：`$env:DEBUG='0'; .venv\Scripts\python.exe scripts\prod_render_check.py` → 11/11 PASS
- 端到端：`.venv\Scripts\python.exe scripts\smoke_test.py` → SMOKE TEST OK（訂單 T20261223-4852 寫入 Neon）
- 資料庫遷移：`railway/migrations/0003_drop_orphan_sync_columns.py` 移除 production 遺留的 `source`/`synced_at` 欄位（否則 `seed_demo` 新增車站會撞 NOT NULL），已套用 production
- 滾動班次：已執行 `manage.py seed_demo`，production 既有日期補到 2027-01-05、新增斗六站與推薦班次（12/23 起）

> **部署提醒**：Render 的 GitHub 自動部署未接通（repo 沒有 deploy hook／workflow），依專案既有紀錄需由組員在 Render Dashboard → 服務 `railway-redesign` → **Manual Deploy → Deploy latest commit**。按下後 buildCommand 會自動跑 migrate、collectstatic、seed_demo。部署後開 `/healthz/` 與 `/search/`（出發站應為下拉、日期預設 12/23）確認新版本。

## 4. 已知限制

- 班次資料為課程示範資料（8 條路線），非即時台鐵時刻、無真實剩餘座位。
- 付款為模擬、QR code 為課程 Demo，不連動真實閘門。
- 回饋 16 筆、55 個 session，樣本少且多為同儕測試，僅作方向性判斷。
- 超寬螢幕的大字模式未逐一實測（目前測 1280 與 390）。
