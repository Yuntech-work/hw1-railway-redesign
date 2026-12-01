/* ============================================================
   HW2 /analytics/ 圖表渲染（WS-4）
   ------------------------------------------------------------
   - 只在本頁載入（templates/railway/analytics.html 的 extra_js）。
   - 資料來源：後端以 json_script 輸出的 #analytics-chart-data（不手拼 JSON 字串）。
   - 五張圖：dailyEventsChart／eventTypeChart／pageChart／durationChart／feedbackChart。
   - FIG-1 的型態切換鈕（[data-chart-switch]）只在這裡切換 Chart type 與 aria-pressed；
     chart_change 事件由 tracker.js（WS-2）負責送出，本檔不送任何事件。
   - 任何錯誤都不得讓頁面壞掉：Chart.js 未載入、資料為空或格式錯誤時顯示可讀提示。
   ============================================================ */
(function () {
  'use strict';

  var DATA_ID = 'analytics-chart-data';

  var COLORS = {
    primary: '#0B4F8F',
    primarySoft: 'rgba(11, 79, 143, 0.16)',
    accent: '#C43E06',
    accentSoft: 'rgba(196, 62, 6, 0.85)',
    success: '#256B3C',
    text: '#16202B',
    text2: '#43505F',
    grid: '#E2E8F0',
    tooltipBg: '#10182A'
  };

  var CANVAS_IDS = ['dailyEventsChart', 'eventTypeChart', 'pageChart', 'durationChart', 'feedbackChart'];

  var prefersReducedMotion = false;
  try {
    prefersReducedMotion = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  } catch (e) { prefersReducedMotion = false; }

  function readData() {
    var el = document.getElementById(DATA_ID);
    if (!el) return null;
    var raw = '';
    try { raw = el.textContent || ''; } catch (e) { return null; }
    if (!raw) return null;
    try { return JSON.parse(raw); } catch (e2) { return null; }
  }

  function cardOf(canvas) {
    if (!canvas) return null;
    try { return canvas.closest ? canvas.closest('.chart-card') : null; } catch (e) { return null; }
  }

  function setCardEmpty(canvas, message) {
    var card = cardOf(canvas);
    if (!card) return;
    card.classList.add('is-empty');
    var note = card.querySelector('.chart-empty');
    if (note && message) note.textContent = message;
    canvas.hidden = true;
  }

  function markChartsUnavailable(message) {
    for (var i = 0; i < CANVAS_IDS.length; i += 1) {
      var canvas = document.getElementById(CANVAS_IDS[i]);
      if (canvas) setCardEmpty(canvas, message);
    }
  }

  function hasSeries(values) {
    if (!values || !values.length) return false;
    for (var i = 0; i < values.length; i += 1) {
      if (Number(values[i]) > 0) return true;
    }
    return false;
  }

  // FIG-4 的空資料判定必須用「有效 n > 0」，不能看平均秒數是否為 0：
  // 平均 0.04 秒（2 位小數）仍是有效資料，用 values 加總會被誤判成 N=0。
  function hasValidDuration(data) {
    var ns = data && data.n ? data.n : [];
    for (var i = 0; i < ns.length; i += 1) {
      if (Number(ns[i]) > 0) return true;
    }
    // 舊 payload 沒有 n 時才退回看數值（新 payload 一律帶 n）
    return !ns.length && hasSeries(data && data.values);
  }

  function fontFamily() {
    try {
      var css = window.getComputedStyle(document.body).fontFamily;
      return css || 'system-ui, sans-serif';
    } catch (e) {
      return 'system-ui, sans-serif';
    }
  }

  function baseOptions(extra) {
    var family = fontFamily();
    var options = {
      responsive: true,
      maintainAspectRatio: false,
      animation: prefersReducedMotion ? false : { duration: 350 },
      interaction: { mode: 'index', intersect: false },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: COLORS.tooltipBg,
          titleFont: { family: family, size: 13 },
          bodyFont: { family: family, size: 13 },
          padding: 10,
          displayColors: false
        }
      },
      scales: {
        x: {
          grid: { color: COLORS.grid, drawBorder: false },
          ticks: { color: COLORS.text2, font: { family: family, size: 12 }, autoSkip: true, maxRotation: 0 }
        },
        y: {
          beginAtZero: true,
          grid: { color: COLORS.grid, drawBorder: false },
          ticks: { color: COLORS.text2, font: { family: family, size: 12 }, precision: 0 }
        }
      }
    };
    if (extra) {
      Object.keys(extra).forEach(function (key) {
        options[key] = extra[key];
      });
    }
    return options;
  }

  function tooltipCount(suffix) {
    return function (context) {
      var label = context.label || (context.dataset && context.dataset.label) || '';
      var value = context.parsed && typeof context.parsed === 'object'
        ? (context.parsed.y !== undefined ? context.parsed.y : context.parsed.x)
        : context.parsed;
      return label + '：' + value + ' ' + suffix;
    };
  }

  var charts = {};

  function createChart(canvasId, config) {
    var canvas = document.getElementById(canvasId);
    if (!canvas) return null;
    if (canvas.hidden) return null;
    try {
      return new window.Chart(canvas.getContext('2d'), config);
    } catch (err) {
      setCardEmpty(canvas, '圖表繪製失敗，數字仍可由圖說核對');
      return null;
    }
  }

  /* ------------------------------------------------------------- FIG-1 */
  function renderDaily(data) {
    var canvasId = 'dailyEventsChart';
    var canvas = document.getElementById(canvasId);
    if (!canvas) return;
    if (!hasSeries(data.values)) {
      setCardEmpty(canvas, '尚無資料（N=0）');
      return;
    }
    charts.daily = createChart(canvasId, {
      type: 'line',
      data: {
        labels: data.labels,
        datasets: [{
          label: '事件筆數',
          data: data.values,
          borderColor: COLORS.primary,
          backgroundColor: COLORS.primarySoft,
          borderWidth: 2,
          pointRadius: 3,
          pointHoverRadius: 5,
          pointBackgroundColor: COLORS.primary,
          tension: 0.3,
          fill: true
        }]
      },
      options: baseOptions({
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: COLORS.tooltipBg,
            callbacks: { label: tooltipCount('筆') }
          }
        }
      })
    });
  }

  function switchDaily(type) {
    var chart = charts.daily;
    if (!chart) return;
    try {
      chart.config.type = (type === 'bar') ? 'bar' : 'line';
      var dataset = chart.data.datasets[0];
      if (dataset) {
        if (chart.config.type === 'bar') {
          dataset.fill = false;
          dataset.tension = 0;
          dataset.backgroundColor = COLORS.accentSoft;
          dataset.borderColor = COLORS.accent;
          chart.options.scales.x.grid = { display: false };
        } else {
          dataset.fill = true;
          dataset.tension = 0.3;
          dataset.backgroundColor = COLORS.primarySoft;
          dataset.borderColor = COLORS.primary;
          chart.options.scales.x.grid = { color: COLORS.grid, drawBorder: false };
        }
      }
      chart.update();
    } catch (e) {
      /* 切換失敗不影響頁面其他功能 */
    }
    var canvas = document.getElementById('dailyEventsChart');
    if (canvas) {
      canvas.setAttribute(
        'aria-label',
        chart.config.type === 'bar'
          ? '每日操作趨勢長條圖：依日期分組的事件筆數'
          : '每日操作趨勢折線圖：依日期分組的事件筆數'
      );
    }
  }

  /* ------------------------------------------------------------- FIG-2 */
  function renderEventTypes(data) {
    var canvas = document.getElementById('eventTypeChart');
    if (!canvas) return;
    if (!hasSeries(data.values)) {
      setCardEmpty(canvas, '尚無資料（N=0）');
      return;
    }
    charts.eventTypes = createChart('eventTypeChart', {
      type: 'bar',
      data: {
        labels: data.labels,
        datasets: [{
          label: '事件筆數',
          data: data.values,
          backgroundColor: COLORS.primary,
          borderRadius: 4,
          maxBarThickness: 26
        }]
      },
      options: baseOptions({
        indexAxis: 'y',
        plugins: {
          legend: { display: false },
          tooltip: { backgroundColor: COLORS.tooltipBg, callbacks: { label: tooltipCount('筆') } }
        }
      })
    });
  }

  /* ------------------------------------------------------------- FIG-3 */
  function renderPages(data) {
    var canvas = document.getElementById('pageChart');
    if (!canvas) return;
    if (!hasSeries(data.values)) {
      setCardEmpty(canvas, '尚無資料（N=0）');
      return;
    }
    charts.pages = createChart('pageChart', {
      type: 'bar',
      data: {
        labels: data.labels,
        datasets: [{
          label: '事件筆數',
          data: data.values,
          backgroundColor: COLORS.primary,
          borderRadius: 4,
          maxBarThickness: 26
        }]
      },
      options: baseOptions({
        indexAxis: 'y',
        plugins: {
          legend: { display: false },
          tooltip: { backgroundColor: COLORS.tooltipBg, callbacks: { label: tooltipCount('筆') } }
        }
      })
    });
  }

  /* ------------------------------------------------------------- FIG-4 */
  function renderDurations(data) {
    var canvas = document.getElementById('durationChart');
    if (!canvas) return;
    if (!hasValidDuration(data)) {
      setCardEmpty(canvas, '尚無有效停留時間資料（N=0）');
      return;
    }
    var ns = data.n || [];
    charts.durations = createChart('durationChart', {
      type: 'bar',
      data: {
        labels: data.labels,
        datasets: [{
          label: '平均可見秒數',
          data: data.values,
          backgroundColor: COLORS.success,
          borderRadius: 4,
          maxBarThickness: 26
        }]
      },
      options: baseOptions({
        indexAxis: 'y',
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: COLORS.tooltipBg,
            callbacks: {
              label: function (context) {
                var idx = context.dataIndex;
                var n = ns[idx] !== undefined ? ns[idx] : '—';
                var seconds = Number(context.parsed.x);
                return (context.label || '') + '：' + (isNaN(seconds) ? context.parsed.x : seconds.toFixed(2)) + ' 秒（有效 n=' + n + '）';
              }
            }
          }
        }
      })
    });
  }

  /* ------------------------------------------------------------- FIG-5 */
  function renderFeedback(data) {
    var canvas = document.getElementById('feedbackChart');
    if (!canvas) return;
    if (!hasSeries(data.like) && !hasSeries(data.dislike)) {
      setCardEmpty(canvas, '尚無回饋資料（N=0）');
      return;
    }
    charts.feedback = createChart('feedbackChart', {
      type: 'bar',
      data: {
        labels: data.labels,
        datasets: [
          {
            label: '讚',
            data: data.like,
            backgroundColor: COLORS.success,
            borderRadius: 4,
            maxBarThickness: 20
          },
          {
            label: '倒讚',
            data: data.dislike,
            backgroundColor: COLORS.accent,
            borderRadius: 4,
            maxBarThickness: 20
          }
        ]
      },
      options: baseOptions({
        indexAxis: 'y',
        interaction: { mode: 'nearest', axis: 'y', intersect: false },
        plugins: {
          legend: {
            display: true,
            position: 'top',
            labels: { boxWidth: 12, boxHeight: 12, color: COLORS.text2, font: { family: fontFamily(), size: 12 } }
          },
          tooltip: {
            backgroundColor: COLORS.tooltipBg,
            callbacks: {
              label: function (context) {
                return (context.dataset.label || '') + '：' + context.parsed.x + ' 筆';
              }
            }
          }
        }
      })
    });
  }

  /* --------------------------------------------------- FIG-1 型態切換 */
  function bindChartSwitches() {
    var buttons = document.querySelectorAll('[data-chart-switch]');
    if (!buttons.length) return;
    Array.prototype.forEach.call(buttons, function (button) {
      button.addEventListener('click', function () {
        var group = null;
        try { group = button.closest ? button.closest('.seg') : null; } catch (e) { group = null; }
        if (group) {
          var peers = group.querySelectorAll('[data-chart-switch]');
          Array.prototype.forEach.call(peers, function (peer) {
            peer.setAttribute('aria-pressed', peer === button ? 'true' : 'false');
          });
        } else {
          button.setAttribute('aria-pressed', 'true');
        }
        var target = String(button.getAttribute('data-chart-switch') || '');
        if (target === 'events_bar' || target === 'events_line') {
          switchDaily(target === 'events_bar' ? 'bar' : 'line');
        }
      });
    });
  }

  /* ------------------------------------------------------------ 啟動 */
  function init() {
    var data = readData();
    if (!data) {
      markChartsUnavailable('資料載入失敗，請重新整理本頁');
      return;
    }
    if (!window.Chart) {
      markChartsUnavailable('圖表元件（Chart.js）未載入，統計數字仍可由圖說核對');
      return;
    }
    try { renderDaily(data.daily || {}); } catch (e) { markChartsUnavailable('每日趨勢圖繪製失敗'); }
    try { renderEventTypes(data.eventTypes || {}); } catch (e2) { markChartsUnavailable('事件類型圖繪製失敗'); }
    try { renderPages(data.pages || {}); } catch (e3) { markChartsUnavailable('頁面操作圖繪製失敗'); }
    try { renderDurations(data.durations || {}); } catch (e4) { markChartsUnavailable('可見時間圖繪製失敗'); }
    try { renderFeedback(data.feedback || {}); } catch (e5) { markChartsUnavailable('回饋比較圖繪製失敗'); }
    bindChartSwitches();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
