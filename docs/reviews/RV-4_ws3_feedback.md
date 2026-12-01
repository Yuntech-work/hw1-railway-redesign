# RV-4 交叉審查：WS-3 頁面回饋 UI（讚／倒讚＋意見）

- 審查者：ws4-analytics（WS-4 Builder，**非 WS-3 作者**）｜審查日期：2026-12-01
- 受審檔案（全程唯讀，未修改）：
  - `templates/partials/_feedback.html`（61 行）
  - `static/js/feedback.js`（242 行）
  - `static/css/feedback.css`（173 行）
- 對照基準：`docs/HW2_EVENT_CONTRACT.md` §6（POST /api/feedback/ 與 400 code）、§7（隱私）、§8（前端不得阻斷原站）；`templates/base.html` 的 `#feedback-mount`／meta；`railway/tracking_api.py` 的 `api_feedback`；`static/js/tracker.js` 的 button_click／form_validated 規則。
- 方法：靜態逐行審查＋本機 runserver（127.0.0.1:8005，`$env:HW2_TEST_PHASE='dev'`）以 ego 瀏覽器實測（DOM／網路 stub／CDP Emulation 375px）＋真實 API 送出 2 筆 development 回饋（見 §6）＋唯讀查 DB 核對。
- 本輪只新增本文件與審查截圖（`build/dev-shots/rv4/*.png`，審查證據非交付物）；未修改 WS-3 任何檔案、未動 urls.py／base.html／models、未 collectstatic、未 git commit。

## 1. 驗收指令與實測環境

| 項目 | 實際結果 |
|---|---|
| 伺服器 | `.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8005 --noreload`（`HW2_TEST_PHASE=dev`）→ 啟動成功，首頁 200 |
| 頁面 HTML（SSR） | `page-id=home`；`<section class="feedback" data-feedback-root hidden>` 存在（無 JS 時保持隱藏）；`feedback.css` link 出現 2 次（見 N1） |
| 真實 API | 鍵盤送出讚 → `感謝你的回饋（#4）`；滑鼠送出倒讚 → `感謝你的回饋（#5）`；DB 唯讀核對 id 4／5 內容正確（見 §6） |
| 瀏覽器 | ego Chrome；桌面 1264px、大字 `?mode=large`、CDP Emulation 375×812 手機寬度 |
| 網路 stub | 以 `Page.addScriptToEvaluateOnNewDocument` 在頁面載入前替換 `window.fetch`／`navigator.sendBeacon`，可攔截 tracker 與 feedback.js 的請求且**不寫 DB**（用於 400／403／5xx／網路錯誤／送出中／成功／button_click 驗證） |
| 截圖 | `build/dev-shots/rv4/`：desktop 全頁、error 狀態、success 狀態、mobile 375、大字全頁 |

## 2. 逐項對照表（10 項）

