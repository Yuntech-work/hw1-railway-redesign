/* =========================================================================
 * HW2 使用者行為追蹤（WS-2）
 * 契約：docs/HW2_EVENT_CONTRACT.md（凍結 v1）§1–§5、§7–§8
 * 載入位置：templates/base.html 於 app.js 之後、feedback.js 之前。
 *
 * 設計摘要
 *  - 停用：?track=0 或 meta[name=track-enabled] != "1"（含 admin／排除頁／unknown page_id）
 *    → 完全不初始化，連 page_view 都不送（契約 §8）。
 *  - session_id：sessionStorage "hw2_session_id"（uuid4）；seq：sessionStorage "hw2_seq" 由 1 遞增。
 *  - 9 種事件（page_view / nav_click / button_click / search / filter_change /
 *    chart_change / page_duration / form_invalid / form_validated）。
 *  - 一般事件 fetch + X-CSRFToken；離頁事件（nav_click、chip filter_change、
 *    page_duration）用 navigator.sendBeacon，失敗才退回 fetch keepalive。
 *  - 失敗事件進 sessionStorage "hw2_queue"，最多重試 3 次、退避 1s/2s/4s，沿用同一 event_id。
 *  - 除錯面板：meta track-debug=1 且 URL ?track=debug 才顯示；可匯出 JSON、清除、關閉。
 *  - 所有監聽與傳送都包 try/catch：追蹤壞掉絕不影響原網站功能，也不在 console 洗 error。
 * 暴露：window.HW2Tracker = { enabled, pageId, sessionId, stop(), flush(), events(), status() }
 * ========================================================================= */
