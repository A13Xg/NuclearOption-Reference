"""Session logs: a readable record of how a mission was made, grouped by mission and kept apart per run.

Layout (logs/ in this repo, git-ignored; override with NO_LOGS):
  logs/<mission>/index.md                one line per run: the request, the final message, tool calls (failed), --why coverage,
                                         the last build (PASS/FAIL and the mission's SHA-256)
  logs/<mission>/<run>/conversation.md   what the human and the agent said: the request, the agent's visible replies, questions
                                         and answers, extra instructions, the final message (missionEngine.py log KIND TEXT)
  logs/<mission>/<run>/tool_calls.md     every run of catalogUse.py, missionEngine.py and verification.py: time, command, the
                                         agent's reason (--why "..."), exit code, duration, an output excerpt, and for build and
                                         export the verification status and the mission's SHA-256. Written by the tools.
  logs/<mission>/<run>/run.jsonl         the same events, one JSON object per line, for scoring (type "conversation" or "tool")

A run is one working session:
  - `missionEngine.py log start [TITLE]` begins one; so does a `log user` that follows a `log final` (a new request);
  - otherwise a run starts on the first entry, or after NO_LOG_IDLE_MIN minutes without an entry (default 120);
  - NO_RUN=NAME (or --run NAME on any command) pins a session to a run of that name, so parallel sessions in one repository
    stay apart; without it the current run is shared through logs/.current.json.
A run begun before any mission exists sits in logs/_unassigned/ and moves under the first mission a command names. Runs are
never overwritten or deleted by the tools except by `missionEngine.py logs ... --keep/--older-than --yes`; `new --force` and
`delete` leave them alone. A local export copies the mission's logs (--logs all, latest or none) and keeps them current; the
game's folder never gets them. NO_LOG=1 turns logging off.
"""
import datetime
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time

import paths

KINDS = {"user": "USER", "agent": "AGENT", "question": "AGENT ASKS", "answer": "USER ANSWERS", "final": "AGENT FINAL"}
UNASSIGNED = "_unassigned"
STATE = ".current.json"          # in logs/: {"run", "last"} for sessions without NO_RUN
EXPORTS = ".exports.json"        # in logs/<mission>/: {export folder: "all" | "latest"} kept in step
EXCERPT_HEAD, EXCERPT_TAIL = 1500, 500
NAMED = {"new", "add", "set", "remove", "show", "build", "install", "export", "sweep", "delete", "ops"}
LOG_MODES = ("all", "latest", "none")


# ---- where --------------------------------------------------------------------------------------------------------------------
def enabled():
    return os.environ.get("NO_LOG", "").lower() not in ("1", "true", "yes", "on")


def root():
    return os.environ.get("NO_LOGS") or os.path.join(paths.REPO, "logs")


def _now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _is_mission(name):
    return bool(name) and os.path.isfile(os.path.join(paths.WORK, name, "spec.json"))


def _idle_limit():
    try:
        return float(os.environ.get("NO_LOG_IDLE_MIN", "120")) * 60
    except ValueError:
        return 7200.0


def _slug(title):
    return re.sub(r"[^A-Za-z0-9]+", "-", title or "").strip("-").lower()[:40]


def _pinned():
    """The run name a session is pinned to (NO_RUN), or None."""
    return _slug(os.environ.get("NO_RUN", "")) or None


def _state():
    try:
        with open(os.path.join(root(), STATE), encoding="utf-8") as f:
            st = json.load(f)
        return st if isinstance(st, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_state(folder):
    if _pinned():
        return  # a pinned session never moves the shared pointer
    os.makedirs(root(), exist_ok=True)
    with open(os.path.join(root(), STATE), "w", encoding="utf-8") as f:
        json.dump({"run": os.path.relpath(folder, root()), "last": time.time()}, f)


def groups():
    """Mission names (and _unassigned) that have logs."""
    if not os.path.isdir(root()):
        return []
    return sorted(d for d in os.listdir(root()) if os.path.isdir(os.path.join(root(), d)) and not d.startswith("."))


def runs_of(group):
    base = os.path.join(root(), group)
    return sorted(d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d))) if os.path.isdir(base) else []


def _find_run(name):
    for g in groups():
        if os.path.isdir(os.path.join(root(), g, name)):
            return os.path.join(root(), g, name)
    return None