| # | 審查項 | 結果 | 證據 | 判定 |
|---|---|---|---|---|
| 1 | 掛載：root 預設 hidden、JS 成功才顯示、page_id 來源、unknown 不顯示 | base 的 `#feedback-mount` include partial；root 帶 `hidden`，feedback.js 只在取得有效 page_id 且欄位齊全後才 `root.hidden=false`。page_id 先讀 mount 的 `data-page-id`，空值才 fallback meta。page_id 空／unknown 直接 return（保持 hidden），SSR HTML 有 hidden＋`.feedback[hidden]{display:none!important}`，無 JS 降級正確 | partial L18；feedback.js L64-82（init／欄位檢查）、L80-81（unknown return）、L225-226（顯示）；base L108-110；runtime：`rootHidden=false`、mountPageId=home、metaPageId=home；SSR 實測 hidden=true | ✅（unknown 分支以程式碼＋SSR 驗證；現有 14 頁全在白名單，無專用 unknown 路由可點） |
| 2 | 評分必選、意見 trim 1–2000、即時字數、maxlength | 評分未選→錯誤並 focus 第一個評分鈕；comment 先 trim，空字串與「全空白」都擋；>2000 擋；textarea `maxlength=2000`；input 事件即時更新 `n/2000` | feedback.js L121-141（validate／trim）、L98-103（counter）；partial L44（maxlength）；runtime：未選→「請先選擇…」、空白→「請填寫意見內容（1–2000 字）。」、全空白→同上、2001 字→「意見最多 2000 字…」；輸入 51 字顯示 `51/2000` | ✅ |
| 3 | 送出中：按鈕／textarea 全 disabled、文字「送出中…」、aria-busy | `setBusy(true)` 一次 disabled 兩個評分鈕＋textarea＋送出鈕，root `aria-busy=true`，按鈕文字換成「送出中…」 | feedback.js L105-111；runtime（延遲 promise 攔截）：`busy=true`、rateDisabled=true、taDisabled=true、subDisabled=true、subText=送出中… | ✅ |
| 4 | 成功：顯示 id、表單收合、不可重送 | 成功顯示「感謝你的回饋（#id）」、`form.hidden=true`、root `data-state=done`、`sent=true` 鎖住 submit；status 取得焦點 | feedback.js L143-152（onSuccess）、L200、L217（sent 鎖）；runtime 真實 API：#4／#5；mock：#777；成功後再 dispatch submit 一次 `fetch` 呼叫數 +0 | ✅ |
| 5 | 失敗：400 四個 code 中文化、403／5xx／網路錯誤保留輸入可重試、全部 try/catch | 400 依 `data.code` 對照 4 個中文訊息；其他狀態碼與網路錯誤用通用訊息；失敗後不隱藏表單、不清空輸入、`setBusy(false)` 恢復可重試；init 有 safeInit、每個 handler 有 safe()、fetch 鏈有 .catch | feedback.js L12-17（訊息表）、L186-191（400 對照）、L190-197（403／5xx／網路）、L54-62（safe）、L229-235（safeInit）；runtime 以 stub 逐一驗證 4 個 code 訊息正確，403／500／network reject 皆顯示「送出失敗，請稍後再試。」、輸入保留、控制項恢復 | ✅ |
| 6 | 無障礙：aria-live、aria-pressed、fieldset/legend、Tab 順序、focus-visible | status 為 `role=status aria-live=polite tabindex=-1`；評分鈕 `aria-pressed` 正確切換；fieldset/legend＋必選標記；Tab 順序 讚→倒讚→textarea→送出；按鈕 focus-visible 有 3px 橘框；成功後焦點移到 status | partial L26-38（fieldset/legend/aria-pressed）、L59（status）；feedback.css L97（focus-visible）；styles.css L68（全域 focus-visible，含 button/input/select/[tabindex]）；runtime：Tab 由讚→倒讚（`focusVisible=true`）、textarea→送出、Shift+Tab 回到 textarea、成功後 `activeIsStatus=true` | ✅（textarea 焦點樣式見 N2） |
| 7 | 視覺：品牌色、沿用 .btn/.field/.input、大字與手機無水平溢出 | 使用 `--c-primary/#0B4F8F`、`--c-accent/#C43E06` 與既有 `.btn btn--primary`、`.field`、`.input` 慣例；大字模式字級用 `--font-scale`；375px 時評分改單欄、送出鈕滿寬；三種寬度皆無水平溢出 | feedback.css L22-29（卡片）、L64-98（評分鈕）、L101（textarea）、L156-169（大字／響應式）；runtime：桌面 `scrollW=innerW=1264`；lg `scrollW=innerW=1264`、標題 25.96px、按鈕高 48px；375px `scrollW=375`、評分單欄 305px、送出鈕 305px | ✅ |
| 8 | data-track 能讓 tracker 記錄 button_click（btn_feedback_*）而不誤記 | 三個元素都有 `data-track`；實際以 tracker 攔截驗證：點讚／倒讚／送出各產生 1 筆 `button_click`，`target_id` 精確為 `btn_feedback_like`／`btn_feedback_dislike`／`btn_feedback_submit`，`page_id=home`、`test_phase=dev`；rating 點擊沒有產生 nav／filter／search 等錯誤事件 | partial L31、L34、L54；tracker.js L779-788（button_click＋elementTargetId）；runtime（fetch/beacon stub，未寫 DB）攔到：page_view、button_click(btn_feedback_like)、button_click(btn_feedback_dislike)、button_click(btn_feedback_submit)、form_validated(見 N3) | ✅（另有 form_validated 觀察，見 N3） |
| 9 | 實際跑本機四情境＋真實 API 200＋鍵盤 | 讚（鍵盤）→ 真實 200、顯示 #4；倒讚（滑鼠）→ 真實 200、顯示 #5；空白意見→前端擋下不送 API；2001 字→前端擋下不送 API；鍵盤完整操作（Enter 選讚、輸入、Tab 到送出、Enter 送出）成功 | 見 §1／§6；DB 唯讀核對 id 4／5（page_id=home、rating=like／dislike、comment 內容見 §6） | ✅ |
| 10 | feedback.css 是否由 base.html head 載入、是否有樣式缺口或重複 | base.html head 已載入；partial 仍保留自己的 `<link>` → 每頁 2 個 link，但瀏覽器只發 1 次請求（performance entry 僅 1 筆），無樣式衝突／缺漏；computed style 正確（左框 5px #0B4F8F、白底、圓角 14px）；styles.css／app.css 無任何 feedback 規則，不會互相覆蓋 | base.html L22；partial L17；runtime：`linkCount=2`、resource entry=1、computed `borderLeftWidth=5px／borderLeftColor=rgb(11,79,143)／radius=14px`；grep styles.css/app.css feedback 命中 0 | ✅（重複 link 與過時註解見 N1） |

