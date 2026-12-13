/* ==========================================================================================================
   shared.js: linked by Basic.html, Standard.html and Full.html from partials/; the engine inlines it.
   Reads the page's settings from <script id="brief-data" type="application/json"> (written by the engine):
     {"key": storage key, "limit": seconds or null, "scale": seconds the time bar spans,
      "phases": [{"id": "p1", "need": targets to finish it, "rows": ["t1_1", ...], "required": true, "mark": "short title"}]}
   and drives, through data- attributes in the markup:
     the mission clock     #clock, [data-clock-t], [data-clock-rem], [data-clock-go], [data-clock-reset]
     kill stamps           input[data-target=KEY] -> [data-stamp=KEY] shows T+mm:ss
     finished phases       [data-phase-box=ID] gets class done, [data-phase-stamp=ID] shows the time
     mission success       [data-success-stamp] shows MISSION SUCCESS T+mm:ss
     the time bar          [data-timebar] .tb-fill width, .tb-marks markers for finished phases
     the tally (Full)      [data-tally] shows required targets down / required targets
     fill-ins              input[data-fill=KEY]
     clear marks           [data-clear]
     print                 #print-btn
   State lives in localStorage (inside try/catch: the page works without it). DESIGN_SPEC.md section 8.
   ========================================================================================================== */
