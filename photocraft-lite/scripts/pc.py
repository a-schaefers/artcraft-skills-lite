#!/usr/bin/env python3
"""pc.py: drive PhotoCraft (the ArtCraft Flatpak) with short commands.

Built for small models: every subcommand prints a few plain lines, exits 0 on
success and 1 on failure, and never needs anything but Python 3.11+ and the
Flatpak `ai.storyteller.photocraft`. Run `pc.py help` for the list.
"""
from __future__ import annotations

import json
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
STATE_DIR = HOME / ".cache" / "photocraft-lite"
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
  export IN OUT           save a flat copy (.pcraft to .png, .jpg, ...)

Edit in the open app (when the user wants to watch)
  start                   launch PhotoCraft with remote control on
  open FILE               open a picture in it
  do STEPS                run steps on the open picture
  do ID ['JSON']          run one command on the open picture
  layers                  the open picture's layers, top first
  shot OUT.png            screenshot of the window
  save OUT                save the open picture (.pcraft keeps layers; .png is flat)
  quit                    close PhotoCraft (unsaved work is lost)

STEPS is a .json file, or the JSON itself in quotes: a list of [command, params]
pairs, for example:
  [["image.imageSize", {"width": 800, "height": 600}],
   ["layer.selectTop", {}]]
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

def read_steps(path: str) -> list:
    """A steps file, '-' for stdin, or the JSON list itself (starts with '[')."""
    try:
        if path.lstrip().startswith("["):
            text = path
        elif path == "-":
            text = sys.stdin.read()
        else:
            text = Path(path).read_text()
        steps = json.loads(text)
    except (OSError, json.JSONDecodeError) as e:
        fail(f"can't read steps: {e}")
    if not isinstance(steps, list):
        fail("steps must be a JSON list of [command, params] pairs")
    out = []
    for i, s in enumerate(steps, 1):
        if isinstance(s, str):
            s = [s, {}]
        if not (isinstance(s, list) and 1 <= len(s) <= 2 and isinstance(s[0], str)):
            fail(f"step {i} is not [command, params]: {json.dumps(s)}")
        out.append((s[0], s[1] if len(s) == 2 else {}))
    return out


def cmd_run(src: str, dst: str, steps_path: str) -> None:
    src_p, dst_p = Path(src).expanduser().resolve(), Path(dst).expanduser().resolve()
    if not src_p.exists():
        fail(f"no such file: {src_p}")
    if src_p == dst_p:
        fail("OUT is the same file as IN: pick a new name, the original is never overwritten")
    args = ["run", str(src_p)]
    skipped = 0
    for name, params in read_steps(steps_path):
        if name.startswith(("ui.", "app.")):
            skipped += 1
            continue
        args += ["--cmd", name, "--params", json.dumps(params)]
    args += ["--out", str(dst_p)]
    proc = cli(*args, check=False)
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    for ln in lines:
        print("ok  " + ln[:200])
    for ln in proc.stderr.splitlines():
        if ln.strip():
            print(ln[:300])
    if skipped:
        print(f"note: skipped {skipped} ui./app. step(s): they only work in the open app")
    if proc.returncode != 0:
        print(f"FAILED at step {len(lines) + 1}: fix that step and run again")
        sys.exit(1)
    print(f"saved {dst_p}")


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
    if len(args) == 1 and (args[0].endswith(".json") or args[0] == "-" or args[0].lstrip().startswith("[")):
        steps = read_steps(args[0])
    else:
        try:
            steps = [(args[0], json.loads(args[1]) if len(args) > 1 else {})]
        except json.JSONDecodeError as e:
            fail(f"params are not JSON: {e}")
    live = Live()
    for i, (name, params) in enumerate(steps, 1):
        if not show(live.step(name, params), name):
            print(f"FAILED at step {i} of {len(steps)}; steps before it stay applied (undo: pc.py do edit.undo)")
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
    target = dest if inside else STATE_DIR / "out" / dest.name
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
    need = {"find": 1, "params": 1, "stats": 1, "seeds": 1, "run": 3, "export": 2, "open": 1, "shot": 1,
            "save": 1}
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
            fail("do takes STEPS.json, or a command id and optional JSON params")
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
