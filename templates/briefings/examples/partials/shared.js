/* ==========================================================================================================
   shared.js: linked by Basic.html, Standard.html and Full.html from partials/; the engine inlines it.
   Reads the page's settings from <script id="brief-data" type="application/json"> (written by the engine):
     {"key": storage key, "limit": seconds or null, "scale": seconds the time bar spans,
      "phases": [{"id": "p1", "need": targets to finish it, "rows": ["t1_1", ...], "required": true, "mark": "PHASE 1", "title": "...",
                  "color": "o1", "due": planned seconds or null}], "names": {"t1_1": "1 label"}}
   and drives, through data- attributes in the markup:
     the mission clock     #clock, [data-clock-t], [data-clock-rem], [data-clock-go], [data-clock-reset]
     marking a target      a click anywhere on [data-row=KEY]; on [data-phase-click=ID] for every target of the objective
     kill stamps           input[data-target=KEY] -> [data-stamp=KEY] shows T+mm:ss
     finished phases       [data-phase-box=ID] gets class done, [data-phase-stamp=ID] shows the time
     mission success       [data-success-stamp] shows MISSION SUCCESS T+mm:ss
     the time bar          [data-seg=ID] filled when the objective is done, [data-due=ID] its label, .tb-now at the clock's time
     the tally (Full)      [data-tally] shows required targets down / required targets
     fill-ins              input[data-fill=KEY]
     clear marks           [data-clear]
     print                 #print-btn
     marking by itself     #rec-btn, #rec-box and #live-box (made here), from the game's recording read by recording.js
     the pop-out map       .map-svg opens #mapbox; its marks and names come from <script id="map-data"> (tools/briefmap.py, large)
   State lives in localStorage (inside try/catch: the page works without it). DESIGN_SPEC.md section 8.
   ========================================================================================================== */
