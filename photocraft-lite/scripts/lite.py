"""lite.py: the shared core of the *-lite tools (one copy in each skill's scripts/ folder).

Edit shared/lite.py, then run `python3 shared/sync.py` to copy it into every skill;
tests/test_shared.py fails when a copy differs. Standard library only.

What every tool gets from here:
- App: run the Flatpak's headless CLI (sandboxed to home and /tmp), with plain errors.
- Problems: collect EVERY mistake in a plan before anything runs, with did-you-mean.
- parse_steps(): plan lines `ID key=value ...` or `ID {json}` (bullets and # comments ok).
- check_steps(): step ids and parameter names against the app's own command list.
- Mcp / Control: an app's MCP server on stdio, or its live control channel (JSON lines + token).
- decode_png / encode_png / describe(): see a picture without vision (brightness, 3x3 colours).
"""
from __future__ import annotations

import base64
import difflib
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import time
import zlib
from pathlib import Path

HOME = Path.home()
# `--replace` anywhere on a tool's command line lets OUT replace an existing file (it is taken off
# sys.argv here, before the tool reads its arguments). Without it an existing OUT is refused.
REPLACE = "--replace" in sys.argv
if REPLACE:
    sys.argv = [a for a in sys.argv if a != "--replace"]
SANDBOX = ["--filesystem=home", "--filesystem=/tmp"]
ROOTS = (HOME, Path("/tmp"))


class Failed(Exception):
    pass


def fail(msg: str) -> None:
    print(f"error: {msg}")
    sys.exit(1)


def say(msg: str) -> None:
    print("ok  " + msg)


def warn(msg: str) -> None:
    print("warning: " + msg)


def fmt(x: float) -> str:
    """3, 2.5, 0.33: short numbers for plain output."""
    return f"{x:.2f}".rstrip("0").rstrip(".") if x != int(x) else f"{int(x)}"


# ---------- the Flatpak and its headless CLI ----------

class App:
    def __init__(self, app_id: str, cli_name: str) -> None:
        self.id, self.cli_name = app_id, cli_name

    def flatpak(self, *args: str, command: str | None = None) -> list[str]:
        cmd = ["flatpak", "run", "--die-with-parent", *SANDBOX]
        if command:
            cmd.append(f"--command={command}")
        return cmd + [self.id, *args]

    def cli(self, *args: str, input: str | None = None, timeout: int = 900, ok_codes=(0,)) -> str:
        """One headless CLI call: its stdout, or fail with its last error line."""
        try:
            proc = subprocess.run(self.flatpak(*args, command=self.cli_name), input=input,
                                  capture_output=True, text=True, timeout=timeout)
        except FileNotFoundError:
            fail("flatpak is not installed")
        except subprocess.TimeoutExpired:
            fail(f"{self.cli_name} took longer than {timeout} s")
        if proc.returncode not in ok_codes:
            self.check_installed(proc.stderr)
            err = [ln for ln in (proc.stderr or proc.stdout).strip().splitlines() if ln.strip()]
            raise Failed((err[-1] if err else f"{self.cli_name} exited {proc.returncode}").removeprefix("error: "))
        return proc.stdout

    def json(self, *args: str, **kw):
        out = self.cli(*args, **kw)
        try:
            return json.loads(out)
        except json.JSONDecodeError:
            raise Failed(f"{self.cli_name} did not answer in JSON: {out.strip()[:200]}")

    def check_installed(self, stderr: str) -> None:
        if self.id in (stderr or "") and "not installed" in stderr:
            fail(f"{self.id} is not installed: run install.sh, or flatpak install --user artcraft-oci {self.id}")


# ---------- files ----------

def resolve(name: str, base: Path, what: str) -> Path:
    """An input file: ~ expanded, relative to the plan's folder (else the current one), inside the sandbox."""
    p = Path(os.path.expanduser(str(name)))
    if not p.is_absolute():
        p = (base / p) if (base / p).exists() or not (Path.cwd() / p).exists() else Path.cwd() / p
    p = p.resolve()
    if not p.exists():
        raise Failed(f"{what}: no such file: {p}")
    if not any(r == p or r in p.parents for r in ROOTS):
        raise Failed(f"{what}: {p} is outside your home folder and /tmp, which the app can't read: "
                     "copy it into your home folder")
    return p


