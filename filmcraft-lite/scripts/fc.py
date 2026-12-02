#!/usr/bin/env python3
"""fc.py: make videos with FilmCraft (the ArtCraft Flatpak) from a short plan.

Built for small models: the model writes a plan (which clips, which part of each,
music, text), this tool builds it in FilmCraft and saves the result. Every
subcommand prints a few plain lines and exits 0 on success, 1 on failure. Needs only
Python 3.11+ and the Flatpak `ai.storyteller.filmcraft`. Run `fc.py help`.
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

APP = "ai.storyteller.filmcraft"
HOME = Path.home()
TICKS = 254016000000  # FilmCraft time units per second
STATE_DIR = HOME / ".cache" / "filmcraft-lite"
STATE = STATE_DIR / "state.json"
TOKEN = STATE_DIR / "control.token"
DEFAULT_PORT = 7879
# The sandbox sees only these, so files outside them can't be opened or saved.
SANDBOX = ["--filesystem=home", "--filesystem=/tmp"]
ROOTS = (HOME, Path("/tmp"))

# Output file extension -> export preset (see `filmcraft-cli export --list-presets`).
PRESETS = {
    ".mp4": "Match Source – Adaptive Medium Bitrate",
    ".mp3": "MP3 48 kHz 320 kbps",
    ".wav": "Waveform Audio 48 kHz 16-bit",
    ".m4a": "AAC Audio 48 kHz 320 kbps",
    ".flac": "FLAC 48 kHz 24-bit",
}

HELP = """fc.py: FilmCraft video editing from the command line (Flatpak).

Look at media (video, sound, picture, or a .fcproj project)
  info FILE                    length, picture size, frame rate, sound
  look FILE SECONDS [...]      colours of the frame at each time: brightness, a 3x3 grid
  frame FILE SECONDS OUT.png   save the frame at that time as a picture

Make a video without a window (preferred)
  make PLAN OUT                build the plan and save OUT: .mp4 .gif .mp3 .wav .m4a
                               .flac, or .fcproj (a project to open in the app)
  export PROJECT.fcproj OUT    save a project (e.g. made in the app) as a video or sound

Look things up
  effects WORD                 effect and transition names containing WORD
  find WORD                    command ids containing WORD (for "steps" in a plan)
  params ID                    the parameters of one command

In the open app (when the user wants to watch)
  start                        launch FilmCraft with remote control on
  show PLAN                    build the plan in the open app
  do ID ['JSON']               run one command there
  shot OUT.png                 screenshot of the window
  save OUT.fcproj              save the project
  quit                         close FilmCraft (unsaved work is lost)

PLAN is a text file (or the text in single quotes), one thing per line, times in
seconds, settings as key=value at the end of the line:
  clip ~/Videos/a.mkv from=10 to=15
  clip ~/Pictures/b.jpg seconds=3
  dissolve 0.5
  music ~/Music/song.mp3 volume=-8
  text Hello there at=0 for=3
  step effects.apply {"clips": ["$clip1"], "effect": "Black & White"}
Every line is checked before anything runs. (A JSON object plan works too.)
"""


class Failed(Exception):
    pass


def fail(msg: str) -> None:
    print(f"error: {msg}")
    sys.exit(1)


def secs(ticks: int | float) -> float:
    return ticks / TICKS


def fmt(s: float) -> str:
    return f"{s:.2f}".rstrip("0").rstrip(".") if s != int(s) else f"{int(s)}"


def flatpak(*args: str) -> list[str]:
    return ["flatpak", "run", "--die-with-parent", *SANDBOX, *args]


def cli(*args: str) -> str:
    """One headless filmcraft-cli call; its stdout, or fail with its last error line."""
    try:
        proc = subprocess.run(flatpak("--command=filmcraft-cli", APP, *args),
                              capture_output=True, text=True, timeout=900)
    except FileNotFoundError:
        fail("flatpak is not installed")
    if proc.returncode != 0:
        check_installed(proc.stderr)
        err = (proc.stderr or proc.stdout).strip().splitlines()
        fail((err[-1] if err else f"filmcraft-cli exited {proc.returncode}").removeprefix("error: "))
    return proc.stdout


def check_installed(stderr: str) -> None:
    if APP in stderr and "not installed" in stderr:
        fail(f"FilmCraft is not installed: run install.sh, or flatpak install --user artcraft-oci {APP}")


# ---------- engines: the same commands, headless or in the open app ----------

class Headless:
    """filmcraft-cli's MCP server on stdio: one headless FilmCraft for this run."""

    def __init__(self) -> None:
        try:
            self.proc = subprocess.Popen(flatpak("--command=filmcraft-cli", APP, "mcp"), stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
        except FileNotFoundError:
            fail("flatpak is not installed")
        self.n = 0
        self.rpc("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                "clientInfo": {"name": "filmcraft-lite", "version": "1"}})
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        self.proc.stdin.flush()

    def rpc(self, method: str, params: dict) -> dict:
        self.n += 1
        try:
            self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method,
                                              "params": params}) + "\n")
            self.proc.stdin.flush()
            line = self.proc.stdout.readline()
        except BrokenPipeError:
            line = ""
        if not line:
            err = self.proc.stderr.read()
            check_installed(err)
            fail("filmcraft-cli stopped: " + (err.strip().splitlines() or ["no message"])[-1])
        reply = json.loads(line)
        if "error" in reply:
            raise Failed(reply["error"].get("message", str(reply["error"])))
        return reply["result"]

    def tool(self, name: str, args: dict) -> dict:
        res = self.rpc("tools/call", {"name": name, "arguments": args})
        text = "\n".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
        if res.get("isError"):
            raise Failed(text.strip().removeprefix("error: ") or "failed")
        res["text"] = text
        return res

    def run(self, cmd: str, params: dict | None = None):
        text = self.tool("command_run", {"id": cmd, "params": params or {}})["text"]
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text

    def render(self, seconds: float, max_side: int) -> bytes:
        res = self.tool("render_frame", {"seconds": seconds, "max_side": max_side})
        for c in res.get("content", []):
            if c.get("type") == "image":
                return base64.b64decode(c["data"])
        raise Failed("no frame came back")


