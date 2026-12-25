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
     the pop-out map       .map-svg opens #mapbox; its marks and names come from <script id="map-data"> (tools/briefmap.py, large)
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
      save(); drawMarks(); if (map) map.redraw();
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
  var printing = false, map = null;   // map: the pop-out map, set at the end
  function printMode(on) { document.documentElement.classList.toggle('print-mode', on); drawBar(); }
  var pb = document.getElementById('print-btn');
  if (pb) pb.addEventListener('click', function () { if (map) map.close(); printing = true; printMode(true); fitZoom(false); window.print(); });
  window.addEventListener('beforeprint', function () { if (map && map.isOpen()) map.toPaper(); printMode(true); fitZoom(false); });   // Ctrl+P with the map open prints the map
  window.addEventListener('afterprint', function () { printing = false; if (map) map.offPaper(); printMode(false); fitZoom(true); });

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

  // ---- the pop-out map: the ground scales, the marks and names keep their size and are placed afresh at every zoom ----
  // u = drawing units of the large map (tools/briefmap.py); on screen: x = u * view.s + view.x
  function largeMap() {
    var box = document.getElementById('mapbox'), small = document.querySelector('.map-svg'), D;
    try { D = JSON.parse(document.getElementById('map-data').textContent); } catch (e) { return null; }   // a skeleton template
    if (!box || !small) return null;
    var pane = box.querySelector('.mb-view'), svg = box.querySelector('.mb-svg'), world = box.querySelector('.mb-world'), over = box.querySelector('.mb-over'),
        head = box.querySelector('.mb-head'), key = box.querySelector('.mb-key'), MAXZOOM = 24, IN = 96;
    var view = null, paper = null, opener = null, queued = false, pointers = {}, moved = false;

    function el(name, attrs, text) {
      var e = document.createElementNS('http://www.w3.org/2000/svg', name);
      for (var a in attrs) e.setAttribute(a, attrs[a]);
      if (text != null) e.textContent = text;
      return e;
    }
    function button(text, label, act, parent) {
      var b = document.createElement('button');
      b.type = 'button'; b.textContent = text; b.title = label; b.setAttribute('aria-label', label);
      b.addEventListener('click', act); parent.appendChild(b);
      return b;
    }

    // -- the view --
    function size() { return paper || { w: Math.max(50, pane.clientWidth), h: Math.max(50, pane.clientHeight) }; }
    function fitScale(z) { return Math.min(z.w / D.w, z.h / D.h); }
    function whole() { var z = size(), s = fitScale(z); return { s: s, x: (z.w - D.w * s) / 2, y: (z.h - D.h * s) / 2 }; }
    function clamp() {   // never lose the map: it covers the pane, or stays centred in it when smaller
      var z = size(), f = fitScale(z);
      view.s = Math.max(f, Math.min(f * MAXZOOM, view.s));
      var w = D.w * view.s, h = D.h * view.s;
      view.x = w <= z.w ? (z.w - w) / 2 : Math.min(0, Math.max(z.w - w, view.x));
      view.y = h <= z.h ? (z.h - h) / 2 : Math.min(0, Math.max(z.h - h, view.y));
    }
    function zoom(by, px, py) {
      var z = size(), old = view.s;
      if (px == null) { px = z.w / 2; py = z.h / 2; }
      view.s = Math.max(fitScale(z), Math.min(fitScale(z) * MAXZOOM, old * by));
      view.x = px - (px - view.x) * view.s / old; view.y = py - (py - view.y) * view.s / old;
      redraw();
    }
    function pan(dx, dy) { view.x += dx; view.y += dy; redraw(); }
    function redraw() {
      if (!view || queued) return;
      queued = true;
      requestAnimationFrame(function () { queued = false; if (view) draw(); });
    }

    // -- the drawing --
    function gridRef(u, v) {
      var g = D.grid;
      if (!g) return '';
      var c = Math.floor((u / D.k + D.left - g.x) / 1000), r = Math.floor((g.z - D.top + v / D.k) / 1000);
      if (c < 0 || r < 0 || c >= g.cols || r >= g.rows) return '';
      return rowName(r) + (c < 10 ? '0' : '') + c;
    }
    function rowName(r) { return String.fromCharCode(65 + Math.floor(r / 10), 97 + r % 10); }
    function draw() {
      clamp();
      var z = size(), s = view.s, km = 1000 * D.k * s, boxes = [], fs = 13;
      var X = function (u) { return u * s + view.x; }, Y = function (v) { return v * s + view.y; };
      svg.setAttribute('viewBox', '0 0 ' + z.w + ' ' + z.h);
      world.setAttribute('transform', 'translate(' + view.x.toFixed(2) + ' ' + view.y.toFixed(2) + ') scale(' + s.toFixed(5) + ')');
      over.textContent = '';
      var step = [1, 2, 5, 10, 20, 50, 100].filter(function (n) { return n * km >= 85; })[0] || 100, i, x, y;
      if (D.grid) {
        for (i = 0; i <= D.grid.cols; i += step) {
          x = X((D.grid.x + i * 1000 - D.left) * D.k);
          if (x < 0 || x > z.w) continue;
          over.appendChild(el('path', { 'class': 'm-grid', d: 'M' + x.toFixed(1) + ' 0V' + z.h }));
          over.appendChild(el('text', { 'class': 'm-axis', x: x + 3, y: z.h - 5, 'font-size': 11 }, (i < 10 ? '0' : '') + i));
        }
        for (i = 0; i <= D.grid.rows; i += step) {
          y = Y((D.top - D.grid.z + i * 1000) * D.k);
          if (y < 0 || y > z.h) continue;
          over.appendChild(el('path', { 'class': 'm-grid', d: 'M0 ' + y.toFixed(1) + 'H' + z.w }));
          over.appendChild(el('text', { 'class': 'm-axis', x: 3, y: y + 12, 'font-size': 11 }, rowName(i)));
        }
      }
      // marks closer than a dot's width on screen share one dot; zooming in takes them apart
      var sites = [];
      D.pins.forEach(function (p) {
        var px = X(p.x), py = Y(p.y), dead = !!(p.key && p.key in state.kills), near = sites.filter(function (q) { return q.cls === p.cls && Math.hypot(q.x - px, q.y - py) < 13; })[0];
        if (!near) sites.push(near = { x: px, y: py, cls: p.cls, texts: [], names: [], dead: true });
        near.dead = near.dead && dead;
        if (p.text && near.texts.indexOf(p.text) < 0) near.texts.push(p.text);
        if (p.name && near.names.indexOf(p.name) < 0) near.names.push(p.name);
      });
      sites = sites.filter(function (q) { return q.x > -9 && q.y > -9 && q.x < z.w + 9 && q.y < z.h + 9; });
      var st = D.start && { x: X(D.start.x), y: Y(D.start.y) }, first = D.pins.filter(function (p) { return p.cls === 'tgt'; })[0];
      if (st && first) over.appendChild(el('path', { 'class': 'm-route', d: 'M' + st.x + ' ' + st.y + 'L' + X(first.x) + ' ' + Y(first.y) }));
      var bases = D.places.map(function (p) { return { x: X(p.x), y: Y(p.y), p: p }; }).filter(function (q) { return q.x > 0 && q.y > 0 && q.x < z.w && q.y < z.h; });
      bases.forEach(function (q) { if (q.p.base) over.appendChild(el('circle', { 'class': 'm-base ' + q.p.side, cx: q.x, cy: q.y, r: 8 })); });
      sites.slice().reverse().forEach(function (q) {
        var r = q.cls === 'other' ? 3.6 : 6, c = 'm-' + q.cls + (q.dead ? ' killed' : '');
        over.appendChild(q.cls === 'prot' ? el('rect', { 'class': c, x: q.x - r, y: q.y - r, width: 2 * r, height: 2 * r }) : el('circle', { 'class': c, cx: q.x, cy: q.y, r: r }));
        boxes.push([q.x - r, q.y - r, q.x + r, q.y + r]);
      });
      if (st) { over.appendChild(el('rect', { 'class': 'm-start', x: st.x - 8, y: st.y - 5, width: 16, height: 10 })); boxes.push([st.x - 8, st.y - 5, st.x + 8, st.y + 5]); }
      var bar = step * km;
      boxes.push([0, z.h - 44, bar + 34, z.h], [z.w - 34, 0, z.w, 46]);
      // names: the first free side; a target's name always shows, so does a base that has a side; any other place's only where there is room
      function label(text, x, y, f, cls, gap, must) {
        var w = text.length * f * 0.61, best = null;
        [[gap, -f - 2], [-gap - w, -f - 2], [gap, 2], [-gap - w, 2], [-w / 2, -f - gap], [-w / 2, gap], [gap, -f / 2], [-gap - w, -f / 2]].some(function (o) {
          var a = x + o[0], b = y + o[1], hit = 0;
          if (a < 2 || b < 2 || a + w > z.w - 2 || b + f > z.h - 2) return false;
          boxes.forEach(function (q) { hit += Math.max(0, Math.min(a + w, q[2]) - Math.max(a, q[0])) * Math.max(0, Math.min(b + f, q[3]) - Math.max(b, q[1])); });
          if (!best || hit < best[0]) best = [hit, a, b];
          return !hit;
        });
        if (!best || (best[0] && !must)) return;
        boxes.push([best[1] - 4, best[2], best[1] + w + 4, best[2] + f]);
        over.appendChild(el('text', { 'class': cls, x: best[1].toFixed(1), y: (best[2] + f * 0.82).toFixed(1), 'font-size': f }, text));
      }
      sites.forEach(function (q) {
        var t = q.names.concat(q.texts.length ? [q.texts.join('\u00b7')] : []).join(' ');
        if (t) label(t, q.x, q.y, fs + 1, 'm-' + q.cls + '-t' + (q.dead ? ' killed' : ''), 9, true);
      });
      if (st) label(D.start.short, st.x, st.y, fs, 'm-start-t', 11, true);
      bases.forEach(function (q) { label(q.p.name, q.x, q.y, fs - 1, 'm-place ' + q.p.side, q.p.base ? 11 : 3, !!q.p.side); });
      // scale bar and north arrow
      over.appendChild(el('path', { 'class': 'm-inkline', d: 'M16 ' + (z.h - 24) + 'h' + bar + 'M16 ' + (z.h - 28) + 'v8M' + (16 + bar) + ' ' + (z.h - 28) + 'v8' }));
      over.appendChild(el('text', { 'class': 'm-ink', x: 16 + bar / 2, y: z.h - 31, 'font-size': 12, 'text-anchor': 'middle' }, step + ' km'));
      over.appendChild(el('path', { 'class': 'm-ink', d: 'M' + (z.w - 18) + ' 8l6 18h-12Z' }));
      over.appendChild(el('text', { 'class': 'm-ink', x: z.w - 18, y: 39, 'font-size': 12, 'text-anchor': 'middle' }, 'N'));
    }

    // -- what is under the pointer: the mark, the grid reference, distance and bearing from the start --
    function tell(px, py) {
      tip.textContent = '';
      if (px == null) return;
      var u = (px - view.x) / view.s, v = (py - view.y) / view.s, rows = [], near = [];
      if (u < 0 || v < 0 || u > D.w || v > D.h) return;
      D.pins.forEach(function (p) {
        if (p.title && Math.hypot(p.x * view.s + view.x - px, p.y * view.s + view.y - py) < 12) near.push((p.text ? p.text + '  ' : '') + p.title + (p.ref ? '  ' + p.ref : ''));
      });
      rows = near.slice(0, 8);
      if (near.length > 8) rows.push('and ' + (near.length - 8) + ' more');
      var where = gridRef(u, v);
      if (D.start) {
        var dx = (u - D.start.x) / D.k, dy = (D.start.y - v) / D.k, d = Math.hypot(dx, dy) / 1000, b = Math.round((Math.atan2(dx, dy) * 180 / Math.PI + 360) % 360) % 360;
        where += (where ? ' \u00b7 ' : '') + (d < 10 ? d.toFixed(1) : Math.round(d)) + ' km, bearing ' + ('00' + b).slice(-3) + ' from the start';
      }
      if (!rows.length) rows.push('');
      rows.concat([where]).forEach(function (t) { if (t) { var e = document.createElement('div'); e.textContent = t; tip.appendChild(e); } });
    }

    // -- open, close, full screen --
    function isOpen() { return !box.hidden; }
    function open() {
      if (isOpen()) return;
      opener = document.activeElement;
      box.hidden = false; sheet.inert = true; if (pb) pb.inert = true;
      document.documentElement.style.overflow = 'hidden';
      view = whole(); draw(); pane.focus();
    }
    function close() {
      if (!isOpen()) return;
      if (document.fullscreenElement) document.exitFullscreen();
      box.hidden = true; sheet.inert = false; if (pb) pb.inert = false;
      document.documentElement.style.overflow = ''; view = null; pointers = {}; tell();
      if (opener && opener.focus) opener.focus();
    }
    function full() {
      if (document.fullscreenElement) document.exitFullscreen();
      else if (box.requestFullscreen) box.requestFullscreen().catch(function () { /* not allowed here: the map already fills the window */ });
    }

    // -- paper: the part of the map in view, on a landscape page of its own, with the targets listed under it --
    var pageRule = null, before = null;
    function toPaper() {
      if (paper) return;
      var z = size(), listed = D.pins.filter(function (p) { return p.title && p.cls !== 'other'; });
      before = view || whole();
      var mid = { u: (z.w / 2 - before.x) / before.s, v: (z.h / 2 - before.y) / before.s }, by = before.s / fitScale(z);
      key.textContent = '';
      listed.forEach(function (p) {
        var d = document.createElement('div'), b = document.createElement('b');
        b.textContent = p.text || (p.cls === 'opt' ? 'OPT' : ''); d.appendChild(b);
        d.appendChild(document.createTextNode((b.textContent ? ' ' : '') + p.title + (p.ref ? ' \u00b7 ' + p.ref : ''))); key.appendChild(d);
      });
      var high = Math.max(3.5, 7.2 - Math.ceil(listed.length / 4) * 13 / IN);   // inches: the page less the heading and the list
      paper = { w: Math.round(10.3 * IN), h: Math.round(high * IN) };
      svg.style.height = high + 'in';
      var s = fitScale(paper) * by;
      view = { s: s, x: paper.w / 2 - mid.u * s, y: paper.h / 2 - mid.v * s };
      pageRule = document.createElement('style');
      pageRule.textContent = '@page { size: landscape; margin: 0.3in; }';
      document.head.appendChild(pageRule);
      document.documentElement.classList.add('print-map');
      tell(); draw();
    }
    function offPaper() {
      if (!paper) return;
      paper = null; svg.style.height = ''; pageRule.remove();
      document.documentElement.classList.remove('print-map');
      view = before;
      if (isOpen()) draw(); else view = null;
    }
    function print() { printing = true; toPaper(); printMode(true); fitZoom(false); window.print(); }

    // -- the buttons --
    var wrap = document.createElement('div'), btns = document.createElement('div');
    wrap.className = 'map-wrap'; btns.className = 'map-btns noprint';
    small.parentNode.insertBefore(wrap, small); wrap.appendChild(small); wrap.appendChild(btns);
    button('expand', 'Open the large map: zoom, move, full screen', open, btns);
    button('print map', 'Print the map on a page of its own', print, btns);
    small.addEventListener('click', open);
    var legend = document.createElement('span'), ctl = document.createElement('div'), tip = document.createElement('div');
    legend.className = 'mb-legend'; ctl.className = 'mb-ctl noprint'; tip.className = 'mb-tip noprint';
    D.legend.forEach(function (l) {
      var i = document.createElement('i'), dash = document.createElement('em');
      dash.className = l.cls; dash.textContent = '- - '; i.appendChild(dash); i.appendChild(document.createTextNode(l.weapon + ' ' + l.range)); legend.appendChild(i);
    });
    head.appendChild(legend); head.appendChild(ctl); pane.appendChild(tip); pane.tabIndex = 0;
    button('+', 'Zoom in (+)', function () { zoom(1.5); }, ctl);
    button('\u2212', 'Zoom out (-)', function () { zoom(1 / 1.5); }, ctl);
    button('whole map', 'Show the whole map (0)', function () { view = whole(); draw(); }, ctl);
    if (document.fullscreenEnabled) button('full screen', 'Full screen on or off (F)', full, ctl);
    button('print', 'Print the part of the map in view', print, ctl);
    button('close', 'Close the map (Esc)', close, ctl);

    // -- wheel, drag, pinch, double click, keys --
    function at(e) { var r = pane.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; }
    pane.addEventListener('wheel', function (e) {
      e.preventDefault();
      var p = at(e), d = e.deltaY * (e.deltaMode === 1 ? 33 : e.deltaMode === 2 ? 400 : 1);
      zoom(Math.exp(-Math.max(-240, Math.min(240, d)) * 0.0022), p.x, p.y);
    }, { passive: false });
    pane.addEventListener('pointerdown', function (e) {
      if (e.button) return;
      pointers[e.pointerId] = at(e); moved = false; pane.setPointerCapture(e.pointerId); pane.classList.add('drag');
    });
    pane.addEventListener('pointermove', function (e) {
      if (!view) return;
      var p = at(e), ids = Object.keys(pointers), was = pointers[e.pointerId];
      if (!was) { tell(p.x, p.y); return; }
      if (ids.length === 1) pan(p.x - was.x, p.y - was.y);
      else {
        var o = pointers[ids.filter(function (i) { return i !== String(e.pointerId); })[0]], mx = (p.x + o.x) / 2, my = (p.y + o.y) / 2;
        view.x += (p.x - was.x) / 2; view.y += (p.y - was.y) / 2;
        zoom(Math.hypot(p.x - o.x, p.y - o.y) / Math.max(1, Math.hypot(was.x - o.x, was.y - o.y)), mx, my);
      }
      pointers[e.pointerId] = p; moved = true; tell();
    });
    ['pointerup', 'pointercancel'].forEach(function (n) {
      pane.addEventListener(n, function (e) {
        if (!(e.pointerId in pointers)) return;
        delete pointers[e.pointerId];
        if (!Object.keys(pointers).length) pane.classList.remove('drag');
        if (!moved && view) { var p = at(e); tell(p.x, p.y); }   // a tap says what is there
      });
    });
    pane.addEventListener('pointerleave', function () { tell(); });
    pane.addEventListener('dblclick', function (e) { var p = at(e); zoom(e.shiftKey ? 0.5 : 2, p.x, p.y); });
    document.addEventListener('keydown', function (e) {
      if (!isOpen() || e.ctrlKey || e.metaKey || e.altKey) return;
      var k = e.key, step = 80;
      if (k === 'Escape') close();
      else if (k === '+' || k === '=') zoom(1.5);
      else if (k === '-' || k === '_') zoom(1 / 1.5);
      else if (k === '0') { view = whole(); draw(); }
      else if (k === 'f' || k === 'F') full();
      else if (k === 'ArrowLeft') pan(step, 0);
      else if (k === 'ArrowRight') pan(-step, 0);
      else if (k === 'ArrowUp') pan(0, step);
      else if (k === 'ArrowDown') pan(0, -step);
      else return;
      e.preventDefault();
    });
    // a new window size keeps the same middle and the same zoom
    var last = null;
    if (window.ResizeObserver) new ResizeObserver(function () {
      if (!view || paper) { return; }
      var z = size();
      if (last && (last.w !== z.w || last.h !== z.h)) {
        var u = (last.w / 2 - view.x) / view.s, v = (last.h / 2 - view.y) / view.s;
        view.s *= fitScale(z) / fitScale(last); view.x = z.w / 2 - u * view.s; view.y = z.h / 2 - v * view.s;
      }
      last = z; redraw();
    }).observe(pane);
    return { open: open, close: close, isOpen: isOpen, redraw: redraw, toPaper: toPaper, offPaper: offPaper };
  }

  map = largeMap();
  drawClock(); drawMarks(); drawBar(); fitCheck(); fitZoom(true);
  setInterval(function () { drawClock(); drawBar(); }, 1000);    // the clock face and the sliding time bar every second
})();
