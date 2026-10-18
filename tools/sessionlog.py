"""Session logs: a readable record of how a mission was made, kept with the mission.

Two files in work/<name>/logs/, copied to exportedMissions/<name>/logs/ on a local export (never to the game's folder):
  conversation.md  what the human and the agent said to each other: the request, the agent's visible replies, questions and
                   answers, extra instructions, the final message. The agent writes these entries:
                   python tools/missionEngine.py log user|agent|question|answer|final TEXT   (TEXT, - for stdin, or @file)
  tool_calls.md    every run of catalogUse.py, missionEngine.py and verification.py: time, command, the agent's one-line reason
                   (--why "..." on any command, optional), exit code, duration and an excerpt of the output. Written by the tools
                   themselves, so it costs the agent nothing.

Entries go to the mission the command names; commands that name none (lookups, list) go to the active mission (the last one
a missionEngine command named). Before any mission exists they wait in work/.pending/ and move into the first mission created.
Set NO_LOG=1 to turn logging off.
"""
import datetime
import io
import os
import re
import shutil
import sys
import time

import paths

KINDS = {"user": "USER", "agent": "AGENT", "question": "AGENT ASKS", "answer": "USER ANSWERS", "final": "AGENT FINAL"}
PENDING = ".pending"
ACTIVE_FILE = ".active"
EXPORTED_FILE = ".exported_to"   # in work/<name>/: the local export folder whose logs/ is kept in step
EXCERPT_HEAD, EXCERPT_TAIL = 1500, 500
NAMED = {"new", "add", "set", "remove", "show", "build", "install", "export", "sweep", "delete", "ops"}


def enabled():
    return os.environ.get("NO_LOG", "").lower() not in ("1", "true", "yes", "on")


def _now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _is_mission(name):
    return bool(name) and os.path.isfile(os.path.join(paths.WORK, name, "spec.json"))


def active():
    try:
        with open(os.path.join(paths.WORK, ACTIVE_FILE), encoding="utf-8") as f:
            name = f.read().strip()
    except OSError:
        return None
    return name if _is_mission(name) else None


def set_active(name):
    os.makedirs(paths.WORK, exist_ok=True)
    with open(os.path.join(paths.WORK, ACTIVE_FILE), "w", encoding="utf-8") as f:
        f.write(name)


def log_dir(name=None):
    """The logs folder of a mission (or of the active one, or the pending folder when there is none)."""
    target = name if _is_mission(name) else active()
    return os.path.join(paths.WORK, target or PENDING, "logs")


def _append(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(text)
    _resync(os.path.dirname(os.path.dirname(path)))


def _resync(mission_dir):
    """Keep an exported copy of the logs current: entries written after a local export (the final message) reach it too."""
    try:
        with open(os.path.join(mission_dir, EXPORTED_FILE), encoding="utf-8") as f:
            folder = f.read().strip()
    except OSError:
        return
    if os.path.isdir(folder):
        shutil.copytree(os.path.join(mission_dir, "logs"), os.path.join(folder, "logs"), dirs_exist_ok=True)


def adopt_pending(name):
    """Move entries written before any mission existed into this mission's logs, ahead of its own."""
    src = os.path.join(paths.WORK, PENDING, "logs")
    if not os.path.isdir(src) or not _is_mission(name):
        return
    dst = os.path.join(paths.WORK, name, "logs")
    os.makedirs(dst, exist_ok=True)
    for fn in os.listdir(src):
        with open(os.path.join(src, fn), encoding="utf-8") as f:
            early = f.read()
        later = ""
        if os.path.exists(os.path.join(dst, fn)):
            with open(os.path.join(dst, fn), encoding="utf-8") as f:
                later = f.read()
        with open(os.path.join(dst, fn), "w", encoding="utf-8") as f:
            f.write(early + later)
    shutil.rmtree(os.path.join(paths.WORK, PENDING), ignore_errors=True)


def read_text(text):
    """TEXT as given, '-' for stdin, or @file."""
    if text == "-":
        return sys.stdin.read()
    if text.startswith("@") and os.path.isfile(text[1:]):
        with open(text[1:], encoding="utf-8") as f:
            return f.read()
    return text


def record_conversation(kind, text, name=None):
    """One conversation entry; returns the file written."""
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    path = os.path.join(log_dir(name), "conversation.md")
    _append(path, f"## {_now()} · {KINDS[kind]}\n\n{read_text(text).strip()}\n\n")
    return path


def _excerpt(text):
    text = text.rstrip()
    if len(text) <= EXCERPT_HEAD + EXCERPT_TAIL:
        return text
    return f"{text[:EXCERPT_HEAD]}\n... ({len(text) - EXCERPT_HEAD - EXCERPT_TAIL} characters omitted) ...\n{text[-EXCERPT_TAIL:]}"


def _quote(arg):
    return arg if re.fullmatch(r"[\w@%+=:,./-]+", arg) else "'" + arg.replace("'", "'\\''") + "'"


def record_tool(tool, argv, why, code, output, seconds, name=None):
    cmd = " ".join(["python", f"tools/{tool}.py"] + [_quote(a) for a in argv])
    head = " ".join([tool] + argv[:1])
    entry = [f"### {_now()} · {head} (exit {code}, {seconds:.1f} s)", ""]
    if why:
        entry += [f"why: {why}", ""]
    entry += ["```", cmd, "```", "", "```text", _excerpt(output) or "(no output)", "```", "", ""]
    _append(os.path.join(log_dir(name), "tool_calls.md"), "\n".join(entry))


def sync_export(name, folder):
    """Copy a mission's logs into its exported folder (local exports only)."""
    if os.path.isdir(folder):
        with open(os.path.join(paths.WORK, name, EXPORTED_FILE), "w", encoding="utf-8") as f:
            f.write(folder)
        _resync(os.path.join(paths.WORK, name))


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
            if tool == "missionEngine" and argv[:1] == ["delete"]:
                return code  # the mission and its logs are gone
            if _is_mission(name):
                if argv[:1] == ["new"]:
                    adopt_pending(name)
                if tool == "missionEngine":
                    set_active(name)
            record_tool(tool, argv, why, code, "".join(buf), time.monotonic() - start, name)
            m = re.search(r"^exported to the local folder: (.+)$", "".join(buf), re.M)
            if m and _is_mission(name):
                sync_export(name, m.group(1).strip())
        except OSError:
            pass  # a log that cannot be written never fails the tool
    return code
