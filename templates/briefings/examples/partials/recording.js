/* ==========================================================================================================
   recording.js: reads the game's own Tacview recording so that the briefing marks itself (DESIGN_SPEC.md section 8).
   Inlined by the engine before shared.js, which owns the marks, the clock and the buttons; this file knows nothing of the page.
     BriefRecording.reader(track, on)   follows one recording: feed(text) in pieces, credit(key) says who did it
     BriefRecording.unpack(file)        the text of a finished recording, piece by piece (.zip.acmi, or plain .acmi)
     BriefRecording.follow(dir, on)     keeps reading the newest running recording (.tmp.acmi) in a folder
   track (the engine, tools/briefing.py, track()): {"title": mission name, "ours": colour of the player's faction, "rows": {row key: {
     "k": "gone", "m": [[type, x, z, metres off at most], ...]}          every listed unit has left the recording (a building: "Has been destroyed")
     "k": "own",  "x", "z", "r"}                                         the airbase's buildings took the faction's colour
     "k": "reach", "m": [[x, height, z, range], ...], "order", "gate"}   a player went through the points
     "k": "near", "m": units as in gone, "r", "need", "gate"}}}          a player came near the units
   gate: {"p": objective ids that come first, "t": seconds after them}: a place only counts once its task has started.
   A recording says neither who scored a kill nor why a unit is gone: credit() names the shooter of the nearest weapon, an estimate.
   ========================================================================================================== */
