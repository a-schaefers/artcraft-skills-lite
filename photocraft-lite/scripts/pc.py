#!/usr/bin/env python3
"""pc.py: drive PhotoCraft (the ArtCraft Flatpak) with short commands.

Built for small models: every subcommand prints a few plain lines, exits 0 on
success and 1 on failure, and never needs anything but Python 3.11+ and the
Flatpak `ai.storyteller.photocraft`. Run `pc.py help` for the list.
"""
from __future__ import annotations

import difflib
import json
import re
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from collections import deque
from pathlib import Path

APP = "ai.storyteller.photocraft"
HOME = Path.home()
# PHOTOCRAFT_LITE_STATE: another state folder, so a test runs its own app and never drives or
# quits the user's open one (filmcraft-lite's FILMCRAFT_LITE_STATE, 2026-12-02)
STATE_DIR = Path(os.environ.get("PHOTOCRAFT_LITE_STATE") or HOME / ".cache" / "photocraft-lite")
STATE = STATE_DIR / "state.json"
TOKEN = STATE_DIR / "control.token"
DEFAULT_PORT = 7878
# The sandbox sees only these, so files outside them can't be opened or saved.
SANDBOX = ["--filesystem=home", "--filesystem=/tmp"]

HELP = """pc.py: PhotoCraft from the command line (Flatpak).

Look things up
  find WORD               commands whose id or label contains WORD, one line each
  params ID               the full parameters of one command

Look at a picture (PNG, JPG, PSD, .pcraft, ...)
  stats FILE              size, transparency, average colour, a 3x3 colour grid
  probe FILE X,Y [X,Y..]  the RGBA colour at each point
  seeds FILE              points inside the flat background, for select.magicWand

Edit without a window (preferred)
  run IN OUT STEPS        open IN, run the steps, save OUT (never overwrites IN)
  check STEPS [IN]        check the steps without running them (IN: size words from it)
  batch STEPS OUTDIR FILE...  the same steps on many pictures (--as jpg: the format)
  export IN OUT           save a flat copy (.pcraft to .png, .jpg, ...)

Edit in the open app (when the user wants to watch)
  start                   launch PhotoCraft with remote control on
  open FILE               open a picture in it
  do STEPS                run steps on the open picture
  do ID [key=value ...]   run one command on the open picture
  layers                  the open picture's layers, top first
  shot OUT.png            screenshot of the window
  save OUT                save the open picture (.pcraft keeps layers; .png is flat)
  quit                    close PhotoCraft (unsaved work is lost)

STEPS is a text file (or -, for stdin): one command per line, its params after it as
key=value, or as one {...}. Blank lines and lines starting with # are skipped:
  layer.selectTop
  select.magicWand x=338 y=104 tolerance=18 mode=replace
  layer.renameLayer name=Subject
  layer.new.layer name=Clouds mode="Soft Light" opacity=0.7
  image.imageSize {"width": 800, "height": 600}
Words do whole jobs, sized from the picture as it is at that line (the arithmetic is done):
  fit 1080x1080 [mode=cover|contain] [color=#000000]   cover crops, contain pads
  look warm|cool|bw|noir|sepia|vintage|fade|vivid|teal-orange [strength=0..1]
  caption TEXT [where=bottom|top|middle] [color=#ffffff] [outline=#000000|none]
  place FILE [where=topRight|bottomLeft|center|...] [width=W] [opacity=0..1]
  vignette [strength=0.5]        redact X Y W H [style=pixelate|blur]
  border [size=PX] [color=#ffffff] (flattens: put it last)   enhance [denoise=true]
A value is JSON when it reads as JSON (3, 0.7, true, [[1,2]], "two words"), else the
text itself, so quote a value with spaces. Every command and param is checked before
anything runs. OUT's extension decides how it is saved: .pcraft keeps the layers;
.png, .jpg, .webp ... are flat. There is no export or save step.
"""


def fail(msg: str) -> None:
    print(f"error: {msg}")
    sys.exit(1)


# ---------- the CLI inside the Flatpak ----------