def plan_and_out(args: list[str], plan_first: bool = True) -> list[str]:
    """`make` takes a PLAN and an OUT; tools differ in which comes first (PLAN OUT, or OUT PLAN
    like `edit IN OUT PLAN`). Models trained on one skill write the other order, so put the two
    first arguments in this tool's order when it's clear which is the plan: lines (a newline), or
    an existing file opposite a not-yet-existing file name; else a file name opposite words."""
    if len(args) < 2:
        return args
    plan, out = (args[0], args[1]) if plan_first else (args[1], args[0])

    def is_plan(a: str) -> bool:
        return "\n" in a or Path(a).expanduser().is_file()

    def file_name(a: str) -> bool:  # out.docx, ~/x/y.png: one word with an ending
        return "\n" not in a and " " not in a and bool(re.fullmatch(r"\.[A-Za-z0-9]{1,6}", Path(a).suffix))

    swap = (is_plan(out) and not is_plan(plan) and file_name(plan)) or \
           (not is_plan(plan) and not is_plan(out) and file_name(plan) and not file_name(out) and " " in out)
    if swap:
        plan, out = out, plan
    return ([plan, out] if plan_first else [out, plan]) + args[2:]


def out_path(out: str, inputs: list[Path], kinds: tuple[str, ...] = ()) -> Path:
    """Where to save: never an input, in an existing folder inside the sandbox, with a known ending."""
    dst = Path(out).expanduser().resolve()
    if dst in inputs:
        fail("OUT is one of the input files: pick a new name, inputs are never overwritten")
    if not dst.parent.is_dir():
        fail(f"no such folder: {dst.parent}")
    if not any(r in dst.parents for r in ROOTS):
        fail(f"{dst.parent} is outside your home folder and /tmp, where the app can't write")
    if kinds and dst.suffix.lower() not in kinds:
        fail(f"can't save {dst.suffix or 'a file without an ending'}: use {' '.join(kinds)}")
    refuse_existing(dst)
    return dst


def guard_outputs(targets, inputs=()) -> None:
    """EVERY file a job will write (OUT, OUT-1.png, OUT.json, split parts, frame folders...), checked
    before anything is written: none may be an input, even with --replace (inputs: every file the plan
    reads: pictures, decals, inserts, referenced media); then each existing one needs --replace."""
    ins = [Path(p).expanduser().resolve() for p in inputs]
    outs = [Path(t).expanduser().resolve() for t in targets]
    for t in outs:
        if t in ins or (t.exists() and any(i.exists() and os.path.samefile(t, i) for i in ins)):
            fail(f"{t} is one of the input files: pick a new name, inputs are never overwritten")
    for t in outs:
        refuse_existing(t)


def refuse_existing(dst: Path) -> None:
    """An existing OUT (a file, or a folder with files in it) is the user's: refuse unless --replace."""
    busy = dst.is_file() or (dst.is_dir() and any(dst.iterdir()))
    if busy and not REPLACE:
        fail(f"{dst} already exists: pick a new name (or add --replace to replace it)")


def read_plan_text(arg: str, words=()) -> tuple[str, Path]:
    """A plan given as a file name, or as the text itself (one line, or several)."""
    p = Path(arg).expanduser()
    if "\n" in arg or arg.lstrip().startswith(("{", "[")) or not os.path.isfile(p):
        if "\n" not in arg and not arg.lstrip().startswith(("{", "[")) and words and \
                arg.split(" ")[0].lower() not in words and not re.match(r"[a-z]+\.[a-zA-Z.]+", arg):
            fail(f"can't read the plan: no such file: {p.resolve()}")
        return arg, Path.cwd()
    try:
        return p.read_text(), p.resolve().parent
    except (OSError, UnicodeDecodeError) as e:
        fail(f"can't read the plan: {e}")


# ---------- collecting every problem ----------