class Live:
    """The running app's control channel (JSON lines on 127.0.0.1, token on every line)."""

    def __init__(self) -> None:
        try:
            port = json.loads(STATE.read_text())["port"]
            self.token = TOKEN.read_text().strip()
        except (OSError, ValueError, KeyError):
            fail("FilmCraft is not started: run fc.py start")
        try:
            self.sock = socket.create_connection(("127.0.0.1", port), timeout=600)
        except OSError:
            fail("FilmCraft is not running: run fc.py start")
        self.file = self.sock.makefile("r", encoding="utf-8")
        self.n = 0

    def call(self, method: str, params: dict) -> dict:
        self.n += 1
        self.sock.sendall((json.dumps({"id": self.n, "token": self.token, "method": method,
                                       "params": params}) + "\n").encode())
        line = self.file.readline()
        if not line:
            fail("FilmCraft closed the connection")
        return json.loads(line)

    def run(self, cmd: str, params: dict | None = None):
        if cmd.startswith(("ui.", "app.", "perf.")):
            reply = self.call(cmd, params or {})
        else:
            reply = self.call("engine.execute", {"command": cmd, "params": params or {}})
        if not reply.get("ok"):
            err = reply.get("error")
            raise Failed(err.get("message", json.dumps(err)) if isinstance(err, dict) else str(err))
        return reply.get("result")


# ---------- reading media ----------

def resolve(name: str, base: Path, what: str) -> Path:
    p = Path(os.path.expanduser(name))
    if not p.is_absolute():  # next to the plan file, else from the current folder
        p = (base / p) if (base / p).exists() or not (Path.cwd() / p).exists() else Path.cwd() / p
    p = p.resolve()
    if not p.exists():
        raise Failed(f"{what}: no such file: {p}")
    if not any(r == p or r in p.parents for r in ROOTS):
        raise Failed(f"{what}: {p} is outside your home folder and /tmp, which FilmCraft can't read: "
                     "copy it into your home folder")
    return p


def is_project(p: Path) -> bool:
    return p.suffix.lower() == ".fcproj"


def kinds(eng) -> dict[int, tuple[str, float]]:
    """item -> (video|still|sound, length in seconds), as FilmCraft sees the imported files."""
    names = {"Still Image": "still", "Audio": "sound"}
    return {c["item"]: (names.get(c["type"], "video"), secs(c.get("duration") or 0))
            for c in eng.run("project.inspect", {})["root"]["children"]}


def cmd_info(path: str) -> None:
    try:
        p = resolve(path, Path.cwd(), "info")
    except Failed as e:
        fail(str(e))
    if is_project(p):
        eng = Headless()
        try:
            eng.run("file.open", {"path": str(p)})
            describe_project(eng)
        except Failed as e:
            fail(str(e))
        return
    m = json.loads(cli("--compact", "probe", str(p)))
    v, a = m.get("video"), m.get("audio_streams") or []
    sound = (f"sound {a[0]['codec']} {a[0]['channels']} channel(s) {a[0]['sample_rate']} Hz" if a else "no sound")
    if m.get("kind") == "Still" and v:
        print(f"picture, {v['width']}x{v['height']}")
    elif v:
        fr = v["frame_rate"]
        rate = "" if m.get("container") == "GIF" else f"{fmt(round(fr['num'] / fr['den'], 3))} fps, "  # GIF rates misread
        print(f"video, {length(secs(m['duration']))}, {v['width']}x{v['height']}, {rate}{sound}")
    else:
        print(f"sound only, {length(secs(m['duration']))}, {sound.removeprefix('sound ')}")


def length(s: float) -> str:
    """12.5 s, or 2599.38 s (43:19) when it's long."""
    return f"{fmt(round(s, 2))} s" + (f" ({int(s // 60)}:{int(s % 60):02d})" if s >= 60 else "")


def describe_project(eng) -> None:
    seq = eng.run("sequence.inspect", {})
    if not seq:
        print("project with no sequence")
        return
    st = seq["settings"]
    fr = st["frame_rate"]
    print(f"sequence {seq['name']!r}: {fmt(round(secs(seq['duration']), 2))} s, {st['width']}x{st['height']}, "
          f"{fmt(round(fr['num'] / fr['den'], 3))} fps")
    for tr in seq["video"] + seq["audio"]:
        for it in tr["items"]:
            print(f"  {tr['name']}: {it['name']}  {fmt(round(secs(it['start']), 2))}-"
                  f"{fmt(round(secs(it['end']), 2))} s" + (f" speed {fmt(it['speed'] * 100)}%" if it.get('speed', 1) != 1 else ""))


def open_for_frames(eng, p: Path) -> float:
    """Make p the active sequence; return its length in seconds (0 for a still)."""
    if is_project(p):
        eng.run("file.open", {"path": str(p)})
    else:
        eng.run("file.newProject", {"name": "look"})
        item = eng.run("file.import", {"paths": [str(p)]})["items"][0]
        kind = kinds(eng)[item][0]
        if kind == "sound":
            raise Failed("a sound file has no pictures")
        eng.run("file.newSequence", {"name": "look", "fromItem": item})
        if kind == "still":
            return 0.0
    seq = eng.run("sequence.inspect", {})
    if not seq or not seq["duration"]:
        raise Failed("nothing to show: the sequence is empty")
    return secs(seq["duration"])


def frame_time(t: str, length: float) -> float:
    try:
        s = float(t)
    except ValueError:
        raise Failed(f"{t!r} is not a time in seconds")
    if length and not 0 <= s < length:
        raise Failed(f"{fmt(s)} s is outside the video (0 to {fmt(round(length, 2))} s)")
    return s


def cmd_look(path: str, times: list[str]) -> None:
    eng = Headless()
    try:
        p = resolve(path, Path.cwd(), "look")
        length = open_for_frames(eng, p)
        for t in times:
            s = frame_time(t, length)
            w, h, px = decode_png(eng.render(s, 192))
            describe_frame(f"{fmt(s)} s", w, h, px)
    except Failed as e:
        fail(str(e))