(function () {
  'use strict';
  var cfg;
  try { cfg = JSON.parse(document.getElementById('brief-data').textContent); }
  catch (e) { cfg = { key: 'nobrief:skeleton', limit: 2700, kind: 'limit', scale: 2700, phases: [], names: {}, skeleton: true }; }   // a skeleton template opened as it is
  var $ = function (sel) { return Array.prototype.slice.call(document.querySelectorAll(sel)); };

  // ---- state: {clock: {acc, since}, kills: {key: seconds}, fills: {key: text}, by: {key: who did it, from the recording}, rec: the recording read last} ----
  var state = { clock: { acc: 0, since: null }, kills: {}, fills: {}, by: {}, rec: '' };
  try {
    var saved = JSON.parse(localStorage.getItem(cfg.key) || 'null');
    if (saved && typeof saved === 'object') {
      state.clock = saved.clock || state.clock; state.kills = saved.kills || {}; state.fills = saved.fills || {};
      state.by = saved.by || {}; state.rec = saved.rec || '';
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
  var phaseOf = {};
  cfg.phases.forEach(function (p) { p.rows.forEach(function (k) { phaseOf[k] = p; }); });
  function isDown(k) { return k in state.kills || !!(phaseOf[k] && phaseDone(phaseOf[k]) !== null); }   // ticked, or no longer needed
  function isKilled(k) { return k in state.kills; }
  function mark(keys, on) {
    keys.forEach(function (k) { if (!on || !(k in state.kills)) { delete state.by[k]; delete parts[k]; } if (!on) delete state.kills[k]; else if (!(k in state.kills)) state.kills[k] = elapsed(); });
    save(); drawMarks(); drawBar();
  }
  function markPhase(p) {   // the whole objective; one that needs only some of its targets is marked target by target
    if (p && p.need >= p.rows.length) mark(p.rows, phaseDone(p) === null);
  }
  // who a mark is credited to when the recording made it: 'you' (or another player) for any part of it, 'ai', 'unknown'; '' for a mark by hand
  var parts = {};   // row key -> {n, of, by} while the recording shows only some of its units gone
  var BADGE = { you: 'YOU', friendly: 'FRIENDLY', unknown: 'UNKNOWN', hand: 'BY HAND' }, GLYPH = { you: '\u25a0', friendly: '\u25a1', both: '\u25e7', unknown: '?', hand: '\u2713' };
  function kindOf(b) { var ff = b ? b.ai + b.ally : 0; return !b ? 'hand' : b.you && ff ? 'both' : b.you ? 'you' : ff ? 'friendly' : 'unknown'; }
  function who(k) { return k in state.kills ? kindOf(state.by[k]) : ''; }
  function sum(list) { return list.reduce(function (a, b) { ['you', 'ally', 'ai', 'unknown'].forEach(function (n) { a[n] += b ? b[n] : 0; }); return a; }, { you: 0, ally: 0, ai: 0, unknown: 0 }); }
  // the bar behind a task under way: solid for the player, striped for friendly forces, with a slow shimmer (.prog in shared.css)
  function bar(host, share, b) {
    var p = host.querySelector('.prog');
    if (!share) { if (p) p.remove(); return; }
    if (!p) { p = document.createElement('span'); p.className = 'prog noprint'; p.appendChild(document.createElement('i')); p.appendChild(document.createElement('i')); host.appendChild(p); }
    var ff = b ? b.ai + b.ally : 0, all = ff + (b ? b.you + b.unknown : 0);
    p.style.width = (100 * share).toFixed(1) + '%'; p.firstChild.style.width = 100 * (all ? 1 - ff / all : 1) + '%'; p.lastChild.style.width = 100 * (all ? ff / all : 0) + '%';
  }
  function put(el, text) {   // in a box of its own: the line through a finished row stops at it
    el.textContent = '';
    if (text) { var e = document.createElement('span'); e.className = 'own'; e.textContent = text; el.appendChild(e); }
  }
  function badge(before, kind) {   // the name tag in front of a time; without a recording there is nobody to tell apart
    var b = before.previousElementSibling;
    if (!b || !b.classList.contains('badge')) { if (!kind) return; b = document.createElement('span'); before.parentNode.insertBefore(b, before); }
    b.className = 'badge ' + (kind || 'none'); put(b, BADGE[kind]);
    if (kind === 'both') ['you', 'friendly'].forEach(function (n) { var e = document.createElement('em'); put(e, BADGE[n]); b.appendChild(e); });
  }
  function tagOf(k) { var w = who(k); return w === 'hand' && !state.rec ? '' : w; }
  function byText(k) {
    var b = state.by[k], names = { you: 'you', ally: 'other players', ai: 'friendly forces', unknown: 'not known' };
    if (!b) return '';
    var list = Object.keys(names).filter(function (n) { return b[n]; });
    return list.length ? 'by (estimate): ' + list.map(function (n) { return names[n] + (list.length > 1 || b[n] > 1 ? ' ' + b[n] : ''); }).join(', ') : 'marked from the recording';
  }
  function drawMarks() {
    $('input[data-target]').forEach(function (cb) {
      var k = cb.getAttribute('data-target');
      cb.checked = k in state.kills;
      $('[data-stamp="' + k + '"]').forEach(function (el) { put(el, k in state.kills ? 'T+' + mmss(state.kills[k]) : parts[k] ? parts[k].n + ' of ' + parts[k].of : ''); el.title = byText(k); badge(el, tagOf(k)); });
      cb.className = who(k) && 'by-' + who(k);
      $('[data-row="' + k + '"]').forEach(function (el) { el.classList.toggle('killed', k in state.kills); el.classList.toggle('part', k in parts); bar(el.querySelector('td') || el, parts[k] && parts[k].n / parts[k].of, parts[k] && parts[k].by); });
    });
    var allRequired = true, lastRequired = 0, marks = [];
    cfg.phases.forEach(function (p) {
      var t = phaseDone(p);
      $('[data-phase-box="' + p.id + '"]').forEach(function (el) { el.classList.toggle('done', t !== null); });
      $('[data-phase-stamp="' + p.id + '"]').forEach(function (el) { put(el, t !== null ? 'done T+' + mmss(t) : ''); });
      $('[data-seg="' + p.id + '"], [data-due="' + p.id + '"], [data-of="' + p.id + '"]').forEach(function (el) { el.classList.toggle('done', t !== null); });
      var got = 0, by = sum(p.rows.map(function (k) { got += k in state.kills ? 1 : parts[k] ? parts[k].n / parts[k].of : 0; return k in state.kills ? state.by[k] : parts[k] && parts[k].by; }));
      $('[data-seg="' + p.id + '"]').forEach(function (el) {
        bar(el, t === null && Math.min(1, got / p.need), by);
        var s = el.querySelector('.sym'), k = p.rows.some(function (r) { return state.by[r]; }) ? kindOf(by) : 'hand';
        if (!s) { s = document.createElement('span'); el.appendChild(s); }
        s.className = 'sym by-' + k; s.hidden = t === null;
      });
      if (t !== null && p.required) marks.push({ t: t, label: p.mark });
      if (p.required) { if (t === null) allRequired = false; else lastRequired = Math.max(lastRequired, t); }
    });
    var anyRequired = cfg.phases.some(function (p) { return p.required; });
    $('[data-success-stamp]').forEach(function (el) { el.textContent = anyRequired && allRequired ? 'MISSION SUCCESS T+' + mmss(lastRequired) : ''; });
    var req = $('input[data-target][data-req]'), down = req.filter(function (cb) { return cb.checked; }).length;
    $('[data-tally]').forEach(function (el) { el.textContent = down + '/' + req.length; });
    // time bar markers for finished phases
    $('[data-timebar] .tb-marks').forEach(function (box) {
      box.textContent = '';
      marks.forEach(function (m) {
        var d = document.createElement('div');
        d.className = 'tb-mark'; d.style.left = Math.min(100, 100 * m.t / cfg.scale) + '%'; d.title = m.label + ' done T+' + mmss(m.t);
        box.appendChild(d);
      });
    });
    if (map) map.sync();
  }
  $('input[data-target]').forEach(function (cb) {
    cb.addEventListener('change', function () { mark([cb.getAttribute('data-target')], cb.checked); });
  });
  // a click anywhere on a row marks it (a <label> does that by itself); selecting text or using a control does not
  function plainClick(e) { return !e.target.closest('input, button, a, label') && !String(window.getSelection()); }
  $('tr[data-row]').forEach(function (el) {
    var k = el.getAttribute('data-row');
    el.addEventListener('click', function (e) { if (plainClick(e)) mark([k], !(k in state.kills)); });
  });
  $('[data-phase-click]').forEach(function (el) {
    var p = cfg.phases.filter(function (q) { return q.id === el.getAttribute('data-phase-click'); })[0];
    if (!p) return;
    if (p.need < p.rows.length) { el.style.cursor = 'default'; el.title = 'any ' + p.need + ' of ' + p.rows.length + ': mark the targets themselves'; return; }
    el.title = 'click: mark the whole objective';
    el.addEventListener('click', function (e) { if (plainClick(e)) markPhase(p); });
  });
  // the row under the pointer lights its marks on the map, and a mark its rows
  function light(keys) {
    $('[data-row]').forEach(function (el) { el.classList.toggle('lit', keys.indexOf(el.getAttribute('data-row')) >= 0); });
    $('.map-svg [data-keys]').forEach(function (el) {
      el.classList.toggle('lit', el.getAttribute('data-keys').split(' ').some(function (k) { return keys.indexOf(k) >= 0; }));
    });
  }
  function lightOn(sel, keysOf) {
    $(sel).forEach(function (el) {
      el.addEventListener('mouseenter', function () { light(keysOf(el)); });
      el.addEventListener('mouseleave', function () { light([]); });
    });
  }
  lightOn('[data-row]', function (el) { return [el.getAttribute('data-row')]; });
  lightOn('[data-phase-click]', function (el) { return cfg.phases.filter(function (p) { return p.id === el.getAttribute('data-phase-click'); }).reduce(function (a, p) { return a.concat(p.rows); }, []); });
  lightOn('.map-svg [data-keys]:not(.m-ring)', function (el) { return el.getAttribute('data-keys').split(' '); });

  // ---- fill-ins (at most two, for observations the player must note) ----
  $('input[data-fill]').forEach(function (el) {
    var k = el.getAttribute('data-fill');
    if (state.fills[k] != null) el.value = state.fills[k];
    el.addEventListener('input', function () { state.fills[k] = el.value; save(); });
  });

  // ---- clear marks: ticks, stamps and fill-ins (the clock has its own reset) ----
  $('[data-clear]').forEach(function (b) {
    b.addEventListener('click', function () {
      state.kills = {}; state.fills = {}; state.by = {}; parts = {}; save();
      $('input[data-fill]').forEach(function (el) { el.value = ''; });
      drawMarks();
    });
  });

  // ---- time bar: NOW at the elapsed time; a planned time that has passed turns red ----
  function drawBar() {
    var e = elapsed(), at = Math.min(100, 100 * e / cfg.scale);
    $('[data-timebar] .tb-now').forEach(function (el) { el.style.left = at + '%'; el.classList.toggle('r', at > 95); });
    cfg.phases.forEach(function (p) {
      $('[data-due="' + p.id + '"]').forEach(function (el) { el.classList.toggle('late', !!p.due && e > p.due && phaseDone(p) === null); });
    });
  }

  // ---- print: print mode on, print dialog, print mode off when the dialog closes ----
  var printing = false, map = null;   // map: the pop-out map, set at the end
  function printMode(on) { document.documentElement.classList.toggle('print-mode', on); drawBar(); }
  var pb = document.getElementById('print-btn');
  if (pb) pb.addEventListener('click', function () { if (map) map.close(); printing = true; printMode(true); fitZoom(false); window.print(); });
  window.addEventListener('beforeprint', function () { if (map && map.isOpen()) map.toPaper(); printMode(true); fitZoom(false); });   // Ctrl+P with the map open prints the map
  window.addEventListener('afterprint', function () { printing = false; if (map) map.offPaper(); printMode(false); fitZoom(true); });

  // ---- marking by itself: the running recording of the game, or a finished one (recording.js does the reading) ----
  function recorder() {
    var R = window.BriefRecording, track = cfg.track;
    if (!R || !track || cfg.skeleton) return;
    function make(tag, parent, text) { var e = document.createElement(tag); if (text) e.textContent = text; parent.appendChild(e); return e; }
    var btn = make('button', document.body, 'REC'), box = make('div', document.body), live = null, run = 0;
    btn.id = 'rec-btn'; btn.type = 'button'; btn.className = 'noprint'; btn.title = 'Mark from the game\'s recording';
    btn.setAttribute('aria-expanded', 'false'); btn.setAttribute('aria-controls', 'rec-box');
    box.id = 'rec-box'; box.className = 'noprint'; box.hidden = true;
    make('b', box, 'Mark from the game\'s recording');
    var row = make('div', box), go = make('button', row, 'follow the flight'), load = make('button', row, 'load a finished one'), pick = make('input', box);
    var say = make('p', box, window.showDirectoryPicker ? 'Follow the flight: choose the folder Documents\\Tacview, then start the mission. Turn on auto-start recording in the game\'s Tacview settings.'
      : 'This browser can only load a finished recording. Chrome and Edge can also follow the flight.');
    make('p', box, 'Solid: you. Striped, or an outlined mark: friendly forces. Who did it is an estimate.' + (cfg.track.manual ? ' Tick by hand: ' + cfg.track.manual + '.' : ''));
    say.setAttribute('role', 'status'); go.type = load.type = 'button'; go.hidden = !window.showDirectoryPicker;
    pick.type = 'file'; pick.accept = '.acmi'; pick.hidden = true;
    // the live status: how fresh the marks are (the mission time is the clock's)
    var status = make('div', document.body), stats = {};
    status.id = 'live-box'; status.className = 'noprint'; status.hidden = true;
    make('b', status, 'Live status');
    [['behind', 'behind the game'], ['since', 'since last update'], ['longest', 'longest wait']].forEach(function (d) {
      var line = make('div', status); make('span', line, d[1]); stats[d[0]] = make('span', line, '--');
    });
    function fresh(v) { status.hidden = !v; if (v) for (var k in stats) stats[k].textContent = v[k] == null ? '--' : v[k].toFixed(1) + ' s'; }
    function show(on) { box.hidden = !on; btn.setAttribute('aria-expanded', on); }
    function tell(text, cls) { if (say.textContent !== text) say.textContent = text; btn.className = 'noprint ' + (cls || ''); }
    btn.addEventListener('click', function () { show(box.hidden); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !box.hidden) { show(false); btn.focus(); } });

    // one recording: a new one starts with a clean board, the same one read again keeps what was ticked by hand
    function reading(name) {
      var other = '', dirty = true, made = {};
      var r = R.reader(track, {
        begin: function (title, found) {
          if (title !== track.title && !found) { other = title || name; return false; }
          if (state.rec !== name) { state.kills = {}; state.by = {}; state.rec = name; }
          parts = {}; dirty = true;
        },
        done: function (k, t) { state.kills[k] = t; delete parts[k]; made[k] = t; dirty = true; },
        part: function (k, n, of, t) { if (!(k in state.kills)) parts[k] = { n: n, of: of }; made[k] = t; dirty = true; },
        phase: function (id) { var p = cfg.phases.filter(function (q) { return q.id === id; })[0]; return p ? phaseDone(p) : null; }
      });
      return {
        feed: r.feed, time: r.time, behind: r.behind, title: r.title, other: function () { return other; },
        show: function () {
          Object.keys(made).forEach(function (k) {   // a weapon can outlast what it hit by a moment: look again for a few seconds
            var b = r.credit(k), was = k in state.kills ? state.by[k] : parts[k] && parts[k].by;
            if (JSON.stringify(b) !== JSON.stringify(was)) { dirty = true; if (k in state.kills) state.by[k] = b; else if (parts[k]) parts[k].by = b; }
            if (r.time() - made[k] > 5) delete made[k];
          });
          if (dirty) { dirty = false; save(); drawMarks(); }
        }
      };
    }
    function setClock(t, running) { state.clock = { acc: t, since: running ? Date.now() : null }; save(); drawClock(); drawBar(); }
    function wrong(r) { return 'This recording is of "' + r.other() + '", not of this mission.'; }
    function stop() { run++; if (live) live.stop(); live = null; fresh(null); btn.textContent = 'REC'; }

    function follow(dir) {
      stop();
      var last = null, grew = 0, lag = null;
      tell('Waiting for the mission to start.', 'wait');
      live = R.follow(dir, {
        start: function (name) { last = null; return reading(name); },
        more: function (r, s) {
          if (r.other()) { fresh(null); tell(wrong(r) + ' Waiting for the next one.', 'wait'); return; }
          var t = r.time();
          if (t === null) return;
          r.show();
          if (t !== last) { last = t; grew = Date.now(); lag = r.behind(); setClock(t, true); }
          else if (Date.now() - grew > 3000 && state.clock.since) setClock(t, false);   // the game is paused
          s.behind = lag; fresh(s);
          btn.textContent = 'LIVE'; tell('Following ' + r.title() + '.', 'live');
        },
        idle: function (ended) {
          if (ended && state.clock.since && last !== null) setClock(last, false);
          fresh(null); btn.textContent = 'REC'; tell(ended ? 'The recording has ended. The next flight starts a clean board.' : 'Waiting for the mission to start.', 'wait');
        },
        trouble: function (e) { tell('Can\'t read the recording right now (' + e.name + '). Trying again.', 'bad'); }
      });
    }
    async function finished(file) {
      stop();
      var mine = run, r = reading(file.name.replace(/\.(zip|tmp)?\.?acmi$/i, '.tmp.acmi'));   // the name it had while it ran
      tell('Reading ' + file.name + '.', 'wait');
      try { await R.unpack(file, function (text) { return mine === run && r.feed(text); }); }
      catch (e) { if (mine === run) tell('Can\'t read ' + file.name + ' (' + (e.message || e.name) + ').', 'bad'); return; }
      if (mine !== run) return;
      if (r.other() || r.time() === null) { tell(r.other() ? wrong(r) : file.name + ' holds no recording.', 'bad'); return; }
      r.show(); setClock(r.time(), false);
      tell('Marked from ' + file.name + '.', 'read');
    }
    go.addEventListener('click', function () {
      window.showDirectoryPicker({ id: 'tacview', startIn: 'documents' }).then(follow, function (e) { if (e.name !== 'AbortError') tell('Can\'t open that folder (' + e.name + ').', 'bad'); });
    });
    load.addEventListener('click', function () { pick.click(); });
    pick.addEventListener('change', function () { if (pick.files[0]) finished(pick.files[0]); pick.value = ''; });
    // the folder or a recording dropped on the page does the same
    window.addEventListener('dragover', function (e) { e.preventDefault(); });
    window.addEventListener('drop', function (e) {
      e.preventDefault();
      var item = e.dataTransfer.items[0], file = e.dataTransfer.files[0];
      if (!item || item.kind !== 'file') return;
      show(true);
      if (!item.getAsFileSystemHandle) { finished(file); return; }
      item.getAsFileSystemHandle().then(function (h) { if (h.kind === 'directory') follow(h); else finished(file); });
    });
  }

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
      if (/ellipsis/.test(cs.textOverflow) && !el.closest('[data-clip], .killed')) {   // a finished row gives way to its name tag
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
    var lit = [];
    function allDown(pins) { return pins.every(function (p) { return p.key.split(' ').every(isDown); }); }
    function objOf(key) { return key.charAt(0) === 'x' ? 'x' : key.split('_')[0]; }   // the enemies that are no objective count as one
    function nextTarget() { return D.pins.filter(function (p) { return p.cls === 'tgt' && !isDown(p.key); })[0]; }
    function slice(q, r, i, n, cls) {   // a dot, or one slice of it for each objective on the spot
      var d = r * 1.25;
      if (n === 1 && /^m-opt/.test(cls)) return el('path', { 'class': cls, d: 'M' + q.x + ' ' + (q.y - d) + 'L' + (q.x + d) + ' ' + q.y + 'L' + q.x + ' ' + (q.y + d) + 'L' + (q.x - d) + ' ' + q.y + 'Z' });   // optional: a hollow diamond
      if (n === 1) return el('circle', { 'class': cls, cx: q.x, cy: q.y, r: r });
      var a = 2 * Math.PI * i / n - Math.PI / 2, b = 2 * Math.PI * (i + 1) / n - Math.PI / 2, R = r + 1;
      return el('path', { 'class': cls, d: 'M' + q.x + ' ' + q.y + 'L' + (q.x + R * Math.cos(a)) + ' ' + (q.y + R * Math.sin(a)) + 'A' + R + ' ' + R + ' 0 0 1 ' + (q.x + R * Math.cos(b)) + ' ' + (q.y + R * Math.sin(b)) + 'Z' });
    }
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
        var px = X(p.x), py = Y(p.y), near = sites.filter(function (q) { return q.cls === p.cls && Math.hypot(q.x - px, q.y - py) < 13; })[0];
        if (!near) sites.push(near = { x: px, y: py, cls: p.cls, objs: [], names: [], keys: [] });
        if (p.key) {
          near.keys = near.keys.concat(p.key.split(' '));
          var ob = near.objs.filter(function (o) { return o.id === objOf(p.key); })[0];
          if (!ob) near.objs.push(ob = { id: objOf(p.key), color: p.color, pins: [] });
          ob.pins.push(p);
        }
        if (p.name && near.names.indexOf(p.name) < 0) near.names.push(p.name);
      });
      sites = sites.filter(function (q) { return q.x > -9 && q.y > -9 && q.x < z.w + 9 && q.y < z.h + 9; });
      var st = D.start && { x: X(D.start.x), y: Y(D.start.y) }, first = nextTarget();
      if (st && first) over.appendChild(el('path', { 'class': 'm-route', d: 'M' + st.x + ' ' + st.y + 'L' + X(first.x) + ' ' + Y(first.y) }));
      var bases = D.places.map(function (p) { return { x: X(p.x), y: Y(p.y), p: p }; }).filter(function (q) { return q.x > 0 && q.y > 0 && q.x < z.w && q.y < z.h; });
      bases.forEach(function (q) { if (q.p.base) over.appendChild(el('circle', { 'class': 'm-base ' + q.p.side, cx: q.x, cy: q.y, r: 8 })); });
      sites.slice().reverse().forEach(function (q) {
        var r = q.cls === 'other' ? 3.6 : 7, c = 'm-' + q.cls;
        if (q.keys.some(function (k) { return lit.indexOf(k) >= 0; })) over.appendChild(el('circle', { 'class': 'm-halo', cx: q.x, cy: q.y, r: 12 }));
        if (q.objs.length) q.objs.forEach(function (o, i) { over.appendChild(slice(q, r, i, q.objs.length, c + ' ' + o.color + (allDown(o.pins) ? ' gone' : ''))); });
        else over.appendChild(q.cls === 'prot' ? el('rect', { 'class': c, x: q.x - r, y: q.y - r, width: 2 * r, height: 2 * r }) : el('circle', { 'class': c, cx: q.x, cy: q.y, r: r }));
        // under way: a ring that fills
        var going = q.keys.filter(function (k) { return parts[k]; })[0];
        if (going) {
          var R = r + 4.5, a = 2 * Math.PI * parts[going].n / parts[going].of, own = q.objs.filter(function (o) { return o.id === objOf(going); })[0];
          over.appendChild(el('path', { 'class': 'm-going ' + own.color, d: 'M' + q.x + ' ' + (q.y - R) + 'A' + R + ' ' + R + ' 0 ' + (a > Math.PI ? 1 : 0) + ' 1 ' + (q.x + R * Math.sin(a)) + ' ' + (q.y - R * Math.cos(a)) }));
        }
        boxes.push([q.x - r, q.y - r, q.x + r, q.y + r]);
      });
      if (st) { over.appendChild(el('rect', { 'class': 'm-start', x: st.x - 8, y: st.y - 5, width: 16, height: 10 })); boxes.push([st.x - 8, st.y - 5, st.x + 8, st.y + 5]); }
      var bar = step * km;
      boxes.push([0, z.h - 44, bar + 34, z.h], [z.w - 34, 0, z.w, 46]);
      // names: the first free side; a target's name always shows, so does a base that has a side; any other place's only where there is room
      function label(text, x, y, f, cls, gap, must, parts) {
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
        var t = el('text', { 'class': cls, x: best[1].toFixed(1), y: (best[2] + f * 0.82).toFixed(1), 'font-size': f }, parts ? null : text);
        (parts || []).forEach(function (p) { t.appendChild(el('tspan', { 'class': p[1] }, p[0])); });
        over.appendChild(t);
      }
      sites.forEach(function (q) {
        var parts = q.objs.length && q.names.length ? [[q.names.join(' '), q.objs[0].color + (q.keys.every(isDown) ? ' gone' : '')]] : [], numbers = 0;
        q.objs.forEach(function (o) {
          o.pins.forEach(function (p) { if (p.text) { parts.push([(numbers++ ? '\u00b7' : parts.length ? ' ' : '') + p.text, o.color + (allDown([p]) ? ' gone' : '')]); if (who(p.key)) parts.push([GLYPH[who(p.key)], o.color]); } });
          var k = o.pins[0].key.split(' ');   // an optional one has a name and no number
          if (!o.pins[0].text && k.every(isKilled)) parts.push([' ' + GLYPH[k.some(function (r) { return state.by[r]; }) ? kindOf(sum(k.map(function (r) { return state.by[r]; }))) : 'hand'], o.color]);
        });
        var t = parts.length ? parts.map(function (p) { return p[0]; }).join('') : q.names.join(' ');
        if (t) label(t, q.x, q.y, fs + 1, 'm-' + q.cls + '-t', 10, true, parts.length ? parts : null);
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

    // -- the objectives beside the map --
    var pins = {}, side = document.createElement('div'), sideRows = [];
    D.pins.forEach(function (p) { if (p.key) pins[p.key] = p; });
    function sideButton(parent, color, text, act, keys) {
      var b = document.createElement('button'), a = document.createElement('span'), c = document.createElement('span');
      b.type = 'button'; if (color) b.className = color;
      c.className = 'info'; a.textContent = text; b.appendChild(a); b.appendChild(c); parent.appendChild(b);
      b.addEventListener('click', act);
      b.addEventListener('mouseenter', function () { lit = keys; redraw(); });
      b.addEventListener('mouseleave', function () { lit = []; redraw(); });
      return { b: b, info: c };
    }
    function buildSide() {
      side.className = 'mb-side noprint'; side.setAttribute('aria-label', 'Objectives');
      cfg.phases.forEach(function (p) {
        var top = document.createElement('div'), there = p.rows.filter(function (k) { return pins[k]; });
        top.className = 'mb-obj ' + p.color; side.appendChild(top);
        var h = sideButton(top, '', (p.required ? p.mark + ' ' : 'OPT ') + p.title, function () { markPhase(p); }, p.rows);
        h.b.title = p.need >= p.rows.length ? 'Mark the whole objective' : 'Any ' + p.need + ' of its targets';
        sideRows.push({ b: h.b, info: h.info, phase: p });
        if (there.length) { var go = button('\u25ce', 'Go to ' + p.title + ' on the map', function () { goTo(there); }, top); go.className = 'mb-go'; }
        p.rows.forEach(function (k) {
          var r = sideButton(side, p.color, cfg.names[k] || k, function () { mark([k], !(k in state.kills)); }, [k]);
          var s = document.createElement('span'); r.b.insertBefore(s, r.b.firstChild);
          r.b.title = 'Mark this target'; sideRows.push({ b: r.b, info: r.info, sym: s, key: k });
        });
      });
    }
    function drawSide() {
      sideRows.forEach(function (r) {
        var t = r.phase ? phaseDone(r.phase) : r.key in state.kills ? state.kills[r.key] : null;
        r.b.classList.toggle('down', t !== null); r.b.setAttribute('aria-pressed', t !== null);
        if (r.key) { r.sym.className = 'sym by-' + (who(r.key) || 'none'); r.sym.hidden = !who(r.key); badge(r.info, tagOf(r.key)); bar(r.b, parts[r.key] && parts[r.key].n / parts[r.key].of, parts[r.key] && parts[r.key].by); }
        put(r.info, t !== null ? 'T+' + mmss(t) : parts[r.key] ? parts[r.key].n + ' of ' + parts[r.key].of : r.phase ? (r.phase.due && r.phase.required ? 'by ' + mmss(r.phase.due) : '') : (pins[r.key] || {}).ref || '');
      });
    }
    function goTo(keys) {
      var z = size(), xs = keys.map(function (k) { return pins[k].x; }), ys = keys.map(function (k) { return pins[k].y; });
      var x0 = Math.min.apply(null, xs), x1 = Math.max.apply(null, xs), y0 = Math.min.apply(null, ys), y1 = Math.max.apply(null, ys), room = 8000 * D.k;   // at least 8 km across
      view.s = Math.min(z.w / Math.max(room, (x1 - x0) * 1.6), z.h / Math.max(room, (y1 - y0) * 1.6));
      view.s = Math.max(fitScale(z), Math.min(fitScale(z) * MAXZOOM, view.s));
      view.x = z.w / 2 - (x0 + x1) / 2 * view.s; view.y = z.h / 2 - (y0 + y1) / 2 * view.s; redraw();
    }
    function toggleSide() { side.hidden = !side.hidden; pane.focus(); }
    // after a tick: the marks, rings and route of both maps, and the list
    function sync() {
      $('.map-svg [data-keys], .mb-world [data-keys]').forEach(function (e) { e.classList.toggle('gone', e.getAttribute('data-keys').split(' ').every(e.classList.contains('m-ring') ? isKilled : isDown)); });   // a ring stays while its launcher stands
      var line = small.querySelector('.m-route'), n = nextTarget(), f = D.small;
      if (line && D.start && f) {
        var sx = function (u) { return ((D.left + u / D.k - f.left) * f.k).toFixed(1); }, sy = function (v) { return ((f.top - D.top + v / D.k) * f.k).toFixed(1); };
        line.setAttribute('d', n ? 'M' + sx(D.start.x) + ' ' + sy(D.start.y) + 'L' + sx(n.x) + ' ' + sy(n.y) : '');
      }
      drawSide(); redraw();
    }

    // -- open, close, full screen --
    function isOpen() { return !box.hidden; }
    function open() {
      if (isOpen()) return;
      opener = document.activeElement;
      box.hidden = false; sheet.inert = true; if (pb) pb.inert = true;
      document.documentElement.style.overflow = 'hidden';
      side.hidden = window.innerWidth < 760;   // a phone shows the map first
      view = whole(); draw(); pane.focus();
    }
    function close() {
      if (!isOpen()) return;
      if (document.fullscreenElement) document.exitFullscreen();
      box.hidden = true; sheet.inert = false; if (pb) pb.inert = false;
      document.documentElement.style.overflow = ''; view = null; pointers = {}; lit = []; tell();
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
      lit = [];
      before = view || whole();
      var mid = { u: (z.w / 2 - before.x) / before.s, v: (z.h / 2 - before.y) / before.s }, by = before.s / fitScale(z);
      key.textContent = '';
      listed.forEach(function (p) {
        var d = document.createElement('div'), b = document.createElement('b');
        d.className = p.color;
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
    var body = document.createElement('div');
    body.className = 'mb-body'; pane.parentNode.insertBefore(body, pane); body.appendChild(pane); body.appendChild(side); buildSide();
    button('objectives', 'Show or hide the objectives (L)', toggleSide, ctl);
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
        if (!moved && view) { var p = at(e); tell(p.x, p.y); showRows(p); }   // a tap says what is there and shows it in the list
      });
    });
    function showRows(at) {
      lit = D.pins.filter(function (p) { return p.key && Math.hypot(p.x * view.s + view.x - at.x, p.y * view.s + view.y - at.y) < 12; }).map(function (p) { return p.key; });
      var rows = sideRows.filter(function (r) { var on = !!r.key && lit.indexOf(r.key) >= 0; r.b.classList.toggle('lit', on); return on; });
      if (rows[0]) rows[0].b.scrollIntoView({ block: 'nearest' });
      redraw();
    }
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
      else if (k === 'l' || k === 'L') toggleSide();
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
    return { open: open, close: close, isOpen: isOpen, sync: sync, toPaper: toPaper, offPaper: offPaper };
  }

  map = largeMap();
  drawClock(); drawMarks(); drawBar(); recorder(); fitCheck(); fitZoom(true);
  setInterval(function () { drawClock(); drawBar(); }, 1000);    // the clock face and NOW on the time bar every second
})();