class Problems:
    """Everything wrong with a plan, gathered so one run reports it all."""

    def __init__(self) -> None:
        self.items: list[str] = []

    def add(self, where: str, msg: str) -> None:
        self.items.append(f"{where}: {msg}")

    def number(self, d: dict, key: str, where: str, default=None, low=None, high=None):
        v = d.get(key, default)
        if v is None:
            return None
        if isinstance(v, str) and re.fullmatch(r"\d+(:[0-5]?\d){1,2}(\.\d+)?", v):  # 1:05 or 1:02:03.5
            v = sum(float(x) * 60 ** k for k, x in enumerate(reversed(v.split(":"))))
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            self.add(where, f"{key} must be a number, not {json.dumps(v)}")
            return default
        if low is not None and v < low:
            self.add(where, f"{key} must be at least {fmt(low)}")
            return default
        if high is not None and v > high:
            self.add(where, f"{key} must be at most {fmt(high)}")
            return default
        return v

    def flag(self, d: dict, key: str, where: str, default=False) -> bool:
        v = d.get(key, default)
        if not isinstance(v, bool):
            self.add(where, f"{key} must be true or false")
            return default
        return v

    def choice(self, d: dict, key: str, where: str, options, default=None):
        v = d.get(key, default)
        if v is None or v in options:
            return v
        self.add(where, f'{key} must be one of: {", ".join(map(str, options))} (not {json.dumps(v)})'
                        f"{did_you_mean(str(v), options)}")
        return default

    def color(self, d: dict, key: str, where: str, default=None):
        v = d.get(key, default)
        if v is None or (isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v)):
            return v
        self.add(where, f"{key} must look like #ffcc00, not {json.dumps(v)}")
        return default

    def keys(self, d: dict, allowed, where: str, usage: str = "") -> None:
        for k in sorted(set(d) - set(allowed)):
            self.add(where, f'unknown setting "{k}"{did_you_mean(k, allowed)} '
                            + (f"(usage: {usage})" if usage else
                               f'(settings here: {", ".join(sorted(allowed)) or "none"})'))


def did_you_mean(word: str, choices) -> str:
    choices = [str(c) for c in choices]
    low = {c.lower(): c for c in choices}
    near = difflib.get_close_matches(word.lower(), list(low), n=1, cutoff=0.6)
    if not near:
        near = [c for c in low if word and (c.startswith(word.lower()) or word.lower() in c)][:1]
    return f'; did you mean "{low[near[0]]}"?' if near else ""


def report(chk: Problems, then: str = "saved") -> None:
    """Print every problem, sorted by line, and stop; or do nothing when there are none."""
    if not chk.items:
        return
    print(f"FAILED: {len(chk.items)} problem(s) in the plan:")
    line = lambda p: int(m.group(1)) if (m := re.match(r"line (\d+):", p)) else 0  # noqa: E731
    for p in sorted(chk.items, key=line):
        print("  " + p)
    print(f"nothing was {then}; fix these in the plan file and run again. Never write code to repair a plan.")
    sys.exit(1)


# ---------- plan lines ----------

KV = re.compile(r'\s([A-Za-z_][\w.-]*)=("(?:[^"\\]|\\.)*"|\S+)\s*$')
LOOSE = re.compile(r'^(.*)\s([A-Za-z_][\w.-]*)=(\S.*)$')  # the LAST key= takes the rest: text=AMMO 42


def value(v: str):
    """key=value values: JSON when it parses (3.5, true, "a b", [1]), else the text itself."""
    try:
        return json.loads(v)
    except json.JSONDecodeError:
        return v


def unquote(s: str) -> str:
    s = s.strip()
    return s[1:-1] if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'" else s


def settings(s: str) -> tuple[dict, str]:
    """Peel key=value settings off the end of a line; return them and what is left."""
    opts = {}
    while True:
        if m := KV.search(s):
            opts.setdefault(m.group(1), value(m.group(2)))
        elif m := LOOSE.match(s):  # the rest of the line after the last key= is its value (quotes optional)
            opts.setdefault(m.group(2), unquote(m.group(3)))
            s = m.group(1)
            continue
        else:
            return opts, s
        s = s[:m.start()]


def plan_lines(text: str):
    """(where, line) for each meaningful line: bullets, numbering and # comments dropped."""
    for n, raw in enumerate(text.splitlines(), 1):
        line = re.sub(r"^\s*(?:[-*]|\d+[.)])\s+", "", raw).strip()
        if line and not line.startswith("#"):
            yield f"line {n}", line


