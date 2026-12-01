# assets/hw2 — 統計頁與表單截圖（WS-5 簡報素材）

本資料夾放「統計頁、Admin、回饋表單」的直接截圖；`build/report_hw2.py` 會自動偵測並嵌入，
缺圖時改用 python-pptx 原生圖表（依 `build/hw2_stats.json`）或「截圖待補」佔位框。
**圖表截圖在 12/3–12/4 真實資料進來後由 Lead 補拍，補完重跑 `build\report_hw2.py` 就會自動換圖。**

## 檔名（固定，勿改名）

| 檔名 | 對應頁 | 內容 | 圖說會寫 |
|---|---|---|---|
| `fig1.png` | P9 | `/analytics/` 的「每日操作趨勢」圖表卡 | 來源／/analytics/、資料區間、N、單位、擷取時間 |
| `fig2.png` | P10 | 「事件類型排行」（9 種） | 同上 |
| `fig3.png` | P11 | 「入口與導覽排行」（nav_click × target_id；選配） | 同上 |
| `fig4.png` | P12 | 「各頁面使用情況」（13 頁） | 同上 |
| `fig5.png` | P13 | 「各頁面平均可見時間」（逐頁有效 n） | 同上 |
| `fig6.png` | P14 | 「各頁面回饋比較」（like／dislike 分組） | 同上 |
| `admin-page-duration.png` | P6 | Django Admin 單筆 UIEvent（可見 `visible_ms`、`reason`） | Admin 原始紀錄 |
| `feedback-form.png` | P7 | 前台回饋表單（讚／倒讚＋文字） | 前台表單 |
| `feedback-success.png` | P7 | 回饋送出成功（回傳 id） | 送出成功 |

## 截圖規格

- PNG、寬度 ≥ 1440px（16:9 區塊佳），不要壓縮到文字模糊。
- 含瀏覽器網址列；左上角加註「第 13 組｜擷取 2026-12-0X HH:MM｜/analytics/」。
- 統計頁截圖必須是 `/analytics/` 公開唯讀區塊（KPI 與圖表同一支 railway/analytics.py，數字與 JSON 同源）。
- 不可以用示意圖、期中舊圖或 AI 生成圖。

## 補圖後重跑

```
.venv\Scripts\python.exe scripts\hw2_stats.py --phase real
"C:\Users\will0\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe" build\report_hw2.py
```

簡報產生器只讀 `build/hw2_stats.json`，不重算數字；圖說中的 N／擷取時間自動取自 JSON。
