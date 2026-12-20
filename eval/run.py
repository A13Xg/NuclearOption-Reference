"""run: drive an LLM through this repository's own tools on evaluation cases, then score each case with tools/evaluate.py.

Usage: python eval/run.py --provider anthropic|openai|claude-cli --model M [--base-url U] [--cases ID ...|--rung R|--all] [--max-turns N]
       python eval/run.py --provider script --script FILE --cases ID     (offline: replays a fixed tool-call sequence; the tests use it)
       python eval/run.py --show-prompt --cases ID                       (print the system prompt, the request and the tools; no model is called)

The model gets the same instructions an agent in a session gets (skills/nuclear-option-missions/SKILL.md) plus the case request,
and four tools defined once below (TOOLS): catalogUse, missionEngine, read_file, write_file. Every tool call runs the repository's
own command line in a subprocess with a timeout; output is clipped; writes are confined to the case's folder; nothing else runs.
The loop is sequential: one model turn, then its tool calls in order, until the model stops calling tools or a limit is hit
(--max-turns, --max-tool-calls, --max-seconds).

Providers (keys and URLs from the environment; nothing is sent anywhere else):
  anthropic   the Messages API with tool use. ANTHROPIC_API_KEY; ANTHROPIC_BASE_URL (default https://api.anthropic.com)
  openai      any OpenAI-compatible /chat/completions endpoint with tools (OpenAI, OpenRouter, Ollama, LM Studio, vLLM).
              OPENAI_API_KEY (optional for a local server); OPENAI_BASE_URL (default https://api.openai.com/v1)
  claude-cli  `claude -p` (Claude Code) as the agent in the repository: Claude Code runs its own tool loop, so this harness does
              not see or confine single tool calls, cannot cap tool calls, and logs Claude Code's own stream instead
  script      a scripted fake that replays a JSON list of turns (offline; for the tests)
--base-url overrides the URL and --api-key-env the name of the key variable.

Output: eval/runs/<time>_<provider>_<model>/<case>/ (git-ignored, or --out DIR) holds transcript.jsonl (every turn: messages,
tool calls, results, tokens, and cost when the provider reports it), files/ (what the model wrote), work/ (the built mission)
logs/ (the session log the tools keep, pinned to a run named after the case) and result.json (the evaluate.py result plus turns, tool
calls, tokens, cost, time, why the loop stopped and `process`: the session log's tool calls and failures, --why coverage, whether the
request and final message were logged and whether a build passed; reported beside the score, never folded into it).
At the end the run folder is scored with: python tools/evaluate.py --batch RUN_FOLDER
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS_DIR = os.path.join(REPO, "tools")
SKILL = os.path.join(REPO, "skills", "nuclear-option-missions", "SKILL.md")
RUNS = os.path.join(REPO, "eval", "runs")
sys.path.insert(0, TOOLS_DIR)
import evaluate  # noqa: E402
import sessionlog  # noqa: E402

CATALOG_COMMANDS = ("guide", "find", "use", "where", "map", "places", "can", "threats", "list")
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp")
ENGINE_COMMANDS = ("new", "plan", "show", "build", "log")
JSON_COMMANDS = ("plan", "build")   # the harness asks these for JSON and feeds their structured problems back first
# parts of the repository the model may not read: the answers (eval/), the repository's history and anything machine-local
READ_DENY = ("eval", ".git", ".claude", "work", "logs", "exportedMissions", "analysis")

# ---- the tools, defined once (JSON schema); each adapter converts them to its provider's format ------------------------------------------
TOOLS = [
    {"name": "catalogUse",
     "description": "Run `python tools/catalogUse.py COMMAND ARGS...` from the repository root and return its output. Look up units, weapons, "
                    "airbases, triggers, actions, facts, unknowns and patterns (guide, find WORDS, use KEY, list patterns), positions "
                    "(where X Z | GRID | PLACE [--map M]), the map in text with an ASCII map (map MAP: regions, airbases, towns, roads, bridges, grid), "
                    "named places (places MAP [--kind K] [--near X Z|PLACE] [--km N]), airbase capabilities (can AIRBASE TYPE) and threats (threats X Z ALT --spec FILE). "
                    "A FILE is a name in your work folder.",
     "parameters": {"type": "object", "properties": {
         "command": {"type": "string", "enum": list(CATALOG_COMMANDS)},
         "args": {"type": "array", "items": {"type": "string"}, "description": "the arguments after the command, one per item"}},
         "required": ["command"]}},
    {"name": "missionEngine",
     "description": "Run `python tools/missionEngine.py COMMAND NAME ARGS...` from the repository root and return its output: new (start a "
                    "mission, from a pattern or a spec file), plan (check the spec's intent.plan alone, before placing anything: `plan NAME --spec FILE`), "
                    "show (what a mission holds; --spec prints the whole spec), build (compile and verify; `--spec FILE` first replaces the mission's "
                    "spec with FILE from your work folder; the report is JSON), log (the session log: `log start TITLE`, `log user TEXT|@FILE`, "
                    "`log final TEXT|@FILE`). The problems of plan and build come first, one per line: path, rule, message and fix. "
                    "Add --why \"reason\" to the args of every catalogUse and missionEngine call.",
     "parameters": {"type": "object", "properties": {
         "command": {"type": "string", "enum": list(ENGINE_COMMANDS)},
         "args": {"type": "array", "items": {"type": "string"}, "description": "the mission name, then the options, one per item"}},
         "required": ["command", "args"]}},
    {"name": "read_file",
     "description": "Read a text file: a path relative to the repository root (for example skills/nuclear-option-missions/REFERENCE.md), "
                    "or a file you wrote to your work folder. A folder returns its listing. Long files are clipped: use offset and limit (lines).",
     "parameters": {"type": "object", "properties": {
         "path": {"type": "string"}, "offset": {"type": "integer", "minimum": 0}, "limit": {"type": "integer", "minimum": 1}},
         "required": ["path"]}},
    {"name": "write_file",
     "description": "Write a text file (a spec, for example spec.json) into your work folder, replacing it if it exists. Then pass its name "
                    "to missionEngine build NAME --spec FILE.",
     "parameters": {"type": "object", "properties": {"path": {"type": "string", "description": "a file name in your work folder"},
                                                     "content": {"type": "string"}}, "required": ["path", "content"]}},
]

HARNESS_NOTE = """