def parse_step(where: str, rest: str, chk: Problems) -> dict | None:
    """`ID key=value ...` or `ID {json}` -> {"_where", "id", "params"}; None (and a problem) if broken."""
    ident, _, params = rest.strip().partition(" ")
    params = params.strip()
    if params.startswith("{"):
        try:
            p = json.loads(params)
        except json.JSONDecodeError as e:
            chk.add(where, f"the step's {{...}} is not valid JSON ({e.msg} at column {e.colno}): rewrite it")
            return None
    else:
        p, left = settings(" " + params)
        if left.strip():
            chk.add(where, f'"{left.strip()}" is not key=value: write params as key=value or one {{...}}')
            return None
    return {"_where": where, "id": ident, "params": p}


def parse_steps(text: str, chk: Problems) -> list[dict]:
    """A step list: lines (an optional leading `step` word), or a JSON list of [command, params]."""
    if text.lstrip().startswith("["):
        try:
            raw = json.loads(text)
        except json.JSONDecodeError as e:
            chk.add("steps", f"not valid JSON (line {e.lineno}, column {e.colno}: {e.msg}); write one step "
                             "per line instead: ID key=value")
            return []
        out = []
        for i, s in enumerate(raw if isinstance(raw, list) else [], 1):
            s = [s, {}] if isinstance(s, str) else s
            if not (isinstance(s, list) and 1 <= len(s) <= 2 and isinstance(s[0], str)):
                chk.add(f"steps[{i}]", f"is not [command, params]: {json.dumps(s)[:80]}")
                continue
            out.append({"_where": f"steps[{i}]", "id": s[0], "params": s[1] if len(s) == 2 else {}})
        return out
    out = []
    for where, line in plan_lines(text):
        if line.split(" ")[0].lower() in ("step", "steps"):
            line = line.partition(" ")[2]
        if s := parse_step(where, line, chk):
            out.append(s)
    return out


def param_names(schema) -> set[str] | None:
    """Parameter names from a command's schema: a JSON-schema dict, a {name: ...} dict, a list of
    {"name"} entries, or a one-line doc string like {"clip":id,"value":num?}. None when unknown."""
    if schema is None:
        return None
    if isinstance(schema, dict):
        if isinstance(schema.get("properties"), dict):
            return set(schema["properties"])
        return set(schema) or None
    if isinstance(schema, list):
        names = {p.get("name") or p.get("id") for p in schema if isinstance(p, dict)}
        return {n for n in names if n} or None
    if isinstance(schema, str):
        quoted = set(re.findall(r'"([A-Za-z_]\w*)"\s*:', schema))
        if quoted:
            return quoted
        return prose_params(schema)
    return None


def prose_params(doc: str) -> set[str] | None:
    """Top-level names of a prose signature such as `{control?: id, value?: number, ids?} — text`, or
    alternatives `{layer?, index?} | {layer?, above?: id}` (every group counts). None when it is
    open-ended (`...`) or not a {...} signature. After a `|` (an alternative value, or `| dir?`)
    only a word marked `name?` or `name:` counts, so `id|null` adds nothing."""
    doc = doc.strip()
    if not doc.startswith("{"):
        return None
    head = re.split(r"\s(?:→|—|->)\s", doc)[0]
    names: set[str] = set()
    depth, piece, after_bar = 0, "", False

    def take():
        pat = r"\s*([A-Za-z_]\w*)(?:\?|(?=\s*:))" if after_bar else r"\s*([A-Za-z_]\w*)\??(?=\s*(?::|\(|\[|$))"
        if m := re.match(pat, piece):
            names.add(m.group(1))

    for ch in head:
        if ch == "{" and depth == 0:
            depth, piece, after_bar = 1, "", False
            continue
        if ch in "{[(":
            depth += 1
        elif ch in "}])":
            depth -= 1
            if depth == 0:
                take()
                piece = ""
            else:
                piece += " "
            continue
        if depth == 1 and ch in ",;|":
            take()
            piece, after_bar = "", ch == "|"
        elif depth >= 1:
            piece += ch if depth == 1 else " "
    if "..." in head or "…" in head:
        return None
    return names or None


