# 作業二｜部署與線上驗收清單（M3）

> 站台：https://railway-redesign.onrender.com/ ｜ Render 免費方案冷啟動約 60 秒（第一次請求會 503，屬正常）
> agent 沒有部署密鑰，**部署由使用者手動按**；按下前請確認本機 commit 已 push 到 `origin/main`。

## 1. 部署前（Lead 已完成）

- [x] `manage.py check` → 0 issues
- [x] `manage.py makemigrations --check --dry-run` → No changes detected
- [x] `manage.py test railway --keepdb` → 89 tests OK（tracking 44＋analytics 32＋既有 13）
- [x] `npm run build`（check＋collectstatic）→ 6 static files copied
- [x] **`$env:DEBUG='0'; manage.py collectstatic --noinput`（模擬 production manifest storage）→ 378 post-processed、exit 0**（這步會抓出本機 DEBUG=1 看不到的缺檔，例如 vendored Chart.js 的 sourceMappingURL）（tracker.js／feedback.js／feedback.css／analytics.js／chart.umd.min.js／analytics.html 相關）
- [x] migration `0002_feedback_uievent` 已套 production（Render 部署時會 no-op）
- [x] 本機端到端：9 事件＋event_id 去重＋回饋四情境＋/analytics/ 200＋Neon 讀回 9/9（`scripts/acceptance_check.py` PASS）
- [ ] `git push origin main`（Lead 執行）

## 2. 使用者手動部署（約 2 分鐘）

1. 開 Render Dashboard → 服務 `railway-redesign`。
2. 確認 Events 最新 commit = 本機 `git log -1`。
3. 按 **Manual Deploy → Deploy latest commit**（若自動部署未接通）。
4. 等 build 完成（collectstatic＋migrate＋seed_demo 會自動跑）。
5. 用瀏覽器開 https://railway-redesign.onrender.com/healthz/ ，第一次可能 503，重試最多 4 次（間隔 20 秒），直到 `{"status":"ok","database":"ok"}`。

## 3. 部署後線上驗收（Lead 執行）

> 2026-12-01 23:5x 已執行：commit `77d9a6a` 部署成功，9 事件＋去重＋回饋四情境＋/analytics/＋Neon 讀回 9/9 全部 PASS（test_phase=acceptance）。


```
.venv\Scripts\python.exe scripts\acceptance_check.py --base-url https://railway-redesign.onrender.com --phase acceptance
```

通過標準：
- [ ] 匿名首頁有 csrftoken cookie 與 csrf/page-id meta（沒有就代表靜態檔或 middleware 壞了）
- [ ] 9 種事件全部 200
- [ ] 重送同一 event_id → 200 `duplicated=true`
- [ ] 回饋：讚／倒讚 200、空白／超長 400
- [ ] `/analytics/` 200（公開唯讀）
- [ ] Neon 讀回 9/9 同一 event_id（script 直接查 DB）
- [ ] 瀏覽器手動：`/?track=debug` 事件面板可開、`/?track=0` 零請求、`/analytics/` 圖表切換器可切且產生 `chart_change`

## 4. 常見失敗與處理

| 症狀 | 原因 | 處理 |
|---|---|---|
| **build 失敗：`whitenoise.storage.MissingFileError: vendor/chart.umd.js.map`** | vendored JS 檔尾有 `//# sourceMappingURL=` 指向不存在的 map，manifest storage 會嚴格檢查 | 已移除該行（2026-12-01）；未來換版 Chart.js 要再檢查一次，或加 `.map` 檔 |
| 全站 500，log 有 `ValueError: Missing staticfiles manifest entry` | 新 static 檔沒被 collectstatic 收進 manifest | 確認 `npm run build` 有跑、commit 含 `static/js/*`；Render buildCommand 已含 collectstatic |
| `/api/events/` 403 `csrf_failed` | 匿名頁沒有 csrftoken／meta 沒渲染 | 檢查 base.html meta 與 CsrfViewMiddleware；本機 `scripts/ws0_gate.py` 應 PASS |
| beacon 403 `bad_origin` | Origin 不在 ALLOWED_HOSTS／CSRF_TRUSTED_ORIGINS | Render 環境變數 `ALLOWED_HOSTS=.onrender.com`、`CSRF_TRUSTED_ORIGINS=https://*.onrender.com` |
| 冷啟動 503 | 免費方案休眠 | 重試；勿當成壞站 |
| 部署後 DB 沒新表 | migrate 沒跑 | Render buildCommand 有 `migrate`；或手動 Run command `python manage.py migrate` |

## 5. 資料凍結（12/4 23:59）

- [ ] 停止本機 dev 測試寫入（本機事件一律 `HW2_TEST_PHASE=dev`）
- [ ] 清除可辨識的測試回饋（comment 以 `E2E：`／`驗收：` 開頭者；`scripts/purge_test_feedback.py --dry-run` 先看再刪）
- [ ] 重跑 `scripts/hw2_stats.py --phase real` → 更新 `build/hw2_stats.json`
- [ ] 重跑 `build/report_hw2.py` → 更新 PPT