## This session (an evaluation run)
There is no shell. Four tools stand in for the commands above:
- catalogUse: `python tools/catalogUse.py COMMAND ARGS...` (guide, find, use, where, map, places, can, threats, list);
  `map MAP` is the map in text (read it while planning); the PNGs under world/maps are not available here;
- missionEngine: `python tools/missionEngine.py COMMAND ARGS...` (new, plan, show, build, log; plan and build report as JSON, their problems first:
  path, rule, message and the one-line fix; fix the entry each path names and build again);
- read_file: a file of the repository (REFERENCE.md is skills/nuclear-option-missions/REFERENCE.md) or one you wrote;
- write_file: a file in your work folder (a spec); pass its name to `build NAME --spec FILE`.
Name the mission `{name}`. Nobody answers questions in this session: choose, and say so in your final message. Keep the session log
as above: `log start`, `log user` with the request, `--why "reason"` on every catalogUse and missionEngine call, and `log final` with your
handover (write it to a file, then `log final @FILE`); the run scores it beside the mission. The briefing and install are not available
here; skip them. When the mission is built, reply with your handover and stop calling tools."""


def clip(text, limit):
    """At most about `limit` characters: the head and the tail, with how much was cut in between."""
    if len(text) <= limit:
        return text
    head, tail = limit * 2 // 3, limit // 3
    return text[:head] + f"\n... [{len(text) - head - tail} characters cut] ...\n" + text[-tail:]


def _inside(path, root):
    try:
        return os.path.commonpath([os.path.realpath(path), os.path.realpath(root)]) == os.path.realpath(root)
    except ValueError:   # another drive
        return False


class Sandbox:
    """Runs the model's tool calls for one case: the repository's tools in subprocesses, with every folder they write
    (work/, exportedMissions/, logs/, the game's folder, backups) moved into the case folder."""

    def __init__(self, case_dir, timeout=120, max_output=12000, hide_patterns=()):
        self.dir = os.path.abspath(case_dir)
        self.hide = tuple(hide_patterns)   # patterns named like the case: hidden from list/use/search/new and from read_file
        self.files = os.path.join(self.dir, "files")
        self.work = os.path.join(self.dir, "work")
        os.makedirs(self.files, exist_ok=True)
        os.makedirs(self.work, exist_ok=True)
        self.timeout, self.max_output = timeout, max_output
        self.env = dict(os.environ, NO_WORK=self.work, NO_OUT=os.path.join(self.dir, "out"), NO_LOGS=os.path.join(self.dir, "logs"),
                        NO_GAME_DATA=os.path.join(self.dir, "game-data"),
                        NO_RUN=os.path.basename(self.dir), NO_HIDE_PATTERNS=",".join(self.hide), PYTHONIOENCODING="utf-8")
        self.env.pop("NO_LOG", None)   # the session log is part of what a run is scored on (process_stats)

    # -- paths --
    def _readable(self, path):
        """The absolute path a read may open, or a reason it may not."""
        mine = os.path.join(self.files, path)
        if not os.path.isabs(path) and os.path.exists(mine) and _inside(mine, self.files):
            return mine, None
        p = path if os.path.isabs(path) else os.path.join(REPO, path)
        if _inside(p, self.files):
            return p, None
        if not _inside(p, REPO):
            return None, "outside the repository"
        rel = os.path.relpath(os.path.realpath(p), os.path.realpath(REPO)).replace(os.sep, "/")
        if rel.split("/")[0] in READ_DENY:
            return None, f"{rel.split('/')[0]}/ is not part of the toolkit"
        if any(rel.lower() == f"library/patterns/{n}.json".lower() for n in self.hide):
            return None, "this pattern is hidden in this evaluation run"
        return p, None

    def _arg_path_ok(self, value):
        """A file argument (`--spec FILE`, `@FILE`) must be in the work folder or the repository."""
        if value == "-":
            return "stdin is not available: write the file with write_file and pass its name"
        p = value if os.path.isabs(value) else os.path.join(self.files, value)
        if _inside(p, self.files):
            return None
        _, why = self._readable(value)
        return f"{value}: {why}" if why else None

    # -- tools --
    def call(self, name, args):
        try:
            if name == "catalogUse":
                return self._cli("catalogUse", CATALOG_COMMANDS, args)
            if name == "missionEngine":
                return self._cli("missionEngine", ENGINE_COMMANDS, args)
            if name == "read_file":
                return self._read(args)
            if name == "write_file":
                return self._write(args)
            return f"ERROR: no tool {name!r} (tools: {', '.join(t['name'] for t in TOOLS)})"
        except Exception as e:   # a bad call is reported to the model, never raised
            return f"ERROR: {type(e).__name__}: {e}"

    def _cli(self, tool, allowed, args):
        cmd, rest = args.get("command"), args.get("args") or []
        if cmd not in allowed:
            return f"ERROR: {tool} command must be one of {', '.join(allowed)}"
        if not isinstance(rest, list) or not all(isinstance(x, (str, int, float)) for x in rest):
            return "ERROR: args must be a list of strings"
        rest = [str(x) for x in rest]
        for i, v in enumerate(rest):
            opt, _, val = v.partition("=") if v.startswith("--") else (v, "", "")
            if opt.startswith("--") and opt != "--spec" and "--spec".startswith(opt):
                return f"ERROR: write the option in full: --spec, not {opt}"   # argparse would accept the abbreviation
            # every value that could name a file is checked, whatever option it follows (--spec FILE, --spec=FILE, @FILE, a bare path)
            for cand in ([val] if val else []) + ([] if v.startswith("--") else [v]):
                cand = cand[1:] if cand.startswith("@") else cand
                is_path = (cand.startswith("@") or v.startswith("@") or (i and rest[i - 1] == "--spec") or opt == "--spec"
                           or "/" in cand or "\\" in cand or ".." in cand or os.path.isabs(cand)
                           or os.path.exists(os.path.join(self.files, cand)))
                if is_path:
                    why = self._arg_path_ok(cand)
                    if why:
                        return f"ERROR: {why}"
        if tool == "missionEngine" and cmd in JSON_COMMANDS and "--json" not in rest:
            rest.append("--json")
        try:
            r = subprocess.run([sys.executable, os.path.join(TOOLS_DIR, tool + ".py"), cmd, *rest], cwd=self.files, env=self.env,
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=self.timeout)
        except subprocess.TimeoutExpired:
            return f"ERROR: timed out after {self.timeout} s"
        out = (r.stdout or "") + (("\n[stderr]\n" + r.stderr) if r.stderr.strip() else "")
        if tool == "missionEngine" and cmd in JSON_COMMANDS:
            out = problems_first(r.stdout) + out
        return clip(f"[exit {r.returncode}]\n{out}", self.max_output)

    def _read(self, args):
        p, why = self._readable(str(args.get("path", "")))
        if why:
            return f"ERROR: cannot read {args.get('path')!r}: {why}"
        if os.path.isdir(p):
            names = sorted(n + ("/" if os.path.isdir(os.path.join(p, n)) else "") for n in os.listdir(p) if not n.startswith("."))
            return clip("\n".join(names), self.max_output)
        if not os.path.isfile(p):
            return f"ERROR: no file {args.get('path')!r}"
        if p.lower().endswith(IMAGE_EXT):
            return f"{args.get('path')!r} is a binary image; use catalogUse map MAP for the text overview (and places / where for any place)"
        with open(p, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
        off, lim = int(args.get("offset") or 0), args.get("limit")
        part = lines[off: off + int(lim)] if lim else lines[off:]
        more = f"\n[lines {off + 1}-{off + len(part)} of {len(lines)}]" if off or len(part) < len(lines) else ""
        return clip("\n".join(part) + more, self.max_output)

    def _write(self, args):
        name, content = str(args.get("path", "")), args.get("content")
        if not isinstance(content, str):
            return "ERROR: content must be a string"
        p = os.path.join(self.files, name)
        if not name or os.path.isabs(name) or not _inside(p, self.files) or os.path.realpath(p) == os.path.realpath(self.files):
            return f"ERROR: {name!r} is not a file name inside your work folder"
        if len(content) > 2_000_000:
            return "ERROR: content over 2 MB"
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        return f"wrote {name} ({len(content)} characters)"


def problems_first(stdout, limit=40):
    """The structured problems of a plan or build report (--json), one line each, so that a clipped report still shows every failing entry:
    `PATH (ID) [RULE] MESSAGE -> fix: FIX`. Empty when the output is not JSON or has no problems."""
    try:
        rep = json.loads(stdout)
    except ValueError:
        return ""
    probs = rep.get("problems") if isinstance(rep, dict) else None
    if not probs:
        return ""
    lines = [f"PROBLEMS ({len(probs)}): fix the entry each path names, then run the command again"]
    for p in probs[:limit]:
        if isinstance(p, dict):
            who = p.get("path", "") + (f" ({p['id']})" if p.get("id") and p.get("id") != p.get("path") else "")
            lines.append(f"- {who} [{p.get('rule')}] {p.get('message')} -> fix: {p.get('fix')}")
        else:
            lines.append(f"- {p}")
    if len(probs) > limit:
        lines.append(f"... and {len(probs) - limit} more")
    return "\n".join(lines) + "\n\nFULL REPORT:\n"


# ---- providers ------------------------------------------------------------------------------------------------------------------------------
class Reply:
    def __init__(self, text="", calls=(), usage=None, cost=None, raw=None):
        self.text, self.calls, self.usage, self.cost, self.raw = text, list(calls), usage or {}, cost, raw


def post_json(url, body, headers, timeout=300, retries=3):
    """POST JSON and return the decoded answer; retries on 429 and 5xx with a growing pause."""
    data = json.dumps(body).encode("utf-8")
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=data, headers={"content-type": "application/json", **headers}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:2000]
            if e.code in (429, 500, 502, 503, 504, 529) and attempt < retries:
                time.sleep(2 ** (attempt + 1))
                continue
            raise RuntimeError(f"HTTP {e.code} from {url}: {detail}") from None


class AnthropicProvider:
    """The Messages API with tool use."""
    name = "anthropic"

    def __init__(self, model, base_url=None, api_key=None, max_tokens=8192, post=post_json):
        self.model, self.max_tokens, self.post = model, max_tokens, post
        self.url = (base_url or os.environ.get("ANTHROPIC_BASE_URL") or "https://api.anthropic.com").rstrip("/") + "/v1/messages"
        self.key = api_key
        self.tools = [{"name": t["name"], "description": t["description"], "input_schema": t["parameters"]} for t in TOOLS]

    def start(self, system, user):
        self.system, self.messages = system, [{"role": "user", "content": user}]

    def step(self):
        body = {"model": self.model, "max_tokens": self.max_tokens, "system": self.system, "tools": self.tools, "messages": self.messages}
        r = self.post(self.url, body, {"x-api-key": self.key or "", "anthropic-version": "2023-06-01"})
        content = r.get("content") or []
        self.messages.append({"role": "assistant", "content": content})
        text = "\n".join(b.get("text", "") for b in content if b.get("type") == "text")
        calls = [{"id": b["id"], "name": b["name"], "input": b.get("input") or {}} for b in content if b.get("type") == "tool_use"]
        u = r.get("usage") or {}
        return Reply(text, calls, {"input": u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0),
                                   "output": u.get("output_tokens", 0)}, None, {"stop_reason": r.get("stop_reason")})

    def add_results(self, results):
        self.messages.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": c["id"], "content": out} for c, out in results]})