# ---- runs ---------------------------------------------------------------------------------------------------------------------
def start_run(title=None, mission=None):
    """Begin a new run (or, when pinned with NO_RUN, make sure that run exists); returns its folder."""
    mission = mission if _is_mission(mission) else None
    pinned = _pinned()
    if pinned:
        folder = _find_run(pinned) or os.path.join(root(), mission or UNASSIGNED, pinned)
    else:
        run = datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + (f"-{_slug(title)}" if _slug(title) else "")
        name, n = run, 1
        while _find_run(name):  # run names are unique across missions (two runs can start in the same second)
            n += 1
            name = f"{run}-{n}"
        folder = os.path.join(root(), mission or UNASSIGNED, name)
    new = not os.path.isdir(folder)
    os.makedirs(folder, exist_ok=True)
    if new and title:
        with open(os.path.join(folder, "conversation.md"), "w", encoding="utf-8") as f:
            f.write(f"# {title}\n\n")
    _save_state(folder)
    _index(os.path.basename(os.path.dirname(folder)))
    return folder


def _assign(folder, mission):
    """File an unassigned run under the first mission named."""
    if not _is_mission(mission) or os.path.basename(os.path.dirname(folder)) != UNASSIGNED:
        return folder
    dest, n = os.path.join(root(), mission, os.path.basename(folder)), 1
    while os.path.exists(dest):  # a pinned name already used under this mission
        n += 1
        dest = os.path.join(root(), mission, f"{os.path.basename(folder)}-{n}")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.move(folder, dest)
    _index(UNASSIGNED)
    return dest


def current_run(mission=None):
    """The folder entries go to: the pinned run, or the shared current run (a new one after a long pause)."""
    if _pinned():
        folder = _find_run(_pinned()) or start_run(mission=mission)
    else:
        st = _state()
        folder = os.path.join(root(), st["run"]) if st.get("run") else None
        if not folder or not os.path.isdir(folder) or time.time() - float(st.get("last", 0)) > _idle_limit():
            folder = start_run(mission=mission)
    folder = _assign(folder, mission)
    _save_state(folder)
    return folder


def _last_heading(folder):
    try:
        with open(os.path.join(folder, "conversation.md"), encoding="utf-8") as f:
            heads = [line for line in f if line.startswith("## ")]
    except OSError:
        return ""
    return heads[-1].strip() if heads else ""