## 3. Blocking 問題

**無（0 項）。** 掛載／降級、驗證、送出中、成功鎖、失敗保留輸入、無障礙、視覺、tracker 對應與隱私邊界均符合契約；真實 API 已由本審查實際送出並核對 DB。

## 4. 非 blocking 觀察（8 項，不影響 PASS）

| # | 觀察 | 影響 | 建議 |
|---|---|---|---|
| N1 | `feedback.css` 被載入 2 次：base.html head（Lead 已加，L22）＋partial 自己的 `<link>`（L17）。partial 的註解仍寫「base.html 未載入，所以由 partial 載入」，已過時 | 瀏覽器只抓 1 次（實測 resource entry=1），無外觀影響；但多餘 markup 與過時註解會誤導後續維護 | WS-3 可移除 partial 的 `<link>` 並更新註解（一行改動）；或由 Lead 決定保留（非必要） |
| N2 | textarea 沒有專屬 focus-visible 樣式：全域規則（styles.css L68）涵蓋 button/input/select/[tabindex]，未含 textarea；實測 textarea 取得鍵盤焦點時是 UA 預設 `outline: auto 1px`（可見但不符品牌色） | 可及性仍可辨識，只是與按鈕的橘框不一致 | 可在 feedback.css 加 `.feedback__textarea:focus-visible` 或由 Lead 在 styles.css 補 textarea（皆為非 blocking） |
| N3 | 送出回饋時 tracker 會額外送 1 筆 `form_validated`，其 `target_id` 為 `form_home_form_get`（因表單沒有 id/action，tracker 以「pageId_form_method」命名，未使用 partial 的 `data-track="form_feedback"`） | 統計頁的 form_validated 會多算回饋表單；且該筆無法從 target_id 辨識是回饋表單（RV-2 已列同類觀察 N1，此處補 target_id 細節） | 屬 WS-2 tracker 設計；若要改善，tracker 的 formKey 可優先讀 `form.dataset.track`，或排除 `[data-feedback-form]`。本輪不列 blocking |
| N4 | 前端 sent 鎖只在同一頁面有效；重新整理後可再次投票（後端沒有限制同一 session/page 只能一筆） | 同一受測者可重複投票，回饋比例可能被少數人放大（稽核 R8 已列風險） | 若要嚴格，需 WS-1 在後端以 `(page_id, session?)` 去重或前台以 localStorage 標記；目前屬產品取捨，非 WS-3 規格缺陷 |
| N5 | 以程式方式（非使用者輸入）塞入 2001 字時，計數器會顯示 `2001/2000`；`maxlength` 可擋一般輸入與貼上 | 實務上使用者無法超過 2000 字；伺服器端也會回 `comment_too_long` | 可在 input 事件把顯示上限夾在 2000（cosmetic），非必要 |
| N6 | 成功後 `setBusy(false)` 會把已隱藏表單內的控制項重新啟用、`aria-busy` 設回 false（未移除屬性） | 表單已 hidden，使用者無法操作，無實際影響 | 可接受；若要求嚴格，成功後可保持 disabled |
| N7 | 截圖中的成功訊息 `#777` 是網路 stub 的 mock id（為避免多寫 DB）；真實送出為 #4／#5 | 僅影響審查截圖標示，不影響程式 | 報告與截圖說明已標註 mock；正式驗收請看真實 id |
| N8 | 本審查在 production DB 留下 2 筆 development 回饋（#4／#5），且回饋表沒有 `test_phase` 欄位可標記 | 這兩筆會計入統計頁的讚／倒讚與按讚率，直到被清除 | 請 Lead 依 §6 清單刪除；本審查未送任何事件到後端（tracker／feedback 的 400、500、成功 mock 皆以 stub 攔截） |

