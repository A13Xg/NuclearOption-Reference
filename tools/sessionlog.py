"""Session logs: a readable record of how a mission was made, grouped by mission and kept apart per run.

Layout (logs/ in this repo, git-ignored; override with NO_LOGS):
  logs/<mission>/index.md                     one line per run: when, title, the user's first words, how it ended
  logs/<mission>/<run>/conversation.md        what the human and the agent said to each other: the request, the agent's visible
                                              replies, questions and answers, extra instructions, the final message. The agent
                                              writes these: missionEngine.py log user|agent|question|answer|final TEXT
  logs/<mission>/<run>/tool_calls.md          every run of catalogUse.py, missionEngine.py and verification.py: time, command,
                                              the agent's one-line reason (--why "..."), exit code, duration, output excerpt.
                                              Written by the tools themselves, so it costs the agent nothing.

A run is one working session. `missionEngine.py log start [TITLE]` begins one explicitly; otherwise a run starts by itself on
the first entry, or after NO_LOG_IDLE_MIN minutes without an entry (default 120). Its folder is named by its start time
(YYYYMMDD-HHMMSS, plus the title). A run begun before any mission exists sits in logs/_unassigned/ and moves under the first
mission a missionEngine command names. Runs are never overwritten or deleted by the tools: `new --force` and `delete` leave
them alone. A local export copies logs/<mission>/ into exportedMissions/<name>/logs/ and keeps it current; the game's folder
never gets it. NO_LOG=1 turns logging off.
"""
import datetime
import io
import json
import os
import re
import shutil
import sys
import time

import paths

KINDS = {"user": "USER", "agent": "AGENT", "question": "AGENT ASKS", "answer": "USER ANSWERS", "final": "AGENT FINAL"}
UNASSIGNED = "_unassigned"
STATE = ".current.json"          # in logs/: {"mission", "run", "last"}
EXPORTED = ".exported_to"        # in logs/<mission>/: the local export folder kept in step
EXCERPT_HEAD, EXCERPT_TAIL = 1500, 500
NAMED = {"new", "add", "set", "remove", "show", "build", "install", "export", "sweep", "delete", "ops"}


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