(function () {
  'use strict';

  /* ---------------------------------------------------------------- 常數 */
  var SESSION_KEY = 'hw2_session_id';
  var SEQ_KEY = 'hw2_seq';
  var QUEUE_KEY = 'hw2_queue';
  var MAX_ATTEMPTS = 3;        // 佇列事件最多重試 3 次
  var MAX_QUEUE = 50;          // 佇列上限，避免 sessionStorage 爆掉
  var SEARCH_DEBOUNCE_MS = 500;
  var HIDDEN_FLUSH_DELAY_MS = 1000;
  var QUEUE_BASE_DELAY_MS = 1000;

  /* ------------------------------------------------------- DOM／環境小工具 */
  function metaContent(name) {
    try {
      var el = document.querySelector('meta[name="' + name + '"]');
      return el ? String(el.getAttribute('content') || '').trim() : '';
    } catch (e) { return ''; }
  }

  function bodyAttr(name) {
    try { return document.body ? String(document.body.getAttribute(name) || '').trim() : ''; } catch (e) { return ''; }
  }

  function safe(fn) {
    return function (event) {
      try { return fn(event); } catch (e) { debugLog('handler error', e); return undefined; }
    };
  }

  /* --------------------------------------------------------- 初始化前置檢查 */
  var trackFlag = null;
  try { trackFlag = new URLSearchParams(window.location.search).get('track'); } catch (e) { trackFlag = null; }

  // 契約 §8：?track=0 → 完全不初始化（連 page_view 都不送）
  if (trackFlag === '0') { return; }

  var pageId = (metaContent('page-id') || bodyAttr('data-page-id') || 'unknown').trim();
  var enabledFlag = metaContent('track-enabled') || bodyAttr('data-track-enabled');

  // 只有明確 "1" 才啟用（admin／排除頁／未列入白名單頁面由 context processor 給 0）
  if (String(enabledFlag) !== '1') { return; }

  // page_id 不在契約 §3 白名單（unknown）就不送，避免製造 400 垃圾事件。
  // 例：/analytics/ 目前 page_id=unknown（page-id 對照表尚無 analytics），見交付報告。
  if (!pageId || pageId === 'unknown') { return; }

  // 同一 document 只初始化一次（避免 script 被重複載入時重送 page_view）
  if (window.__HW2_TRACKER_INIT__) { return; }
  window.__HW2_TRACKER_INIT__ = true;

  var debugAllowed = metaContent('track-debug') === '1';
  var debugMode = debugAllowed && trackFlag === 'debug';
  var eventsApi = metaContent('events-api') || '/api/events/';
  var uiVersion = metaContent('ui-version');
  var testPhase = metaContent('test-phase');

  try { document.documentElement.setAttribute('data-hw2-tracker', pageId); } catch (e) {}

  /* -------------------------------------------------------------- 儲存層 */
  var memoryStore = {};
  function storageGet(key) {
    try {
      var v = window.sessionStorage.getItem(key);
      return v === null ? null : v;
    } catch (e) {
      return Object.prototype.hasOwnProperty.call(memoryStore, key) ? memoryStore[key] : null;
    }
  }
  function storageSet(key, value) {
    try { window.sessionStorage.setItem(key, String(value)); }
    catch (e) { memoryStore[key] = String(value); }
  }

  function uuid4() {
    try {
      if (window.crypto && typeof window.crypto.randomUUID === 'function') return window.crypto.randomUUID();
    } catch (e) {}
    try {
      var bytes = new Uint8Array(16);
      if (window.crypto && typeof window.crypto.getRandomValues === 'function') window.crypto.getRandomValues(bytes);
      else for (var i = 0; i < 16; i += 1) bytes[i] = Math.floor(Math.random() * 256);
      bytes[6] = (bytes[6] & 0x0f) | 0x40;
      bytes[8] = (bytes[8] & 0x3f) | 0x80;
      var hex = '';
      for (var j = 0; j < 16; j += 1) hex += (bytes[j] + 0x100).toString(16).slice(1);
      return hex.slice(0, 8) + '-' + hex.slice(8, 12) + '-' + hex.slice(12, 16) + '-' + hex.slice(16, 20) + '-' + hex.slice(20);
    } catch (e2) {
      return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function (c) {
        var r = (Math.random() * 16) | 0;
        var v = c === 'x' ? r : ((r & 0x3) | 0x8);
        return v.toString(16);
      });
    }
  }

  var sessionId = storageGet(SESSION_KEY);
  if (!sessionId || !/^[0-9a-f]{8}-[0-9a-f]{4}-/i.test(String(sessionId))) {
    sessionId = uuid4();
    storageSet(SESSION_KEY, sessionId);
  }

  function nextSeq() {
    var current = parseInt(storageGet(SEQ_KEY) || '0', 10);
    var next = (isFinite(current) && current > 0 ? current : 0) + 1;
    storageSet(SEQ_KEY, next);
    return next;
  }

  /* -------------------------------------------------------- 文字正規化工具 */
  function normalizeKey(value) {
    try {
      return String(value == null ? '' : value)
        .trim()
        .toLowerCase()
        .replace(/[^0-9a-z\u3400-\u9fff]+/g, '_')
        .replace(/^_+|_+$/g, '')
        .slice(0, 40) || 'unknown';
    } catch (e) { return 'unknown'; }
  }

  function normalizeText(value) {
    try {
      var text = String(value == null ? '' : value)
        .replace(/[\s\u3000]+/g, '')
        .replace(/必填/g, '')
        .replace(/[\u2715\u00d7\u2192\u2190\u2191\u2193\u30fb\u00b7,，。、!！?？:：;；'"「」『』“”‘’()（）\[\]【】<>《》\/\\|+\-—_=~\x60@#$%^&*]/g, '')
        .slice(0, 24);
      return text || 'unknown';
    } catch (e) { return 'unknown'; }
  }

  var KNOWN_PREFIXES = ['nav_', 'card_', 'btn_', 'search_', 'filter_', 'chart_', 'form_', 'field_', 'page_', 'select_'];

  // 契約 §4 取值 fallback 鏈：dataset.track → id → name → 正規化文字（加前綴）
  function elementTargetId(el, prefix) {
    var explicit = el.getAttribute && el.getAttribute('data-track');
    if (explicit && String(explicit).trim()) {
      var raw = String(explicit).trim();
      for (var i = 0; i < KNOWN_PREFIXES.length; i += 1) {
        if (raw.indexOf(KNOWN_PREFIXES[i]) === 0) return raw.slice(0, 64);
      }
      return (prefix + normalizeKey(raw)).slice(0, 64);
    }
    if (el.id) return (prefix + normalizeKey(el.id)).slice(0, 64);
    var name = el.getAttribute && el.getAttribute('name');
    if (name) return (prefix + normalizeKey(name)).slice(0, 64);
    return (prefix + normalizeText(el.textContent)).slice(0, 64);
  }

  /* --------------------------------------------------------------- 除錯記錄 */
  var records = [];
  var recordIndex = {};

  function addRecord(payload) {
    var record = { payload: payload, status: 'sending', at: Date.now() };
    records.push(record);
    recordIndex[payload.event_id] = record;
    renderPanel();
    return record;
  }

  function setRecordStatus(eventId, status) {
    var record = recordIndex[eventId];
    if (record) record.status = status;
    renderPanel();
  }

  function debugLog() {
    if (!debugMode) return;
    try { console.debug.apply(console, ['[HW2 tracker]'].concat(Array.prototype.slice.call(arguments))); } catch (e) {}
  }

  /* -------------------------------------------------------------- 封包組裝 */
  function buildPayload(eventType, targetId, data) {
    var payload = {
      event_id: uuid4(),
      session_id: sessionId,
      seq: nextSeq(),
      event_type: eventType,
      page_id: pageId,
      target_id: targetId ? String(targetId).slice(0, 64) : '',
      occurred_at: new Date().toISOString(),
      data: data || {}
    };
    if (uiVersion) payload.ui_version = uiVersion;
    if (testPhase) payload.test_phase = testPhase;
    return payload;
  }

  function csrfToken() {
    var token = metaContent('csrf-token');
    if (token && token !== 'NOTPROVIDED') return token;
    try {
      var match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
      if (match) return decodeURIComponent(match[1]);
    } catch (e) {}
    return '';
  }

  /* ------------------------------------------------------------ 傳送／佇列 */
  var active = true;

  function sendEvent(eventType, targetId, data, options) {
    if (!active) return null;
    try {
      options = options || {};
      var payload = buildPayload(eventType, targetId, data);
      addRecord(payload);
      if (options.leave && beaconSend(payload)) {
        setRecordStatus(payload.event_id, 'beacon');
      } else {
        fetchSend(payload, { keepalive: !!options.keepalive || !!options.leave });
      }
      return payload;
    } catch (e) {
      debugLog('sendEvent failed', eventType, e);
      return null;
    }
  }

  function beaconSend(payload) {
    try {
      if (!navigator.sendBeacon) return false;
      // sendBeacon 不能帶自訂 header（無法送 X-CSRFToken）；後端 beacon 通道以
      // Content-Type: text/plain 判定並豁免 CSRF（契約 §5.4）。body 仍是 JSON。
      var blob = new Blob([JSON.stringify(payload)], { type: 'text/plain;charset=UTF-8' });
      return navigator.sendBeacon(eventsApi, blob);
    } catch (e) {
      return false;
    }
  }

  function requestHeaders() {
    var headers = { 'Content-Type': 'application/json' };
    var token = csrfToken();
    if (token) headers['X-CSRFToken'] = token;
    return headers;
  }

  function fetchSend(payload, options) {
    options = options || {};
    try {
      window.fetch(eventsApi, {
        method: 'POST',
        headers: requestHeaders(),
        body: JSON.stringify(payload),
        credentials: 'same-origin',
        keepalive: !!options.keepalive
      }).then(function (response) {
        if (response && response.ok) { setRecordStatus(payload.event_id, 'sent'); return; }
        var status = response ? response.status : 0;
        // 5xx／408／429 視為暫時性失敗 → 進重試佇列；4xx（400/403）是契約問題，重送無用。
        if (!response || status >= 500 || status === 408 || status === 429) enqueue(payload, 'http_' + status);
        else setRecordStatus(payload.event_id, 'rejected_' + status);
      })['catch'](function () {
        enqueue(payload, 'network');
      });
    } catch (e) {
      enqueue(payload, 'fetch_error');
    }
  }

  function readQueue() {
    var raw = storageGet(QUEUE_KEY);
    if (!raw) return [];
    try {
      var parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) return [];
      return parsed.filter(function (item) { return item && item.payload && item.payload.event_id; });
    } catch (e) { return []; }
  }

  function writeQueue(queue) {
    try { storageSet(QUEUE_KEY, JSON.stringify(queue.slice(-MAX_QUEUE))); } catch (e) {}
  }

  function removeFromQueue(eventId) {
    writeQueue(readQueue().filter(function (item) { return item.payload.event_id !== eventId; }));
  }

  function queueContains(eventId) {
    return readQueue().some(function (item) { return item.payload.event_id === eventId; });
  }

  function enqueue(payload, reason) {
    if (!active) return;
    try {
      if (queueContains(payload.event_id)) return;
      var queue = readQueue();
      queue.push({ payload: payload, attempts: 0, next_at: Date.now() + QUEUE_BASE_DELAY_MS, last_error: String(reason || '') });
      writeQueue(queue);
      setRecordStatus(payload.event_id, 'queued');
      debugLog('queued', payload.event_type, reason);
      scheduleFlush();
    } catch (e) {
      debugLog('enqueue failed', e);
    }
  }

  function bumpAttempt(eventId) {
    var queue = readQueue();
    for (var i = 0; i < queue.length; i += 1) {
      if (queue[i].payload.event_id !== eventId) continue;
      queue[i].attempts = (queue[i].attempts || 0) + 1;
      if (queue[i].attempts >= MAX_ATTEMPTS) {
        queue.splice(i, 1);
        setRecordStatus(eventId, 'dropped');
      } else {
        // 指數退避：第 1 次失敗等 1s、第 2 次 2s、第 3 次 4s
        queue[i].next_at = Date.now() + Math.min(4000, QUEUE_BASE_DELAY_MS * Math.pow(2, queue[i].attempts));
      }
      break;
    }
    writeQueue(queue);
  }

  var flushTimer = null;

  function scheduleFlush() {
    if (!active || flushTimer) return;
    var queue = readQueue();
    if (!queue.length) return;
    var now = Date.now();
    var wait = Infinity;
    queue.forEach(function (item) {
      if ((item.attempts || 0) >= MAX_ATTEMPTS) { removeFromQueue(item.payload.event_id); setRecordStatus(item.payload.event_id, 'dropped'); return; }
      var at = item.next_at || now;
      if (at - now < wait) wait = at - now;
    });
    if (!isFinite(wait)) return;
    flushTimer = window.setTimeout(function () {
      flushTimer = null;
      flushQueue();
    }, Math.max(250, Math.min(wait, 4000)));
  }

  function flushQueue() {
    if (!active) return;
    var queue = readQueue();
    if (!queue.length) return;
    var now = Date.now();
    var due = queue.filter(function (item) {
      return (item.attempts || 0) < MAX_ATTEMPTS && (!item.next_at || item.next_at <= now);
    });
    if (!due.length) { scheduleFlush(); return; }
    due.forEach(postQueued);
  }

  function postQueued(item) {
    var payload = item.payload;
    try {
      window.fetch(eventsApi, {
        method: 'POST',
        headers: requestHeaders(),
        body: JSON.stringify(payload),
        credentials: 'same-origin',
        keepalive: true
      }).then(function (response) {
        if (response && response.ok) {
          removeFromQueue(payload.event_id);
          setRecordStatus(payload.event_id, 'resent');
        } else {
          var status = response ? response.status : 0;
          if (response && status >= 400 && status < 500 && status !== 408 && status !== 429) {
            removeFromQueue(payload.event_id);
            setRecordStatus(payload.event_id, 'rejected_' + status);
          } else {
            bumpAttempt(payload.event_id);
          }
        }
        scheduleFlush();
      })['catch'](function () {
        bumpAttempt(payload.event_id);
        scheduleFlush();
      });
    } catch (e) {
      bumpAttempt(payload.event_id);
      scheduleFlush();
    }
  }

  /* ------------------------------------------------------------ 頁面可見時間 */
  var visibleMs = 0;
  var visibleSince = null;
  var durationSent = false;

  function nowMs() {
    try { return window.performance.now(); } catch (e) { return Date.now(); }
  }
  function startClock() {
    if (visibleSince === null && !durationSent) visibleSince = nowMs();
  }
  function stopClock() {
    if (visibleSince !== null) {
      visibleMs += Math.max(0, nowMs() - visibleSince);
      visibleSince = null;
    }
  }

  function sendDuration(reason) {
    if (durationSent) return;
    durationSent = true;
    stopClock();
    sendEvent('page_duration', '', {
      visible_ms: Math.max(0, Math.round(visibleMs)),
      reason: reason
    }, { leave: true });
  }

  function stopTracking() {
    try { sendDuration('stop'); } catch (e) {}
    try { flushQueue(); } catch (e) {}
    active = false;
    try { document.documentElement.setAttribute('data-hw2-tracker', 'stopped'); } catch (e) {}
  }

  /* -------------------------------------------------------- 頁面結果筆數（best-effort） */
  // 修正：原本只數畫面上的卡片（每頁 6 班）就當成 result_count，結果總是 0/6；
  // 改為優先讀頁面上的「符合條件的車次（N）」標題與摘要列的「共 N 班」，讀不到才退回數卡片。
  function resultCount() {
    try {
      var nodes = document.querySelectorAll('h2, .summary__when');
      for (var i = 0; i < nodes.length; i += 1) {
        var text = String(nodes[i].textContent || '');
        var m = text.match(/符合條件的車次[（(]\s*(\d+)/) || text.match(/共\s*(\d+)\s*班/);
        if (m) return parseInt(m[1], 10);
      }
      return document.querySelectorAll('.train, .trip, .result').length;
    } catch (e) { return 0; }
  }

  /* ------------------------------------------------------------- 表單輔助 */
  function formKey(form) {
    if (!form) return 'form';
    try {
      if (form.id) return form.id;
      var action = form.getAttribute && form.getAttribute('action');
      if (action) return action;
      var method = (form.getAttribute('method') || 'get').toLowerCase();
      return pageId + '_form_' + method;
    } catch (e) { return 'form'; }
  }

  function validityReason(field) {
    try {
      var v = field && field.validity;
      if (!v) return 'value_missing';
      if (v.valueMissing) return 'value_missing';
      if (v.typeMismatch) return 'type_mismatch';
      if (v.patternMismatch) return 'pattern_mismatch';
      return 'value_missing';
    } catch (e) { return 'value_missing'; }
  }

  function firstInvalidField(form) {
    try {
      var elements = form.elements || [];
      for (var i = 0; i < elements.length; i += 1) {
        var el = elements[i];
        if (!el || !el.willValidate) continue;
        if (el.validity && el.validity.valid === false) return el;
      }
    } catch (e) {}
    return null;
  }

  var lastInvalid = { key: '', at: 0 };

  function sendFormInvalid(form, field, reason) {
    var fieldName = field ? String(field).slice(0, 40) : 'form';
    var key = formKey(form) + '|' + fieldName;
    var now = Date.now();
    if (lastInvalid.key === key && now - lastInvalid.at < 1000) return;
    lastInvalid = { key: key, at: now };
    // novalidate 表單不阻止送出，送出流程會換頁 → keepalive 保住這筆
    sendEvent('form_invalid', 'form_' + normalizeKey(formKey(form)), {
      field: fieldName,
      reason: reason || 'value_missing'
    }, { keepalive: true });
  }

  var lastValidated = { key: '', at: 0 };

  function sendFormValidated(form) {
    var key = formKey(form);
    var now = Date.now();
    if (lastValidated.key === key && now - lastValidated.at < 1000) return;
    lastValidated = { key: key, at: now };
    // 真表單送出後會立刻換頁，keepalive 讓請求不被卸載中斷
    sendEvent('form_validated', 'form_' + normalizeKey(key), {}, { keepalive: true });
  }

  /* ------------------------------------------------------- 導覽目的地對照表 */
  var PATH_PAGE_MAP = [
    [/^\/$/, 'home'],
    [/^\/search\/results\/?$/, 'results'],
    [/^\/search\/?$/, 'search'],
    [/^\/compare\/?$/, 'compare'],
    [/^\/fares\/?$/, 'fares'],
    [/^\/status\/?$/, 'status'],
    [/^\/my\/bookings\/?$/, 'my_bookings'],
    [/^\/my\/profile\/?$/, 'profile'],
    [/^\/accounts\/login\/?$/, 'login'],
    [/^\/accounts\/signup\/?$/, 'signup'],
    [/^\/analytics\/?$/, 'analytics'],
    [/^\/booking\/complete\/[^/]+\/?$/, 'complete'],
    [/^\/booking\/[^/]+\/carriage\/?$/, 'carriage'],
    [/^\/booking\/[^/]+\/ticket\/?$/, 'ticket'],
    [/^\/booking\/[^/]+\/passenger\/?$/, 'passenger']
  ];

  function pageIdFromHref(href) {
    if (!href) return '';
    try {
      var url = new URL(href, window.location.href);
      if (url.origin !== window.location.origin) return '';
      for (var i = 0; i < PATH_PAGE_MAP.length; i += 1) {
        if (PATH_PAGE_MAP[i][0].test(url.pathname)) return PATH_PAGE_MAP[i][1];
      }
    } catch (e) {}
    return '';
  }

  /* -------------------------------------------------------------- 搜尋欄判定 */
  function isSearchField(el) {
    if (!el || el.nodeType !== 1 || el.tagName !== 'INPUT') return false;
    var type = (el.getAttribute('type') || 'text').toLowerCase();
    if (type === 'search') return true;
    if (type !== 'text') return false;
    var name = (el.getAttribute('name') || '').toLowerCase();
    var id = (el.getAttribute('id') || '').toLowerCase();
    if (name === 'from' || name === 'to' || id === 'q-from' || id === 'q-to' || id === 'from' || id === 'to') return true;
    var form = el.form || (el.closest ? el.closest('form') : null);
    var action = form && form.getAttribute ? String(form.getAttribute('action') || '') : '';
    return /search|results/i.test(action);
  }

  var searchTimer = null;
  var composing = false;
  var lastSearch = { sig: '', at: 0 };

  function scheduleSearch(el) {
    if (searchTimer) window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(function () {
      searchTimer = null;
      try {
        var length = String(el.value || '').trim().length;
        if (!length) return; // 空字串不記，避免無意義事件
        var sig = pageId + '|' + normalizeKey(el.getAttribute('name') || el.id || 'q') + '|' + length;
        var now = Date.now();
        if (lastSearch.sig === sig && now - lastSearch.at < 1500) return;
        lastSearch = { sig: sig, at: now };
        sendEvent('search', 'search_' + pageId, {
          keyword_length: length,
          result_count: resultCount()
        });
      } catch (e) { debugLog('search send failed', e); }
    }, SEARCH_DEBOUNCE_MS);
  }

  /* ------------------------------------------------------------ 除錯面板 */
  var panel = null;

  var PANEL_CSS = [
    '[data-hw2-debug-root]{font:12px/1.45 system-ui,-apple-system,"Segoe UI","Noto Sans TC",sans-serif;color:#0f172a}',
    '.hw2dbg{position:fixed;right:12px;bottom:64px;z-index:9998;width:min(430px,calc(100vw - 24px));max-height:42vh;display:flex;flex-direction:column;background:#fff;border:1px solid #c7d2e0;border-radius:10px;box-shadow:0 8px 24px rgba(11,79,143,.18);overflow:hidden}',
    '.hw2dbg__bar{display:flex;align-items:center;gap:6px;padding:6px 8px;background:#0B4F8F;color:#fff;font-weight:700}',
    '.hw2dbg__bar button{font:11px/1 inherit;padding:3px 7px;border:0;border-radius:5px;background:rgba(255,255,255,.18);color:#fff;cursor:pointer}',
    '.hw2dbg__bar button:hover,.hw2dbg__bar button:focus-visible{background:rgba(255,255,255,.32);outline:2px solid #fff}',
    '.hw2dbg__sp{margin-left:auto}',
    '.hw2dbg__sum{font-weight:400;font-size:11px;opacity:.92}',
    '.hw2dbg__body{overflow:auto;max-height:calc(42vh - 34px)}',
    '.hw2dbg table{width:100%;border-collapse:collapse;font-size:11px}',
    '.hw2dbg th,.hw2dbg td{padding:3px 6px;text-align:left;border-bottom:1px solid #e6edf5;white-space:nowrap}',
    '.hw2dbg th{position:sticky;top:0;background:#eef4fb;font-weight:700}',
    '.hw2dbg td.hw2dbg__tg{max-width:140px;overflow:hidden;text-overflow:ellipsis}',
    '.hw2dbg__tag{display:inline-block;padding:0 5px;border-radius:999px;background:#eef4fb}',
    '.hw2dbg__tag[data-s="sent"],.hw2dbg__tag[data-s="beacon"],.hw2dbg__tag[data-s="resent"]{background:#dcfce7;color:#166534}',
    '.hw2dbg__tag[data-s="queued"],.hw2dbg__tag[data-s="sending"]{background:#fef3c7;color:#92400e}',
    '.hw2dbg__tag[data-s^="rejected"],.hw2dbg__tag[data-s="dropped"]{background:#fee2e2;color:#991b1b}',
    '.hw2dbg-pill{position:fixed;right:12px;bottom:64px;z-index:9998;padding:5px 10px;border:1px solid #c7d2e0;border-radius:999px;background:#fff;color:#0B4F8F;font:12px/1.2 system-ui,sans-serif;font-weight:700;cursor:pointer;box-shadow:0 4px 12px rgba(11,79,143,.18);display:none}'
  ].join('');

  function escapeHtml(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function timeLabel(ms) {
    try {
      var d = new Date(ms);
      var p = function (n) { return (n < 10 ? '0' : '') + n; };
      return p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds());
    } catch (e) { return '--:--:--'; }
  }

  function statusLabel(status) {
    if (status === 'sending') return '送出中';
    if (status === 'sent') return '已送出';
    if (status === 'beacon') return '已送出(beacon)';
    if (status === 'queued') return '佇列中';
    if (status === 'resent') return '重送成功';
    if (status === 'dropped') return '重試失敗';
    if (String(status).indexOf('rejected_') === 0) return '被拒 ' + String(status).slice(9);
    return String(status || '');
  }

  function ensurePanel() {
    if (!debugMode || panel) return panel;
    try {
      var style = document.createElement('style');
      style.setAttribute('data-hw2-debug', 'style');
      style.textContent = PANEL_CSS;
      document.head.appendChild(style);

      var root = document.createElement('div');
      root.setAttribute('data-hw2-debug-root', '1');
      root.innerHTML = [
        '<div class="hw2dbg" data-hw2-dbg="panel">',
        '  <div class="hw2dbg__bar">',
        '    <strong>HW2 事件追蹤</strong>',
        '    <span class="hw2dbg__sum" data-hw2-dbg="summary"></span>',
        '    <span class="hw2dbg__sp"></span>',
        '    <button type="button" data-hw2-dbg="export" title="下載本頁事件 JSON">匯出 JSON</button>',
        '    <button type="button" data-hw2-dbg="clear" title="清空面板列表">清除</button>',
        '    <button type="button" data-hw2-dbg="close" title="關閉面板">×</button>',
        '  </div>',
        '  <div class="hw2dbg__body">',
        '    <table>',
        '      <thead><tr><th>time</th><th>type</th><th>page</th><th>target</th><th>seq</th><th>狀態</th></tr></thead>',
        '      <tbody data-hw2-dbg="rows"></tbody>',
        '    </table>',
        '  </div>',
        '</div>',
        '<button type="button" class="hw2dbg-pill" data-hw2-dbg="open">HW2 追蹤</button>'
      ].join('');
      document.body.appendChild(root);

      root.addEventListener('click', safe(function (event) {
        var trigger = event.target && event.target.closest ? event.target.closest('[data-hw2-dbg]') : null;
        if (!trigger) return;
        var action = trigger.getAttribute('data-hw2-dbg');
        if (action === 'export') exportJson();
        else if (action === 'clear') { records = []; recordIndex = {}; renderPanel(); }
        else if (action === 'close') togglePanel(false);
        else if (action === 'open') togglePanel(true);
      }));

      panel = {
        root: root,
        box: root.querySelector('[data-hw2-dbg="panel"]'),
        pill: root.querySelector('[data-hw2-dbg="open"]'),
        summary: root.querySelector('[data-hw2-dbg="summary"]'),
        rows: root.querySelector('[data-hw2-dbg="rows"]')
      };
      renderPanel();
    } catch (e) {
      debugLog('panel init failed', e);
    }
    return panel;
  }

  function togglePanel(show) {
    if (!panel) return;
    panel.box.style.display = show ? 'flex' : 'none';
    panel.pill.style.display = show ? 'none' : 'inline-block';
  }

  function renderPanel() {
    if (!debugMode) return;
    var ui = ensurePanel();
    if (!ui) return;
    try {
      var queued = readQueue().length;
      var sentCount = records.filter(function (r) {
        return r.status === 'sent' || r.status === 'beacon' || r.status === 'resent';
      }).length;
      ui.summary.textContent = 'page=' + pageId + ' · 已送 ' + sentCount + ' · 佇列 ' + queued;
      var rows = records.slice(-80).reverse().map(function (record) {
        var p = record.payload;
        return '<tr>' +
          '<td>' + escapeHtml(timeLabel(record.at)) + '</td>' +
          '<td>' + escapeHtml(p.event_type) + '</td>' +
          '<td>' + escapeHtml(p.page_id) + '</td>' +
          '<td class="hw2dbg__tg" title="' + escapeHtml(p.target_id) + '">' + escapeHtml(p.target_id || '—') + '</td>' +
          '<td>' + escapeHtml(p.seq) + '</td>' +
          '<td><span class="hw2dbg__tag" data-s="' + escapeHtml(record.status) + '">' + escapeHtml(statusLabel(record.status)) + '</span></td>' +
          '</tr>';
      }).join('');
      ui.rows.innerHTML = rows || '<tr><td colspan="6" style="padding:8px">尚無事件</td></tr>';
    } catch (e) {
      debugLog('panel render failed', e);
    }
  }

  function exportStamp() {
    var d = new Date();
    var p = function (n) { return (n < 10 ? '0' : '') + n; };
    return '' + d.getFullYear() + p(d.getMonth() + 1) + p(d.getDate()) + '-' + p(d.getHours()) + p(d.getMinutes());
  }

  function exportJson() {
    try {
      var payload = {
        exported_at: new Date().toISOString(),
        page_id: pageId,
        session_id: sessionId,
        ui_version: uiVersion || null,
        test_phase: testPhase || null,
        count: records.length,
        events: records.map(function (record) {
          var item = {};
          Object.keys(record.payload).forEach(function (key) { item[key] = record.payload[key]; });
          item.status = record.status;
          item.recorded_at = new Date(record.at).toISOString();
          return item;
        })
      };
      var blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
      var url = URL.createObjectURL(blob);
      var anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = 'hw2-events-' + exportStamp() + '.json';
      anchor.style.display = 'none';
      document.body.appendChild(anchor);
      anchor.click();
      window.setTimeout(function () {
        try { document.body.removeChild(anchor); URL.revokeObjectURL(url); } catch (e) {}
      }, 1000);
    } catch (e) {
      debugLog('export failed', e);
    }
  }

  /* ------------------------------------------------------------- 事件監聽 */
  function isDebugUi(el) {
    return !!(el && el.closest && el.closest('[data-hw2-debug-root]'));
  }

  // nav_click：導覽列 .nav a、頁尾 .appfoot a、首頁卡片 a.task
  document.addEventListener('click', safe(function (event) {
    if (event.defaultPrevented) return;
    if (event.button !== undefined && event.button !== 0) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    var link = event.target && event.target.closest ? event.target.closest('a[href]') : null;
    if (!link || isDebugUi(link)) return;
    if (link.getAttribute('target') === '_blank') return;
    var inNav = !!link.closest('.nav');
    var inFoot = !!link.closest('.appfoot');
    var isCard = link.matches('a.task');
    if (!inNav && !inFoot && !isCard) return;
    var dest = pageIdFromHref(link.getAttribute('href'));
    var target;
    var explicit = link.getAttribute('data-track');
    if (explicit && String(explicit).trim()) {
      target = String(explicit).trim().slice(0, 64);
    } else if (isCard) {
      target = 'card_' + (dest || normalizeText(link.textContent));
    } else {
      target = 'nav_' + (dest || normalizeText(link.textContent));
    }
    // 會換頁，用 sendBeacon 送
    sendEvent('nav_click', target, {}, { leave: true });
  }), true);

  // button_click：button、a.btn、[role=button]（排除 nav_click 規則內元素）
  document.addEventListener('click', safe(function (event) {
    if (event.defaultPrevented) return;
    var el = event.target && event.target.closest ? event.target.closest('button, a.btn, [role="button"]') : null;
    if (!el || isDebugUi(el)) return;
    if (el.closest('.nav') || el.closest('.appfoot') || el.matches('a.task')) return;
    // 圖表切換由 chart_change 專責（[data-chart-switch]／[data-chart-select]，analytics.js），
    // 不再重複記 button_click，避免 FIG-2 的按鈕次數被圖表切換墊高（RV-3 N2）。
    if (el.closest('[data-chart-switch], [data-chart-select]')) return;
    var target = elementTargetId(el, 'btn_');
    // keepalive：表單送出鈕可能緊接著換頁，避免請求被中斷
    sendEvent('button_click', target, {}, { keepalive: true });
  }), true);

  // search：input 事件 debounce 500ms；中文組字期間不送
  document.addEventListener('compositionstart', safe(function (event) {
    if (isSearchField(event.target)) composing = true;
  }), true);
  document.addEventListener('compositionend', safe(function (event) {
    if (!isSearchField(event.target)) return;
    composing = false;
    scheduleSearch(event.target);
  }), true);
  document.addEventListener('input', safe(function (event) {
    var el = event.target;
    if (!isSearchField(el)) return;
    if (composing || event.isComposing) return;
    scheduleSearch(el);
  }), true);

  // filter_change：select 變更（不含 chart 的 [data-chart-select]）
  document.addEventListener('change', safe(function (event) {
    var el = event.target;
    if (!el || el.tagName !== 'SELECT') return;
    if (el.hasAttribute('data-chart-select')) return;
    var field = normalizeKey(el.getAttribute('name') || el.id || 'select');
    var data = { result_count: resultCount() };
    data['selected_' + field] = String(el.value || '').slice(0, 40);
    sendEvent('filter_change', 'filter_' + field + '_' + pageId, data);
  }), true);

  // filter_change（chip）：results／my_bookings 的 a.chip 會換頁 → sendBeacon
  document.addEventListener('click', safe(function (event) {
    if (event.defaultPrevented) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    if (pageId !== 'results' && pageId !== 'my_bookings') return;
    var chip = event.target && event.target.closest ? event.target.closest('a.chip') : null;
    if (!chip || isDebugUi(chip)) return;
    var label = normalizeText(chip.textContent);
    var pressed = chip.getAttribute('aria-pressed') === 'true' || !!chip.querySelector('.chip__x');
    var data = { result_count: resultCount() };
    // 已選取（帶 ✕／aria-pressed=true）代表這次是「取消篩選」，否則「套用篩選」
    data['selected_' + label] = pressed ? 'clear' : 'apply';
    sendEvent('filter_change', 'filter_' + label + '_' + pageId, data, { leave: true });
  }), true);

  // chart_change：[data-chart-switch] 點擊、[data-chart-select] 變更
  document.addEventListener('click', safe(function (event) {
    var el = event.target && event.target.closest ? event.target.closest('[data-chart-switch]') : null;
    if (!el || isDebugUi(el)) return;
    sendEvent('chart_change', 'chart_' + pageId, {
      selected_chart: String(el.getAttribute('data-chart-switch') || '').trim().slice(0, 40)
    });
  }), true);
  document.addEventListener('change', safe(function (event) {
    var el = event.target;
    if (!el || !el.hasAttribute || !el.hasAttribute('data-chart-select')) return;
    sendEvent('chart_change', 'chart_' + pageId, {
      selected_chart: String(el.value || '').trim().slice(0, 40)
    });
  }), true);

  // form_invalid：原生 invalid（捕獲階段）；novalidate 表單由 submit 的 checkValidity 補判定
  document.addEventListener('invalid', safe(function (event) {
    var el = event.target;
    if (!el || !el.validity) return;
    var form = el.form || (el.closest ? el.closest('form') : null);
    sendFormInvalid(form, el.getAttribute('name') || el.id || 'form', validityReason(el));
  }), true);

  document.addEventListener('submit', safe(function (event) {
    var form = event.target;
    if (!form || form.tagName !== 'FORM') return;
    var valid = true;
    try { valid = form.checkValidity(); } catch (e) { valid = true; }
    if (!valid) {
      // 不阻止原送出流程（novalidate 表單照原樣送出，由伺服器驗證）
      var bad = firstInvalidField(form);
      sendFormInvalid(form, bad ? (bad.getAttribute('name') || bad.id || 'form') : 'form', bad ? validityReason(bad) : 'value_missing');
    } else {
      sendFormValidated(form);
    }
  }), true);

  // page_duration：可見時間分段累計
  document.addEventListener('visibilitychange', safe(function () {
    if (document.visibilityState === 'hidden') {
      stopClock();
      window.setTimeout(function () {
        try {
          if (document.visibilityState === 'hidden' && !durationSent) sendDuration('hidden');
        } catch (e) { debugLog('duration hidden failed', e); }
      }, HIDDEN_FLUSH_DELAY_MS);
    } else {
      startClock();
    }
  }));

  window.addEventListener('pagehide', safe(function () {
    if (!durationSent) sendDuration('pagehide');
  }));

  window.addEventListener('pageshow', safe(function (event) {
    // BFCache 返回：本文件已結算過就不再重送；若未結算則恢復計時
    if (event && event.persisted && !durationSent) startClock();
  }));

  window.addEventListener('online', safe(function () { flushQueue(); }));

  /* ---------------------------------------------------------------- 啟動 */
  function boot() {
    try {
      if (debugMode) ensurePanel();
      // 佇列先清（上一頁殘留），再記本頁 page_view
      flushQueue();
      if (document.visibilityState === 'hidden') {
        // 極端情況：載入時頁面已隱藏，先不計時
      } else {
        startClock();
      }
      sendEvent('page_view', '', {});
      debugLog('tracker ready', { pageId: pageId, sessionId: sessionId, testPhase: testPhase, uiVersion: uiVersion });
    } catch (e) {
      debugLog('boot failed', e);
    }
  }

  window.HW2Tracker = {
    enabled: true,
    pageId: pageId,
    sessionId: sessionId,
    stop: stopTracking,
    flush: function () { flushQueue(); },
    events: function () {
      return records.map(function (record) {
        return {
          event_type: record.payload.event_type,
          target_id: record.payload.target_id,
          page_id: record.payload.page_id,
          seq: record.payload.seq,
          status: record.status,
          data: record.payload.data
        };
      });
    },
    status: function () {
      return { page_id: pageId, queue: readQueue().length, recorded: records.length, duration_sent: durationSent };
    }
  };

  boot();
})();