def check_steps(steps: list[dict], commands: dict, chk: Problems, refuse: tuple[str, ...] = (),
                refuse_msg: str = "", lookup: str = "find WORD", hint=None) -> None:
    """Each step's id against the app's command list ({id: schema}), and its parameter names.
    hint(word, choices) words the did-you-mean (did_you_mean unless a tool knows its names better)."""
    hint = hint or did_you_mean
    for s in steps:
        where, ident = s["_where"], s["id"]
        if any(ident == r or ident.startswith(r + ".") or ident.endswith("." + r) for r in refuse):
            chk.add(where, f'leave out "{ident}": {refuse_msg}')
            continue
        if ident not in commands:
            chk.add(where, f'no command "{ident}"{hint(ident, commands) or "; look it up with: " + lookup}')
            continue
        allowed = param_names(commands[ident])
        if allowed and isinstance(s["params"], dict):
            for k in sorted(set(s["params"]) - allowed):
                chk.add(where, f'{ident} has no parameter "{k}"{hint(k, allowed)} '
                               f'(its parameters: {", ".join(sorted(allowed))})')


# ---------- MCP over stdio (most apps' headless server) ----------

class Mcp:
    def __init__(self, cmd: list[str], app: App | None = None) -> None:
        self.app = app
        try:
            self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                         text=True, bufsize=1)
        except FileNotFoundError:
            fail("flatpak is not installed")
        self.n = 0
        self.rpc("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                "clientInfo": {"name": "artcraft-skills-lite", "version": "1"}})
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def send(self, msg: dict) -> None:
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()

    def rpc(self, method: str, params: dict) -> dict:
        self.n += 1
        try:
            self.send({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params})
            while True:
                line = self.proc.stdout.readline()
                if not line:
                    break
                reply = json.loads(line)
                if reply.get("id") == self.n:
                    break
        except BrokenPipeError:
            line = ""
        if not line:
            err = self.proc.stderr.read()
            if self.app:
                self.app.check_installed(err)
            fail("the app's MCP server stopped: " + ((err or "").strip().splitlines() or ["no message"])[-1])
        if "error" in reply:
            raise Failed(reply["error"].get("message", str(reply["error"])))
        return reply["result"]

    def tool(self, name: str, args: dict) -> dict:
        res = self.rpc("tools/call", {"name": name, "arguments": args})
        res["text"] = "\n".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
        if res.get("isError"):
            raise Failed(res["text"].strip().removeprefix("error: ") or "failed")
        return res

    def tool_json(self, name: str, args: dict):
        text = self.tool(name, args)["text"]
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text

    def image(self, name: str, args: dict) -> bytes:
        for c in self.tool(name, args).get("content", []):
            if c.get("type") == "image":
                return base64.b64decode(c["data"])
        raise Failed("no picture came back")

    def tools(self) -> list[dict]:
        return self.rpc("tools/list", {}).get("tools", [])


# ---------- the open app's control channel ----------

class Control:
    """JSON lines on 127.0.0.1, the token on every line. State (port, token) lives in a folder that
    `<APP>_LITE_STATE` can move, so tests never drive (or quit) the app the user has open."""

    def __init__(self, name: str, default_port: int) -> None:
        env = f"{name.upper()}_LITE_STATE"
        self.dir = Path(os.environ.get(env) or HOME / ".cache" / f"{name}-lite")
        self.state, self.token_file = self.dir / "state.json", self.dir / "control.token"
        self.default_port = default_port
        self.sock = None

    def port(self) -> int | None:
        try:
            return json.loads(self.state.read_text())["port"]
        except (OSError, ValueError, KeyError):
            return None

    @staticmethod
    def port_open(port: int) -> bool:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            return True
        except OSError:
            return False

    def start(self, app: App, args_for_port, token_env: str | None, port: int | None = None,
              token_arg=None) -> None:
        """Launch the app with remote control. args_for_port(port) -> its command-line flags. The token
        goes through token_env (never argv) unless the app only takes a token file (token_arg(path))."""
        port = port or self.default_port
        running = self.port()
        if running and self.port_open(running):
            print(f"already running on port {running}")
            return
        if self.port_open(port):
            fail(f"port {port} is busy: pick another with --port N")
        self.dir.mkdir(parents=True, exist_ok=True)
        old = os.umask(0o077)
        self.token_file.write_text(secrets.token_hex(32))
        os.umask(old)
        env = dict(os.environ)
        extra = list(args_for_port(port))
        if token_env:
            env[token_env] = self.token_file.read_text()
        if token_arg:
            extra += token_arg(str(self.token_file))
        log = open(self.dir / "app.log", "w")
        subprocess.Popen(["flatpak", "run", *SANDBOX, app.id, *extra], env=env, stdout=log,
                         stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        for _ in range(90):
            if self.port_open(port):
                self.state.write_text(json.dumps({"port": port}))
                print(f"{app.id.split('.')[-1]} is running, remote control on port {port}")
                return
            time.sleep(0.5)
        fail(f"the app did not start in 45 s; see {self.dir / 'app.log'}")

    def connect(self) -> None:
        port = self.port()
        try:
            self.token = self.token_file.read_text().strip()
        except OSError:
            port = None
        if not port:
            fail("the app is not started: run start first")
        try:
            self.sock = socket.create_connection(("127.0.0.1", port), timeout=600)
        except OSError:
            fail("the app is not running: run start")
        self.file = self.sock.makefile("r", encoding="utf-8")
        self.n = 0

    def call(self, method: str, params: dict | None = None, token_key: str | None = "token"):
        """One request. token_key=None sends no token: for apps that take an `auth` frame first."""
        if not self.sock:
            self.connect()
        self.n += 1
        msg = {"id": self.n, "method": method, "params": params or {}}
        if token_key:
            msg[token_key] = self.token
        self.sock.sendall((json.dumps(msg) + "\n").encode())
        line = self.file.readline()
        if not line:
            fail("the app closed the connection")
        reply = json.loads(line)
        if reply.get("ok") is False or "error" in reply and reply.get("error"):
            err = reply.get("error")
            raise Failed(err.get("message", json.dumps(err)) if isinstance(err, dict) else str(err))
        return reply.get("result")

    def forget(self) -> None:
        self.state.unlink(missing_ok=True)


# ---------- pictures without vision ----------

def _png_rows(data: bytes):
    """(w, h, chans, bytes per sample, unfiltered rows) of an 8/16-bit, non-interlaced PNG."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise Failed("not a PNG")
    pos, idat, w = 8, b"", 0
    while pos < len(data):
        n = int.from_bytes(data[pos:pos + 4], "big")
        kind, body = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            w, h, depth, ctype, interlace = (int.from_bytes(body[0:4], "big"), int.from_bytes(body[4:8], "big"),
                                             body[8], body[9], body[12])
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    chans = {0: 1, 2: 3, 4: 2, 6: 4}.get(ctype)
    if not w or depth not in (8, 16) or interlace or not chans:
        raise Failed("unsupported PNG (palette, interlaced or under 8 bits)")
    size = depth // 8
    bpp = chans * size
    raw, stride = zlib.decompress(idat), w * bpp
    prev, rows = bytearray(stride), []
    for y in range(h):
        f, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b, c = prev[i], prev[i - bpp] if i >= bpp else 0
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        prev = line
        rows.append(bytes(line[::size]) if size == 2 else bytes(line))  # 16-bit: keep the high byte
    return w, h, chans, rows


def decode_png(data: bytes) -> tuple[int, int, list[tuple[int, int, int]]]:
    """8/16-bit grey/grey+alpha/RGB/RGBA PNG, not interlaced -> (w, h, [(r, g, b)...]); alpha is dropped
    over black (16-bit samples keep their high byte). Palette PNGs are refused."""
    w, h, chans, rows = _png_rows(data)
    out = []
    for line in rows:
        for x in range(w):
            p = line[x * chans:(x + 1) * chans]
            if chans < 3:
                k = p[0] * (p[1] if chans == 2 else 255) // 255
                out.append((k, k, k))
            elif chans == 4:
                out.append((p[0] * p[3] // 255, p[1] * p[3] // 255, p[2] * p[3] // 255))
            else:
                out.append((p[0], p[1], p[2]))
    return w, h, out


def png_alphas(data: bytes) -> list[int] | None:
    """Every pixel's alpha (0-255) of an RGBA/grey+alpha PNG, or None when it has no alpha."""
    w, h, chans, rows = _png_rows(data)
    if chans not in (2, 4):
        return None
    return [a for line in rows for a in line[chans - 1::chans]]


def png_alpha(data: bytes) -> float | None:
    """Fraction of fully transparent pixels in an RGBA/grey+alpha PNG (None when it has no alpha)."""
    alphas = png_alphas(data)
    return None if alphas is None else sum(1 for a in alphas if a == 0) / max(1, len(alphas))


def encode_png(w: int, h: int, px: list) -> bytes:
    rows = b"".join(b"\x00" + bytes(v for p in px[y * w:(y + 1) * w] for v in p[:3]) for y in range(h))
    chunk = lambda k, d: len(d).to_bytes(4, "big") + k + d + zlib.crc32(k + d).to_bytes(4, "big")  # noqa: E731
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", w.to_bytes(4, "big") + h.to_bytes(4, "big") + bytes([8, 2, 0, 0, 0]))
            + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b""))