def _state():
    try:
        with open(os.path.join(root(), STATE), encoding="utf-8") as f:
            st = json.load(f)
        return st if isinstance(st, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_state(st):
    os.makedirs(root(), exist_ok=True)
    with open(os.path.join(root(), STATE), "w", encoding="utf-8") as f:
        json.dump(st, f)


def _slug(title):
    s = re.sub(r"[^A-Za-z0-9]+", "-", title or "").strip("-").lower()
    return s[:40]


def start_run(title=None, mission=None):
    """Begin a new run; returns its folder. Without a mission it starts unassigned and moves under the first mission named."""
    mission = mission if _is_mission(mission) else None
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    run = stamp + (f"-{_slug(title)}" if _slug(title) else "")
    base = os.path.join(root(), mission or UNASSIGNED)
    n, folder = 1, os.path.join(base, run)
    while os.path.exists(folder):  # two runs started in the same second
        n += 1
        folder = os.path.join(base, f"{run}-{n}")
    os.makedirs(folder)
    if title:
        with open(os.path.join(folder, "conversation.md"), "w", encoding="utf-8") as f:
            f.write(f"# {title}\n\n")
    _save_state({"mission": mission, "run": os.path.relpath(folder, root()), "last": time.time()})
    _index(mission or UNASSIGNED)
    return folder


def current_run(mission=None):
    """The folder of the run entries go to: the current one, moved under `mission` if it was unassigned; a new one after a long pause."""
    st = _state()
    folder = os.path.join(root(), st["run"]) if st.get("run") else None
    if not folder or not os.path.isdir(folder) or time.time() - float(st.get("last", 0)) > _idle_limit():
        return start_run(mission=mission)
    group = os.path.basename(os.path.dirname(folder))
    if _is_mission(mission) and group == UNASSIGNED:  # the run's first mission: file the run under it
        dest = os.path.join(root(), mission, os.path.basename(folder))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.move(folder, dest)
        folder, group = dest, mission
        _index(UNASSIGNED)
    _save_state({"mission": None if group == UNASSIGNED else group, "run": os.path.relpath(folder, root()), "last": time.time()})
    return folder


def _first_line(path, marker):
    """The first line of text after the first heading that contains `marker`."""
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return ""
    for i, line in enumerate(lines):
        if line.startswith("## ") and line.endswith(marker):
            for nxt in lines[i + 1:]:
                if nxt.strip():
                    return nxt.strip()[:100]
    return ""


def _index(group):
    """Rewrite logs/<group>/index.md: one line per run."""
    base = os.path.join(root(), group)
    if not os.path.isdir(base):
        return
    runs = sorted(d for d in os.listdir(base) if os.path.isdir(os.path.join(base, d)))
    rows = [f"# Runs for {group}", "", "| Run | Request | Final message | Tool calls |", "|---|---|---|---|"]
    for r in runs:
        conv, calls = os.path.join(base, r, "conversation.md"), os.path.join(base, r, "tool_calls.md")
        n = 0
        if os.path.exists(calls):
            with open(calls, encoding="utf-8") as f:
                n = sum(1 for line in f if line.startswith("### "))
        cell = lambda s: (s or "-").replace("|", "/")  # noqa: E731
        rows.append(f"| [{r}]({r}/) | {cell(_first_line(conv, '· USER'))} | {cell(_first_line(conv, '· AGENT FINAL'))} | {n} |")
    with open(os.path.join(base, "index.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(rows) + "\n")


def _append(folder, fname, text):
    with open(os.path.join(folder, fname), "a", encoding="utf-8") as f:
        f.write(text)
    group = os.path.basename(os.path.dirname(folder))
    _index(group)
    _resync(group)


def _resync(group):
    """Keep an exported copy of a mission's logs current, so entries written after the export (the final message) reach it."""
    try:
        with open(os.path.join(root(), group, EXPORTED), encoding="utf-8") as f:
            folder = f.read().strip()
    except OSError:
        return
    if os.path.isdir(folder):
        shutil.copytree(os.path.join(root(), group), os.path.join(folder, "logs"), dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns(EXPORTED))


def read_text(text):
    """TEXT as given, '-' for stdin, or @file."""
    if text == "-":
        return sys.stdin.read()
    if text.startswith("@") and os.path.isfile(text[1:]):
        with open(text[1:], encoding="utf-8") as f:
            return f.read()
    return text


def record_conversation(kind, text, mission=None):
    """One conversation entry; returns the file written."""
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    folder = current_run(mission)
    _append(folder, "conversation.md", f"## {_now()} · {KINDS[kind]}\n\n{read_text(text).strip()}\n\n")
    return os.path.join(folder, "conversation.md")


def _excerpt(text):
    text = text.rstrip()
    if len(text) <= EXCERPT_HEAD + EXCERPT_TAIL:
        return text
    return f"{text[:EXCERPT_HEAD]}\n... ({len(text) - EXCERPT_HEAD - EXCERPT_TAIL} characters omitted) ...\n{text[-EXCERPT_TAIL:]}"


def _quote(arg):
    return arg if re.fullmatch(r"[\w@%+=:,./-]+", arg) else "'" + arg.replace("'", "'\\''") + "'"


def record_tool(tool, argv, why, code, output, seconds, mission=None):
    cmd = " ".join(["python", f"tools/{tool}.py"] + [_quote(a) for a in argv])
    head = " ".join([tool] + argv[:1])
    entry = [f"### {_now()} · {head} (exit {code}, {seconds:.1f} s)", "", f"why: {why}" if why else "why: (not given)", "",
             "```", cmd, "```", "", "```text", _excerpt(output) or "(no output)", "```", "", ""]
    _append(current_run(mission), "tool_calls.md", "\n".join(entry))


def mark_export(mission, folder):
    """Remember a mission's local export folder and copy its logs there."""
    base = os.path.join(root(), mission)
    if os.path.isdir(base) and os.path.isdir(folder):
        with open(os.path.join(base, EXPORTED), "w", encoding="utf-8") as f:
            f.write(folder)
        _resync(mission)


class _Tee(io.TextIOBase):
    def __init__(self, stream, buf):
        self.stream, self.buf = stream, buf

    def write(self, s):
        self.buf.append(s)
        return self.stream.write(s)

    def flush(self):
        self.stream.flush()

    def fileno(self):
        return self.stream.fileno()

    @property
    def encoding(self):
        return self.stream.encoding


def _take_why(argv):
    """Remove --why TEXT / --why=TEXT from the arguments; returns (argv, why)."""
    out, why, i = [], None, 0
    while i < len(argv):
        if argv[i] == "--why" and i + 1 < len(argv):
            why, i = argv[i + 1], i + 2
            continue
        if argv[i].startswith("--why="):
            why = argv[i][len("--why="):]
        else:
            out.append(argv[i])
        i += 1
    return out, why


def _mission_of(tool, argv):
    pos = [a for a in argv if not a.startswith("-")]
    if tool == "missionEngine" and len(pos) >= 2 and pos[0] in NAMED:
        return pos[1]
    if tool == "verification" and pos:
        return pos[0]
    return None


def run(main, tool):
    """Run a tool's main() with logging; a closed output pipe (| head) ends quietly with exit 1. Returns the exit code."""
    for stream in (sys.stdout, sys.stderr):  # unit names may not be encodable in the console code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    argv, why = _take_why(sys.argv[1:])
    sys.argv[1:] = argv
    logging = enabled() and not (tool == "missionEngine" and argv[:1] == ["log"]) and not ({"-h", "--help"} & set(argv))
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
        os.dup2(os.open(os.devnull, os.O_WRONLY), real_out.fileno())  # the interpreter flushes stdout at exit
        code = 1
    finally:
        sys.stdout, sys.stderr = real_out, real_err
    if logging:
        try:
            name = _mission_of(tool, argv)
            mission = name if _is_mission(name) else None
            record_tool(tool, argv, why, code, "".join(buf), time.monotonic() - start, mission)
            m = re.search(r"^exported to the local folder: (.+)$", "".join(buf), re.M)
            if m and mission:
                mark_export(mission, m.group(1).strip())
        except OSError:
            pass  # a log that cannot be written never fails the tool
    return code