# ---- writing ------------------------------------------------------------------------------------------------------------------
def _append(folder, fname, text, event):
    with open(os.path.join(folder, fname), "a", encoding="utf-8") as f:
        f.write(text)
    event = {"time": _now(), "run": os.path.basename(folder), "mission": os.path.basename(os.path.dirname(folder)), **event}
    with open(os.path.join(folder, "run.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")
    group = os.path.basename(os.path.dirname(folder))
    _index(group)
    _resync(group)


def read_text(text):
    """TEXT as given, '-' for stdin, or @file."""
    if text == "-":
        return sys.stdin.read()
    if text.startswith("@") and os.path.isfile(text[1:]):
        with open(text[1:], encoding="utf-8") as f:
            return f.read()
    return text


def record_conversation(kind, text, mission=None):
    """One conversation entry; returns the file written. A request after a final message starts a new run."""
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    folder = current_run(mission)
    if kind == "user" and not _pinned() and _last_heading(folder).endswith(KINDS["final"]):
        folder = start_run(mission=mission)
    body = read_text(text).strip()
    _append(folder, "conversation.md", f"## {_now()} · {KINDS[kind]}\n\n{body}\n\n", {"type": "conversation", "kind": kind, "text": body})
    return os.path.join(folder, "conversation.md")


def _excerpt(text):
    text = text.rstrip()
    if len(text) <= EXCERPT_HEAD + EXCERPT_TAIL:
        return text
    return f"{text[:EXCERPT_HEAD]}\n... ({len(text) - EXCERPT_HEAD - EXCERPT_TAIL} characters omitted) ...\n{text[-EXCERPT_TAIL:]}"


def command_line(tool, argv):
    """The command as it could be typed: Windows quoting on Windows, POSIX quoting elsewhere."""
    args = ["python", f"tools/{tool}.py"] + list(argv)
    if os.name == "nt":
        return subprocess.list2cmdline(args)
    return " ".join(a if re.fullmatch(r"[\w@%+=:,./-]+", a) else "'" + a.replace("'", "'\\''") + "'" for a in args)


def record_tool(tool, argv, why, code, output, seconds, mission=None, result=None):
    head = " ".join([tool] + argv[:1])
    lines = [f"### {_now()} · {head} (exit {code}, {seconds:.1f} s)", "", f"why: {why}" if why else "why: (not given)", ""]
    if result:
        lines += [f"result: {result.get('status', '?')}" + (f" · mission sha256 {result['sha256']}" if result.get("sha256") else ""), ""]
    lines += ["```", command_line(tool, argv), "```", "", "```text", _excerpt(output) or "(no output)", "```", "", ""]
    event = {"type": "tool", "tool": tool, "command": argv[:1][0] if argv else "", "argv": argv, "why": why, "exit": code,
             "seconds": round(seconds, 2), "mission_named": mission, "result": result}
    _append(current_run(mission), "tool_calls.md", "\n".join(lines), event)


def _sha(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


# ---- index and stats ----------------------------------------------------------------------------------------------------------
def stats(folder):
    """What a run did, from run.jsonl: tool calls, failures, --why coverage, whether the request and final message were logged, builds."""
    s = {"run": os.path.basename(folder), "calls": 0, "failed": 0, "why": 0, "request": "", "final": "", "builds": [], "exports": 0}
    events = []
    try:
        with open(os.path.join(folder, "run.jsonl"), encoding="utf-8", errors="replace") as f:
            for line in f:   # one damaged line (a crash mid-write) costs that line only, not the whole run's statistics
                try:
                    e = json.loads(line) if line.strip() else None
                except ValueError:
                    continue
                if isinstance(e, dict):
                    events.append(e)
    except OSError:
        pass
    for e in events:
        if e.get("type") == "tool":
            s["calls"] += 1
            s["failed"] += e.get("exit") not in (0, None)
            s["why"] += bool(e.get("why"))
            if e.get("command") == "build" and e.get("result"):
                s["builds"].append(e["result"])
            if e.get("command") in ("install", "export") and e.get("exit") == 0:
                s["exports"] += 1
        elif e.get("type") == "conversation":
            if e.get("kind") == "user" and not s["request"]:
                s["request"] = " ".join(e.get("text", "").split())[:100]
            if e.get("kind") == "final":
                s["final"] = " ".join(e.get("text", "").split())[:100]
    return s


def _index(group):
    base = os.path.join(root(), group)
    if not os.path.isdir(base):
        return
    rows = [f"# Runs for {group}", "", "| Run | Request | Final message | Tool calls (failed) | --why | Last build | Exports |",
            "|---|---|---|---|---|---|---|"]
    cell = lambda v: (v or "-").replace("|", "/")  # noqa: E731
    for r in runs_of(group):
        s = stats(os.path.join(base, r))
        last = s["builds"][-1] if s["builds"] else None
        build = f"{last.get('status')} {str(last.get('sha256') or '')[:12]}".strip() if last else "-"
        rows.append(f"| [{r}]({r}/) | {cell(s['request'])} | {cell(s['final'])} | {s['calls']} ({s['failed']}) | {s['why']}/{s['calls']} "
                    f"| {build} | {s['exports']} |")
    with open(os.path.join(base, "index.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(rows) + "\n")


# ---- export -------------------------------------------------------------------------------------------------------------------
def _exports(group):
    try:
        with open(os.path.join(root(), group, EXPORTS), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _resync(group):
    """Keep exported copies of a mission's logs current, so entries written after the export (the final message) reach them."""
    for folder, mode in _exports(group).items():
        if not os.path.isdir(folder):
            continue
        dest = os.path.join(folder, "logs")
        src = os.path.join(root(), group)
        if mode == "latest":
            runs = sorted(runs_of(group), key=lambda r: os.path.getmtime(os.path.join(src, r)))
            shutil.rmtree(dest, ignore_errors=True)
            if runs:
                shutil.copytree(os.path.join(src, runs[-1]), os.path.join(dest, runs[-1]))
        else:
            shutil.copytree(src, dest, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".*"))


def mark_export(mission, folder, mode="all"):
    """Copy a mission's logs into a local export folder (all runs, the latest, or none) and keep them in step."""
    base = os.path.join(root(), mission)
    exports = _exports(mission)
    if mode == "none":
        exports.pop(folder, None)
        shutil.rmtree(os.path.join(folder, "logs"), ignore_errors=True)
    else:
        exports[folder] = mode
    if os.path.isdir(base):
        with open(os.path.join(base, EXPORTS), "w", encoding="utf-8") as f:
            json.dump(exports, f)
        _resync(mission)


# ---- housekeeping -------------------------------------------------------------------------------------------------------------
def prune(group=None, keep=None, older_than_days=None, apply=False):
    """Runs to remove (all groups, or one): beyond the newest `keep`, or started more than `older_than_days` ago. The current run is
    never removed. Returns the folders; removes them only with apply=True."""
    current = os.path.join(root(), _state().get("run", "")) if _state().get("run") else None
    protected = {os.path.abspath(p) for p in (current, _find_run(_pinned()) if _pinned() else None) if p}
    cutoff = time.time() - older_than_days * 86400 if older_than_days is not None else None
    doomed = []
    for g in [group] if group else groups():
        runs = runs_of(g)
        for i, r in enumerate(runs):
            folder = os.path.join(root(), g, r)
            if os.path.abspath(folder) in protected:
                continue
            too_many = keep is not None and i < len(runs) - keep
            too_old = cutoff is not None and os.path.getmtime(folder) < cutoff
            if too_many or too_old:
                doomed.append(folder)
    if apply:
        for folder in doomed:
            shutil.rmtree(folder, ignore_errors=True)
        for g in {os.path.basename(os.path.dirname(d)) for d in doomed}:
            _index(g)
            _resync(g)
    return doomed


# ---- running a tool -----------------------------------------------------------------------------------------------------------
def _silence(stream):
    """Point a stream whose reader has gone at the null device, so later flushes (the interpreter flushes stdout at exit) succeed quietly."""
    try:
        os.dup2(os.open(os.devnull, os.O_WRONLY), stream.fileno())
    except (OSError, ValueError):
        pass


class _Tee(io.TextIOBase):
    def __init__(self, stream, buf):
        self.stream, self.buf = stream, buf

    def write(self, s):
        self.buf.append(s)
        return self.stream.write(s)

    def flush(self):
        try:
            self.stream.flush()
        except BrokenPipeError:  # the reader left early (`| head`); also reached when the tee is collected at exit
            _silence(self.stream)

    def fileno(self):
        return self.stream.fileno()

    @property
    def encoding(self):
        return self.stream.encoding


def _take(argv, flag):
    """Remove FLAG VALUE / FLAG=VALUE from the arguments; returns (argv, value)."""
    out, value, i = [], None, 0
    while i < len(argv):
        if argv[i] == flag and i + 1 < len(argv):
            value, i = argv[i + 1], i + 2
            continue
        if argv[i].startswith(flag + "="):
            value = argv[i][len(flag) + 1:]
        else:
            out.append(argv[i])
        i += 1
    return out, value


def _mission_of(tool, argv):
    pos = [a for a in argv if not a.startswith("-")]
    if tool == "missionEngine" and len(pos) >= 2 and pos[0] in NAMED:
        return pos[1]
    if tool == "verification" and pos:
        return pos[0]
    return None


def _result(tool, argv, output, mission):
    """For build, export and verification of a named mission: the verification status and the built mission's SHA-256."""
    cmd = argv[:1][0] if argv else ""
    if not mission or not ((tool == "missionEngine" and cmd in ("build", "install", "export")) or tool == "verification"):
        return None
    m = re.search(r"VERIFICATION: (PASS|FAIL)", output) or re.search(r'"verification_status": "(PASS|FAIL)"', output)
    status = m.group(1) if m else ("CANNOT BUILD" if "CANNOT BUILD" in output else None)
    if status == "PASS" and ("does not match its intent" in output or '"intent_ok": false' in output):
        status = "INTENT MISS"
    if cmd in ("install", "export"):
        status = "exported" if re.search(r"^exported to the ", output, re.M) else "not exported"   # not "not exported to the game: ..."
    return {"status": status or "?", "sha256": _sha(os.path.join(paths.WORK, mission, mission + ".json"))}


def run(main, tool):
    """Run a tool's main() with logging; a closed output pipe (| head) ends quietly with exit 1. Returns the exit code."""
    for stream in (sys.stdout, sys.stderr):  # unit names may not be encodable in the console code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    argv, why = _take(sys.argv[1:], "--why")
    argv, pinned = _take(argv, "--run")
    if pinned:
        os.environ["NO_RUN"] = pinned
    sys.argv[1:] = argv
    logging = enabled() and not (tool == "missionEngine" and argv[:1] in (["log"], ["logs"])) and not ({"-h", "--help"} & set(argv))
    buf, real_out, real_err = [], sys.stdout, sys.stderr
    if logging:
        sys.stdout, sys.stderr = _Tee(real_out, buf), _Tee(real_err, buf)
    start, code = time.monotonic(), 0
    try:
        code = main() or 0
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        if not isinstance(e.code, (int, type(None))):
            print(e.code, file=sys.stderr)
    except BrokenPipeError:
        _silence(real_out)
        code = 1
    finally:
        sys.stdout, sys.stderr = real_out, real_err
    try:
        real_out.flush()
    except BrokenPipeError:
        _silence(real_out)
    if logging:
        try:
            output = "".join(buf)
            name = _mission_of(tool, argv)
            mission = name if _is_mission(name) else None
            record_tool(tool, argv, why, code, output, time.monotonic() - start, mission, _result(tool, argv, output, mission))
            m = re.search(r"^exported to the local folder: (.+)$", output, re.M)
            if m and mission:
                mode = _take(argv, "--logs")[1] or ("none" if "--no-logs" in argv else "all")
                mark_export(mission, m.group(1).strip(), mode if mode in LOG_MODES else "all")
        except OSError:
            pass  # a log that cannot be written never fails the tool
    return code