def describe_frame(label: str, w: int, h: int, px: list) -> None:
    lum = [0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2] for p in px]
    bright = sum(lum) / len(lum) / 2.55
    mean = [sum(p[i] for p in px) / len(px) for i in range(3)]
    note = "  (black)" if bright < 3 else "  (white)" if bright > 97 else ""
    print(f"{label}: brightness {bright:.0f}%, average colour {hexcol(mean)}{note}")
    rows = []
    for gy in range(3):
        row = []
        for gx in range(3):
            cell = [px[y * w + x] for y in range(gy * h // 3, (gy + 1) * h // 3)
                    for x in range(gx * w // 3, (gx + 1) * w // 3)]
            row.append(hexcol([sum(c[i] for c in cell) / len(cell) for i in range(3)]))
        rows.append("  " + "  ".join(row))
    print("\n".join(rows))


def hexcol(c) -> str:
    return "#%02x%02x%02x" % tuple(int(round(v)) for v in c[:3])


def cmd_frame(path: str, t: str, out: str) -> None:
    dst = Path(out).expanduser().resolve()
    if dst.suffix.lower() != ".png":
        fail("OUT must end in .png")
    eng = Headless()
    try:
        p = resolve(path, Path.cwd(), "frame")
        if p == dst:
            fail("OUT is the same file as the input: pick a new name")
        s = frame_time(t, open_for_frames(eng, p))
        st = eng.run("sequence.inspect", {})["settings"]
        dst.write_bytes(eng.render(s, max(st["width"], st["height"])))
    except Failed as e:
        fail(str(e))
    print(f"saved {dst}")


def decode_png(data: bytes) -> tuple[int, int, list[tuple[int, int, int]]]:
    """Enough PNG for FilmCraft's frames: 8-bit grey/RGB/RGBA, not interlaced."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise Failed("the frame is not a PNG")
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
    if not w or depth != 8 or interlace or not chans:
        raise Failed("unexpected PNG format for a frame")
    raw, stride = zlib.decompress(idat), w * chans
    prev, out = bytearray(stride), []
    for y in range(h):
        f, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - chans] if i >= chans else 0
            b, c = prev[i], prev[i - chans] if i >= chans else 0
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
        for x in range(w):
            p = line[x * chans:(x + 1) * chans]
            out.append((p[0], p[0], p[0]) if chans < 3 else (p[0], p[1], p[2]))
    return w, h, out


# ---------- the plan ----------
#
# A plan is lines, one thing per line (JSON is accepted too, for programs):
#   size 1080x1920
#   clip ~/Videos/a.mkv from=10 to=15 fit=fill
#   clip ~/Pictures/b.jpg seconds=3
#   dissolve 0.5
#   music ~/Music/song.mp3 from=20 volume=-8
#   text Hello there at=0 for=3 where=bottom
#   step effects.apply {"clips": ["$clip1"], "effect": "Black & White"}
#   step clip.audioGain clips=["$audio1"] mode=set db=-3
# Settings are key=value at the end of a line; a value with spaces goes in "quotes".

SETTINGS = {
    "clip": {"from", "to", "seconds", "speed", "volume", "mute", "fit"},
    "music": {"from", "at", "volume", "fade"},
    "text": {"at", "for", "where", "size", "color"},
}
SINGLE = {"size", "fps", "dissolve", "fade"}
ALIASES = {"clips": "clip", "video": "clip", "picture": "clip", "image": "clip", "photo": "clip",
           "song": "music", "audio": "music", "sound": "music", "title": "text", "caption": "text",
           "steps": "step", "command": "step", "transition": "dissolve", "crossfade": "dissolve"}
WORDS = ["clip", "music", "text", "step", *sorted(SINGLE)]
KV = re.compile(r'\s([A-Za-z_]+)=("(?:[^"\\]|\\.)*"|\S+)\s*$')
OUT_KINDS = ".mp4 .gif .mp3 .wav .m4a .flac or .fcproj"


class Problems:
    """Everything wrong with a plan, gathered so one run reports it all."""

    def __init__(self) -> None:
        self.items: list[str] = []

    def add(self, where: str, msg: str) -> None:
        self.items.append(f"{where}: {msg}")

    def number(self, d: dict, key: str, where: str, default=None, low=None):
        v = d.get(key, default)
        if v is None:
            return None
        if isinstance(v, str) and re.fullmatch(r"\d+(:[0-5]?\d){1,2}(\.\d+)?", v):  # 20:00 or 1:02:03.5
            parts = v.split(":")
            v = sum(float(x) * 60 ** k for k, x in enumerate(reversed(parts)))
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            unit = " of seconds" if key in ("from", "to", "seconds", "at", "for", "fade", "dissolve") else ""
            self.add(where, f'{key} must be a number{unit}, not {json.dumps(v)}')
            return default
        if low is not None and v < low:
            self.add(where, f"{key} must be at least {fmt(low)}")
            return default
        return v

    def keys(self, d: dict, allowed: set, where: str) -> None:
        for k in sorted(set(d) - allowed):
            self.add(where, f'unknown setting "{k}"{did_you_mean(k, allowed)} '
                            f'(settings here: {", ".join(sorted(allowed)) or "none"})')


def did_you_mean(word: str, choices) -> str:
    near = difflib.get_close_matches(word, list(choices), n=1, cutoff=0.6)
    return f'; did you mean "{near[0]}"?' if near else ""


def value(v: str):
    """key=value values: JSON when it parses (3.5, true, "a b", [1]), else the text itself."""
    try:
        return json.loads(v)
    except json.JSONDecodeError:
        return v


def unquote(s: str) -> str:
    s = s.strip()
    return s[1:-1] if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'" else s


def parse_lines(text: str, chk: Problems) -> dict:
    plan: dict = {"clips": [], "music": [], "text": [], "steps": []}
    for n, raw in enumerate(text.splitlines(), 1):
        line = re.sub(r"^\s*(?:[-*]|\d+[.)])\s+", "", raw).strip()  # tolerate list bullets
        if not line or line.startswith("#"):
            continue
        where = f"line {n}"
        word, _, rest = line.partition(" ")
        word = ALIASES.get(word.lower(), word.lower())
        if word in ("export", "save", "output", "render"):
            chk.add(where, f'leave out "{word}": the name you give make (OUT.mp4, OUT.gif, ...) decides how it '
                           "is saved")
            continue
        if word not in WORDS:
            chk.add(where, f'"{word}" is not a plan word{did_you_mean(word, WORDS)} '
                           f'(plan words: {", ".join(WORDS)})')
            continue
        if word in SINGLE:
            if word in plan:
                chk.add(where, f"{word} is given twice")
            plan[word] = value(rest.strip()) if word != "size" else rest.strip()
            continue
        if word == "step":
            ident, _, params = rest.strip().partition(" ")
            params = params.strip()
            if params.startswith("{"):
                try:
                    p = json.loads(params)
                except json.JSONDecodeError as e:
                    chk.add(where, f"the step's {{...}} is not valid JSON ({e.msg} at column {e.colno}): rewrite it")
                    continue
            else:
                p, left = settings(" " + params)
                if left.strip():
                    chk.add(where, f'"{left.strip()}" is not key=value: write params as key=value or one {{...}}')
                    continue
            plan["steps"].append({"_where": where, "id": ident, "params": p})
            continue
        opts, head = settings(" " + rest)
        head = unquote(head)
        if not head:
            chk.add(where, f"{word} needs {'the words to show' if word == 'text' else 'a file'} after it")
            continue
        entry = {"_where": where, ("text" if word == "text" else "file"): head, **opts}
        plan["clips" if word == "clip" else word].append(entry)
    return plan


def settings(s: str) -> tuple[dict, str]:
    """Peel key=value settings off the end of a line; return them and what is left."""
    opts = {}
    while m := KV.search(s):
        opts.setdefault(m.group(1), value(m.group(2)))
        s = s[:m.start()]
    return opts, s


def read_plan(arg: str) -> tuple[dict, Path, Problems]:
    chk = Problems()
    p = Path(arg).expanduser()
    if arg.lstrip().startswith("{") or "\n" in arg or not os.path.isfile(p):
        text, base = arg, Path.cwd()
        if not arg.lstrip().startswith("{") and "\n" not in arg and arg.partition(" ")[0].lower() not in (
                *WORDS, *ALIASES):
            fail(f"can't read the plan: no such file: {p.resolve()}")
    else:
        try:
            text, base = p.read_text(), p.resolve().parent
        except (OSError, UnicodeDecodeError) as e:
            fail(f"can't read the plan: {e}")
    if text.lstrip().startswith("{"):
        try:
            plan = json.loads(text)
        except json.JSONDecodeError as e:
            fail(f"the plan is not valid JSON (line {e.lineno}, column {e.colno}: {e.msg}). Rewrite it; "
                 "a plan in lines (see help) has no brackets to get wrong. Never write code to repair a plan.")
        if not isinstance(plan, dict):
            fail('a JSON plan must be an object: {"clips": [...]}')
        for k in ("clips", "music", "text", "steps"):
            plan[k] = as_list(plan.get(k, []))
        for k in ("clips", "music", "text"):
            plan[k] = [dict(e, _where=f"{k}[{i}]") if isinstance(e, dict) else e
                       for i, e in enumerate(plan[k], 1)]
        plan["steps"] = [json_step(s, i, chk) for i, s in enumerate(plan["steps"], 1)]
        chk.keys(plan, {"clips", "size", "fps", "dissolve", "fade", "music", "text", "steps", "export"}, "plan")
    else:
        plan = parse_lines(text, chk)
    return plan, base, chk


def json_step(s, i: int, chk: Problems) -> dict:
    where = f"steps[{i}]"
    if isinstance(s, str):
        s = [s, {}]
    if not (isinstance(s, list) and 1 <= len(s) <= 2 and isinstance(s[0], str)
            and isinstance(s[1] if len(s) == 2 else {}, dict)):
        chk.add(where, f"is not [command, params]: {json.dumps(s)[:80]}")
        return {"_where": where, "id": None, "params": {}}
    return {"_where": where, "id": s[0], "params": s[1] if len(s) == 2 else {}}


def as_list(v) -> list:
    return v if isinstance(v, list) else [v]


def prepare(plan: dict, base: Path, chk: Problems) -> dict:
    """Check everything that needs no FilmCraft; return the plan with defaults filled in."""
    spec = {"clips": [], "music": [], "text": [], "steps": [e for e in plan["steps"] if e["id"]],
            "export": plan.get("export", {})}
    size = plan.get("size")
    spec["size"] = None
    if size is not None:
        try:
            w, h = size if isinstance(size, list) else [int(v) for v in str(size).lower().split("x")]
            spec["size"] = (int(w), int(h))
        except ValueError:
            chk.add("size", f'must look like 1280x720, not {json.dumps(size)}')
    spec["fps"] = chk.number(plan, "fps", "fps", None, 1)
    spec["dissolve"] = chk.number(plan, "dissolve", "dissolve", 0, 0)
    spec["fade"] = chk.number(plan, "fade", "fade", 0, 0)
    if not isinstance(spec["export"], dict):
        chk.add("export", 'must be an object, e.g. {"preset": "YouTube 1080p Full HD"}')
        spec["export"] = {}
    if not plan["clips"]:
        chk.add("plan", "has no clips: add a line like  clip ~/Videos/a.mp4 from=0 to=5")
    for kind, entries in (("clip", plan["clips"]), ("music", plan["music"])):
        for e in entries:
            if not isinstance(e, dict):
                chk.add(kind, f"must be an object {{...}}, not {json.dumps(e)[:60]}")
                continue
            where = e["_where"]
            chk.keys({k: v for k, v in e.items() if k not in ("_where", "file")}, SETTINGS[kind], where)
            if not isinstance(e.get("file"), str):
                chk.add(where, 'needs a "file"')
                continue
            try:
                path = resolve(e["file"], base, where)
            except Failed as err:
                chk.items.append(str(err))
                continue
            if is_project(path):
                chk.add(where, "a .fcproj can't be a clip: export it to .mp4 first")
                continue
            n = chk.number
            if kind == "clip":
                fit = e.get("fit", "fit")
                if fit not in ("fit", "fill", "none"):
                    chk.add(where, 'fit must be fit (whole picture shows), fill (no black bars) or none')
                if not isinstance(e.get("mute", False), bool):
                    chk.add(where, "mute must be true or false")
                spec["clips"].append({"where": where, "path": path, "from": n(e, "from", where, None, 0),
                                      "to": n(e, "to", where, None, 0), "seconds": n(e, "seconds", where, None, 0.04),
                                      "speed": n(e, "speed", where, 100, 1), "volume": n(e, "volume", where),
                                      "mute": e.get("mute") is True, "fit": fit})
            else:
                spec["music"].append({"where": where, "path": path, "from": n(e, "from", where, 0, 0),
                                      "at": n(e, "at", where, 0, 0), "volume": n(e, "volume", where),
                                      "fade": n(e, "fade", where, 1, 0)})
    for e in plan["text"]:
        if not isinstance(e, dict):
            chk.add("text", f"must be an object {{...}}, not {json.dumps(e)[:60]}")
            continue
        where = e["_where"]
        chk.keys({k: v for k, v in e.items() if k not in ("_where", "text")}, SETTINGS["text"], where)
        if not isinstance(e.get("text"), str) or not e["text"].strip():
            chk.add(where, "needs the words to show")
            continue
        pos = e.get("where", "bottom")
        if pos not in ("top", "middle", "bottom"):
            chk.add(where, "where must be top, middle or bottom")
        color = e.get("color", "#ffffff")
        if not (isinstance(color, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", color)):
            chk.add(where, f'color must look like #ffcc00, not {json.dumps(color)}')
        spec["text"].append({"where": where, "text": e["text"], "at": chk.number(e, "at", where, 0, 0),
                             "for": chk.number(e, "for", where, 3, 0.04), "pos": pos,
                             "size": chk.number(e, "size", where, None, 4), "color": color})
    return spec


def check_media(eng, spec: dict, chk: Problems) -> dict:
    """Import the files and check the plan against them (lengths, kinds) and the command list."""
    files: dict[Path, int] = {}
    for e in spec["clips"] + spec["music"]:
        files.setdefault(e["path"], 0)
    eng.run("file.newProject", {"name": "filmcraft-lite"})
    if files:
        res = eng.run("file.import", {"paths": [str(p) for p in files]})
        for err in res.get("errors") or []:
            chk.add("import", str(err))
        for p, item in zip(files, res.get("items") or []):
            files[p] = item
    info = kinds(eng)
    total = 0.0
    for c in spec["clips"]:
        item = files.get(c["path"])
        if item not in info:
            continue
        c["item"], (c["kind"], length) = item, info[item]
        where, name = c["where"], c["path"].name
        if c["kind"] == "sound":
            chk.add(where, f"{name} is sound only: use it as music")
            continue
        if c["kind"] == "still":
            if c["from"] is not None or c["to"] is not None:
                chk.add(where, "a picture has no from/to: give seconds=N (how long it shows)")
            if c["speed"] != 100:
                chk.add(where, "a picture has no speed: change seconds")
            c["start"], c["dur"] = 0.0, c["seconds"] or 3
        else:
            start = c["from"] or 0
            end = c["to"] if c["to"] is not None else (start + c["seconds"] if c["seconds"] else length)
            if end > length + 0.01:
                chk.add(where, f'{"to" if c["to"] is not None else "from + seconds"} {fmt(end)} is past the end of '
                               f"{name} ({fmt(round(length, 2))} s)")
            elif end <= start:
                chk.add(where, "to must be bigger than from")
            c["start"], c["dur"] = start, max(0.04, min(end, length) - start)
        total += c["dur"] * 100 / c["speed"]
    for m in spec["music"]:
        item = files.get(m["path"])
        if item not in info:
            continue
        m["item"], length = item, info[item][1]
        if m["from"] >= length:
            chk.add(m["where"], f'from {fmt(m["from"])} is past the end of {m["path"].name} '
                                f"({fmt(round(length, 2))} s)")
        if total and m["at"] >= total:
            chk.add(m["where"], f'at {fmt(m["at"])} is past the end of the video (about {fmt(round(total, 1))} s)')
    for x in spec["text"]:
        if total and x["at"] >= total:
            chk.add(x["where"], f'at {fmt(x["at"])} is past the end of the video (about {fmt(round(total, 1))} s)')
    if spec["steps"]:
        check_steps(spec, chk)
    return files


def check_steps(spec: dict, chk: Problems) -> None:
    cmds = {c["id"]: c for c in json.loads(cli("commands", "--json"))}
    names = ({f"$clip{i}" for i in range(1, len(spec["clips"]) + 1)}
             | {f"$audio{i}" for i, c in enumerate(spec["clips"], 1) if c.get("kind") == "video" and not c["mute"]}
             | {f"$music{i}" for i in range(1, len(spec["music"]) + 1)}
             | {f"$text{i}" for i in range(1, len(spec["text"]) + 1)})
    for s in spec["steps"]:
        where, ident = s["_where"], s["id"]
        if ident not in cmds:
            hint = did_you_mean(ident, cmds)
            if any(w in ident.lower() for w in ("export", "save", "render")):
                hint = "; the name you give make (OUT.mp4, ...) decides how it is saved: leave this step out"
            chk.add(where, f'no command "{ident}"{hint or "; look it up with: fc.py find WORD"}')
            continue
        allowed = set(re.findall(r'"([A-Za-z_]\w*)"\s*:', cmds[ident].get("params") or ""))
        if allowed and isinstance(s["params"], dict):
            for k in sorted(set(s["params"]) - allowed):
                chk.add(where, f'{ident} has no parameter "{k}"{did_you_mean(k, allowed)} '
                               f"(see: fc.py params {ident})")
        for ref in sorted(set(re.findall(r"\$[a-z]+\d+", json.dumps(s["params"])))):
            if ref not in names:
                chk.add(where, f"{ref} is not a name here; there are {', '.join(sorted(names)) or 'none'}")


def report(chk: Problems, then: str) -> None:
    if chk.items:
        print(f"FAILED: {len(chk.items)} problem(s) in the plan:")
        line = lambda p: int(m.group(1)) if (m := re.match(r"line (\d+):", p)) else 0  # noqa: E731
        for p in sorted(chk.items, key=line):
            print("  " + p)
        print(f"nothing was {then}; fix these in the plan file and run again. Never write code to repair a plan.")
        sys.exit(1)


def say(msg: str) -> None:
    print("ok  " + msg)


def build(eng, spec: dict) -> None:
    """Build a checked plan as the active sequence."""
    w, h = spec["size"] or (None, None)
    fps = spec["fps"]
    first = next((c for c in spec["clips"] if c["kind"] == "video"), None)
    if first and (w is None or fps is None):
        props = eng.run("file.mediaPropertiesFile", {"path": str(first["path"])}).get("video") or {}
        w, h = (w, h) if w else (props.get("width"), props.get("height"))
        rate = props.get("frameRate") or 0
        fps = fps or (rate if 10 <= rate <= 120 else None)  # a GIF can claim 1 fps
    w, h, fps = w or 1920, h or 1080, fps or 30
    eng.run("file.newSequence", {"name": "Main", "width": w, "height": h, "fps": fps})
    say(f"sequence {w}x{h}, {fmt(fps)} fps")

    ids: dict[str, int] = {}
    t, placed = 0.0, []
    for i, c in enumerate(spec["clips"], 1):
        where, still = c["where"], c["kind"] == "still"
        params = {"item": c["item"], "track": "V1", "seconds": round(t, 6), "duration": {"seconds": c["dur"]},
                  "audio": not c["mute"]}
        if not still:
            params["sourceIn"] = {"seconds": c["start"]}
        try:
            got = eng.run("timeline.place", params)["clips"]
            vid, aud = got[0], got[1] if len(got) > 1 else None
            ids[f"$clip{i}"] = vid
            if aud:
                ids[f"$audio{i}"] = aud
            if c["fit"] != "none":
                eng.run("clip.fitToFrame" if c["fit"] == "fit" else "clip.fillFrame", {"clips": [vid]})
            if c["speed"] != 100:
                eng.run("clip.speedDuration", {"clips": [vid], "speed": c["speed"], "ripple": True})
            if aud and c["volume"] is not None:
                eng.run("clip.audioGain", {"clips": [aud], "mode": "set", "db": c["volume"]})
            end_t = clip_end(eng, vid)
        except Failed as e:
            raise Failed(f"{where}: {e}")
        say(f"{where} {c['path'].name}"
            + ("" if still else f" {fmt(round(c['start'], 3))}-{fmt(round(c['start'] + c['dur'], 3))} s")
            + f" -> {fmt(round(t, 3))}-{fmt(round(end_t, 3))} s" + (" (no sound)" if c["mute"] else ""))
        placed.append((vid, aud))
        t = end_t
    total = t

    if spec["dissolve"] and len(placed) > 1:
        frames = max(1, round(spec["dissolve"] * fps))
        for i, (vid, _) in enumerate(placed[:-1], 1):
            try:
                eng.run("sequence.applyVideoTransition", {"clip": vid, "effect": "Cross Dissolve",
                                                          "frames": frames, "edge": "out", "align": "center"})
            except Failed as e:
                raise Failed(f"dissolve after {spec['clips'][i - 1]['where']}: {e}")
        say(f"dissolve {fmt(spec['dissolve'])} s between clips")
    if spec["fade"]:
        frames = max(1, round(spec["fade"] * fps))
        for (vid, aud), edge in ((placed[0], "in"), (placed[-1], "out")):
            eng.run("sequence.applyVideoTransition", {"clip": vid, "effect": "Dip to Black", "frames": frames,
                                                      "edge": edge})
            if aud:
                eng.run("sequence.applyAudioTransition", {"clip": aud, "effect": "Constant Power",
                                                          "frames": frames, "edge": edge})
        say(f"fade from black and to black, {fmt(spec['fade'])} s")

    for i, m in enumerate(spec["music"], 1):
        dur = min(secs_of(eng, m["item"]) - m["from"], total - m["at"])
        try:
            got = eng.run("timeline.place", {"item": m["item"], "track": f"A{i + 1}", "seconds": m["at"],
                                             "sourceIn": {"seconds": m["from"]}, "duration": {"seconds": dur},
                                             "video": False})["clips"]
            ids[f"$music{i}"] = got[0]
            if m["volume"] is not None:
                eng.run("clip.audioGain", {"clips": got, "mode": "set", "db": m["volume"]})
            if m["fade"]:
                eng.run("sequence.applyAudioTransition", {"clip": got[0], "effect": "Constant Power",
                                                          "frames": max(1, round(m["fade"] * fps)), "edge": "out"})
        except Failed as e:
            raise Failed(f"{m['where']}: {e}")
        say(f"{m['where']} {m['path'].name} {fmt(round(m['from'], 3))}-{fmt(round(m['from'] + dur, 3))} s -> "
            f"{fmt(round(m['at'], 3))}-{fmt(round(m['at'] + dur, 3))} s")

    for i, x in enumerate(spec["text"], 1):
        dur = min(x["for"], total - x["at"])
        asked = size = x["size"] or round(min(w, h) / 12)
        try:
            got = eng.run("graphics.newText", {"text": x["text"], "size": size, "seconds": dur,
                                               "time": round(x["at"] * TICKS)})
            # Text doesn't wrap: measure it and shrink it until it fits inside the frame.
            for _ in range(4):
                ys = {"top": h * 0.08 + size, "middle": h / 2 + size * 0.35, "bottom": h * 0.92}
                eng.run("graphics.set", {"clip": got["clip"], "layer": 0, "props": {
                    "size": size, "align": "center", "position": [w / 2, ys[x["pos"]]],
                    "fill_color": x["color"], "font_style": "Bold", "stroke": True,
                    "stroke_width": max(2, round(size / 14)), "stroke_color": "#000000"}})
                width = text_width(eng, got["clip"])
                if width <= w * 0.92 or size <= 8:
                    break
                size = max(8, int(size * w * 0.9 / width))
        except Failed as e:
            raise Failed(f"{x['where']}: {e}")
        ids[f"$text{i}"] = got["clip"]
        say(f"{x['where']} {x['text'][:40]!r} {fmt(round(x['at'], 3))}-{fmt(round(x['at'] + dur, 3))} s, {x['pos']}"
            + (f" (size {fmt(asked)} was wider than the picture: made it {size})" if size != asked else ""))

    for s in spec["steps"]:
        try:
            r = eng.run(s["id"], fill(s["params"], ids))
        except Failed as e:
            raise Failed(f"{s['_where']} {s['id']}: {e}")
        res = json.dumps(r)
        say(f"{s['_where']} {s['id']}" + ("" if res == "null" else f" {res[:150]}"))


def text_width(eng, clip: int) -> float:
    """Width in pixels of a text clip's first layer (0 when FilmCraft doesn't say)."""
    layers = (eng.run("graphics.list", {"clip": clip}) or {}).get("layers") or [{}]
    b = layers[0].get("localBounds")
    return (b[2] - b[0]) * layers[0].get("scale", 100) / 100 if b else 0.0


def secs_of(eng, item: int) -> float:
    return kinds(eng)[item][1]


def fill(v, ids: dict):
    """Swap "$clip1" and friends for the ids they stand for (checked before the build)."""
    if isinstance(v, str) and v in ids:
        return ids[v]
    if isinstance(v, list):
        return [fill(x, ids) for x in v]
    if isinstance(v, dict):
        return {k: fill(x, ids) for k, x in v.items()}
    return v


def clip_end(eng, clip: int) -> float:
    seq = eng.run("sequence.inspect", {})
    for tr in seq["video"] + seq["audio"]:
        for it in tr["items"]:
            if it["clip"] == clip:
                return secs(it["end"])
    raise Failed(f"clip {clip} is not in the sequence")


def save_out(eng, dst: Path, extra: dict) -> None:
    ext = dst.suffix.lower()
    if ext == ".fcproj":
        eng.run("file.saveAs", {"path": str(dst)})
        print(f"saved {dst}")
        return
    params = {"path": str(dst), "wait": True}
    if ext == ".gif":
        st = eng.run("sequence.inspect", {})["settings"]
        fr = st["frame_rate"]
        params.update(format="gif", scale=min(1.0, 480 / max(st["width"], st["height"])),  # GIFs get big fast
                      fps=min(15.0, fr["num"] / fr["den"]))
    else:
        params["preset"] = PRESETS[ext]
    params.update(extra)
    tmp = dst.with_name(f".{dst.stem}.part{dst.suffix}")
    params["path"] = str(tmp)
    started = time.time()
    try:
        r = eng.run("file.exportMedia", params)
    except Failed:
        tmp.unlink(missing_ok=True)
        raise
    for w in r.get("warnings") or []:
        print(f"warning: {w}")
    if r.get("offlineMedia"):
        tmp.unlink(missing_ok=True)
        raise Failed(f"export drew missing media: {r['offlineMedia']}")
    res = r.get("result") or {}
    wrote = Path(res.get("path") or tmp)
    if not wrote.exists():
        raise Failed("the export reported success but wrote no file")
    if wrote != tmp:
        wrote.unlink()
        raise Failed(f"FilmCraft renamed the file to {wrote.name}; use an extension it keeps, like .mp4")
    tmp.replace(dst)
    print(f"saved {dst} ({res.get('frames', '?')} frames, {res.get('bytes', dst.stat().st_size) // 1024} KB, "
          f"{time.time() - started:.0f} s to export)")


def out_path(out: str, inputs: list[Path]) -> Path:
    dst = Path(out).expanduser().resolve()
    if dst in inputs:
        fail("OUT is one of the input files: pick a new name, inputs are never overwritten")
    if not dst.parent.is_dir():
        fail(f"no such folder: {dst.parent}")
    if not any(r in dst.parents for r in ROOTS):
        fail(f"{dst.parent} is outside your home folder and /tmp, where FilmCraft can't write")
    return dst


def video_out(out: str, inputs: list[Path]) -> Path:
    dst = out_path(out, inputs)
    ext = dst.suffix.lower()
    if ext not in PRESETS and ext not in (".gif", ".fcproj"):
        fail(f"can't save {ext or 'a file without an extension'}: use {OUT_KINDS} "
             "(FilmCraft writes H.264 video as .mp4 only)")
    return dst


def cmd_make(plan_arg: str, out: str) -> None:
    plan, base, chk = read_plan(plan_arg)
    spec = prepare(plan, base, chk)
    dst = video_out(out, [e["path"] for e in spec["clips"] + spec["music"]])
    eng = Headless()
    check_media(eng, spec, chk)
    report(chk, "saved")
    try:
        build(eng, spec)
        save_out(eng, dst, spec["export"])
    except Failed as e:
        print(f"FAILED: {e}")
        print("nothing was saved; fix the plan and run make again")
        sys.exit(1)


def cmd_export(src: str, out: str) -> None:
    try:
        p = resolve(src, Path.cwd(), "export")
    except Failed as e:
        fail(str(e))
    if not is_project(p):
        fail('export takes a .fcproj project; to cut a video use make with a plan')
    dst = out_path(out, [p])
    eng = Headless()
    try:
        eng.run("file.open", {"path": str(p)})
        save_out(eng, dst, {})
    except Failed as e:
        fail(str(e))


# ---------- looking things up ----------

def cmd_find(word: str) -> None:
    cmds = json.loads(cli("commands", "--json"))
    w = word.lower()
    hits = [c for c in cmds if w in c["id"].lower() or w in (c.get("label") or "").lower()]
    if not hits:
        fail(f"no command matches {word!r}; try a shorter word")
    for c in hits[:40]:
        print(f"{c['id']}  ({(c.get('label') or '').rstrip('…')})")
    if len(hits) > 40:
        print(f"... and {len(hits) - 40} more: use a longer word")


def cmd_params(ident: str) -> None:
    for c in json.loads(cli("commands", "--json")):
        if c["id"] == ident:
            print(c["params"])
            return
    fail(f"no command {ident!r}; use: fc.py find WORD")


def cmd_effects(word: str) -> None:
    effects = json.loads(cli("--compact", "exec", "effects.list"))
    w = word.lower()
    hits = [e for e in effects if w in e["name"].lower() or w in e["id"] or w in e.get("path", "").lower()]
    if not hits:
        fail(f"no effect matches {word!r}; try a shorter word")
    names = {"Video": "video effect", "Audio": "audio effect", "VideoTransition": "video transition",
             "AudioTransition": "audio transition"}
    for e in hits[:40]:
        print(f"{e['name']}  ({names.get(e['kind'], e['kind'])}; params: {', '.join(e.get('params', [])) or '-'})")
    if len(hits) > 40:
        print(f"... and {len(hits) - 40} more: use a longer word")


# ---------- the open app ----------

def port_open(port: int) -> bool:
    try:
        socket.create_connection(("127.0.0.1", port), timeout=1).close()
        return True
    except OSError:
        return False


def cmd_start(port: int) -> None:
    try:
        running = json.loads(STATE.read_text())["port"]
    except (OSError, ValueError, KeyError):
        running = None
    if running and port_open(running):
        print(f"already running on port {running}")
        return
    if port_open(port):
        fail(f"port {port} is busy: pick another with --port N")
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    old = os.umask(0o077)
    TOKEN.write_text(secrets.token_hex(32))
    os.umask(old)
    # The token goes through the environment, never the command line.
    env = dict(os.environ, FILMCRAFT_CONTROL_TOKEN=TOKEN.read_text())
    log = open(STATE_DIR / "app.log", "w")
    subprocess.Popen(["flatpak", "run", *SANDBOX, APP, "--control", str(port), "--empty", "--no-recover"],
                     env=env, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    for _ in range(60):
        if port_open(port):
            STATE.write_text(json.dumps({"port": port}))
            print(f"FilmCraft is running, remote control on port {port}")
            return
        time.sleep(0.5)
    fail(f"FilmCraft did not start in 30 s; see {STATE_DIR / 'app.log'}")


def cmd_show(plan_arg: str) -> None:
    plan, base, chk = read_plan(plan_arg)
    spec = prepare(plan, base, chk)
    if spec["export"]:
        print('note: "export" is ignored here; save with: fc.py save OUT.fcproj')
    eng = Live()
    check_media(eng, spec, chk)
    report(chk, "built")
    try:
        build(eng, spec)
    except Failed as e:
        print(f"FAILED: {e}")
        print("the steps before it stay in the app; fix the plan and run show again (it starts a new project)")
        sys.exit(1)
    print("built in the open app")


def cmd_do(ident: str, raw: str | None) -> None:
    try:
        params = json.loads(raw) if raw else {}
    except json.JSONDecodeError as e:
        fail(f"params are not JSON: {e}")
    try:
        r = Live().run(ident, params)
    except Failed as e:
        print(f"ERR {ident}: {e}")
        sys.exit(1)
    res = json.dumps(r)
    print(f"ok  {ident}" + ("" if res == "null" else f" {res[:300]}"))


def cmd_shot(out: str) -> None:
    dst = out_path(out, [])
    try:
        Live().run("ui.screenshot", {"path": str(dst)})
    except Failed as e:
        fail(str(e))
    print(f"saved {dst}")


def cmd_save(out: str) -> None:
    dst = out_path(out, [])
    if dst.suffix.lower() != ".fcproj":
        fail("save writes a .fcproj project; for a video run: fc.py save X.fcproj, then fc.py export X.fcproj OUT.mp4")
    try:
        Live().run("file.saveAs", {"path": str(dst)})
    except Failed as e:
        fail(str(e))
    print(f"saved {dst}")


def cmd_quit() -> None:
    try:
        Live().run("app.quit", {})
    except (SystemExit, Failed, OSError):
        pass
    STATE.unlink(missing_ok=True)
    print("FilmCraft closed")


def main(argv: list[str]) -> None:
    if not argv or argv[0] in ("help", "-h", "--help"):
        print(HELP)
        return
    cmd, rest = argv[0], argv[1:]
    need = {"info": 1, "frame": 3, "make": 2, "export": 2, "find": 1, "params": 1, "effects": 1, "show": 1,
            "shot": 1, "save": 1, "quit": 0}
    if cmd in need and len(rest) != need[cmd]:
        fail(f"{cmd} takes {need[cmd]} argument(s); see fc.py help")
    if cmd == "info":
        cmd_info(rest[0])
    elif cmd == "look":
        if len(rest) < 2:
            fail("look takes FILE and at least one time in seconds")
        cmd_look(rest[0], rest[1:])
    elif cmd == "frame":
        cmd_frame(*rest)
    elif cmd == "make":
        cmd_make(*rest)
    elif cmd == "export":
        cmd_export(*rest)
    elif cmd == "find":
        cmd_find(rest[0])
    elif cmd == "params":
        cmd_params(rest[0])
    elif cmd == "effects":
        cmd_effects(rest[0])
    elif cmd == "start":
        port = DEFAULT_PORT
        if rest[:1] == ["--port"] and len(rest) == 2 and rest[1].isdigit():
            port = int(rest[1])
        elif rest:
            fail("start takes only --port N")
        cmd_start(port)
    elif cmd == "show":
        cmd_show(rest[0])
    elif cmd == "do":
        if not 1 <= len(rest) <= 2:
            fail("do takes a command id and optional JSON params")
        cmd_do(rest[0], rest[1] if len(rest) == 2 else None)
    elif cmd == "shot":
        cmd_shot(rest[0])
    elif cmd == "save":
        cmd_save(rest[0])
    elif cmd == "quit":
        cmd_quit()
    else:
        fail(f"unknown command {cmd!r}; see fc.py help")


if __name__ == "__main__":
    main(sys.argv[1:])