def cli(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    cmd = ["flatpak", "run", "--die-with-parent", *SANDBOX, f"--command=photocraft-cli", APP, *args]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    except FileNotFoundError:
        fail("flatpak is not installed")
    if proc.returncode != 0 and f"{APP}" in proc.stderr and "not installed" in proc.stderr:
        fail(f"PhotoCraft is not installed: run install.sh, or "
             f"flatpak install --user artcraft-oci {APP}")
    if check and proc.returncode != 0:
        err = (proc.stderr or proc.stdout).strip().splitlines()
        msg = err[-1] if err else f"photocraft-cli exited {proc.returncode}"
        fail(msg.removeprefix("error: "))
    return proc


_COMMANDS: list | None = None


def commands() -> list:
    global _COMMANDS
    if _COMMANDS is None:
        _COMMANDS = json.loads(cli("commands", "--json").stdout)
    return _COMMANDS


def cmd_find(word: str) -> None:
    w = word.lower()
    hits = [c for c in commands() if w in c["id"].lower() or w in (c.get("label") or "").lower()]
    if not hits:
        fail(f"no command matches {word!r}; try a shorter word")
    for c in hits[:40]:
        print(f"{c['id']}  ({c.get('label', '').rstrip('…')})")
    if len(hits) > 40:
        print(f"... and {len(hits) - 40} more: use a longer word")


def cmd_params(ident: str) -> None:
    for c in commands():
        if c["id"] == ident:
            print(c["params"])
            return
    fail(f"no command {ident!r}; use: pc.py find WORD")


# ---------- reading pixels (flattened through the CLI, parsed here) ----------

def load_image(path: str) -> tuple[int, int, list[tuple[int, int, int, int]]]:
    src = Path(path).expanduser().resolve()
    if not src.exists():
        fail(f"no such file: {src}")
    with tempfile.TemporaryDirectory(prefix="pc-", dir="/tmp") as tmp:
        out = Path(tmp) / "flat.pam"
        cli("convert", str(src), str(out))
        data = out.read_bytes()
    return parse_netpbm(data)


def parse_netpbm(data: bytes) -> tuple[int, int, list[tuple[int, int, int, int]]]:
    if data[:2] == b"P7":
        end = data.index(b"ENDHDR\n") + 7
        head = dict(line.split(" ", 1) for line in data[3:end - 7].decode().split("\n") if " " in line)
        w, h, depth = int(head["WIDTH"]), int(head["HEIGHT"]), int(head["DEPTH"])
        maxval = int(head.get("MAXVAL", "255"))
    elif data[:2] in (b"P6", b"P5"):
        fields, i = [], 2
        while len(fields) < 3:
            while data[i:i + 1].isspace():
                i += 1
            if data[i:i + 1] == b"#":
                i = data.index(b"\n", i)
                continue
            j = i
            while not data[j:j + 1].isspace():
                j += 1
            fields.append(int(data[i:j]))
            i = j
        end = i + 1
        w, h, maxval = fields
        depth = 3 if data[:2] == b"P6" else 1
    else:
        fail("unexpected image data from photocraft-cli")
    if maxval != 255:
        size = 2
        raw = data[end:]
        vals = [int.from_bytes(raw[k:k + 2], "big") * 255 // maxval for k in range(0, len(raw), 2)]
    else:
        size = 1
        vals = data[end:]
    px = []
    for k in range(w * h):
        p = vals[k * depth:(k + 1) * depth]
        if depth == 1:
            px.append((p[0], p[0], p[0], 255))
        elif depth == 2:
            px.append((p[0], p[0], p[0], p[1]))
        elif depth == 3:
            px.append((p[0], p[1], p[2], 255))
        else:
            px.append((p[0], p[1], p[2], p[3]))
    del size
    return w, h, px


def hexcol(c) -> str:
    return "#%02x%02x%02x" % tuple(int(v) for v in c[:3])


def cmd_stats(path: str) -> None:
    w, h, px = load_image(path)
    clear = sum(1 for p in px if p[3] < 128)
    opaque = [p for p in px if p[3] >= 128] or px
    mean = [sum(p[i] for p in opaque) / len(opaque) for i in range(3)]
    print(f"size {w}x{h}, transparent {100 * clear / len(px):.1f}%, average colour {hexcol(mean)}")
    print("3x3 grid (top row first), average colour of each cell, '-' when mostly transparent:")
    for gy in range(3):
        row = []
        for gx in range(3):
            cell = [px[y * w + x] for y in range(gy * h // 3, (gy + 1) * h // 3)
                    for x in range(gx * w // 3, (gx + 1) * w // 3)]
            vis = [p for p in cell if p[3] >= 128]
            row.append(hexcol([sum(p[i] for p in vis) / len(vis) for i in range(3)])
                       if len(vis) * 2 >= len(cell) else "   -   ")
        print("  " + "  ".join(row))


def cmd_probe(path: str, points: list[str]) -> None:
    w, h, px = load_image(path)
    for pt in points:
        try:
            x, y = (int(v) for v in pt.split(","))
        except ValueError:
            fail(f"point {pt!r} is not X,Y")
        if not (0 <= x < w and 0 <= y < h):
            print(f"{x},{y}: outside the {w}x{h} picture")
            continue
        r, g, b, a = px[y * w + x]
        print(f"{x},{y}: {hexcol((r, g, b))} alpha {a}")


def cmd_seeds(path: str) -> None:
    """Points inside the flat background: the corner colour, and every patch of it
    big enough to matter, enclosed pockets included. One magicWand per point."""
    w, h, px = load_image(path)
    corners = [px[0], px[w - 1], px[(h - 1) * w], px[h * w - 1]]
    bg = max(corners, key=lambda c: sum(1 for d in corners if max(abs(c[i] - d[i]) for i in range(3)) <= 14))
    near = [max(abs(p[i] - bg[i]) for i in range(3)) <= 14 and p[3] >= 128 for p in px]
    label = [0] * (w * h)
    regions = []
    for start in range(w * h):
        if not near[start] or label[start]:
            continue
        n = len(regions) + 1
        label[start] = n
        todo, members = [start], []
        while todo:
            k = todo.pop()
            members.append(k)
            x, y = k % w, k // w
            for nk in ((k - 1) if x else -1, (k + 1) if x < w - 1 else -1, k - w, k + w):
                if 0 <= nk < w * h and near[nk] and not label[nk]:
                    label[nk] = n
                    todo.append(nk)
        regions.append(members)
    keep = [i + 1 for i, m in enumerate(regions) if len(m) >= max(50, w * h // 1000)]
    if not keep:
        fail(f"no flat background found (corner colour {hexcol(bg)}); cut out by hand with select.lasso")
    # The deepest point of each patch: farthest from anything that isn't background.
    dist = [-1] * (w * h)
    q = deque()
    for k in range(w * h):
        if not near[k]:
            dist[k] = 0
            q.append(k)
    for x in range(w):
        for k in (x, (h - 1) * w + x):
            if dist[k] < 0:
                dist[k] = 1
                q.append(k)
    for y in range(h):
        for k in (y * w, y * w + w - 1):
            if dist[k] < 0:
                dist[k] = 1
                q.append(k)
    while q:
        k = q.popleft()
        x = k % w
        for nk in ((k - 1) if x else -1, (k + 1) if x < w - 1 else -1, k - w, k + w):
            if 0 <= nk < w * h and dist[nk] < 0:
                dist[nk] = dist[k] + 1
                q.append(nk)
    best: dict[int, int] = {}
    for k in range(w * h):
        n = label[k]
        if n in keep and (n not in best or dist[k] > dist[best[n]]):
            best[n] = k
    total = sum(len(regions[n - 1]) for n in keep)
    print(f"background colour {hexcol(bg)}, {len(keep)} patch(es), {100 * total / (w * h):.1f}% of the picture")
    print("seed points (x,y), largest patch first:")
    for n in sorted(keep, key=lambda n: -len(regions[n - 1])):
        k = best[n]
        print(f"  {k % w},{k // w}")


# ---------- headless editing ----------

KV = re.compile(r'\s([A-Za-z_]+)=("(?:[^"\\]|\\.)*"|\S+)\s*$')
SAVE_WORDS = ("export", "save", "render", "output")
SAVE_HINT = "OUT's extension decides how it is saved (.pcraft keeps layers, .png is flat): leave this step out"
# commands whose params name some keys and allow more ("…character keys")
OPEN_PARAMS = re.compile(r'…\s*[a-z]+ keys|,\s*…\s*\}\s*\Z|"\s*,\s*…\s*\}')


class Problems:
    """Everything wrong with a steps file, gathered so one run reports it all. A 9B model
    trial (2026-12-02) met the first error, then spent its time writing code to repair a JSON
    list; every problem at once, before anything runs, gives it one rewrite to make."""

    def __init__(self) -> None:
        self.items: list[tuple[int, str]] = []

    def add(self, n: int, msg: str) -> None:
        self.items.append((n, msg))

    def report(self, then: str) -> None:
        if not self.items:
            return
        print(f"FAILED: {len(self.items)} problem(s) in the steps:")
        for n, msg in sorted(self.items, key=lambda x: x[0]):
            print(f"  line {n}: {msg}")
        print(f"nothing was {then}; fix these in the steps file and run again. "
              "Never write code to repair a steps file: rewrite it.")
        sys.exit(1)


# a param name small models reach for, and the one PhotoCraft uses (2026-12-02 trials)
PARAM_SYNONYMS = {"threshold": "tolerance", "color": "colour", "size": "radius"}


def did_you_mean(word: str, choices) -> str:
    """Up to three near names: ones that extend it first (layer.rename → layer.renameLayer,
    layer.newFillLayer → layer.newFillLayer.gradient), then close spellings."""
    choices = list(choices)
    near = sorted(c for c in choices if c.startswith(word) and c != word)[:3]
    near += [c for c in difflib.get_close_matches(word, choices, n=3, cutoff=0.6) if c not in near]
    if (alt := PARAM_SYNONYMS.get(word)) in choices and alt not in near:
        near.insert(0, alt)
    near = near[:3]
    return "; did you mean " + " or ".join(f'"{c}"' for c in near) + "?" if near else ""


def value(v: str):
    """key=value values: JSON when it parses (3.5, true, "a b", [1]), else the text itself."""
    try:
        return json.loads(v)
    except json.JSONDecodeError:
        return v


def settings(s: str) -> tuple[dict, str]:
    """Peel key=value settings off the end of a line; return them and what is left."""
    opts: dict = {}
    while m := KV.search(s):
        opts.setdefault(m.group(1), value(m.group(2)))
        s = s[:m.start()]
    return opts, s


def parse_lines(text: str, chk: Problems) -> list:
    """One step per line: `ID`, `ID key=value ...` or `ID {json}`; an optional leading `step`,
    list bullets, blank lines and # comments are ignored. Returns (line, id, params) triples."""
    steps = []
    for n, raw in enumerate(text.splitlines(), 1):
        line = re.sub(r"^\s*(?:[-*]|\d+[.)])\s+", "", raw).strip()
        if not line or line.startswith("#"):
            continue
        ident, _, rest = line.partition(" ")
        if ident.lower() == "step":
            ident, _, rest = rest.strip().partition(" ")
        rest = rest.strip()
        if not ident:
            chk.add(n, "a step needs a command id")
            continue
        if rest.startswith("{"):
            try:
                params = json.loads(rest)
            except json.JSONDecodeError as e:
                chk.add(n, f"the {{...}} is not valid JSON ({e.msg} at column {e.colno}): rewrite it, "
                           "or write the params as key=value")
                continue
            if not isinstance(params, dict):
                chk.add(n, "params must be one {...} object or key=value pairs")
                continue
        else:
            params, left = settings(" " + rest)
            if ident in WORD_PARAMS and left.strip():
                params["_args"] = left.strip()  # fit 1080x1080, caption HELLO, place FILE
            elif left.strip():
                chk.add(n, f'"{left.strip()}" is not key=value: write params as key=value '
                           '(quote a value with spaces: mode="Soft Light") or as one {...}')
                continue
        steps.append((n, ident, params))
    return steps


def read_steps(arg: str, chk: Problems) -> list:
    """STEPS: a file, '-' for stdin, or the steps themselves (lines, or a JSON list starting '[').
    A JSON list of [command, params] pairs is still read, for programs."""
    path = Path(arg).expanduser()
    if arg == "-":
        text = sys.stdin.read()
    elif "\n" not in arg and path.is_file():
        try:
            text = path.read_text()
        except (OSError, UnicodeDecodeError) as e:
            fail(f"can't read steps: {e}")
    elif "\n" not in arg and ("/" in arg or path.suffix.lower() in (".txt", ".json", ".steps", ".md")):
        fail(f"can't read steps: no such file: {path.resolve()}")
    else:
        text = arg
    if not text.lstrip().startswith("["):
        return parse_lines(text, chk)
    try:
        steps = json.loads(text)
    except json.JSONDecodeError as e:
        fail(f"the steps are not valid JSON (line {e.lineno}, column {e.colno}: {e.msg}). Rewrite them "
             "one per line (see help): that format has no brackets to get wrong. "
             "Never write code to repair a steps file.")
    if not isinstance(steps, list):
        fail("JSON steps must be a list of [command, params] pairs")
    out = []
    for i, s in enumerate(steps, 1):
        if isinstance(s, str):
            s = [s, {}]
        if not (isinstance(s, list) and 1 <= len(s) <= 2 and isinstance(s[0], str)
                and isinstance(s[1] if len(s) == 2 else {}, dict)):
            chk.add(i, f"is not [command, params]: {json.dumps(s)[:80]}")
            continue
        out.append((i, s[0], s[1] if len(s) == 2 else {}))
    return out


def check_steps(steps: list, chk: Problems) -> None:
    """Every command id and param name against PhotoCraft's own list, all at once."""
    cmds = {c["id"]: c for c in commands()}
    for n, ident, params in steps:
        if ident.startswith(("ui.", "app.")):
            continue  # live only: run skips them with a note
        if ident not in cmds:
            if any(w in ident.lower() for w in SAVE_WORDS):
                chk.add(n, f'no step "{ident}": {SAVE_HINT}')
            else:
                hint = did_you_mean(ident, cmds) or "; look it up with: photocraft-lite find WORD"
                chk.add(n, f'no command "{ident}"{hint}')
            continue
        schema = cmds[ident].get("params") or ""
        if OPEN_PARAMS.search(schema):
            continue
        allowed = set(re.findall(r'"([A-Za-z_]\w*)"\s*:', schema))
        if not allowed and schema.strip() not in ("{}", ""):
            continue  # a schema not written as {"key": ...}: nothing to check against
        for k in sorted(set(params) - allowed):
            where = (f'{ident} takes no params' if not allowed else
                     f'{ident} has no param "{k}"{did_you_mean(k, allowed)}')
            chk.add(n, f"{where} (see: photocraft-lite params {ident})")


# ---------- words: one line for a whole job, sized from the picture ----------
# A small model asked to "make it square with a warm look and a caption" got the raw
# commands' arithmetic wrong (scale, centre, baseline). These words do the arithmetic: each
# expands to tested commands, with sizes read from the picture as it is at that line.

LOOKS = {
    # each look's adjustment layers; `strength` scales their opacity. The same names as
    # filmcraft-lite's `grade` (2026-12-02), so a user gets one word in both tools.
    "warm": [("layer.newAdjustmentLayer.photoFilter", {"filter": "warming85", "density": 35})],
    "cool": [("layer.newAdjustmentLayer.photoFilter", {"filter": "cooling80", "density": 35})],
    "bw": [("layer.newAdjustmentLayer.blackWhite", {})],
    "noir": [("layer.newAdjustmentLayer.blackWhite", {"reds": 20, "yellows": 40, "blues": 0}),
             ("layer.newAdjustmentLayer.curves", {"points": [[0, 0], [70, 38], [185, 218], [255, 255]]})],
    "sepia": [("layer.newAdjustmentLayer.blackWhite", {"tint": True, "tintColor": "#a8865a"})],
    "vintage": [("layer.newAdjustmentLayer.curves", {"points": [[0, 35], [128, 128], [255, 232]]}),
                ("layer.newAdjustmentLayer.photoFilter", {"filter": "warming81", "density": 30}),
                ("layer.newAdjustmentLayer.vibrance", {"saturation": -20})],
    "fade": [("layer.newAdjustmentLayer.curves", {"points": [[0, 45], [255, 225]]}),
             ("layer.newAdjustmentLayer.vibrance", {"saturation": -25})],
    "vivid": [("layer.newAdjustmentLayer.vibrance", {"vibrance": 45, "saturation": 10}),
              ("layer.newAdjustmentLayer.curves", {"points": [[0, 0], [64, 56], [192, 200], [255, 255]]})],
    "teal-orange": [("layer.newAdjustmentLayer.colorBalance",
                     {"shadows": [-20, 0, 25], "midtones": [0, 0, 0], "highlights": [20, 0, -20]}),
                    ("layer.newAdjustmentLayer.vibrance", {"vibrance": 15})],
}
WHERE = ("topLeft", "top", "topRight", "left", "center", "right", "bottomLeft", "bottom", "bottomRight")
# what each word takes; its positional text (`fit 1080x1080`, `caption HELLO`) is `_args`
WORD_PARAMS = {
    "fit": {"width", "height", "mode", "color", "anchor"},
    "look": {"strength"},
    "caption": {"where", "color", "outline", "font", "size"},
    "place": {"x", "y", "width", "height", "where", "margin", "opacity", "name"},
    "vignette": {"strength", "color"},
    "redact": {"x", "y", "width", "height", "style"},
    "border": {"size", "color"},
    "enhance": {"denoise"},
}
WORD_HELP = {
    "fit": "fit WxH [mode=cover|contain] [color=#000000] [anchor=center], or fit width=W",
    "look": "look " + "|".join(LOOKS) + " [strength=0..1]",
    "caption": "caption TEXT [where=bottom|top|middle] [color=#ffffff] [outline=#000000|none] [font=Inter] [size=MAX]",
    "place": "place FILE [where=topRight|...] [width=W] [x= y=] [opacity=0..1] [name=]",
    "vignette": "vignette [strength=0.5] [color=#000000]",
    "redact": "redact X Y W H [style=pixelate|blur]",
    "border": "border [size=PX] [color=#ffffff]",
    "enhance": "enhance [denoise=true]",
}


def picture_size(path: Path) -> tuple[int, int] | None:
    try:
        d = json.loads(cli("info", str(path), "--compact", check=False).stdout)
        return int(d["width"]), int(d["height"])
    except (ValueError, KeyError, TypeError):
        return None


def size_after(ident: str, p: dict, w: int, h: int) -> tuple[int, int] | None:
    """The picture's size after a raw command, or None when it can't be told before running."""
    num = lambda k: p.get(k) if isinstance(p.get(k), (int, float)) else None  # noqa: E731
    if ident == "image.imageSize":
        if num("percent"):
            return round(w * p["percent"] / 100), round(h * p["percent"] / 100)
        nw, nh = num("width"), num("height")
        if p.get("units", "px") != "px":
            return None
        if nw and nh:
            return round(nw), round(nh)
        if nw:
            return round(nw), round(h * nw / w)
        if nh:
            return round(w * nh / h), round(nh)
    elif ident == "image.canvasSize":
        nw, nh = num("width") or 0, num("height") or 0
        if p.get("units") == "percent":
            return round(w * nw / 100), round(h * nh / 100)
        return (w + round(nw), h + round(nh)) if p.get("relative") else (round(nw) or w, round(nh) or h)
    elif ident == "image.crop":
        return (round(num("targetWidth") or num("width") or w), round(num("targetHeight") or num("height") or h))
    elif ident in ("image.imageRotation.90cw", "image.imageRotation.90ccw"):
        return h, w
    elif ident in ("image.trim", "image.perspectiveCrop", "image.revealAll", "image.rotation.arbitrary",
                   "file.automate.cropAndStraightenPhotos"):
        return None
    return w, h


def numbers(text: str) -> list[float] | None:
    try:
        return [float(x) for x in re.split(r"[\s,x]+", text.strip()) if x]
    except ValueError:
        return None


class Words:
    """Expands word lines into commands. `measure(text, font)` gives a text's width, top and
    bottom at size 100 against its baseline; `size` is None for `check` without a picture."""

    def __init__(self, size, measure, chk: Problems) -> None:
        self.size, self.measure, self.chk = size, measure, chk
        self.w, self.h = size or (1000, 1000)

    def expand(self, steps: list) -> list:
        out = []
        for n, ident, params in steps:
            if ident in WORD_PARAMS:
                if self.w is None:
                    self.chk.add(n, f"{ident} needs the picture's size, which a step before it changes in a way "
                                    "that can't be told in advance (trim, crop to content, free rotate): move it earlier")
                    continue
                params = dict(params)
                args = params.pop("_args", "")
                bad = sorted(set(params) - WORD_PARAMS[ident])
                for k in bad:
                    self.chk.add(n, f'{ident} has no setting "{k}"{did_you_mean(k, WORD_PARAMS[ident])}; '
                                    f"it is: {WORD_HELP[ident]}")
                if bad:
                    continue
                made = getattr(self, "w_" + ident)(n, str(value(args)) if args else "", params)
                out += [(n, i, p) for i, p in made or []]
            else:
                out.append((n, ident, params))
                if self.w is not None:
                    s = size_after(ident, params, self.w, self.h)
                    self.w, self.h = s if s else (None, None)
        return out

    def bad(self, n: int, ident: str, msg: str) -> None:
        self.chk.add(n, f"{msg}; it is: {WORD_HELP[ident]}")

    def w_fit(self, n, args, p):
        w, h = self.w, self.h
        nums = numbers(args) if args else []
        if args and (not nums or len(nums) != 2):
            return self.bad(n, "fit", f'"{args}" is not WxH, e.g. 1080x1080')
        W, H = (nums or [p.get("width"), p.get("height")])[:2]
        mode = p.get("mode", "cover")
        if mode not in ("cover", "contain"):
            return self.bad(n, "fit", "mode must be cover (fill, crop the rest) or contain (all of it, pad the rest)")
        if not W and not H:
            return self.bad(n, "fit", "give the size: fit 1080x1080, or fit width=1080")
        if not (W and H):  # one side: keep the shape
            W, H = (W, round(h * W / w)) if W else (round(w * H / h), H)
            mode = "contain"
        W, H = int(W), int(H)
        s = max(W / w, H / h) if mode == "cover" else min(W / w, H / h)
        iw, ih = max(1, round(w * s)), max(1, round(h * s))
        if mode == "cover":
            iw, ih = max(iw, W), max(ih, H)
        steps = [("image.imageSize", {"width": iw, "height": ih,
                                      "resample": "bicubicSharper" if s < 1 else "bicubicSmoother"}),
                 ("layer.selectTop", {})]
        if (iw, ih) != (W, H):
            canvas = {"width": W, "height": H, "anchor": p.get("anchor", "center")}
            if mode == "contain":
                canvas["extensionColor"] = p.get("color", "#000000")
            steps.append(("image.canvasSize", canvas))
        self.w, self.h = W, H
        return steps

    def w_look(self, n, args, p):
        name = args.strip().lower()
        if name not in LOOKS:
            return self.chk.add(n, f'no look "{args}"{did_you_mean(name, LOOKS)}; the looks: {", ".join(LOOKS)}')
        strength = p.get("strength", 1)
        if not isinstance(strength, (int, float)) or not 0 < strength <= 1:
            return self.bad(n, "look", "strength must be a number above 0, at most 1")
        steps = [("layer.selectTop", {})]
        for i, (ident, params) in enumerate(LOOKS[name], 1):
            steps.append((ident, {**params, "name": f"Look {name}" + (f" {i}" if len(LOOKS[name]) > 1 else "")}))
            if strength < 1:
                steps.append(("layer.setProps", {"opacity": strength}))
        return steps

    def w_caption(self, n, text, p):
        if not text:
            return self.bad(n, "caption", "the caption has no text")
        where = p.get("where", "bottom")
        if where not in ("top", "middle", "bottom"):
            return self.bad(n, "caption", "where must be top, middle or bottom")
        font = p.get("font", "Inter")
        m = self.measure(text, font) if self.measure else (len(text) * 60, -72, 18)
        if m is None:
            return self.bad(n, "caption", f'could not measure the text in font "{font}" (type.fonts lists the fonts)')
        width, top, bottom = m
        size = min(100 * 0.9 * self.w / max(width, 1), 100 * 0.2 * self.h / max(bottom - top, 1))
        if isinstance(p.get("size"), (int, float)):
            size = min(size, p["size"])
        size = max(6, int(size))
        k, margin = size / 100, round(0.05 * self.h)
        y = {"bottom": self.h - margin - bottom * k, "top": margin - top * k,
             "middle": self.h / 2 - (top + bottom) * k / 2}[where]
        steps = [("layer.selectTop", {}),
                 ("type.create", {"x": round(self.w / 2), "y": round(y), "text": text, "align": "center",
                                  "font": font, "size": size, "color": p.get("color", "#ffffff"),
                                  "name": "Caption"})]
        if p.get("outline", "#000000") != "none":
            steps.append(("layer.layerStyle.stroke", {"size": max(1, round(size / 14)), "position": "outside",
                                                      "color": p.get("outline", "#000000"), "opacity": 100}))
        return steps

    def w_place(self, n, args, p):
        if not args:
            return self.bad(n, "place", "name the picture to place")
        f = Path(args).expanduser().resolve()
        if not f.is_file():
            return self.chk.add(n, f"place: no such file: {f}")
        if not (f.is_relative_to(HOME) or f.is_relative_to("/tmp")):
            return self.chk.add(n, f"place: PhotoCraft can read only your home folder and /tmp: copy {f} there")
        fs = picture_size(f) if self.size else (500, 500)
        if not fs:
            return self.chk.add(n, f"place: PhotoCraft can't open {f}")
        fw, fh = fs
        if isinstance(p.get("width"), (int, float)):
            s = p["width"] / fw
        elif isinstance(p.get("height"), (int, float)):
            s = p["height"] / fh
        else:
            s = min(1, self.w / fw, self.h / fh)
        pw, ph = fw * s, fh * s
        margin = p.get("margin", round(0.03 * min(self.w, self.h)))
        if "x" in p or "y" in p:
            cx, cy = p.get("x", 0) + pw / 2, p.get("y", 0) + ph / 2
        else:
            where = p.get("where", "center")
            if where not in WHERE:
                return self.bad(n, "place", f"where must be one of {', '.join(WHERE)}")
            col = 0 if "Left" in where or where == "left" else 2 if "Right" in where or where == "right" else 1
            row = 0 if where.startswith("top") else 2 if where.startswith("bottom") else 1
            cx = [margin + pw / 2, self.w / 2, self.w - margin - pw / 2][col]
            cy = [margin + ph / 2, self.h / 2, self.h - margin - ph / 2][row]
        steps = [("layer.selectTop", {}),
                 ("file.placeEmbedded", {"path": str(f), "scale": round(s * 100, 3), "fit": False,
                                         "center": [round(cx), round(cy)]}),
                 ("layer.renameLayer", {"name": str(p.get("name", f.stem))})]
        if isinstance(p.get("opacity"), (int, float)):
            steps.append(("layer.setProps", {"opacity": p["opacity"]}))
        return steps

    def w_vignette(self, n, args, p):
        strength = p.get("strength", 0.5)
        if not isinstance(strength, (int, float)) or not 0 < strength <= 1:
            return self.bad(n, "vignette", "strength must be a number above 0, at most 1")
        w, h = self.w, self.h
        return [("layer.selectTop", {}),
                ("select.rect", {"x": round(0.04 * w), "y": round(0.04 * h), "width": round(0.92 * w),
                                 "height": round(0.92 * h), "ellipse": True, "feather": round(0.18 * min(w, h))}),
                ("select.inverse", {}),
                ("layer.newFillLayer.solidColor", {"color": p.get("color", "#000000")}),
                ("layer.renameLayer", {"name": "Vignette"}),
                ("layer.setProps", {"opacity": strength}),
                ("select.deselect", {})]

    def w_redact(self, n, args, p):
        nums = numbers(args) if args else [p.get(k) for k in ("x", "y", "width", "height")]
        if not nums or len(nums) != 4 or any(not isinstance(v, (int, float)) for v in nums):
            return self.bad(n, "redact", "give the area as X Y W H (pixels)")
        x, y, w, h = (round(v) for v in nums)
        if w <= 0 or h <= 0 or (self.size and (x < 0 or y < 0 or x + w > self.w or y + h > self.h)):
            return self.chk.add(n, f"redact: the area {x},{y} {w}x{h} is not inside the {self.w}x{self.h} picture")
        style = p.get("style", "pixelate")
        if style not in ("pixelate", "blur"):
            return self.bad(n, "redact", "style must be pixelate or blur")
        hide = (("filter.pixelate.mosaic", {"cellSize": max(6, min(w, h) // 5)}) if style == "pixelate"
                else ("filter.blur.gaussianBlur", {"radius": max(6, round(min(w, h) / 5))}))
        return [("layer.selectTop", {}), ("layer.stampVisible", {}), ("layer.renameLayer", {"name": "Redact"}),
                ("select.rect", {"x": x, "y": y, "width": w, "height": h}), hide, ("select.deselect", {})]

    def w_border(self, n, args, p):
        size = p.get("size", max(1, round(0.03 * min(self.w, self.h))))
        if not isinstance(size, int) or size <= 0:
            return self.bad(n, "border", "size must be a whole number of pixels")
        self.w, self.h = self.w + 2 * size, self.h + 2 * size
        return [("layer.flattenImage", {}),
                ("image.canvasSize", {"width": size * 2, "height": size * 2, "relative": True,
                                      "extensionColor": p.get("color", "#ffffff")}),
                ("layer.selectTop", {})]

    def w_enhance(self, n, args, p):
        steps = [("layer.selectTop", {}), ("layer.stampVisible", {}), ("layer.renameLayer", {"name": "Enhance"}),
                 ("image.autoTone", {})]
        if p.get("denoise") is True:
            steps.append(("filter.noise.reduceNoise", {"strength": 5}))
        return steps + [("filter.sharpen.unsharpMask", {"amount": 60, "radius": 1, "threshold": 2})]


def load_steps(arg: str, then: str, size=None, measure=None) -> list:
    chk = Problems()
    steps = Words(size, measure, chk).expand(read_steps(arg, chk))
    check_steps(steps, chk)  # the lines that did parse: every problem in one report
    if not steps and not chk.items:
        fail("there are no steps: write one command per line (see help)")
    chk.report(then)
    return steps


def cmd_check(args: list[str]) -> None:
    """check STEPS [IN]: with IN the words are sized from that picture, as run would."""
    size = None
    if len(args) == 2:
        src = Path(args[1]).expanduser().resolve()
        size = picture_size(src) or fail(f"PhotoCraft can't open {src}")
    steps = load_steps(args[0], "run", size, headless_measure(src) if size else None)
    print(f"ok: {len(steps)} step(s), every command and param known")


def bounds_at_100(bounds, y: float):
    if isinstance(bounds, list) and len(bounds) == 4:
        return bounds[2] - bounds[0], bounds[1] - y, bounds[3] - y
    return None


def headless_measure(src: Path):
    """A text's width, top and bottom (against its baseline) at size 100, from type.create's
    bounds on the picture itself: the size in points depends on its resolution."""
    def measure(text: str, font: str):
        with tempfile.TemporaryDirectory(prefix="pc-", dir="/tmp") as tmp:
            proc = cli("run", str(src), "--cmd", "type.create", "--params",
                       json.dumps({"x": 0, "y": 500, "text": text, "font": font, "size": 100}),
                       "--out", str(Path(tmp) / "m.png"), check=False)
        for ln in proc.stdout.splitlines():
            try:
                return bounds_at_100((json.loads(ln).get("result") or {}).get("bounds"), 500)
            except (ValueError, AttributeError):
                continue
        return None
    return measure


def text_off_picture(src: Path, ran: list, lines: list[str]) -> list[str]:
    """A warning for each text that runs off the picture. `ok` and a 3x3 colour grid can't
    show a caption cut off at both sides (2026-12-02: filmcraft-lite's trials met it), so read
    the bounds type.create reports against the picture's size at that step."""
    try:
        size = json.loads(cli("info", str(src), "--compact").stdout)
        w, h = int(size["width"]), int(size["height"])
    except (ValueError, KeyError, TypeError):
        return []
    out = []
    for (n, ident, params), ln in zip(ran, lines):
        try:
            res = json.loads(ln).get("result") or {}
        except (ValueError, AttributeError):
            continue
        if ident in ("image.imageSize", "image.canvasSize", "image.crop") and isinstance(res, dict) \
                and isinstance(res.get("width"), int) and isinstance(res.get("height"), int):
            w, h = res["width"], res["height"]
        b = res.get("bounds") if isinstance(res, dict) and ident.startswith("type.") else None
        if isinstance(b, list) and len(b) == 4 and (b[0] < 0 or b[1] < 0 or b[2] > w or b[3] > h):
            fit = int(params.get("size", 12) * min(1, w * 0.9 / max(1, b[2] - b[0])))
            out.append(f"warning: line {n}: the text runs off the {w}x{h} picture (bounds {b}): "
                       f"make it smaller (size={max(fit, 1)} fits the width) or move x,y, and run again")
    return out


OUT_SUFFIXES = (".pcraft", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".psd", ".gif", ".bmp")


def cmd_run(src: str, dst: str, steps_path: str) -> None:
    src_p, dst_p = Path(src).expanduser().resolve(), Path(dst).expanduser().resolve()
    if not src_p.exists():
        fail(f"no such file: {src_p}")
    if src_p == dst_p:
        fail("OUT is the same file as IN: pick a new name, the original is never overwritten")
    if dst_p.suffix.lower() not in OUT_SUFFIXES:
        fail(f"OUT must end in one of {' '.join(OUT_SUFFIXES)}: its extension decides how it is saved")
    size = picture_size(src_p) or fail(f"PhotoCraft can't open {src_p}")
    steps = load_steps(steps_path, "saved", size, headless_measure(src_p))
    args = ["run", str(src_p)]
    skipped = 0
    for _, name, params in steps:
        if name.startswith(("ui.", "app.")):
            skipped += 1
            continue
        args += ["--cmd", name, "--params", json.dumps(params)]
    args += ["--out", str(dst_p)]
    proc = cli(*args, check=False)
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    for ln in lines:
        print("ok  " + ln[:200])
    ran = [s for s in steps if not s[1].startswith(("ui.", "app."))]
    for warn in text_off_picture(src_p, ran, lines):
        print(warn)
    for ln in proc.stderr.splitlines():
        if ln.strip():
            print(ln[:300])
    if skipped:
        print(f"note: skipped {skipped} ui./app. step(s): they only work in the open app")
    if proc.returncode != 0:
        n = ran[len(lines)][0] if len(lines) < len(ran) else ran[-1][0]
        print(f"FAILED at line {n}: fix that line and run again (nothing was saved)")
        sys.exit(1)
    if not dst_p.exists():
        fail(f"PhotoCraft reported success but {dst_p} was not written")
    print(f"saved {dst_p}")


def cmd_batch(args: list[str]) -> None:
    """batch STEPS OUTDIR FILE... [--as EXT]: the same steps on each picture, sized from each
    one, saved as OUTDIR/<name>.<EXT> (png unless --as). An output that exists is skipped."""
    ext = "png"
    if "--as" in args:
        i = args.index("--as")
        if i + 1 >= len(args):
            fail("--as takes an extension: png, jpg, webp, pcraft ...")
        ext = args[i + 1].lstrip(".").lower()
        args = args[:i] + args[i + 2:]
    if len(args) < 3:
        fail("batch takes STEPS OUTDIR FILE... (one or more pictures)")
    if f".{ext}" not in OUT_SUFFIXES:
        fail(f"--as must be one of {' '.join(s[1:] for s in OUT_SUFFIXES)}")
    steps, outdir, files = args[0], Path(args[1]).expanduser().resolve(), args[2:]
    load_steps(steps, "run")  # every problem once, before any picture
    outdir.mkdir(parents=True, exist_ok=True)
    done = failed = 0
    for f in files:
        src = Path(f).expanduser().resolve()
        dst = outdir / f"{src.stem}.{ext}"
        if dst.exists():
            print(f"skipped {src.name}: {dst} exists (the user's files are never overwritten)")
            continue
        proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "run", str(src), str(dst), steps],
                              capture_output=True, text=True)
        if proc.returncode == 0:
            done += 1
            print(f"ok  {src.name} -> {dst}")
        else:
            failed += 1
            why = [ln for ln in proc.stdout.splitlines() if ln.startswith(("FAILED", "error", "  line"))]
            print(f"FAILED {src.name}: " + " | ".join(why[:3] or proc.stdout.splitlines()[-1:]))
    print(f"{done} saved, {failed} failed, of {len(files)}")
    if failed:
        sys.exit(1)


def cmd_export(src: str, dst: str) -> None:
    src_p, dst_p = Path(src).expanduser().resolve(), Path(dst).expanduser().resolve()
    if not src_p.exists():
        fail(f"no such file: {src_p}")
    if src_p == dst_p:
        fail("OUT is the same file as IN: pick a new name")
    proc = cli("convert", str(src_p), str(dst_p))
    for ln in proc.stderr.splitlines():
        if ln.strip():
            print(ln[:300])
    print(f"saved {dst_p}")


# ---------- the live app ----------

def state() -> dict:
    try:
        return json.loads(STATE.read_text())
    except (OSError, json.JSONDecodeError):
        fail("PhotoCraft is not started: run pc.py start")


def port_open(port: int) -> bool:
    try:
        socket.create_connection(("127.0.0.1", port), timeout=1).close()
        return True
    except OSError:
        return False


def cmd_start(port: int) -> None:
    if STATE.exists() and port_open(json.loads(STATE.read_text()).get("port", 0)):
        print(f"already running on port {json.loads(STATE.read_text())['port']}")
        return
    if port_open(port):
        fail(f"port {port} is busy: pick another with --port N")
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    old = os.umask(0o077)
    TOKEN.write_text(secrets.token_hex(32))
    os.umask(old)
    log = open(STATE_DIR / "app.log", "w")
    subprocess.Popen(
        ["flatpak", "run", *SANDBOX, APP, "--control", str(port), "--control-token-file", str(TOKEN),
         "--automation-read-root", str(HOME), "--automation-read-root", "/tmp",
         "--automation-write-root", str(HOME)],
        stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    for _ in range(60):
        if port_open(port):
            STATE.write_text(json.dumps({"port": port}))
            print(f"PhotoCraft is running, remote control on port {port}")
            return
        time.sleep(0.5)
    fail(f"PhotoCraft did not start in 30 s; see {STATE_DIR / 'app.log'}")


class Live:
    def __init__(self) -> None:
        port = state()["port"]
        try:
            self.sock = socket.create_connection(("127.0.0.1", port), timeout=120)
        except OSError:
            fail("PhotoCraft is not running: run pc.py start")
        self.file = self.sock.makefile("r", encoding="utf-8")
        self.n = 0
        if not self.call("auth", {"token": TOKEN.read_text().strip()}).get("ok"):
            fail("PhotoCraft refused the token: run pc.py quit, then pc.py start")

    def call(self, method: str, params: dict) -> dict:
        self.n += 1
        self.sock.sendall((json.dumps({"id": self.n, "method": method, "params": params}) + "\n").encode())
        line = self.file.readline()
        if not line:
            fail("PhotoCraft closed the connection")
        return json.loads(line)

    def step(self, name: str, params: dict) -> dict:
        if name.startswith(("ui.", "app.", "jobs.")):
            return self.call(name, params)
        return self.call("engine.execute", {"command": name, "params": params})


def show(reply: dict, name: str) -> bool:
    if reply.get("ok"):
        res = json.dumps(reply.get("result"))
        print(f"ok  {name}" + ("" if res == "null" else f" {res[:200]}"))
        return True
    print(f"ERR {name}: {json.dumps(reply.get('error'))[:300]}")
    return False


def cmd_do(args: list[str]) -> None:
    """do STEPS (a file, -, or the steps), or do ID [key=value ... | '{json}']: one command."""
    live = Live()
    doc = live.step("document.inspect", {})
    res = doc.get("result") or {}
    size = (res["width"], res["height"]) if doc.get("ok") and {"width", "height"} <= set(res) else None
    if size is None:
        fail("no picture is open: run photocraft-lite open FILE first")

    def measure(text: str, font: str):  # made in the app and undone at once
        r = live.step("type.create", {"x": 0, "y": 500, "text": text, "font": font, "size": 100})
        if not r.get("ok"):
            return None
        live.step("edit.undo", {})
        return bounds_at_100((r.get("result") or {}).get("bounds"), 500)
    steps = load_steps(" ".join(args), "run", size, measure)
    for i, (n, name, params) in enumerate(steps, 1):
        if not show(live.step(name, params), name):
            print(f"FAILED at line {n} ({i} of {len(steps)}); steps before it stay applied "
                  "(undo: photocraft-lite do edit.undo)")
            sys.exit(1)


def cmd_open(path: str) -> None:
    p = Path(path).expanduser().resolve()
    if not p.exists():
        fail(f"no such file: {p}")
    if not show(Live().call("app.open", {"path": str(p)}), "open"):
        sys.exit(1)


def cmd_layers() -> None:
    r = Live().step("layer.list", {"flat": True})
    if not r.get("ok"):
        show(r, "layer.list")
        sys.exit(1)
    for layer in r["result"]["layers"]:
        flags = ("" if layer.get("visible", True) else " hidden") + (" ACTIVE" if layer.get("active") else "")
        b = layer.get("bounds")
        print(f"{'  ' * layer.get('depth', 0)}{layer['name']}  [{layer.get('kind')}]"
              f"{'' if not b else ' bounds ' + ','.join(map(str, b))}{flags}")


def write_via_home(out: str, method: str, params: dict, label: str) -> None:
    """The app writes only under the home folder (its write root), so anything else
    is written in the cache first and moved into place."""
    dest = Path(out).expanduser().resolve()
    if dest.exists() and dest.is_dir():
        fail(f"{dest} is a folder: give a file name")
    if not dest.parent.is_dir():
        fail(f"no such folder: {dest.parent}")
    inside = HOME in dest.parents
    stage = STATE_DIR if HOME in STATE_DIR.parents else HOME / ".cache" / "photocraft-lite"  # the app writes only here
    target = dest if inside else stage / "out" / dest.name
    target.parent.mkdir(parents=True, exist_ok=True)
    if not show(Live().call(method, {**params, "path": str(target)}), label):
        sys.exit(1)
    if not inside:
        shutil.move(str(target), str(dest))
    print(f"saved {dest}")


def cmd_shot(out: str) -> None:
    write_via_home(out, "ui.screenshot", {"focus": False}, "screenshot")


def cmd_save(out: str) -> None:
    write_via_home(out, "app.save", {}, "save")


def cmd_quit() -> None:
    try:
        Live().call("app.quit", {})
    except SystemExit:
        pass
    STATE.unlink(missing_ok=True)
    print("PhotoCraft closed")


def main(argv: list[str]) -> None:
    if not argv or argv[0] in ("help", "-h", "--help"):
        print(HELP)
        return
    cmd, rest = argv[0], argv[1:]
    need = {"find": 1, "params": 1, "stats": 1, "seeds": 1, "run": 3, "export": 2, "open": 1,
            "shot": 1, "save": 1}
    if cmd in need and len(rest) != need[cmd]:
        fail(f"{cmd} takes {need[cmd]} argument(s); see pc.py help")
    if cmd == "find":
        cmd_find(rest[0])
    elif cmd == "params":
        cmd_params(rest[0])
    elif cmd == "stats":
        cmd_stats(rest[0])
    elif cmd == "probe":
        if len(rest) < 2:
            fail("probe takes FILE and at least one X,Y")
        cmd_probe(rest[0], rest[1:])
    elif cmd == "seeds":
        cmd_seeds(rest[0])
    elif cmd == "run":
        cmd_run(*rest)
    elif cmd == "check":
        if len(rest) not in (1, 2):
            fail("check takes STEPS, and optionally IN to size the words from")
        cmd_check(rest)
    elif cmd == "batch":
        cmd_batch(rest)
    elif cmd == "export":
        cmd_export(*rest)
    elif cmd == "start":
        port = DEFAULT_PORT
        if rest[:1] == ["--port"] and len(rest) == 2 and rest[1].isdigit():
            port = int(rest[1])
        elif rest:
            fail("start takes only --port N")
        cmd_start(port)
    elif cmd == "open":
        cmd_open(rest[0])
    elif cmd == "do":
        if not rest:
            fail("do takes STEPS, or a command id and its params as key=value")
        cmd_do(rest)
    elif cmd == "layers":
        cmd_layers()
    elif cmd == "shot":
        cmd_shot(rest[0])
    elif cmd == "save":
        cmd_save(rest[0])
    elif cmd == "quit":
        cmd_quit()
    else:
        fail(f"unknown command {cmd!r}; see pc.py help")


if __name__ == "__main__":
    main(sys.argv[1:])