## 5. 實際送出的回饋樣本（需 Lead 清除）

| DB id | page_id | rating | comment（原文） | 建立時間（Asia/Taipei） | 用途 |
|---|---|---|---|---|---|
| 4 | home | like | RV-4 交叉審查：讚＋鍵盤送出（reviewer ws4-analytics，2026-12-01） | 2026-12-01 23:25:45 | 真實 API 200＋鍵盤操作（Enter 選讚、Tab 到送出、Enter 送出） |
| 5 | home | dislike | RV-4 交叉審查：倒讚＋滑鼠送出（reviewer ws4-analytics，2026-12-01） | 2026-12-01 23:25:59 | 真實 API 200＋滑鼠操作 |

- 空白意見與 2001 字情境由前端驗證擋下，**沒有**送到 API，未產生 DB 資料。
- 400（4 個 code）、403、500、網路錯誤、送出中、成功（#777）皆以 stub 攔截，未寫 DB。
- 事件通道：tracker 的 button_click／form_validated／page_view 驗證同樣以 stub 攔截，**未寫入 UIEvent**；本審查只新增上述 2 筆 Feedback。
- 刪除指令（Lead 執行）：`Feedback.objects.filter(id__in=[4,5]).delete()`；刪除後統計頁的讚／倒讚會回到本審查前的狀態。

## 6. 結論

- **PASS：0 blocking／8 non-blocking（皆為已知取捨或維護性觀察）**
- WS-3 三檔符合 `docs/HW2_EVENT_CONTRACT.md` §6／§7／§8：無 JS 時回饋區塊保持隱藏；page_id 不在白名單不顯示；rating 必選、comment trim 後 1–2000 字；送出中正確 disabled 與 aria-busy；成功顯示 id、表單收合且不可重送；400 四個 code 有中文訊息、403／5xx／網路錯誤保留輸入可重試；無障礙與品牌視覺、大字與 375px 皆正常。
- 建議 Lead 彙整時：① 清除 §5 的 #4／#5 兩筆 development 回饋；② 視需要請 WS-3 處理 N1（重複 link／過時註解）與 N2（textarea focus 樣式）；③ 將 N3（form_validated 的 target_id）轉給 WS-2 評估；④ N4（重複投票）列入報告限制或由 WS-1 決定是否後端去重。
- 本文件只陳述實測結果，未修改任何程式碼；WS-3 檔案保持原樣。