window.BriefRecording = (function () {
  'use strict';
  var LAUNCH = 300, BURST = 600, HIT = 350, LINGER = 3;   // metres: a weapon from its aircraft, a bomblet from its bomb, a weapon from what it hit; seconds a weapon still counts after it is gone

  // on: {begin(title, found): false to ignore this recording, done(key, seconds), part(key, n, of, seconds), phase(id): seconds or null}
  function reader(track, on) {
    var S = { t: null, first: null, title: '', author: '', begun: null, made: null, objs: {}, weapons: [], rest: '', end: 0 };
    var rows = {}, slots = [], reach = [], own = [];
    Object.keys(track.rows).forEach(function (key) {
      var d = track.rows[key], r = rows[key] = { key: key, d: d, done: null, n: 0, lost: [], next: 0, hit: {}, slots: [] };
      if (d.k === 'gone' || d.k === 'near') d.m.forEach(function (m) { var s = { row: r, type: m[0], x: m[1], z: m[2], off: m[3], obj: null, gone: null }; slots.push(s); r.slots.push(s); });
      if (d.k === 'reach' || d.k === 'near') reach.push(r);
      if (d.k === 'own') own.push(r);
    });
    function now() { return S.t - S.first; }
    function finish(r) { if (r.done === null) { r.done = now(); on.done(r.key, r.done); } }

    function lost(o) {
      (o.slots || []).forEach(function (s) {
        if (s.gone !== null) return;
        s.gone = now(); s.at = [o.u, o.v]; s.color = o.Color;
        var r = s.row; r.lost.push(s);
        if (r.d.k !== 'gone') return;
        if (r.lost.length === r.slots.length) finish(r); else on.part(r.key, r.lost.length, r.slots.length, now());
      });
    }
    function claim(o) {   // the unit the mission placed here: the nearest free one of its type
      var best = {}, id;
      slots.forEach(function (s) {
        if (s.obj || s.type !== o.Name) return;
        var d = Math.hypot(o.u - s.x, o.v - s.z), k = s.row.key;
        if (d <= s.off && (!best[k] || d < best[k].d)) best[k] = { d: d, s: s };
      });
      for (id in best) { best[id].s.obj = o; (o.slots = o.slots || []).push(best[id].s); }
    }
    function shooter(o) {
      var best = null, bd = LAUNCH, id, a, d;
      for (id in S.objs) {
        a = S.objs[id];
        if (a.air && a.u != null && a.Color === o.Color) { d = Math.hypot(a.u - o.u, a.v - o.v); if (d < bd) { bd = d; best = a; } }
      }
      if (best) return best;
      bd = BURST;
      S.weapons.forEach(function (w) {
        if (!w.by || w.Color !== o.Color || (w.gone != null && w.gone < now() - LINGER)) return;
        d = Math.hypot(w.u - o.u, w.v - o.v); if (d < bd) { bd = d; best = w.by; }
      });
      return best;
    }
    function open(gate) {   // has the task started?
      if (!gate) return true;
      var from = 0;
      for (var i = 0; i < gate.p.length; i++) { var t = on.phase(gate.p[i]); if (t === null) return false; from = Math.max(from, t); }
      return now() >= from + gate.t;
    }
    function fly(o) {   // a player's aircraft moved
      reach.forEach(function (r) {
        if (r.done !== null || !open(r.d.gate)) return;
        if (r.d.k === 'near') {
          r.slots.forEach(function (s, i) { if (s.obj && s.gone === null && s.obj.u != null && Math.hypot(s.obj.u - o.u, s.obj.v - o.v, s.obj.h - o.h) < r.d.r) r.hit[i] = 1; });
          if (Object.keys(r.hit).length >= r.d.need) { r.pilot = o.Pilot; finish(r); }
          return;
        }
        // the game completes a point just after the closest approach, not on entering its range (fact obj.reach-closest-approach)
        r.d.m.forEach(function (p, i) {
          if (r.hit[i] || (r.d.order === 'in_order' && i !== r.next)) return;
          var d = Math.hypot(o.u - p[0], o.h - p[1], o.v - p[2]), c = (o.close = o.close || {}), k = r.key + ':' + i;
          if (d < p[3] && !(c[k] <= d)) { c[k] = d; return; }
          if (c[k] != null && d > c[k] + 5) { r.hit[i] = 1; r.next = i + 1; r.pilot = o.Pilot; if (r.d.need > 1) on.part(r.key, Object.keys(r.hit).length, r.d.need, now()); }
        });
        if (Object.keys(r.hit).length >= r.d.need) finish(r);
      });
    }
    function begin() {
      var found = slots.filter(function (s) { return s.obj; }).length;
      S.begun = on.begin(S.title, found) !== false;
    }

    function line(l) {
      var c = l.charAt(0), m;
      if (c === '#') {
        if (S.t !== null && S.begun === null) begin();
        S.t = parseFloat(l.slice(1)); if (S.first === null) S.first = S.t;
        S.end = now();
        return;
      }
      if (c === '-') {
        var id = l.slice(1), g = S.objs[id];
        if (g) { g.gone = now(); lost(g); delete S.objs[id]; }
        return;
      }
      if (l.slice(0, 2) === '0,') {
        if ((m = /^0,Title=(.*)/.exec(l))) S.title = m[1];
        else if ((m = /^0,RecordingTime=(.*)/.exec(l))) S.made = Date.parse(m[1]);
        else if ((m = /^0,Author=(.*)/.exec(l))) S.author = m[1];
        else if ((m = /^0,Event=Message\|([0-9A-Fa-f]+)\|Has been destroyed/.exec(l)) && S.objs[m[1]]) lost(S.objs[m[1]]);
        return;
      }
      m = /^([0-9A-Fa-f]+),/.exec(l);
      if (!m || S.t === null) return;
      var o = S.objs[m[1]], fresh = !o, was = o && o.Color, moved = false;
      if (fresh) o = S.objs[m[1]] = {};
      l.slice(m[0].length).split(',').forEach(function (p) {
        var e = p.indexOf('='), k = p.slice(0, e), v = p.slice(e + 1);
        if (k === 'T') {
          var a = v.split('|'), i = a.length === 5 ? 3 : a.length === 9 ? 6 : 0;
          if (a[2]) o.h = +a[2];
          if (i) { if (a[i]) o.u = +a[i]; if (a[i + 1]) o.v = +a[i + 1]; moved = true; }
        } else if (k === 'Type' || k === 'Name' || k === 'Color' || k === 'Pilot') o[k] = v;
      });
      if (fresh && o.u != null) {
        o.air = /^Air\+/.test(o.Type || '');
        if (/Weapon/.test(o.Type || '')) { o.born = now(); o.by = shooter(o); S.weapons.push(o); }
        else claim(o);
      }
      if (!fresh && o.Color !== was && o.Color === track.ours && now() > 2 && o.u != null)   // the first seconds hand out the opening colours
        own.forEach(function (r) { if (Math.hypot(o.u - r.d.x, o.v - r.d.z) < r.d.r) finish(r); });
      if (moved && o.Pilot && o.Color === track.ours) fly(o);
    }

    return {
      feed: function (text) {
        if (S.begun === false) return false;
        var parts = (S.rest + text).split('\n');
        S.rest = parts.pop();   // a line still being written
        for (var i = 0; i < parts.length && S.begun !== false; i++) line(parts[i].replace(/^\uFEFF/, '').replace(/\r$/, ''));
        return S.begun !== false;
      },
      time: function () { return S.t === null ? null : S.end; },
      title: function () { return S.title; },
      behind: function () { return S.made && S.t !== null ? Math.max(0, (Date.now() - S.made) / 1000 - S.end) : null; },   // seconds; a paused game adds to it
      // {you, ally, ai, unknown}: how many of the row's units each accounts for
      credit: function (key) {
        var r = rows[key], out = { you: 0, ally: 0, ai: 0, unknown: 0 };
        if (r && r.d.k === 'own') { if (r.done !== null) out.ai = 1; return out; }   // ground forces take a base
        if (r && r.d.k !== 'gone') { if (r.pilot) out[r.pilot === S.author ? 'you' : 'ally'] = Object.keys(r.hit).length; return out; }
        if (r) r.lost.forEach(function (s) {
          var best = null, bd = HIT;
          S.weapons.forEach(function (w) {
            if (w.Color === s.color || w.born > s.gone || (w.gone != null && w.gone < s.gone - LINGER)) return;
            var d = Math.hypot(w.u - s.at[0], w.v - s.at[1]); if (d < bd) { bd = d; best = w; }
          });
          out[!best || !best.by ? 'unknown' : !best.by.Pilot ? 'ai' : best.by.Pilot === S.author ? 'you' : 'ally']++;
        });
        return out;
      }
    };
  }

  // ---- a finished recording: a zip with one file in it, or the plain text ----
  async function unpack(file, take) {
    var head = new Uint8Array(await file.slice(0, 2).arrayBuffer()), body = file;
    if (head[0] === 0x50 && head[1] === 0x4b) {
      var from = Math.max(0, file.size - 65558), tail = new DataView(await file.slice(from).arrayBuffer()), e = tail.byteLength - 22;
      while (e >= 0 && tail.getUint32(e, true) !== 0x06054b50) e--;
      if (e < 0) throw new Error('not a complete recording');
      var dir = tail.getUint32(e + 16, true), c = new DataView(await file.slice(dir, dir + 46).arrayBuffer());
      var packed = c.getUint16(10, true), size = c.getUint32(20, true), at = c.getUint32(42, true);
      var h = new DataView(await file.slice(at, at + 30).arrayBuffer()), start = at + 30 + h.getUint16(26, true) + h.getUint16(28, true);
      body = file.slice(start, start + size);
      if (packed) body = new Response(body.stream().pipeThrough(new DecompressionStream('deflate-raw')));
    }
    var stream = (body.stream ? body.stream() : body.body).getReader(), dec = new TextDecoder(), got;
    while (!(got = await stream.read()).done) if (!take(dec.decode(got.value, { stream: true }))) return;
    take('\n');
  }

  // ---- a running recording: the newest .tmp.acmi of the folder, read on from where the last look ended ----
  // on: {start(name): a new reader, more(reader, stats), idle(ended), trouble(error)}; stats, in seconds: since the file last grew, the longest wait between two writes
  function follow(dir, on) {
    var handle = null, name = '', read = null, off = 0, grew = 0, longest = 0, dec = null, busy = false, looked = 0, ended = false, ticker = null, timer = null, stopped = false;
    async function newest() {   // the names carry the date and time
      var best = null;
      for await (var e of dir.values()) if (e.kind === 'file' && /\.tmp\.acmi$/i.test(e.name) && (!best || e.name > best.name)) best = e;
      return best;
    }
    async function look() {
      if (busy || stopped) return;
      busy = true;
      try {
        if (!handle || Date.now() - looked > 3000) {
          looked = Date.now();
          var n = await newest();
          if (stopped) return;
          if (n && n.name !== name) { handle = n; name = n.name; off = grew = longest = 0; dec = new TextDecoder(); read = on.start(name); ended = false; }
          else if (!n && handle) { handle = null; ended = true; }
        }
        if (!handle) { on.idle(ended); return; }
        var f = await handle.getFile();
        if (f.size > off) {
          var bytes = await f.slice(off, f.size).arrayBuffer();
          if (stopped) return;
          off += bytes.byteLength;
          if (grew) longest = Math.max(longest, Date.now() - grew);
          grew = Date.now();
          read.feed(dec.decode(bytes, { stream: true }));
        }
        on.more(read, { since: grew ? (Date.now() - grew) / 1000 : null, longest: longest / 1000 });
      } catch (e) {
        if (e.name === 'NotFoundError') { handle = null; looked = 0; ended = true; }   // zipped just now: the mission is over
        else on.trouble(e);
      } finally { busy = false; }
    }
    // a worker's timer keeps its pace while the page is behind the game; a page's own is slowed down
    try { ticker = new Worker(URL.createObjectURL(new Blob(['setInterval(function () { postMessage(0); }, 500);']))); ticker.onmessage = look; }
    catch (e) { timer = setInterval(look, 500); }
    look();
    return { stop: function () { stopped = true; if (ticker) ticker.terminate(); clearInterval(timer); } };
  }

  return { reader: reader, unpack: unpack, follow: follow };
})();