def hexcol(c) -> str:
    return "#%02x%02x%02x" % tuple(int(round(v)) for v in c[:3])


def describe(label: str, w: int, h: int, px: list) -> None:
    """`label: brightness N%, average colour #rrggbb`, then a 3x3 grid of average colours."""
    lum = [0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2] for p in px]
    bright = sum(lum) / len(lum) / 2.55
    mean = [sum(p[i] for p in px) / len(px) for i in range(3)]
    note = "  (black)" if bright < 3 else "  (white)" if bright > 97 else ""
    print(f"{label}: brightness {bright:.0f}%, average colour {hexcol(mean)}{note}")
    for gy in range(3):
        row = []
        for gx in range(3):
            cell = [px[y * w + x] for y in range(gy * h // 3, (gy + 1) * h // 3)
                    for x in range(gx * w // 3, (gx + 1) * w // 3)] or [(0, 0, 0)]
            row.append(hexcol([sum(c[i] for c in cell) / len(cell) for i in range(3)]))
        print("  " + "  ".join(row))


def sheet(frames: list[tuple[int, int, list]], cols: int, gap: int = 4) -> tuple[int, int, list]:
    """Tile same-size frames into one picture, left to right, top to bottom."""
    fw, fh = frames[0][0], frames[0][1]
    rows = -(-len(frames) // cols)
    W, H = cols * fw + (cols + 1) * gap, rows * fh + (rows + 1) * gap
    px = [(24, 24, 24)] * (W * H)
    for i, (w, h, f) in enumerate(frames):
        x0, y0 = gap + (i % cols) * (fw + gap), gap + (i // cols) * (fh + gap)
        for y in range(min(h, fh)):
            px[(y0 + y) * W + x0:(y0 + y) * W + x0 + min(w, fw)] = f[y * w:y * w + min(w, fw)]
    return W, H, px


# ---------- sound without ears (16-bit PCM WAV) ----------

def wav_levels(path: Path, windows: int = 0) -> dict:
    """Length, peak and RMS (dBFS) of a 16/24/32-bit PCM WAV; with windows=N, also N RMS slices."""
    import math
    import wave
    with wave.open(str(path), "rb") as f:
        ch, width, rate, n = f.getnchannels(), f.getsampwidth(), f.getframerate(), f.getnframes()
        raw = f.readframes(n)
    if width not in (2, 3, 4):
        raise Failed(f"{path.name}: {8 * width}-bit WAV is not supported")
    full = float(2 ** (8 * width - 1))
    vals = [int.from_bytes(raw[i:i + width], "little", signed=True) for i in range(0, len(raw) - width + 1, width)]
    db = lambda x: 20 * math.log10(x) if x > 0 else -120.0  # noqa: E731
    rms = lambda v: math.sqrt(sum(x * x for x in v) / len(v)) / full if v else 0.0  # noqa: E731
    out = {"seconds": n / rate, "rate": rate, "channels": ch, "bits": 8 * width,
           "peak_db": db(max((abs(x) for x in vals), default=0) / full), "rms_db": db(rms(vals))}
    if windows:
        step = max(1, len(vals) // windows)
        out["slices_db"] = [db(rms(vals[i:i + step])) for i in range(0, step * windows, step)]
    return out