class OpenAIProvider:
    """Any OpenAI-compatible chat completions endpoint with function tools."""
    name = "openai"

    def __init__(self, model, base_url=None, api_key=None, max_tokens=None, post=post_json):
        self.model, self.max_tokens, self.post = model, max_tokens, post
        self.url = (base_url or os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/") + "/chat/completions"
        self.key = api_key
        self.tools = [{"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["parameters"]}} for t in TOOLS]

    def start(self, system, user):
        self.messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]

    def step(self):
        body = {"model": self.model, "messages": self.messages, "tools": self.tools}
        if "openrouter" in self.url:   # OpenRouter reports the cost of each call when asked; other servers may refuse the field
            body["usage"] = {"include": True}
        if self.max_tokens:
            body["max_tokens"] = self.max_tokens
        r = self.post(self.url, body, {"authorization": f"Bearer {self.key}"} if self.key else {})
        msg = ((r.get("choices") or [{}])[0]).get("message") or {}
        keep = {"role": "assistant", "content": msg.get("content")}
        if msg.get("tool_calls"):
            keep["tool_calls"] = msg["tool_calls"]
        self.messages.append(keep)
        calls = []
        for tc in msg.get("tool_calls") or []:
            fn = tc.get("function") or {}
            try:
                inp = json.loads(fn.get("arguments") or "{}")
            except ValueError:
                inp = {"_unparsed": fn.get("arguments")}
            calls.append({"id": tc.get("id"), "name": fn.get("name"), "input": inp if isinstance(inp, dict) else {"_unparsed": inp}})
        u = r.get("usage") or {}
        return Reply(msg.get("content") or "", calls, {"input": u.get("prompt_tokens", 0), "output": u.get("completion_tokens", 0)}, u.get("cost"),
                     {"finish_reason": ((r.get("choices") or [{}])[0]).get("finish_reason")})

    def add_results(self, results):
        for c, out in results:
            self.messages.append({"role": "tool", "tool_call_id": c["id"], "content": out})


class ScriptProvider:
    """Replays a fixed list of turns, each {"text": "...", "tool_calls": [{"name", "input"}]}: the offline fake for the tests."""
    name = "script"

    def __init__(self, turns):
        self.turns, self.i, self.seen = list(turns), 0, []

    def start(self, system, user):
        self.system, self.user = system, user

    def step(self):
        if self.i >= len(self.turns):
            return Reply("(script ended)")
        t = self.turns[self.i]
        self.i += 1
        calls = [{"id": f"call_{self.i}_{j}", "name": c["name"], "input": c.get("input") or {}} for j, c in enumerate(t.get("tool_calls") or [])]
        return Reply(t.get("text", ""), calls, {"input": 0, "output": 0})

    def add_results(self, results):
        self.seen.extend(results)


# ---- one case -------------------------------------------------------------------------------------------------------------------------------
class Log:
    def __init__(self, path):
        self.f, self.t0 = open(path, "a", encoding="utf-8"), time.time()

    def __call__(self, kind, **data):
        self.f.write(json.dumps({"t": round(time.time() - self.t0, 2), "type": kind, **data}, ensure_ascii=False, default=str) + "\n")
        self.f.flush()

    def close(self):
        self.f.close()


def system_prompt(case_id):
    with open(SKILL, encoding="utf-8") as f:
        return f.read() + HARNESS_NOTE.format(name=case_id)


def mission_name(case_id, work):
    """The mission to score: the case id, else the only mission in the work folder, else the case id (which then scores as no mission)."""
    if os.path.isfile(os.path.join(work, case_id, "spec.json")):
        return case_id
    found = [d for d in (os.listdir(work) if os.path.isdir(work) else []) if os.path.isfile(os.path.join(work, d, "spec.json"))]
    return found[0] if len(found) == 1 else case_id


def run_loop(case, provider, case_dir, opts):
    """The sequential tool loop for one case; returns the run statistics."""
    box = Sandbox(case_dir, opts.tool_timeout, opts.max_output, hide_patterns=[case["id"]])
    log = Log(os.path.join(case_dir, "transcript.jsonl"))
    system = system_prompt(case["id"])
    log("system", content=system, tools=TOOLS)
    log("user", content=case["request"])
    provider.start(system, case["request"])
    t0, turns, n_calls, tok_in, tok_out, cost, stopped = time.time(), 0, 0, 0, 0, None, "done"
    try:
        while True:
            if turns >= opts.max_turns:
                stopped = "max_turns"
                break
            if time.time() - t0 > opts.max_seconds:
                stopped = "max_seconds"
                break
            turns += 1
            try:
                reply = provider.step()
            except Exception as e:
                log("error", turn=turns, error=f"{type(e).__name__}: {e}")
                stopped = "provider_error"
                break
            tok_in += reply.usage.get("input", 0)
            tok_out += reply.usage.get("output", 0)
            if reply.cost is not None:
                cost = (cost or 0) + reply.cost
            log("assistant", turn=turns, text=reply.text, tool_calls=reply.calls, usage=reply.usage, cost=reply.cost, meta=reply.raw)
            if not reply.calls:
                break
            results = []
            for c in reply.calls:
                if n_calls >= opts.max_tool_calls:
                    out = "ERROR: the tool-call limit of this run is reached; stop and write your handover"
                    stopped = "max_tool_calls"
                else:
                    n_calls += 1
                    out = box.call(c["name"], c["input"])
                log("tool_result", turn=turns, id=c["id"], name=c["name"], input=c["input"], output=out)
                results.append((c, out))
            provider.add_results(results)
            if stopped == "max_tool_calls":
                break
    finally:
        log("end", stopped=stopped, turns=turns, tool_calls=n_calls, tokens={"input": tok_in, "output": tok_out}, cost_usd=cost)
        log.close()
    return {"turns": turns, "tool_calls": n_calls, "tokens": {"input": tok_in, "output": tok_out}, "cost_usd": cost,
            "seconds": round(time.time() - t0, 1), "stopped": stopped, "work": box.work}


def run_claude_cli(case, case_dir, opts):
    """Claude Code as the agent: `claude -p` in the repository, its own tool loop, its stream logged line by line."""
    exe = shutil.which("claude")
    if not exe:
        raise SystemExit("claude-cli: the `claude` command is not on PATH")
    box = Sandbox(case_dir, opts.tool_timeout, opts.max_output, hide_patterns=[case["id"]])   # for its environment: the tools write into the case folder
    files = box.files.replace(os.sep, "/")
    note = (f"\n\n## This session (an evaluation run)\nName the mission `{case['id']}`. Write spec files only in {files}/ and pass their full "
            "path to --spec. Nobody answers questions: choose, and say so in your final message. Keep the session log (log start, log user, "
            "--why on every tool command, log final with your handover): the run scores it. Skip the briefing and install. Do not read eval/. "
            "When the mission is built, reply with your handover.")
    with open(SKILL, encoding="utf-8") as f:
        system = f.read() + note
    cmd = [exe, "-p", case["request"], "--model", opts.model, "--output-format", "stream-json", "--verbose", "--max-turns", str(opts.max_turns),
           "--append-system-prompt", system,
           "--allowedTools", "Bash(python tools/catalogUse.py:*)", "Bash(python tools/missionEngine.py:*)", "Read", "Glob", "Grep",
           f"Write(//{files.lstrip('/')}/**)", f"Edit(//{files.lstrip('/')}/**)",
           "--disallowedTools", "Read(./eval/**)", f"Read(./library/patterns/{case['id']}.json)", "WebFetch", "WebSearch", "Task", "Agent"]
    log = Log(os.path.join(case_dir, "transcript.jsonl"))
    log("command", argv=cmd[:2] + ["<request>"] + cmd[3:cmd.index("--append-system-prompt") + 1] + ["<SKILL.md + note>"] + cmd[cmd.index("--append-system-prompt") + 2:])
    t0, last, stopped = time.time(), {}, "done"
    try:
        p = subprocess.Popen(cmd, cwd=REPO, env=box.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
        try:
            out, err = p.communicate(timeout=opts.max_seconds)
        except subprocess.TimeoutExpired:
            p.kill()
            out, err = p.communicate()
            stopped = "max_seconds"
        for line in out.splitlines():
            try:
                ev = json.loads(line)
            except ValueError:
                log("raw", line=line)
                continue
            log("stream", event=ev)
            if ev.get("type") == "result":
                last = ev
        if err.strip():
            log("stderr", text=err[-4000:])
        if last.get("subtype") == "error_max_turns":
            stopped = "max_turns"
    finally:
        log.close()
    u = last.get("usage") or {}
    return {"turns": last.get("num_turns", 0), "tool_calls": None, "tokens": {"input": u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
            + u.get("cache_creation_input_tokens", 0), "output": u.get("output_tokens", 0)}, "cost_usd": last.get("total_cost_usd"),
            "seconds": round(time.time() - t0, 1), "stopped": stopped, "work": box.work}


def process_stats(case_dir):
    """How the agent worked, from the session logs the tools wrote under the case folder (tools/sessionlog.py): tool calls and failures, --why
    coverage, whether the request and the final message were logged, and the builds. Reported beside the score; it does not change it."""
    runs = []
    for root, _dirs, files in os.walk(os.path.join(case_dir, "logs")):
        if "run.jsonl" in files:
            runs.append(sessionlog.stats(root))
    calls = sum(r["calls"] for r in runs)
    builds = [b.get("status") for r in runs for b in r["builds"]]
    return {"logged": bool(runs), "calls": calls, "failed": sum(r["failed"] for r in runs), "why": sum(r["why"] for r in runs),
            "why_rate": round(sum(r["why"] for r in runs) / calls, 3) if calls else None,
            "request_logged": any(r["request"] for r in runs), "final_logged": any(r["final"] for r in runs),
            "builds": len(builds), "passing_build": "PASS" in builds, "last_build": builds[-1] if builds else None}


def run_case(case, opts, run_dir, provider=None):
    case_dir = os.path.join(run_dir, case["id"])
    os.makedirs(case_dir, exist_ok=True)
    stats = run_claude_cli(case, case_dir, opts) if opts.provider == "claude-cli" else run_loop(case, provider, case_dir, opts)
    name = mission_name(case["id"], stats["work"])
    res = evaluate.evaluate_ref(case, name, stats["work"])
    res.update({k: v for k, v in stats.items() if k != "work"}, provider=opts.provider, model=opts.model, mission=name, process=process_stats(case_dir))
    with open(os.path.join(case_dir, "result.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1, default=list)
    return res


def make_provider(opts):
    if opts.provider == "script":
        with open(opts.script, encoding="utf-8") as f:
            return ScriptProvider(json.load(f))
    if opts.provider == "anthropic":
        return AnthropicProvider(opts.model, opts.base_url, os.environ.get(opts.api_key_env or "ANTHROPIC_API_KEY"), opts.max_tokens or 8192)
    if opts.provider == "openai":
        return OpenAIProvider(opts.model, opts.base_url, os.environ.get(opts.api_key_env or "OPENAI_API_KEY"), opts.max_tokens)
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--provider", choices=("anthropic", "openai", "claude-cli", "script"))
    ap.add_argument("--model", help="the provider's model id (recorded in the results)")
    ap.add_argument("--base-url", help="override the provider's URL (ANTHROPIC_BASE_URL / OPENAI_BASE_URL)")
    ap.add_argument("--api-key-env", help="the environment variable holding the key (default ANTHROPIC_API_KEY / OPENAI_API_KEY)")
    sel = ap.add_mutually_exclusive_group()
    sel.add_argument("--cases", nargs="+", metavar="ID", help="case ids (eval/cases/ID.json)")
    sel.add_argument("--rung", choices=evaluate.RUNGS, help="every case of one rung")
    sel.add_argument("--all", action="store_true", help="every case")
    ap.add_argument("--no-drafts", action="store_true", help="leave draft cases out of --rung and --all")
    ap.add_argument("--max-turns", type=int, default=40, help="model turns per case (default 40)")
    ap.add_argument("--max-tool-calls", type=int, default=80, help="tool calls per case (default 80; not enforced for claude-cli)")
    ap.add_argument("--max-seconds", type=int, default=1200, help="wall-clock limit per case (default 1200)")
    ap.add_argument("--tool-timeout", type=int, default=120, help="seconds per tool call (default 120)")
    ap.add_argument("--max-output", type=int, default=12000, help="characters of tool output returned to the model (default 12000)")
    ap.add_argument("--max-tokens", type=int, help="output tokens per model turn (anthropic default 8192)")
    ap.add_argument("--script", help="--provider script: the JSON list of turns to replay")
    ap.add_argument("--out", help="the run folder (default eval/runs/<time>_<provider>_<model>)")
    ap.add_argument("--show-prompt", action="store_true", help="print the system prompt, the request and the tools for the first case, then stop")
    a = ap.parse_args(argv)
    ids = a.cases and [c for x in a.cases for c in x.split(",") if c]
    cases = evaluate.select_cases(ids=ids, rung=a.rung, drafts=not a.no_drafts) if (ids or a.rung or a.all) else []
    if not cases:
        ap.error("choose the cases: --cases ID ..., --rung R or --all")
    if a.show_prompt:
        c = evaluate.load_case(cases[0])
        print(system_prompt(c["id"]) + "\n\n=== USER ===\n" + c["request"] + "\n\n=== TOOLS ===\n" + json.dumps(TOOLS, indent=1))
        return
    if not a.provider:
        ap.error("--provider is required")
    if a.provider == "script" and not a.script:
        ap.error("--provider script needs --script FILE")
    if a.provider != "script" and not a.model:
        ap.error("--model is required")
    a.model = a.model or "script"
    run_dir = a.out or os.path.join(RUNS, time.strftime("%Y%m%d-%H%M%S") + f"_{a.provider}_{re.sub(r'[^A-Za-z0-9._-]+', '-', a.model)}")
    os.makedirs(run_dir, exist_ok=True)
    for cid in cases:
        case = evaluate.load_case(cid)
        res = run_case(case, a, run_dir, make_provider(a))
        print(f"{'PASS' if res['pass'] else 'FAIL'} {cid:<24} {case['rung']:<8} score {res['score']:.2f}" + (f"  [{res['bucket']}]" if res["bucket"] else "")
              + f"  {res['turns']} turns, {res['tool_calls'] if res['tool_calls'] is not None else '?'} tool calls, stopped: {res['stopped']}"
              + (f", ${res['cost_usd']:.4f}" if res.get("cost_usd") is not None else ""), flush=True)
    print()
    print(evaluate.batch_text(evaluate.batch(run_dir, drafts=not a.no_drafts)))


if __name__ == "__main__":
    main()
