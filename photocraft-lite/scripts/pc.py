#!/usr/bin/env python3
# upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a photocraft/
# app: PhotoCraft 0.23.1 (e83520e2f)
"""pc.py: drive PhotoCraft (ArtCraft's Photoshop-like app) with short commands.

Built for small models: every subcommand prints a few plain lines, exits 0 on
success and 1 on failure, and never needs anything but Python 3.11+ and PhotoCraft,
installed any way (the Flatpak `ai.storyteller.photocraft`, an AppImage, a package, a
.tar.gz: lite's App finds it). Run `pc.py help` for the list.
Standard library only; lite.py (the suite's shared core) sits next to this file.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lite import (HOME, NUMBER, App, Control, Failed, Problems, check_steps, did_you_mean, fail,  # noqa: E402
                  Opts, guard_outputs, out_path, parse_step, parse_steps, plan_lines, raw_value, read_plan_text,
                  report, resolve, settings, step_files)
from lite import in_sandbox  # noqa: E402

APP = App("ai.storyteller.photocraft", "photocraft-cli")
# PHOTOCRAFT_LITE_STATE moves the state folder (lite's <APP>_LITE_STATE), so a test runs its own
# app and never drives or quits the user's open one (filmcraft-lite's FILMCRAFT_LITE_STATE, 2026-12-02)
CTL = Control("photocraft", 7878)
DEFAULT_PORT = CTL.default_port

HELP = """pc.py: PhotoCraft from the command line.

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
  vignette [strength=0.5]        redact X Y W H [style=pixelate|blur] (merges the layers)
  border [size=PX] [color=#ffffff] (flattens: put it last)   enhance [denoise=true]
A value is JSON when it reads as JSON (3, 0.7, true, [[1,2]], "two words"), else the
text itself, so quote a value with spaces. Every command and param is checked before
anything runs. OUT's extension decides how it is saved: .pcraft keeps the layers;
.png, .jpg, .webp ... are flat. There is no export or save step: a step that writes a
file of its own (file.saveACopy, layer.exportAs, ui.screenshot ...) is refused.
An OUT that already exists is refused: add --replace to replace it (an input never is).
"""


# ---------- the CLI, from whichever install is found ----------

def run_cli(*args: str) -> subprocess.CompletedProcess:
    """One photocraft-cli call kept whole (exit code, stdout and stderr), for `run`: its stdout
    has a line per step that ran and its stderr the failing step's error. Other calls use APP.cli."""
    run = APP.launch(*args)
    try:
        proc = subprocess.run(run.argv, env=run.env, capture_output=True, text=True, timeout=900)
    except FileNotFoundError:
        fail(f"can't run {run.argv[0]}: {APP.missing()}")
    except subprocess.TimeoutExpired:
        fail(f"{APP.cli_name} took longer than 900 s")
    if proc.returncode:
        APP.check_installed(proc.stderr)
    return proc


_COMMANDS: list | None = None


def commands() -> list:
    global _COMMANDS
    if _COMMANDS is None:
        _COMMANDS = APP.json("commands", "--json")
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
    """Every pixel's RGBA at full size. Through PAM, not lite.decode_png: a photo's full-size PNG
    decodes several times slower in pure Python (3000x2250: 3.8 s against 1.2 s), and decode_png
    blends alpha over black where stats and seeds need the raw colour and alpha."""
    src = resolve(path, Path.cwd(), "FILE")
    with tempfile.TemporaryDirectory(prefix="pc-", dir="/tmp") as tmp:
        out = Path(tmp) / "flat.pam"
        APP.cli("convert", str(src), str(out))
        data = out.read_bytes()
    return parse_netpbm(data)


def parse_netpbm(data: bytes) -> tuple[int, int, list[tuple[int, int, int, int]]]:
    w, h, depth, maxval, end = netpbm_header(data)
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
    """Truncates (lite.hexcol rounds): stats' colours are pinned by the tests and recipes."""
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
# Steps are plan lines read by lite (plan_lines, parse_step, settings: the last key= takes the
# rest of the line, so mode=Soft Light needs no quotes) and every problem is collected in lite's
# Problems: a 9B model trial (2026-12-02) met the first error, then spent its time writing code
# to repair a JSON list; every problem at once, before anything runs, gives it one rewrite.

SAVE_WORDS = ("export", "save", "render", "output")
SAVE_HINT = "OUT's extension decides how it is saved (.pcraft keeps layers, .png is flat): leave this step out"
# Steps that write files of their own, registered or not (review of bdf27bd: file.saveACopy, a real
# command, replaced an existing PNG, then a later step failed and run said "nothing was saved").
# A dotted part of the id that saves, exports or prints, or a param whose schema says it takes a
# place to write (`"dir":folder`, `"output":pdf path?`, `"path":str} (writes the contents there)`).
# By name alone was wrong: refineEdge's output=layerMask, convertPoint's out=[x,y] and the brush
# presets' folder=[name] write nothing (verifier of the first fix).
WRITES_PART = re.compile(r"save|export|print|screenshot|package", re.I)
WRITES_KEYS = {"dir", "output", "out", "outDir", "outPath", "outputPath", "dest", "destination", "folder",
               "path", "file"}
WRITES_TYPE = re.compile(r"^\s*(?:folder|file|pdf path)\b|\bwrit(?:es|ten)\b")
SCHEMA_KEY = re.compile(r'"(\w+)"\s*:')
# ...that change only the document or read a list: these may run
IN_DOCUMENT = {"select.saveSelection", "layer.smartObjects.saveContents", "layer.smartObjects.exportSvg",
               "file.export.presets.list",
               "file.export.presets.get", "file.printers", "file.print.printers"}
# ...that write files under other names (no save word), or run other steps, which can
WRITES_IDS = {"layer.smartObjects.convertToLinked", "file.generate.imageAssets", "file.automate.lensCorrection",
              "plugin.install"}
RUNS_STEPS = {"file.automate.batch", "file.automate.createDroplet", "file.automate.runDroplet",
              "file.scripts.imageProcessor", "file.scripts.browse", "file.scripts.scriptEventsManager",
              "actions.play", "actions.conditional", "actions.recordAgain", "plugin.run", "plugin.reload"}
# ...that write when one of these params is {"path": ...} (an importKys path is read)
WRITES_NESTED = {"edit.keyboardShortcuts": ("exportKys", "summarize")}
# the app's own Save and Save As (app.save, no registry id), besides the writers' registry shortcuts
SAVE_CHORDS = {"Cmd+S": "save", "Cmd+Shift+S": "save as"}
MODS = {"ctrl": "cmd", "control": "cmd", "command": "cmd", "meta": "cmd", "super": "cmd", "option": "alt",
        "opt": "alt"}


def param_texts(schema: str) -> dict[str, str]:
    """Each param's schema text: '{"dir":folder,"x":1..9}' -> {"dir": "folder,", "x": "1..9}"}."""
    marks = list(SCHEMA_KEY.finditer(schema))
    texts = {}
    for i, m in enumerate(marks):
        texts.setdefault(m.group(1), schema[m.end():marks[i + 1].start() if i + 1 < len(marks) else None])
    return texts


def chord(keys) -> frozenset | None:
    """Ctrl+Alt+S, cmd+alt+s and Alt+Cmd+S are one chord (Ctrl and Cmd are one key here)."""
    if not isinstance(keys, str) or "+" not in keys.strip("+"):
        return None
    return frozenset(MODS.get(k, k) for k in re.split(r"\s*\+\s*", keys.strip().lower()) if k)


def strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from strings(x)


_WRITER_CHORDS = None


def writer_chords(cmds: dict) -> dict:
    """{chord: what it runs} for every shortcut that writes a file."""
    global _WRITER_CHORDS
    if _WRITER_CHORDS is None:
        _WRITER_CHORDS = {chord(k): name for k, name in SAVE_CHORDS.items()}
        for c in commands():
            if c.get("shortcut") and writes_files(c["id"], {}, cmds):
                _WRITER_CHORDS.setdefault(chord(c["shortcut"]), c["id"])
    return _WRITER_CHORDS


def as_object(v) -> dict:
    """V as a {...} (key={"path": "x"} with a space stays text on a line, and may still reach the app)."""
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except ValueError:
            pass
    return v if isinstance(v, dict) else {}


def writes_files(ident: str, params: dict, cmds: dict) -> str | None:
    """Why a step would write a file outside OUT, or None. CMDS: PhotoCraft's {id: params schema}."""
    if ident in RUNS_STEPS:
        return f"{ident} runs other steps, which can write files: put those steps in the list itself"
    if ident.startswith("ui."):  # live do: the GUI saving for it, by menu or by shortcut
        inner = params.get("params") if isinstance(params.get("params"), dict) else {}
        mods = [m for m in ("ctrl", "cmd", "alt", "shift") if params.get(m) is True]
        for v in strings(params):
            if v != ident and v in cmds and writes_files(v, inner, cmds):
                return f"{ident} runs {v}, which writes a file: {SAVE_HINT}"
            keys = "+".join([*mods, v]) if mods and "+" not in v else v
            if (c := chord(keys)) and (owner := writer_chords(cmds).get(c)):
                return f"{ident} {keys} is the shortcut of {owner}, which writes a file: {SAVE_HINT}"
    if ident in IN_DOCUMENT:
        return None
    if ident in WRITES_IDS or any(WRITES_PART.search(part) for part in ident.split(".")):
        return f"{ident} writes a file: {SAVE_HINT}"
    texts = param_texts(cmds.get(ident) or "")
    if any(k in WRITES_KEYS and WRITES_TYPE.search(texts.get(k, "")) for k in params) \
            or any("path" in as_object(params.get(k)) for k in WRITES_NESTED.get(ident, ())):
        return f"{ident} writes a file: {SAVE_HINT}"
    return None


# commands whose params name some keys and allow more ("…character keys"): no param check
OPEN_PARAMS = re.compile(r'…\s*[a-z]+ keys|,\s*…\s*\}\s*\Z|"\s*,\s*…\s*\}')
QUOTED = re.compile(r'"[A-Za-z_]\w*"\s*:')
# a param name small models reach for, and the one PhotoCraft uses (2026-12-02 trials)
PARAM_SYNONYMS = {"threshold": "tolerance", "color": "colour", "size": "radius"}


def suggest(word: str, choices) -> str:
    """lite's did_you_mean, after up to three names that extend the word (layer.rename →
    layer.renameLayer, layer.newFillLayer → layer.newFillLayer.gradient: PhotoCraft's 1009 dotted
    ids make a close spelling the wrong guess there) and PARAM_SYNONYMS."""
    choices = list(choices)
    near = sorted(c for c in choices if c.startswith(word) and c != word)[:3]
    if (alt := PARAM_SYNONYMS.get(word)) in choices and alt not in near:
        near.insert(0, alt)
    if near:
        return "; did you mean " + " or ".join(f'"{c}"' for c in near[:3]) + "?"
    return did_you_mean(word, choices)


def parse(text: str, chk: Problems) -> list[dict]:
    """One step per line (`ID`, `ID key=value ...`, `ID {json}`, an optional leading `step`), or a
    JSON list of [command, params]. A word's text before its settings (fit 1080x1080, caption
    HELLO, place FILE) is its `_args`."""
    if text.lstrip().startswith("["):
        steps = []
        for s in parse_steps(text, chk):
            if isinstance(s["params"], dict):
                steps.append(s)
            else:
                chk.add(s["_where"], "params must be one {...} object or key=value pairs")
        return steps
    steps = []
    for where, line in plan_lines(text):
        if line.split(" ")[0].lower() in ("step", "steps"):
            line = line.partition(" ")[2].strip()
        ident, _, rest = line.partition(" ")
        if not ident:
            chk.add(where, "a step needs a command id")
        elif ident in WORD_PARAMS and not rest.strip().startswith("{"):
            params, left = settings(" " + rest)
            if left.strip():
                params["_args"] = left.strip()
            steps.append({"_where": where, "id": ident, "params": params})
        elif s := parse_step(where, line, chk):
            steps.append(s)
    return steps


def read_steps(arg: str) -> str:
    """STEPS: a file, '-' for stdin, or the steps themselves (lines, or a JSON list)."""
    if arg == "-":
        return sys.stdin.read()
    path = Path(arg).expanduser()
    first = arg.strip().split(" ")[0]
    # one line with a '/' is a step when it starts like one (place ~/logo.png); one word with a
    # steps file's ending is a file name, though edits.json looks like a command id (verifier of
    # the first fix: 'no command "edits.json"; did you mean "edit.stroke"?')
    a_step = first in WORD_PARAMS or first in ("step", "steps") or re.fullmatch(r"[a-z]+(\.\w+)+", first)
    file_end = path.suffix.lower() in (".txt", ".json", ".steps", ".md")
    if "\n" not in arg and not path.is_file() \
            and ((file_end and " " not in arg.strip()) or (not a_step and ("/" in arg or file_end))):
        fail(f"can't read the steps: no such file: {path.resolve()}")
    return read_plan_text(arg, words=set(WORD_PARAMS) | {"step", "steps"})[0]


# Commands that read the file a param names (a LUT, a displacement map, photos to merge): the
# shared writer check (lite.step_files) takes a file it can't tell is read for one the step might
# change, so these are only read, and the files they name are inputs (OUT is never one of them).
READS_FILES = {"image.adjustments.colorLookup": ("file",), "layer.newAdjustmentLayer.colorLookup": ("file",),
               "filter.distort.displace": ("mapPath",), "file.automate.mergeToHdrPro": ("paths",),
               "file.automate.photomerge": ("paths",), "file.scripts.loadFilesIntoStack": ("paths",),
               "file.exrParts": ("path",), "edit.presets.migratePresets": ("path",)}


def named_files(params: dict, keys) -> list[Path]:
    """The existing files the params under KEYS name (a name or a list of names)."""
    found = []
    for k in keys:
        v = params.get(k)
        for x in v if isinstance(v, list) else [v]:
            if isinstance(x, str) and x.strip() and "\n" not in x:
                try:
                    f = Path(x).expanduser().resolve()
                    if f.is_file() and f not in found:
                        found.append(f)
                except (OSError, RuntimeError, ValueError):
                    pass
    return found


def check(steps: list[dict], chk: Problems, inputs: list | None = None) -> None:
    """Every command id and param name against PhotoCraft's own list, all at once (lite's
    check_steps). A schema that names no "keys", or allows more, is not checked (as before lite).
    Files: this tool's own writer lists first (their messages name the PhotoCraft way), then the
    suite's shared check (lite.step_files) on every step, registered or live only (ui./app.),
    with the command's whole description. INPUTS (a list) gets every existing file a reading step
    names, for guard_outputs."""
    cmds = {c["id"]: c.get("params") or "" for c in commands()}
    known = []

    def shared(s, doc) -> bool:
        """lite.step_files: refuse a step that may write a file; note the files it reads."""
        files = step_files(s["id"], s["params"], doc, inputs or ())
        if files.writes:
            chk.add(s["_where"], f'leave out "{s["id"]}": {files.writes}; only OUT is saved, and no other file '
                                 "is changed")
            return False
        if isinstance(inputs, list):
            inputs.extend(f for f in files.reads if f not in inputs)
        return True

    for s in steps:
        ident, where = s["id"], s["_where"]
        live_only = ident.startswith(("ui.", "app."))
        if ident not in cmds and not live_only and any(w in ident.lower() for w in SAVE_WORDS):
            chk.add(where, f'no step "{ident}": {SAVE_HINT}')
        elif (ident in cmds or live_only) and (why := writes_files(ident, s["params"], cmds)):
            chk.add(where, why)  # registered or not, nothing writes a file but OUT
        elif live_only:
            shared(s, None)  # not in the registry: judged by its id and the files it names; run skips them
        elif ident in cmds and cmds[ident].strip() in ("", "{}") and s["params"]:
            chk.add(where, f"{ident} takes no params (see: photocraft-lite params {ident})")
        elif ident in READS_FILES:
            if isinstance(inputs, list):
                inputs.extend(f for f in named_files(s["params"], READS_FILES[ident]) if f not in inputs)
            known.append(s)
        elif ident not in cmds or ident in IN_DOCUMENT or shared(s, cmds[ident]):
            known.append(s)
    schemas = {i: p if QUOTED.search(p) and not OPEN_PARAMS.search(p) else None for i, p in cmds.items()}
    # files are judged above, with each command's whole description (an open schema is None here)
    check_steps(known, schemas, chk, lookup="photocraft-lite find WORD", hint=suggest, refuse_writes=False)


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
# word settings that are text, where `null` is a word like any other (name=null names a layer "null")
TEXT_SETTINGS = {"name", "font"}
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
        d = APP.json("info", str(path), "--compact")
        return int(d["width"]), int(d["height"])
    except (Failed, KeyError, TypeError, ValueError):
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


def word_text(args) -> str:
    """A word's text exactly as written (caption 9.90, caption true, caption null): only a whole
    JSON string ("two  words") loses its quotes (a review found 9.90 -> 9.9, true -> True)."""
    if not isinstance(args, str):
        return json.dumps(args, ensure_ascii=False) if args is not None else ""
    args = args.strip()
    if len(args) >= 2 and args[0] == args[-1] == '"':
        try:
            text = json.loads(args)
            if isinstance(text, str):
                return text
        except ValueError:
            pass
    return args


def numbers(text: str) -> list[float] | None:
    """`1080x1080`, `10 20 30 40`: plain numbers only. float() also took nan, inf and 1e999, which
    then crashed round() (verifier of the second fix)."""
    parts = [x for x in re.split(r"[\s,x]+", text.strip()) if x]
    if not all(NUMBER.fullmatch(x) for x in parts):
        return None
    nums = [float(x) for x in parts]
    return nums if all(math.isfinite(v) for v in nums) else None


class Words:
    """Expands word lines into commands. `measure(text, font)` gives a text's width, top and
    bottom at size 100 against its baseline; `size` is None for `check` without a picture."""

    def __init__(self, size, measure, chk: Problems) -> None:
        self.size, self.measure, self.chk = size, measure, chk
        self.w, self.h = size or (1000, 1000)

    def expand(self, steps: list[dict]) -> list[dict]:
        out = []
        for s in steps:
            where, ident, params = s["_where"], s["id"], s["params"]
            if ident in WORD_PARAMS:
                if self.w is None:
                    self.chk.add(where, f"{ident} needs the picture's size, which a step before it changes in a way "
                                        "that can't be told in advance (trim, crop to content, free rotate): move it earlier")
                    continue
                raw = dict(getattr(params, "raw", {}))  # each setting as written: kept for text settings
                params = Opts(params)
                params.raw = raw
                args = params.pop("_args", "")
                if set(params) - WORD_PARAMS[ident]:
                    self.chk.keys(params, WORD_PARAMS[ident], where, WORD_HELP[ident])
                    continue
                before = len(self.chk.items)
                # `size=null`: Problems.number passes a None through and the word's arithmetic then
                # crashed, or the setting silently fell away (verifier of the second fix). Reported,
                # then left out, so the word's other settings are still checked.
                for k in [k for k, v in params.items() if v is None and k not in TEXT_SETTINGS]:
                    self.bad(where, ident, f"{k}=null: give {k} a value, or leave it out")
                    del params[k]
                made = getattr(self, "w_" + ident)(where, word_text(args), params)
                if len(self.chk.items) > before:  # a bad setting: reported, nothing made
                    continue
                # a redact's steps carry its area: run and save check the saved pixels there
                area = {"_area": self.area} if ident == "redact" else {}
                out += [{"_where": where, "id": i, "params": p, "_word": ident, **area} for i, p in made or []]
            else:
                out.append(s)
                if self.w is not None:
                    size = size_after(ident, params, self.w, self.h)
                    self.w, self.h = size if size else (None, None)
        return out

    def bad(self, where: str, ident: str, msg: str) -> None:
        self.chk.add(where, f"{msg}; usage: {WORD_HELP[ident]}")

    # Every setting goes through Problems (a review found `fit width=wide`, `place F x=left` and
    # `margin=big` crashing with a TypeError, so the plan's other problems were never reported):
    # numbers may be written as text ("1.50"), colours must be #rrggbb, and a word whose setting
    # is wrong is reported with the others and makes no steps.
    def number(self, p, key, where, default=None, low=None, high=None):
        return self.chk.number(p, key, where, default, low, high)

    def colour(self, p, key, where, default, names=()):
        if p.get(key, default) in names:
            return p.get(key, default)
        return self.chk.color(p, key, where, default)

    def strength(self, where, ident, p, default):
        v = self.number(p, "strength", where, default)
        if isinstance(v, (int, float)) and not 0 < v <= 1:
            self.bad(where, ident, "strength must be a number above 0, at most 1")
        return v

    def w_fit(self, where, args, p):
        w, h = self.w, self.h
        nums = numbers(args) if args else []
        if args and (not nums or len(nums) != 2):
            return self.bad(where, "fit", f'"{args}" is not WxH, e.g. 1080x1080')
        if nums:
            W, H = nums
            if W < 1 or H < 1:
                return self.bad(where, "fit", f'"{args}": each side must be at least 1 pixel')
        else:
            W, H = self.number(p, "width", where, low=1), self.number(p, "height", where, low=1)
        mode = p.get("mode", "cover")
        if mode not in ("cover", "contain"):
            self.bad(where, "fit", "mode must be cover (fill, crop the rest) or contain (all of it, pad the rest)")
        color = self.colour(p, "color", where, "#000000", ("background", "foreground", "white", "black", "transparent"))
        anchor = self.chk.choice(p, "anchor", where, WHERE, "center")
        if not W and not H and not ("width" in p or "height" in p):
            return self.bad(where, "fit", "give the size: fit 1080x1080, or fit width=1080")
        if not W and not H:
            return None  # the bad width/height is already reported
        if not (W and H):  # one side: keep the shape
            W, H = (W, round(h * W / w)) if W else (round(w * H / h), H)
            mode = "contain"
        W, H = max(1, round(W)), max(1, round(H))
        s = max(W / w, H / h) if mode == "cover" else min(W / w, H / h)
        iw, ih = max(1, round(w * s)), max(1, round(h * s))
        if mode == "cover":
            iw, ih = max(iw, W), max(ih, H)
        steps = [("image.imageSize", {"width": iw, "height": ih,
                                      "resample": "bicubicSharper" if s < 1 else "bicubicSmoother"}),
                 ("layer.selectTop", {})]
        if (iw, ih) != (W, H):
            canvas = {"width": W, "height": H, "anchor": anchor}
            if mode == "contain":
                canvas["extensionColor"] = color
            steps.append(("image.canvasSize", canvas))
        self.w, self.h = W, H
        return steps

    def w_look(self, where, args, p):
        name = args.strip().lower()
        if name not in LOOKS:
            return self.chk.add(where, f'no look "{args}"{did_you_mean(name, LOOKS)}; the looks: {", ".join(LOOKS)}')
        strength = self.strength(where, "look", p, 1)
        steps = [("layer.selectTop", {})]
        for i, (ident, params) in enumerate(LOOKS[name], 1):
            steps.append((ident, {**params, "name": f"Look {name}" + (f" {i}" if len(LOOKS[name]) > 1 else "")}))
            if strength < 1:
                steps.append(("layer.setProps", {"opacity": strength}))
        return steps

    def w_caption(self, where, text, p):
        n0 = len(self.chk.items)
        if not text:
            return self.bad(where, "caption", "the caption has no text")
        at = p.get("where", "bottom")
        if at not in ("top", "middle", "bottom"):
            self.bad(where, "caption", "where must be top, middle or bottom")
        color = self.colour(p, "color", where, "#ffffff")
        outline = self.colour(p, "outline", where, "#000000", ("none",))
        most = self.number(p, "size", where, low=1)
        font = raw_value(p, "font", "Inter")
        if len(self.chk.items) > n0:
            return None  # reported: don't measure
        m = self.measure(text, font) if self.measure else (len(text) * 60, -72, 18)
        if m is None:
            return self.bad(where, "caption", f'could not measure the text in font "{font}" (type.fonts lists the fonts)')
        width, top, bottom = m
        size = min(100 * 0.9 * self.w / max(width, 1), 100 * 0.2 * self.h / max(bottom - top, 1))
        if most:
            size = min(size, most)
        size = max(6, int(size))
        k, margin = size / 100, round(0.05 * self.h)
        y = {"bottom": self.h - margin - bottom * k, "top": margin - top * k,
             "middle": self.h / 2 - (top + bottom) * k / 2}[at]
        steps = [("layer.selectTop", {}),
                 ("type.create", {"x": round(self.w / 2), "y": round(y), "text": text, "align": "center",
                                  "font": font, "size": size, "color": color, "name": "Caption"})]
        if outline != "none":
            steps.append(("layer.layerStyle.stroke", {"size": max(1, round(size / 14)), "position": "outside",
                                                      "color": outline, "opacity": 100}))
        return steps

    def w_place(self, where, args, p):
        n0 = len(self.chk.items)
        x, y = self.number(p, "x", where), self.number(p, "y", where)
        width, height = self.number(p, "width", where, low=1), self.number(p, "height", where, low=1)
        margin = self.number(p, "margin", where, round(0.03 * min(self.w, self.h)), low=0)
        opacity = self.number(p, "opacity", where, low=0, high=1)
        at = p.get("where", "center")
        if not ("x" in p or "y" in p) and at not in WHERE:
            self.bad(where, "place", f"where must be one of {', '.join(WHERE)}")
        if not args:
            return self.bad(where, "place", "name the picture to place")
        if len(self.chk.items) > n0:
            return None
        f = Path(args).expanduser().resolve()
        if not f.is_file():
            return self.chk.add(where, f"place: no such file: {f}")
        if not in_sandbox(f):
            return self.chk.add(where, f"place: PhotoCraft can read only your home folder and /tmp: copy {f} there")
        fs = picture_size(f) if self.size else (500, 500)
        if not fs:
            return self.chk.add(where, f"place: PhotoCraft can't open {f}")
        fw, fh = fs
        if width:
            s = width / fw
        elif height:
            s = height / fh
        else:
            s = min(1, self.w / fw, self.h / fh)
        pw, ph = fw * s, fh * s
        if "x" in p or "y" in p:
            cx, cy = (x or 0) + pw / 2, (y or 0) + ph / 2
        else:
            col = 0 if "Left" in at or at == "left" else 2 if "Right" in at or at == "right" else 1
            row = 0 if at.startswith("top") else 2 if at.startswith("bottom") else 1
            cx = [margin + pw / 2, self.w / 2, self.w - margin - pw / 2][col]
            cy = [margin + ph / 2, self.h / 2, self.h - margin - ph / 2][row]
        steps = [("layer.selectTop", {}),
                 ("file.placeEmbedded", {"path": str(f), "scale": round(s * 100, 3), "fit": False,
                                         "center": [round(cx), round(cy)]}),
                 ("layer.renameLayer", {"name": raw_value(p, "name", f.stem)})]
        if opacity is not None:
            steps.append(("layer.setProps", {"opacity": opacity}))
        return steps

    def w_vignette(self, where, args, p):
        strength = self.strength(where, "vignette", p, 0.5)
        color = self.colour(p, "color", where, "#000000")
        w, h = self.w, self.h
        return [("layer.selectTop", {}),
                ("select.rect", {"x": round(0.04 * w), "y": round(0.04 * h), "width": round(0.92 * w),
                                 "height": round(0.92 * h), "ellipse": True, "feather": round(0.18 * min(w, h))}),
                ("select.inverse", {}),
                ("layer.newFillLayer.solidColor", {"color": color}),
                ("layer.renameLayer", {"name": "Vignette"}),
                ("layer.setProps", {"opacity": strength}),
                ("select.deselect", {})]

    def w_redact(self, where, args, p):
        style = p.get("style", "pixelate")
        if style not in ("pixelate", "blur"):
            self.bad(where, "redact", "style must be pixelate or blur")
        if args:
            nums = numbers(args)
        else:
            before = len(self.chk.items)
            nums = [self.number(p, k, where) for k in ("x", "y", "width", "height")]
            if len(self.chk.items) > before:
                return None
        if not nums or len(nums) != 4 or any(not isinstance(v, (int, float)) for v in nums):
            return self.bad(where, "redact", "give the area as X Y W H (pixels)")
        x, y, w, h = (round(v) for v in nums)
        if w <= 0 or h <= 0 or (self.size and (x < 0 or y < 0 or x + w > self.w or y + h > self.h)):
            return self.chk.add(where, f"redact: the area {x},{y} {w}x{h} is not inside the {self.w}x{self.h} picture")
        self.area = (x, y, w, h)
        hide = (("filter.pixelate.mosaic", {"cellSize": max(6, min(w, h) // 5)}) if style == "pixelate"
                else ("filter.blur.gaussianBlur", {"radius": max(6, round(min(w, h) / 5))}))
        # Burned in: a pixelated copy on top left the face in the layers below of a .pcraft (review
        # of bdf27bd). Hidden layers go, the visible ones merge into one (an empty layer first, as
        # mergeVisible needs two; it keeps transparency, flattenImage paints it white), then hide.
        # Saved channels, patterns and metadata are dropped from the saved file (scrub_redacted).
        return [("layer.selectTop", {}), ("layer.new.layer", {"name": "Redact"}), ("layer.delete.hiddenLayers", {}),
                ("layer.mergeVisible", {}), ("select.rect", {"x": x, "y": y, "width": w, "height": h}), hide,
                ("select.deselect", {})]

    def w_border(self, where, args, p):
        size = self.number(p, "size", where, max(1, round(0.03 * min(self.w, self.h))), low=1)
        color = self.colour(p, "color", where, "#ffffff")
        if size != int(size):
            return self.bad(where, "border", "size must be a whole number of pixels")
        size = int(size)
        self.w, self.h = self.w + 2 * size, self.h + 2 * size
        return [("layer.flattenImage", {}),
                ("image.canvasSize", {"width": size * 2, "height": size * 2, "relative": True,
                                      "extensionColor": color}),
                ("layer.selectTop", {})]

    def w_enhance(self, where, args, p):
        steps = [("layer.selectTop", {}), ("layer.stampVisible", {}), ("layer.renameLayer", {"name": "Enhance"}),
                 ("image.autoTone", {})]
        if self.chk.flag(p, "denoise", where):
            steps.append(("filter.noise.reduceNoise", {"strength": 5}))
        return steps + [("filter.sharpen.unsharpMask", {"amount": 60, "radius": 1, "threshold": 2})]


def load_steps(text: str, then: str, size=None, measure=None, inputs: list | None = None,
               redacted_before: bool = False, originals=()) -> list[dict]:
    """The steps in TEXT (read_steps gives it), words expanded, every problem reported at once.
    INPUTS (a list) gets every existing file the steps read. After a redact (or all of them, when
    REDACTED_BEFORE: the open picture was redacted), a step that can bring back what it hides is
    refused, and so is one that reads one of ORIGINALS (the picture itself)."""
    chk = Problems()
    steps = Words(size, measure, chk).expand(parse(text, chk))
    found: list = []
    check(steps, chk, found)  # the lines that did parse: every problem in one report
    after_redact(steps, chk, redacted_before, originals)
    if not steps and not chk.items:
        fail("there are no steps: write one command per line (see help)")
    report(chk, then)
    if inputs is not None:
        inputs.extend(f for f in [*found, *step_inputs(steps)] if f not in inputs)
    return steps


def cmd_check(args: list[str]) -> None:
    """check STEPS [IN]: with IN the words are sized from that picture, as run would."""
    size = None
    if len(args) == 2:
        src = resolve(args[1], Path.cwd(), "IN")
        size = picture_size(src) or fail(f"PhotoCraft can't open {src}")
    steps = load_steps(read_steps(args[0]), "run", size, headless_measure(src) if size else None)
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
            proc = run_cli("run", str(src), "--cmd", "type.create", "--params",
                           json.dumps({"x": 0, "y": 500, "text": text, "font": font, "size": 100}),
                           "--out", str(Path(tmp) / "m.png"))
        for ln in proc.stdout.splitlines():
            try:
                return bounds_at_100((json.loads(ln).get("result") or {}).get("bounds"), 500)
            except (ValueError, AttributeError):
                continue
        return None
    return measure


def text_off_picture(src: Path, ran: list[dict], lines: list[str]) -> list[str]:
    """A warning for each text that runs off the picture. `ok` and a 3x3 colour grid can't
    show a caption cut off at both sides (2026-12-02: filmcraft-lite's trials met it), so read
    the bounds type.create reports against the picture's size at that step."""
    size = picture_size(src) if any(s["id"].startswith("type.") for s in ran) else None
    if not size:
        return []
    w, h = size
    out = []
    for s, ln in zip(ran, lines):
        ident, params = s["id"], s["params"]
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
            out.append(f"warning: {s['_where']}: the text runs off the {w}x{h} picture (bounds {b}): "
                       f"make it smaller (size={max(fit, 1)} fits the width) or move x,y, and run again")
    return out


PATH_PARAMS = {"path", "paths", "file", "files", "src", "source", "image", "profile", "lut", "shapePath"}


def step_inputs(steps: list[dict]) -> list[Path]:
    """Every file the steps read (place's picture, file.placeEmbedded path=, a LUT file ...): the
    existing files named by a path-like param, or by any text with a '/' in it. OUT must be none of
    them (review of bdf27bd: OUT == a placed logo, with --replace, overwrote the logo). A layer
    called prev.png is not one (verifier of the first fix: it refused a valid --replace)."""
    found = []

    def walk(v, key):
        if isinstance(v, dict):
            for k, x in v.items():
                walk(x, k)
        elif isinstance(v, list):
            for x in v:
                walk(x, key)
        elif isinstance(v, str) and 0 < len(v) < 4096 and "\n" not in v and (key in PATH_PARAMS or "/" in v):
            try:
                p = Path(v).expanduser().resolve()
                if p.is_file():
                    found.append(p)
            except (OSError, RuntimeError, ValueError):
                pass
    for s in steps:
        walk(s["params"], None)
    return found


def redacted(steps: list[dict]) -> bool:
    return any(s.get("_word") == "redact" for s in steps)


# Steps that bring back pixels from before a redact (verifier of the third fix: `history.selectState
# state=0` or two `edit.undo` after `redact` saved the face, reported as a clean redaction). The
# app's history, snapshots and clipboard all still hold the original, and so does what runs
# other steps (an action, a script, a batch). Refused after a redact line.
RESTORES = {"edit.undo", "edit.redo", "edit.fade", "edit.fillHistory", "edit.paste", "file.revert",
            "file.newFromClipboard", "paint.historyBrush", "paint.artHistoryBrush", "actions.setHistory",
            "layerComp.restoreLastDocumentState", "layer.videoLayers.restoreFrame",
            "layer.videoLayers.restoreAllFrames", "actions.play", "actions.conditional", "actions.recordAgain",
            "file.scripts.browse", "file.automate.batch", "image.applyDataSet"}
RESTORE_PREFIXES = ("history.", "snapshot.", "edit.pasteSpecial.")


def restores(ident: str, p: dict) -> bool:
    """Whether step IDENT with params P can bring back pixels from an earlier state."""
    if ident in RESTORES or ident.startswith(RESTORE_PREFIXES):
        return True
    if ident == "edit.fill" and p.get("contents") == "history":
        return True
    if ident == "path.stroke" and p.get("tool") in ("historyBrush", "artHistoryBrush"):
        return True
    paste = p.get("paste") if ident == "filter.vanishingPoint" else None  # no "layer": the clipboard
    return isinstance(paste, list) and any(not isinstance(x, dict) or "layer" not in x for x in paste)


def after_redact(steps: list[dict], chk: Problems, already: bool, originals) -> None:
    """Each step after the first redact (every step, when ALREADY) that brings back what it
    hides: history, the clipboard, what runs other steps, or reading the picture itself again."""
    seen = already
    originals = {Path(o) for o in originals}
    for s in steps:
        if s.get("_word") == "redact":
            seen = True
            continue
        if not seen:
            continue
        ident, where = s["id"], s["_where"]
        params = s["params"] if isinstance(s["params"], dict) else {}
        if restores(ident, params):
            chk.add(where, f'"{ident}" after a redact can bring back what it hides (history, snapshots and the '
                           "clipboard still hold the original): put it before the redact, or leave it out")
        elif reads := [f for f in step_inputs([s]) if f in originals]:
            name = s["_word"] if s.get("_word") else ident
            chk.add(where, f"{name} reads {reads[0].name} after a redact, which puts back what it hides: "
                           "put it before the redact")


METADATA_NOTE = "dropped the picture's metadata (EXIF, XMP): a camera's thumbnail in it shows what redact hides"
# what a camera or editor hides a copy of the whole photo in: an EXIF block (its IFD1 thumbnail and
# MakerNote previews) and an XMP packet (xmp:Thumbnails, base64 JPEG)
METADATA_MARKS = (b"Exif\0\0", b"<x:xmpmeta", b"http://ns.adobe.com/xap/1.0/", b"xmpGImg:image", b"Thumbnails>")


def scrub_redacted(pcraft: Path, suspect: set | None = None) -> list[str]:
    """A redacted picture must keep no copy of the original anywhere in the file. In the saved
    .pcraft (every redacted save goes through one): drop the document's EXIF and XMP (a camera's EXIF
    holds a thumbnail of the whole photo, its MakerNote previews; XMP can hold xmp:Thumbnails: the
    verifiers of the first two fixes found the face in each), its PSD resources and raw blocks (a
    PSD's thumbnail is one), every saved channel (an alpha channel copied from Red is the whole
    photo in grey), the Quick Mask and selection, every pattern (one defined from the photo is the
    area itself: document["patterns"], written into a .psd too) and the raw PSD data kept outside the
    layers, then the tiles and blobs nothing uses any more. History and snapshots are never saved,
    brushes live in the app's library, layer comps and notes hold no pixels; whatever is left that
    still holds pixels (a tile or blob used by anything but a layer's own pixels, which redact merged
    and pixelated, or a file in the bundle the manifest doesn't name) refuses the save: fail(), and
    nothing is written. SUSPECT (suspect_stores of the picture as the redact left it), when given,
    limits that to the stores from before the redact: a layer made after it (a caption, a placed
    logo) has its own cache and source, and those hold no original pixels (verifier of the third
    fix: they refused every caption after a redact). Rewrites PCRAFT in place; returns a note per
    thing dropped."""
    try:
        with zipfile.ZipFile(pcraft) as z:
            entries = [(i, z.read(i.filename)) for i in z.infolist()]
        data = dict((i.filename, b) for i, b in entries)
        man = json.loads(data["manifest.json"])
        doc = man["document"]
    except (OSError, KeyError, ValueError, TypeError, zipfile.BadZipFile):
        fail(f"{pcraft} can't be read back to drop what redact hides: nothing was saved (redact keeps no "
             "copy of what it hides; report this)")
    notes = []
    meta = doc.get("metadata") or {}
    if meta.get("exif") or meta.get("xmp") or meta.get("psd_resources") or meta.get("psd_global_blocks"):
        notes.append(METADATA_NOTE)
    if isinstance(doc.get("metadata"), dict):
        meta.update(exif=None, xmp=None, psd_resources=[], psd_global_blocks=[])
    chans = doc.get("channels") or []
    if chans:
        names = ", ".join(str(c.get("name")) for c in chans if isinstance(c, dict))
        notes.append(f"deleted {len(chans)} saved channel(s) ({names}): a channel can keep a grey copy of what "
                     "redact hides")
        doc["channels"] = []
    if doc.get("quick_mask"):
        notes.append("dropped the Quick Mask: it can keep a copy of what redact hides")
    for key in ("quick_mask", "selection"):
        if key in doc:
            doc[key] = None
    pats = doc.get("patterns") or []
    if pats:
        names = ", ".join(str(q.get("name")) for q in pats if isinstance(q, dict))
        notes.append(f"dropped {len(pats)} pattern(s) ({names}): a pattern can keep a copy of what redact hides")
        doc["patterns"] = []
    drop_psd_raw({k: v for k, v in doc.items() if k != "layers"})
    left = kept_pixels(man, data, suspect)
    if left:
        fail(f"redact can't clear {left}: it can keep a copy of what redact hides, so nothing was saved "
             "(delete it before the redact, or save a flat copy first: pc.py export IN copy.png)")
    text = json.dumps(man, separators=(",", ":"))
    tmp = pcraft.with_name(f".{pcraft.name}.part")
    with zipfile.ZipFile(tmp, "w") as z:
        for info, blob in entries:
            name = info.filename
            if name.startswith(("blobs/", "tiles/")) and name.split("/")[-1].split(".")[0] not in text:
                continue  # only what was dropped used it
            z.writestr(info, text.encode() if name == "manifest.json" else blob)
    os.replace(tmp, pcraft)
    return notes


def drop_psd_raw(v) -> None:
    """Every psd_raw in V set to null: PSD data kept as it came, which PhotoCraft writes back unread."""
    if isinstance(v, dict):
        for k, x in v.items():
            if k == "psd_raw":
                v[k] = None
            else:
                drop_psd_raw(x)
    elif isinstance(v, list):
        for x in v:
            drop_psd_raw(x)


# what a redacted document may keep in its tiles and blobs: its layers' own pixels, merged and
# pixelated by redact, and its colour profile (an ICC profile, no pixels: dropping it shifts colours)
KEPT_STORES = re.compile(r"layers\[\d+\]\.content\.surface\.tiles\[\d+\]\.hash|icc_profile")


def store_uses(man: dict, data: dict) -> list[tuple[str, str]]:
    """Every (place in the document, tile or blob name) of a .pcraft's manifest MAN, entries DATA."""
    stems = {n.split("/")[-1].split(".")[0] for n in data if n.startswith(("tiles/", "blobs/"))}
    found: list[tuple[str, str]] = []

    def walk(v, where: str) -> None:
        if isinstance(v, dict):
            for k, x in v.items():
                walk(x, f"{where}.{k}" if where else k)
        elif isinstance(v, list):
            for i, x in enumerate(v):
                walk(x, f"{where}[{i}]")
        elif isinstance(v, str) and v in stems:
            found.append((where, v))
    walk(man.get("document"), "")
    return found


def suspect_stores(pcraft: Path) -> set | None:
    """The tiles and blobs (content hashes) of the picture as a redact left it that are not its
    merged, redacted pixels: patterns, channels, metadata, anything from before the redact. A later
    store with one of these hashes is a copy of it. None when the file can't be read (then every
    store outside the layers' own pixels counts)."""
    try:
        with zipfile.ZipFile(pcraft) as z:
            data = {n: b"" for n in z.namelist()}
            man = json.loads(z.read("manifest.json"))
    except (OSError, KeyError, ValueError, TypeError, zipfile.BadZipFile):
        return None
    uses = store_uses(man, data)
    kept = {h for where, h in uses if KEPT_STORES.fullmatch(where)}
    return {h for where, h in uses if not KEPT_STORES.fullmatch(where)} - kept


def kept_pixels(man: dict, data: dict, suspect: set | None = None) -> str | None:
    """The first store in a .pcraft (manifest MAN, entries DATA by name) that can hold pixels
    redact didn't hide: a tile or blob used outside a layer's own pixels (only one of SUSPECT's,
    when given), or an entry the manifest doesn't name; None when there is none."""
    found = [where for where, h in store_uses(man, data)
             if not KEPT_STORES.fullmatch(where) and (suspect is None or h in suspect)]
    if found:
        return f"the document's {found[0]}"
    named = {v for k, v in man.items() if k != "document" and isinstance(v, str)}
    for name in data:
        if name not in named and name != "manifest.json" and not name.endswith("/") \
                and not name.startswith(("tiles/", "blobs/")):
            return f"{name} in the .pcraft"
    return None


def save_redacted(stage: Path, dst: Path, suspect: set | None = None, redacts=(), source: Path | None = None
                  ) -> list[str]:
    """STAGE, a redacted .pcraft, scrubbed (scrub_redacted, SUSPECT) and saved as DST in DST's format:
    its redacted areas checked against SOURCE (shown_again), written under a hidden .part name,
    its bytes read back (one that still holds an EXIF block or an XMP packet is deleted), then
    renamed to DST, so a refused save leaves DST as it was."""
    notes = scrub_redacted(stage, suspect)
    if source and redacts and (area := shown_again(source, stage, redacts)):
        fail(f"the redacted area {area} shows the original picture again after the redact, so nothing was "
             "saved (a step after the redact brought it back: leave it out, or put it before the redact)")
    part = dst.with_name(f".{dst.name}.part")
    try:
        if dst.suffix.lower() == ".pcraft":
            shutil.copyfile(stage, part)
        else:
            proc = run_cli("convert", str(stage), str(part), "--format", dst.suffix[1:].lower(), "--metadata", "none")
            if proc.returncode or not part.exists():
                err = [ln for ln in (proc.stderr or proc.stdout).strip().splitlines() if ln.strip()]
                fail((err[-1] if err else f"photocraft-cli exited {proc.returncode}").removeprefix("error: ")
                     + " (nothing was saved)")
            for ln in proc.stderr.splitlines():
                if ln.strip():
                    print(ln[:300])
            if any(m in part.read_bytes() for m in METADATA_MARKS):
                fail(f"PhotoCraft wrote metadata into {dst.name} after redact, so it was not saved (nothing was "
                     "saved): save as .png instead")
        os.replace(part, dst)
    finally:
        part.unlink(missing_ok=True)
    return notes


def netpbm_header(data: bytes) -> tuple[int, int, int, int, int]:
    """A PAM/PPM/PGM's width, height, samples per pixel, maxval and where its pixels start."""
    if data[:2] == b"P7":
        end = data.index(b"ENDHDR\n") + 7
        head = dict(line.split(" ", 1) for line in data[3:end - 7].decode().split("\n") if " " in line)
        return int(head["WIDTH"]), int(head["HEIGHT"]), int(head["DEPTH"]), int(head.get("MAXVAL", "255")), end
    if data[:2] in (b"P6", b"P5"):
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
        return fields[0], fields[1], 3 if data[:2] == b"P6" else 1, fields[2], i + 1
    fail("unexpected image data from photocraft-cli")


def area_pixels(data: bytes, x: int, y: int, w: int, h: int) -> tuple[tuple[int, int], list[tuple]]:
    """A PAM's size, and the RGBA of each pixel in the area X Y W H (clipped to the picture)."""
    width, height, depth, maxval, end = netpbm_header(data)
    size = 2 if maxval > 255 else 1
    px = []
    for yy in range(max(0, y), min(height, y + h)):
        for xx in range(max(0, x), min(width, x + w)):
            at = end + (yy * width + xx) * depth * size
            v = [int.from_bytes(data[at + k * size:at + (k + 1) * size], "big") * 255 // maxval
                 for k in range(depth)]
            px.append((v[0], v[0], v[0], v[1] if depth == 2 else 255) if depth < 3
                      else (*v[:3], v[3] if depth > 3 else 255))
    return (width, height), px


def shown_again(source: Path, final: Path, redacts) -> str | None:
    """The first redacted area (REDACTS: (x, y, w, h) and the .pcraft as that redact left it) where
    FINAL shows SOURCE's pixels again: of the pixels the redact changed and a later step changed
    again, most back as they were (a caption's outline can match a few, by colour). Areas whose
    picture changed size are not compared (nothing lines up)."""
    with tempfile.TemporaryDirectory(prefix="pc-", dir="/tmp") as tmp:
        flat: dict = {}

        def pam(path: Path) -> bytes:
            if path not in flat:
                out = Path(tmp) / f"{len(flat)}.pam"
                APP.cli("convert", str(path), str(out))
                flat[path] = out.read_bytes()
            return flat[path]
        for (x, y, w, h), at in redacts:
            (s_size, src), (a_size, hid), (f_size, now) = (area_pixels(pam(p), x, y, w, h)
                                                          for p in (source, at, final))
            if not s_size == a_size == f_size:
                continue
            again = [i for i, (a, b, c) in enumerate(zip(src, hid, now)) if a != b and c != b]
            back = sum(1 for i in again if now[i] == src[i])
            if back >= 16 and back * 2 > len(again):
                return f"{x},{y} {w}x{h}"
    return None


OUT_SUFFIXES = (".pcraft", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".psd", ".gif", ".bmp")


def cmd_run(src: str, dst: str, steps_path: str) -> None:
    src_p = resolve(src, Path.cwd(), "IN")
    dst_p = Path(dst).expanduser().resolve()
    if not dst_p.exists():  # ending, folder, sandbox: before the steps
        out_path(dst, [src_p], OUT_SUFFIXES)
    size = picture_size(src_p) or fail(f"PhotoCraft can't open {src_p}")
    read: list = []
    steps = load_steps(read_steps(steps_path), "saved", size, headless_measure(src_p), read, originals=[src_p])
    # never IN nor a picture the steps read (named first: --replace can't help), then an existing OUT
    guard_outputs([dst_p], [src_p, *read])
    out_path(dst, [src_p], OUT_SUFFIXES)
    if not redacted(steps):
        run_part(src_p, steps, dst_p)
        print(f"saved {dst_p}")
        return
    # A redacted picture is made in parts, each in its own photocraft-cli: up to and including the
    # redact lines, then the rest. Each part that ends in a redact is saved as a .pcraft and scrubbed
    # of every copy of the original (metadata thumbnails, saved channels, patterns, stores the
    # redact couldn't clear) before the next part opens it, so no step after a redact can reach the
    # original: the history, snapshots and clipboard that held it went with the process. Then the
    # areas are checked against IN and the last part is written as OUT (save_redacted).
    stage_dir = Path(tempfile.mkdtemp(prefix="pc-", dir="/tmp"))
    try:
        cur, suspect, redacts, notes = src_p, set(), [], []
        for k, part in enumerate(redact_parts(steps)):
            if k and all(s["id"].startswith(("ui.", "app.")) for s in part):
                print(f"note: skipped {len(part)} ui./app. step(s): they only work in the open app")
                continue
            out = stage_dir / f"part{k}.pcraft"
            run_part(cur, part, out)
            cur = out
            if part[-1].get("_word") == "redact":
                found = suspect_stores(out)
                suspect = None if found is None or suspect is None else suspect | found
                notes += scrub_redacted(out)  # all of it is from before the redact
                areas = {s["_where"]: s["_area"] for s in part if s.get("_area")}
                redacts += [(area, out) for area in areas.values()]
        # an area is checked when steps ran after its redact
        notes += save_redacted(cur, dst_p, suspect, [r for r in redacts if r[1] != cur], src_p)
        for note in dict.fromkeys(notes):
            print("ok  " + note)
    finally:
        shutil.rmtree(stage_dir, ignore_errors=True)
    print(f"saved {dst_p}")


def redact_parts(steps: list[dict]) -> list[list[dict]]:
    """STEPS cut after each run of redact lines: the parts run one after another."""
    parts: list[list[dict]] = [[]]
    for i, s in enumerate(steps):
        parts[-1].append(s)
        nxt = steps[i + 1] if i + 1 < len(steps) else None
        if s.get("_word") == "redact" and nxt is not None and nxt.get("_word") != "redact":
            parts.append([])
    return parts


def run_part(src: Path, steps: list[dict], out: Path) -> None:
    """photocraft-cli runs STEPS (but ui./app. ones) on SRC and saves OUT; a failure exits."""
    args = ["run", str(src)]
    ran = [s for s in steps if not s["id"].startswith(("ui.", "app."))]
    for s in ran:
        args += ["--cmd", s["id"], "--params", json.dumps(s["params"])]
    proc = run_cli(*args, "--out", str(out))
    report_run(src, steps, ran, proc)
    if not out.exists():
        fail(f"PhotoCraft reported success but {out} was not written")


def report_run(src_p: Path, steps: list[dict], ran: list[dict], proc) -> None:
    """Each step's line, the warnings; on a failed step, its line and exit 1."""
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    for ln in lines:
        print("ok  " + ln[:200])
    for warn in text_off_picture(src_p, ran, lines):
        print(warn)
    for ln in proc.stderr.splitlines():
        if ln.strip():
            print(ln[:300])
    if len(ran) < len(steps):
        print(f"note: skipped {len(steps) - len(ran)} ui./app. step(s): they only work in the open app")
    if proc.returncode != 0:
        where = ran[len(lines)]["_where"] if len(lines) < len(ran) else ran[-1]["_where"]
        print(f"FAILED at {where}: fix that line and run again (nothing was saved)")
        sys.exit(1)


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
    outdir, files = Path(args[1]).expanduser().resolve(), args[2:]
    # read once: '-' (stdin) can't be read again by each picture's run, so each gets the text on its stdin
    text = read_steps(args[0])
    load_steps(text, "run")  # every problem once, before any picture
    outdir.mkdir(parents=True, exist_ok=True)
    done = failed = 0
    for f in files:
        src = Path(f).expanduser().resolve()
        dst = outdir / f"{src.stem}.{ext}"
        if dst.exists():
            print(f"skipped {src.name}: {dst} exists (the user's files are never overwritten)")
            continue
        proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "run", str(src), str(dst), "-"],
                              input=text, capture_output=True, text=True)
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
    src_p = resolve(src, Path.cwd(), "IN")
    dst_p = out_path(dst, [src_p])  # any ending convert knows; never IN; an existing OUT only with --replace
    proc = run_cli("convert", str(src_p), str(dst_p))
    if proc.returncode:
        err = [ln for ln in (proc.stderr or proc.stdout).strip().splitlines() if ln.strip()]
        fail((err[-1] if err else f"photocraft-cli exited {proc.returncode}").removeprefix("error: "))
    for ln in proc.stderr.splitlines():
        if ln.strip():
            print(ln[:300])
    print(f"saved {dst_p}")


# ---------- the live app ----------
# lite's Control keeps the state folder (port, token file); PhotoCraft takes the token from a file
# and wants an `auth` frame first, so requests after it carry no token.

def cmd_start(port: int) -> None:
    running = CTL.port()
    if not (running and CTL.port_open(running)):  # a new app has read and redacted nothing yet
        inputs_file().unlink(missing_ok=True)
        forget_redacted()
    CTL.start(APP, lambda port: ["--control", str(port), *read_roots(), "--automation-write-root", str(HOME)],
              None, port, token_arg=lambda path: ["--control-token-file", path])


def read_roots() -> list[str]:
    """The app's --automation-read-root flags: home and /tmp, all the Flatpak sees; a native app also
    gets / (it reaches what you can, and the tool lets any path through: open, place), 2026-12-03.
    Read roots repeat and are searched in order; there is one write root, home on every install."""
    roots = [str(HOME), "/tmp"] + ([] if APP.sandboxed() else ["/"])
    return [a for r in roots for a in ("--automation-read-root", r)]


def in_write_root(p) -> bool:
    """Is p under the live app's write root, your home folder (given on every install)? Saves
    elsewhere are written in the cache and moved. Not lite's in_sandbox(home_only=True): natively that
    says yes to every path, but the write root is still home (2026-12-03)."""
    try:
        p = Path(os.path.expanduser(str(p))).resolve()
    except (OSError, RuntimeError, ValueError):
        return False
    home = Path.home()
    return any(r == p or r in p.parents for r in (home, home.resolve()))


def inputs_file() -> Path:
    return CTL.dir / "inputs.json"


def redacted_file() -> Path:
    """There while the open app has run a redact: save then drops the picture's metadata. It holds
    what the redacts left (read_redacted)."""
    return CTL.dir / "redacted"


def forget_redacted() -> None:
    redacted_file().unlink(missing_ok=True)
    shutil.rmtree(stage_folder() / "redacts", ignore_errors=True)


def read_redacted() -> dict:
    """The open app's redacts: `suspect` (suspect_stores of the copies saved right after them;
    None: unknown, so every store outside the layers counts), `redacts` ([[x, y, w, h], copy]) and
    `source` (the picture the app had open)."""
    try:
        d = json.loads(redacted_file().read_text())
        if isinstance(d, dict) and isinstance(d.get("redacts"), list):
            return d
    except (OSError, ValueError):
        pass
    return {"suspect": None, "redacts": [], "source": None}


def stage_folder() -> Path:
    """Where the app writes what the tool moves on: it writes only in home (its write root)."""
    return CTL.dir if in_write_root(CTL.dir) else HOME / ".cache" / "photocraft-lite"


def note_redaction(live, areas: list, source) -> None:
    """Right after a live redact: a copy of the picture as it left it (file.saveACopy), whose
    stores from before the redact are the only ones save then refuses, kept flat (no metadata) for
    save to check the areas against. Without the copy every store outside the layers counts."""
    d = read_redacted()
    folder = stage_folder() / "redacts"
    copy, flat = folder / f".redact-{os.getpid()}.pcraft", folder / f"redact-{len(d['redacts'])}.png"
    folder.mkdir(parents=True, exist_ok=True)
    try:
        live.step("file.saveACopy", {"path": str(copy)})
    except Failed:
        pass
    found = suspect_stores(copy) if copy.exists() else None
    if copy.exists():
        run_cli("convert", str(copy), str(flat), "--format", "png", "--metadata", "none")
        copy.unlink()  # it still holds what the redact hides (metadata, patterns ...)
    old = d.get("suspect", [])
    d["suspect"] = None if found is None or old is None else sorted(set(old) | found)
    if flat.exists():
        d["redacts"] += [[list(a), str(flat)] for a in areas]
    d["source"] = d.get("source") or source
    redacted_file().write_text(json.dumps(d))


def remember_inputs(paths) -> None:
    """The files the open app has read (open FILE, a do step's place), so save never writes over one."""
    known = [str(p) for p in live_inputs()]
    known += [str(p) for p in paths if str(p) not in known]
    try:
        CTL.dir.mkdir(parents=True, exist_ok=True)
        inputs_file().write_text(json.dumps(known))
    except OSError:
        pass


def live_inputs() -> list[Path]:
    try:
        return [Path(p) for p in json.loads(inputs_file().read_text())]
    except (OSError, ValueError, TypeError):
        return []


class Live:
    def __init__(self) -> None:
        CTL.connect()
        try:
            CTL.call("auth", {"token": CTL.token}, token_key=None)
        except Failed:
            fail("PhotoCraft refused the token: run photocraft-lite quit, then photocraft-lite start")

    def call(self, method: str, params: dict):
        return CTL.call(method, params, token_key=None)

    def step(self, name: str, params: dict):
        if name.startswith(("ui.", "app.", "jobs.")):
            return self.call(name, params)
        return self.call("engine.execute", {"command": name, "params": params})


def show(name: str, request) -> bool:
    """Run request() and print `ok  NAME result`, or `ERR NAME: why`."""
    try:
        res = json.dumps(request())
    except Failed as e:
        print(f"ERR {name}: {str(e)[:300]}")
        return False
    print(f"ok  {name}" + ("" if res == "null" else f" {res[:200]}"))
    return True


def cmd_do(args: list[str]) -> None:
    """do STEPS (a file, -, or the steps), or do ID [key=value ... | '{json}']: one command."""
    live = Live()
    try:
        res = live.step("document.inspect", {}) or {}
    except Failed:
        res = {}
    if not (isinstance(res, dict) and {"width", "height"} <= set(res)):
        fail("no picture is open: run photocraft-lite open FILE first")
    size = (res["width"], res["height"])
    source = res.get("path") if isinstance(res.get("path"), str) and res.get("path") else None

    def measure(text: str, font: str):  # made in the app and undone at once
        try:
            r = live.step("type.create", {"x": 0, "y": 500, "text": text, "font": font, "size": 100})
        except Failed:
            return None
        live.step("edit.undo", {})
        return bounds_at_100((r or {}).get("bounds"), 500)
    read: list = []
    was = redacted_file().exists()
    steps = load_steps(read_steps(" ".join(args)), "run", size, measure, read, redacted_before=was,
                       originals=[Path(source)] if source else [])
    remember_inputs(read)
    if redacted(steps) and not was:
        CTL.dir.mkdir(parents=True, exist_ok=True)
        redacted_file().write_text(json.dumps({"suspect": [], "redacts": [], "source": source}))
    areas: dict = {}
    for i, s in enumerate(steps, 1):
        if not show(s["id"], lambda: live.step(s["id"], s["params"])):
            print(f"FAILED at {s['_where']} ({i} of {len(steps)}); steps before it stay applied"
                  + ("" if was or redacted(steps[:i]) else " (undo: photocraft-lite do edit.undo)"))
            sys.exit(1)
        if s.get("_area"):
            areas[s["_where"]] = s["_area"]
        if areas and (i == len(steps) or steps[i].get("_word") != "redact"):
            note_redaction(live, list(areas.values()), source)
            areas = {}


def cmd_open(path: str) -> None:
    p = resolve(path, Path.cwd(), "FILE")
    remember_inputs([p])  # before the app has it: save must never write over it
    if not show("open", lambda: Live().call("app.open", {"path": str(p)})):
        sys.exit(1)


def cmd_layers() -> None:
    try:
        res = Live().step("layer.list", {"flat": True})
    except Failed as e:
        print(f"ERR layer.list: {str(e)[:300]}")
        sys.exit(1)
    for layer in res["layers"]:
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
    guard_outputs([dest], live_inputs())  # before asking the app anything
    live = Live()
    inputs = live_inputs()
    try:  # the picture the app has open, even one opened in its window
        doc = live.step("document.inspect", {}) or {}
        if isinstance(doc, dict) and isinstance(doc.get("path"), str) and doc["path"]:
            inputs.append(Path(doc["path"]))
    except Failed:
        pass
    guard_outputs([dest], inputs)  # never a file the app read; an existing one only with --replace
    inside = in_write_root(dest.parent)
    # the app writes only in home (its write root, on every install)
    stage = stage_folder()
    # after a redact the app saves a .pcraft, scrubbed of every copy of the original, then saved as OUT
    hide = method == "app.save" and redacted_file().exists()
    target = stage / "out" / f".redacted-{os.getpid()}.pcraft" if hide else dest if inside else stage / "out" / dest.name
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        if not show(label, lambda: live.call(method, {**params, "path": str(target)})):
            sys.exit(1)
        if hide:
            d = read_redacted()
            suspect = None if d.get("suspect") is None else set(d["suspect"])
            redacts = [(tuple(a), Path(c)) for a, c in d["redacts"] if Path(c).exists()]
            for note in save_redacted(target, dest, suspect, redacts, Path(d["source"]) if d.get("source") else None):
                print("ok  " + note)
        elif not inside:
            shutil.move(str(target), str(dest))
    finally:
        if hide:
            target.unlink(missing_ok=True)
    print(f"saved {dest}")


def cmd_shot(out: str) -> None:
    write_via_home(out, "ui.screenshot", {"focus": False}, "screenshot")


def cmd_save(out: str) -> None:
    write_via_home(out, "app.save", {}, "save")


def cmd_quit() -> None:
    try:
        Live().call("app.quit", {})
    except (SystemExit, Failed):
        pass
    CTL.forget()
    inputs_file().unlink(missing_ok=True)
    forget_redacted()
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
    try:
        main(sys.argv[1:])
    except Failed as e:
        fail(str(e))