(function () {
  'use strict';
  var cfg;
  try { cfg = JSON.parse(document.getElementById('brief-data').textContent); }
  catch (e) { cfg = { key: 'nobrief:skeleton', limit: 2700, kind: 'limit', scale: 2700, phases: [], skeleton: true }; }   // a skeleton template opened as it is
  var $ = function (sel) { return Array.prototype.slice.call(document.querySelectorAll(sel)); };

  // ---- state: {clock: {acc, since}, kills: {key: seconds}, fills: {key: text}} ----
  var state = { clock: { acc: 0, since: null }, kills: {}, fills: {} };
  try {
    var saved = JSON.parse(localStorage.getItem(cfg.key) || 'null');
    if (saved && typeof saved === 'object') {
      state.clock = saved.clock || state.clock; state.kills = saved.kills || {}; state.fills = saved.fills || {};
    }
  } catch (e) { /* storage blocked or corrupt: start fresh */ }
  function save() { try { localStorage.setItem(cfg.key, JSON.stringify(state)); } catch (e) {} }

  // ---- clock: elapsed seconds since the player started it, minus pauses ----
  function elapsed() {
    var c = state.clock;
    return Math.max(0, Math.floor(c.acc + (c.since ? (Date.now() - c.since) / 1000 : 0)));
  }
  function mmss(s) {
    s = Math.max(0, Math.floor(s));
    var m = Math.floor(s / 60), r = s % 60;
    return (m < 10 ? '0' : '') + m + ':' + (r < 10 ? '0' : '') + r;
  }
  var clock = document.getElementById('clock');
  function drawClock() {
    var e = elapsed();
    $('[data-clock-t]').forEach(function (el) { el.textContent = 'T+' + mmss(e); });
    if (cfg.limit) {
      var left = cfg.limit - e;
      $('[data-clock-rem]').forEach(function (el) { el.textContent = left > 0 ? ' · REMAIN ' + mmss(left) : (cfg.kind === 'hold' ? ' · HELD' : ' · TIME UP'); });
      if (clock && cfg.kind === 'limit') { clock.classList.toggle('low', left > 0 && left <= 300); clock.classList.toggle('over', left <= 0); }
    }
    $('[data-clock-go]').forEach(function (b) { b.textContent = state.clock.since ? 'pause' : (e > 0 ? 'resume' : 'start'); });
  }
  $('[data-clock-go]').forEach(function (b) {
    b.addEventListener('click', function () {
      var c = state.clock;
      if (c.since) { c.acc += (Date.now() - c.since) / 1000; c.since = null; } else { c.since = Date.now(); }
      save(); drawClock(); drawBar();
    });
  });
  $('[data-clock-reset]').forEach(function (b) {
    b.addEventListener('click', function () { state.clock = { acc: 0, since: null }; save(); drawClock(); drawBar(); });
  });

  // ---- targets: a tick stamps the elapsed time; phases finish when enough of their rows are ticked ----
  function phaseDone(p) {
    var times = p.rows.filter(function (k) { return k in state.kills; }).map(function (k) { return state.kills[k]; });
    times.sort(function (a, b) { return a - b; });
    return times.length >= p.need ? times[p.need - 1] : null;   // finish time = the kill that completed it
  }
  function drawMarks() {
    $('input[data-target]').forEach(function (cb) {
      var k = cb.getAttribute('data-target');
      cb.checked = k in state.kills;
      $('[data-stamp="' + k + '"]').forEach(function (el) { el.textContent = k in state.kills ? 'T+' + mmss(state.kills[k]) : ''; });
      $('[data-row="' + k + '"]').forEach(function (el) { el.classList.toggle('killed', k in state.kills); });
    });
    var allRequired = true, lastRequired = 0, marks = [];
    cfg.phases.forEach(function (p) {
      var t = phaseDone(p);
      $('[data-phase-box="' + p.id + '"]').forEach(function (el) { el.classList.toggle('done', t !== null); });
      $('[data-phase-stamp="' + p.id + '"]').forEach(function (el) { el.textContent = t !== null ? 'done T+' + mmss(t) : ''; });
      if (t !== null) marks.push({ t: t, label: p.mark });
      if (p.required) { if (t === null) allRequired = false; else lastRequired = Math.max(lastRequired, t); }
    });
    var anyRequired = cfg.phases.some(function (p) { return p.required; });
    $('[data-success-stamp]').forEach(function (el) { el.textContent = anyRequired && allRequired ? 'MISSION SUCCESS T+' + mmss(lastRequired) : ''; });
    var req = $('input[data-target][data-req]'), down = req.filter(function (cb) { return cb.checked; }).length;
    $('[data-tally]').forEach(function (el) { el.textContent = down + '/' + req.length; });
    // time bar markers for finished phases
    $('[data-timebar] .tb-marks').forEach(function (box) {
      box.textContent = '';
      var lastShown = -100;   // a name closer than 12 % to the previous one is left off (it stays in the block's tooltip)
      marks.slice().sort(function (a, b) { return a.t - b.t; }).forEach(function (m) {
        var d = document.createElement('div'), pc = Math.min(100, 100 * m.t / cfg.scale);
        d.style.left = pc + '%'; d.title = m.label + ' done T+' + mmss(m.t);
        d.className = 'tb-mark' + (pc < 9 ? ' l' : pc > 91 ? ' r' : '');
        if (pc - lastShown >= 12) { var s = document.createElement('span'); s.textContent = m.label; d.appendChild(s); lastShown = pc; }
        box.appendChild(d);
      });
    });
  }
  $('input[data-target]').forEach(function (cb) {
    cb.addEventListener('change', function () {
      var k = cb.getAttribute('data-target');
      if (cb.checked) state.kills[k] = elapsed(); else delete state.kills[k];
      save(); drawMarks();
    });
  });

  // ---- fill-ins (at most two, for observations the player must note) ----
  $('input[data-fill]').forEach(function (el) {
    var k = el.getAttribute('data-fill');
    if (state.fills[k] != null) el.value = state.fills[k];
    el.addEventListener('input', function () { state.fills[k] = el.value; save(); });
  });

  // ---- clear marks: ticks, stamps and fill-ins (the clock has its own reset) ----
  $('[data-clear]').forEach(function (b) {
    b.addEventListener('click', function () {
      state.kills = {}; state.fills = {}; save();
      $('input[data-fill]').forEach(function (el) { el.value = ''; });
      drawMarks();
    });
  });

  // ---- time bar: filled to the elapsed time, and slid left so "now" sits at the edge of the green strip ----
  function drawBar() {
    var f = Math.min(1, elapsed() / cfg.scale), printed = document.documentElement.classList.contains('print-mode');
    $('[data-timebar] .tb-fill').forEach(function (el) { el.style.width = 100 * f + '%'; });
    $('[data-timebar] .tb-slide').forEach(function (el) {
      el.style.transform = printed || !f ? '' : 'translateX(' + (-f * el.clientWidth).toFixed(1) + 'px)';
    });
  }

  // ---- print: print mode on, print dialog, print mode off when the dialog closes ----
  var printing = false;
  function printMode(on) { document.documentElement.classList.toggle('print-mode', on); drawBar(); }
  var pb = document.getElementById('print-btn');
  if (pb) pb.addEventListener('click', function () { printing = true; printMode(true); fitZoom(false); window.print(); });
  window.addEventListener('beforeprint', function () { printMode(true); fitZoom(false); });
  window.addEventListener('afterprint', function () { printing = false; printMode(false); fitZoom(true); });

  // ---- fit: zoom the sheet to the window, up or down, so it fills the window without scrolling (never while printing) ----
  // the sheet keeps its page proportions; the zoom is the smaller of what the width and the height allow. Its margins and outline scale with it.
  var sheet = document.getElementById('sheet');
  function fitZoom(on) {
    if (!on) { sheet.style.zoom = ''; return; }
    sheet.style.zoom = '';
    var w = sheet.offsetWidth + 26, h = sheet.offsetHeight + 48;   // the outline is 13 px each side; the margin 24 px top and bottom
    var z = Math.min((window.innerWidth - 16) / w, (window.innerHeight - 4) / h);
    sheet.style.zoom = z > 0.2 && Math.abs(z - 1) > 0.01 ? z : '';
  }
  window.addEventListener('resize', function () { if (!printing) fitZoom(true); });

  // ---- fit check: does anything stick out of the sheet or get clipped inside it? ----
  // fonts differ between machines (Cascadia Mono, Consolas, Menlo, DejaVu Sans Mono): when the text does not fit, the sheet
  // first tightens itself a step or two (class fit-1, fit-2 on <html>: letter spacing, then line height) before reporting it
  function fitCheck() {
    if (cfg.skeleton) { document.documentElement.setAttribute('data-fit', 'skeleton'); return; }   // placeholders, not content
    var z = sheet.style.zoom, html = document.documentElement, r;
    sheet.style.zoom = '';
    html.classList.remove('fit-1', 'fit-2');
    r = measure();
    for (var level = 1; r.bad && level <= 2; level++) {
      html.classList.remove('fit-1', 'fit-2'); html.classList.add('fit-' + level);
      r = measure();
    }
    sheet.style.zoom = z;
    html.setAttribute('data-fit', r.bad ? 'overflow' : 'ok');
    var w = document.getElementById('fit-warn');
    if (r.bad && w) w.textContent = (r.cut ? 'Text is cut off (' + Math.ceil(r.over) + ' px too wide): shorten it, in <' : 'This page does not fit on one sheet (' + Math.ceil(r.over) + ' px over): shorten the text in or before <') + r.bad.tagName.toLowerCase() +
      (r.bad.className ? ' class="' + r.bad.className + '"' : '') + '> "' + (r.bad.textContent || '').trim().slice(0, 60) + '"';
  }

  function measure() {
    var box = sheet.getBoundingClientRect(), bad = sheet.scrollHeight > sheet.clientHeight + 2 ? sheet : null, over = bad ? sheet.scrollHeight - sheet.clientHeight : 0, cut = false;
    var all = sheet.querySelectorAll('*');
    function clipped(el) {   // inside a box that hides its overflow (that box's own check covers it)
      for (var p = el.parentElement; p && p !== sheet; p = p.parentElement) {
        var ps = getComputedStyle(p);
        if (ps.overflowX !== 'visible' || ps.overflowY !== 'visible') return true;
      }
      return false;
    }
    function inFlow(el) {
      var cs = getComputedStyle(el);
      return cs.display !== 'none' && cs.position !== 'fixed' && cs.position !== 'absolute' && !(el.closest('svg') && el.tagName.toLowerCase() !== 'svg') && !clipped(el);
    }
    for (var i = 0; i < all.length && !bad; i++) {
      var el = all[i];
      if (!inFlow(el)) continue;
      var r = el.getBoundingClientRect(), cs = getComputedStyle(el);
      // past the sheet's edge
      if (r.width && (r.bottom > box.bottom + 1 || r.right > box.right + 1)) { bad = el; over = Math.max(r.bottom - box.bottom, r.right - box.right); break; }
      // text cut off with an ellipsis (a one-line cell too narrow for it); the scripted calls are shortened on purpose (data-clip)
      if (/ellipsis/.test(cs.textOverflow) && !el.closest('[data-clip]')) {
        // a cell's text against the room inside it, with 4 px to spare (a fit by a pixel is a cut-off in print or at another zoom)
        var rg = document.createRange(); rg.selectNodeContents(el);
        var room = el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight), need = rg.getBoundingClientRect().width;
        var tight = cs.display === 'table-cell' && el.textContent.trim() && need > room - 4;   // only a cell has a width of its own; a flex item is as wide as its text
        if (tight || el.scrollWidth > el.clientWidth + 1) { bad = el; cut = true; over = Math.max(1, need - room + 4); break; }
      }
      // content clipped by a box that hides its overflow
      if (/hidden|clip|auto|scroll/.test(cs.overflowY) && el.tagName.toLowerCase() !== 'input' && el.scrollHeight > el.clientHeight + 2 &&
          !/ellipsis/.test(cs.textOverflow)) { bad = el; over = el.scrollHeight - el.clientHeight; break; }
      // a block squeezed shorter than its content, which then spills over the next block (absolute labels do not count)
      for (var c = el.firstElementChild; c; c = c.nextElementSibling) {
        if (inFlow(c) && c.getBoundingClientRect().height && c.getBoundingClientRect().bottom > r.bottom + 2) { bad = c; over = c.getBoundingClientRect().bottom - r.bottom; break; }
      }
    }
    return { bad: bad, over: over, cut: cut };
  }

  drawClock(); drawMarks(); drawBar(); fitCheck(); fitZoom(true);
  setInterval(function () { drawClock(); drawBar(); }, 1000);    // the clock face and the sliding time bar every second
})();
