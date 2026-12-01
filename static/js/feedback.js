/* ============================================================
   HW2 WS-3：頁面回饋 UI（讚／倒讚＋文字意見）
   契約：docs/HW2_EVENT_CONTRACT.md §6 POST /api/feedback/
   配對：templates/partials/_feedback.html、static/css/feedback.css
   原生 JS、無依賴；所有失敗都只影響回饋區塊，不影響原網站功能。
   ============================================================ */
(function () {
  'use strict';

  var MAX_LEN = 2000;
  var GENERIC_ERROR = '送出失敗，請稍後再試。';
  var ERROR_MESSAGES = {
    unknown_page_id: '這個頁面不在回饋範圍內，請重新整理後再試。',
    invalid_rating: '請先選擇「有幫助」或「沒幫助」。',
    empty_comment: '請填寫意見內容（1–2000 字）。',
    comment_too_long: '意見最多 2000 字，請縮短後再送出。'
  };
  var RATINGS = { like: true, dislike: true };

  function metaContent(name) {
    var el = document.querySelector('meta[name="' + name + '"]');
    return el && el.content ? el.content.trim() : '';
  }

  function cookieValue(name) {
    try {
      var parts = document.cookie ? document.cookie.split('; ') : [];
      for (var i = 0; i < parts.length; i += 1) {
        var eq = parts[i].indexOf('=');
        if (eq > -1 && parts[i].slice(0, eq) === name) {
          return decodeURIComponent(parts[i].slice(eq + 1));
        }
      }
    } catch (err) {
      /* cookie 不可用（隱私模式等）時忽略，改走 meta token */
    }
    return '';
  }

  function csrfToken() {
    var token = metaContent('csrf-token');
    if (token && token !== 'NOTPROVIDED') return token;
    return cookieValue('csrftoken');
  }

  function resolvePageId(mount) {
    var id = mount.getAttribute('data-page-id') || '';
    id = id.trim();
    if (!id) id = metaContent('page-id');
    return id.trim();
  }

  // 任何 handler 例外都不得影響原網站其他功能（契約 §8 同精神）。
  function safe(fn) {
    return function (event) {
      try {
        return fn(event);
      } catch (err) {
        return undefined;
      }
    };
  }

  function init() {
    var mount = document.getElementById('feedback-mount');
    if (!mount) return;
    var root = mount.querySelector('[data-feedback-root]');
    if (!root) return;
    if (root.getAttribute('data-feedback-init') === '1') return;

    var form = root.querySelector('[data-feedback-form]');
    var commentEl = root.querySelector('#feedback-comment');
    var counterEl = root.querySelector('[data-feedback-counter]');
    var statusEl = root.querySelector('[data-feedback-status]');
    var submitEl = root.querySelector('[data-feedback-submit]');
    var ratingEls = Array.prototype.slice.call(root.querySelectorAll('[data-rating]'));
    if (!form || !commentEl || !counterEl || !statusEl || !submitEl || !ratingEls.length) return;

    // 契約 §3：白名單外的 page_id 送出去只會被 400，故不顯示回饋區塊。
    var pageId = resolvePageId(mount);
    if (!pageId || pageId === 'unknown') return;

    var endpoint = metaContent('feedback-api') || '/api/feedback/';
    var submitLabel = submitEl.textContent.trim() || '送出回饋';
    var rating = '';
    var submitting = false;
    var sent = false;

    function setStatus(text, state) {
      statusEl.textContent = text || '';
      if (text) {
        statusEl.setAttribute('data-state', state || 'info');
      } else {
        statusEl.removeAttribute('data-state');
      }
    }

    function syncCounter() {
      var len = commentEl.value.length;
      counterEl.textContent = len + '/' + MAX_LEN;
      counterEl.setAttribute('data-full', len >= MAX_LEN ? 'true' : 'false');
      if (commentEl.value.trim()) commentEl.removeAttribute('aria-invalid');
    }

    function setBusy(busy) {
      root.setAttribute('aria-busy', busy ? 'true' : 'false');
      ratingEls.forEach(function (btn) { btn.disabled = busy; });
      commentEl.disabled = busy;
      submitEl.disabled = busy;
      submitEl.textContent = busy ? '送出中…' : submitLabel;
    }

    function selectRating(btn) {
      rating = btn.getAttribute('data-rating') || '';
      ratingEls.forEach(function (other) {
        other.setAttribute('aria-pressed', other === btn ? 'true' : 'false');
      });
      if (statusEl.getAttribute('data-state') === 'error') setStatus('', '');
    }

    function validate() {
      if (!RATINGS[rating]) {
        setStatus(ERROR_MESSAGES.invalid_rating, 'error');
        if (ratingEls[0]) ratingEls[0].focus();
        return null;
      }
      var comment = commentEl.value.trim();
      if (!comment) {
        setStatus(ERROR_MESSAGES.empty_comment, 'error');
        commentEl.setAttribute('aria-invalid', 'true');
        commentEl.focus();
        return null;
      }
      if (comment.length > MAX_LEN) {
        setStatus(ERROR_MESSAGES.comment_too_long, 'error');
        commentEl.setAttribute('aria-invalid', 'true');
        commentEl.focus();
        return null;
      }
      return { page_id: pageId, rating: rating, comment: comment };
    }

    function onSuccess(data) {
      sent = true;
      var id = data && data.id !== undefined && data.id !== null ? String(data.id) : '';
      var message = id ? '感謝你的回饋（#' + id + '）' : '感謝你的回饋';
      setBusy(false);
      form.hidden = true;
      root.setAttribute('data-state', 'done');
      setStatus(message, 'success');
      if (typeof statusEl.focus === 'function') statusEl.focus();
    }

    function send(payload) {
      submitting = true;
      setBusy(true);
      setStatus('', '');

      var headers = {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        'X-Requested-With': 'XMLHttpRequest'
      };
      var token = csrfToken();
      if (token) headers['X-CSRFToken'] = token;

      var request;
      if (typeof window.fetch !== 'function') {
        request = Promise.reject(new Error('fetch unavailable'));
      } else {
        request = window.fetch(endpoint, {
          method: 'POST',
          headers: headers,
          credentials: 'same-origin',
          body: JSON.stringify(payload)
        });
      }

      return request
        .then(function (response) {
          return response.json().catch(function () { return null; }).then(function (data) {
            if (response.ok && data && data.success) {
              onSuccess(data);
              return;
            }
            if (response.status === 400) {
              setStatus(ERROR_MESSAGES[data && data.code] || GENERIC_ERROR, 'error');
              return;
            }
            // 403（CSRF）／5xx／其他狀態碼：保留輸入，可重試
            setStatus(GENERIC_ERROR, 'error');
          });
        })
        .catch(function () {
          // 網路錯誤／JSON 解析失敗／fetch 不存在
          setStatus(GENERIC_ERROR, 'error');
        })
        .then(function () {
          if (!sent) {
            submitting = false;
            setBusy(false);
          }
        });
    }

    ratingEls.forEach(function (btn) {
      btn.addEventListener('click', safe(function () {
        if (submitting || sent) return;
        selectRating(btn);
      }));
    });

    commentEl.addEventListener('input', safe(syncCounter));

    form.addEventListener('submit', safe(function (event) {
      event.preventDefault();
      if (submitting || sent) return;
      var payload = validate();
      if (!payload) return;
      send(payload);
    }));

    syncCounter();
    setStatus('', '');
    root.hidden = false;
    root.setAttribute('data-feedback-init', '1');
  }

  function safeInit() {
    try {
      init();
    } catch (err) {
      // 回饋區塊初始化失敗時保持 hidden，原網站功能不受影響。
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', safeInit);
  } else {
    safeInit();
  }
})();
