"""Tests for craft-anything-lite's ca.py, against the real Craft Anything Flatpak.

    python3 -m unittest tests.test_ca

Skipped entirely when the Flatpak ai.storyteller.craft-anything isn't installed. Every input is generated
here into a temp folder (nothing is read from or written to tests/fixtures): a zip of a red 16x16 PNG, a
blue 32x8 PNG and a 0.5 s WAV; a Godot 4.2 pack holding them; a SQLite save; two small programs compiled
from C that differ in one function and one string (those tests skip without gcc). Craft Anything has no
remote control, so there is no live test (CA_LIVE is not used).
"""
import hashlib
import importlib.util
import math
import os
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CA = ROOT / "craft-anything-lite" / "scripts" / "ca.py"
sys.path.insert(0, str(ROOT / "shared"))
import lite  # noqa: E402

RED, BLUE = (255, 0, 0), (0, 0, 255)
SOURCE = r'''#include <stdio.h>
#include <string.h>
static const char *GREETING = "Hello from MyGame build VERSION";
int score(int a){ return SCORE; }
int main(int c, char**v){ printf("%s %d\n", GREETING, score(c)); if(c>1 && strcmp(v[1],"--fps")==0) puts("fps: 60"); return 0; }
'''


def have_app() -> bool:
    return shutil.which("flatpak") is not None and subprocess.run(
        ["flatpak", "info", "ai.storyteller.craft-anything"], capture_output=True).returncode == 0


def ca(*args, cwd=None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CA), *map(str, args)], capture_output=True, text=True,
                          timeout=600, cwd=cwd)


def load_ca():
    """ca.py as a module, for checks that need no app."""
    spec = importlib.util.spec_from_file_location("ca_under_test", CA)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def godot_pack(files) -> bytes:
    """A Godot 4 pack (format 2) holding [(res:// path, bytes)]."""
    parts = []
    for p, data in files:
        pb = p.encode()
        parts.append((pb + b"\0" * ((4 - len(pb) % 4) % 4), data))
    head = b"GDPC" + struct.pack("<IIIII", 2, 4, 2, 0, 0)
    base = len(head) + 8 + 64 + 4 + sum(4 + len(pb) + 36 for pb, _ in parts)
    table, blob = b"", b""
    for pb, data in parts:
        table += struct.pack("<I", len(pb)) + pb + struct.pack("<QQ", len(blob), len(data)) + \
            hashlib.md5(data).digest() + struct.pack("<I", 0)
        blob += data
    return head + struct.pack("<Q", base) + b"\0" * 64 + struct.pack("<I", len(parts)) + table + blob


def make_inputs(d: Path) -> None:
    (d / "notes.md").write_text("# my notes\n")
    (d / "red.png").write_bytes(lite.encode_png(16, 16, [RED] * 256))
    (d / "blue.png").write_bytes(lite.encode_png(32, 8, [BLUE] * 256))
    half = [RED] * 256
    half[:64] = [BLUE] * 64
    (d / "red2.png").write_bytes(lite.encode_png(16, 16, half))
    with wave.open(str(d / "beep.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * 440 * i / 8000)))
                               for i in range(4000)))
    with zipfile.ZipFile(d / "assets.zip", "w") as z:
        z.write(d / "red.png", "textures/red.png")
        z.write(d / "blue.png", "textures/blue.png")
        z.write(d / "beep.wav", "sounds/beep.wav")
        z.writestr("readme.txt", "My Game assets v1\n")
    with zipfile.ZipFile(d / "assets2.zip", "w") as z:
        z.write(d / "red.png", "textures/red.png")
        z.write(d / "beep.wav", "sounds/beep.wav")
        z.writestr("readme.txt", "My Game assets v2\n")
        z.writestr("levels/one.json", '{"level": 1}')
    (d / "game.pck").write_bytes(godot_pack([
        ("res://textures/red.png", (d / "red.png").read_bytes()), ("res://sounds/beep.wav", (d / "beep.wav").read_bytes()),
        ("res://project.godot", b'config_version=5\n[application]\nconfig/name="My Game"\n')]))
    db = sqlite3.connect(d / "save.db")
    db.execute("create table players(id integer primary key, name text, score int)")
    db.executemany("insert into players(name, score) values(?, ?)", [("ann", 120), ("bob", 95)])
    db.commit()
    db.close()
    shutil.copy(d / "save.db", d / "save2.db")
    db = sqlite3.connect(d / "save2.db")
    db.execute("insert into players(name, score) values('cy', 10)")
    db.execute("create table inventory(item text)")
    db.commit()
    db.close()
    if shutil.which("gcc"):
        for name, version, score in (("hello", "1.2", "a*3+1"), ("hello2", "1.3", "a*4+2")):
            (d / f"{name}.c").write_text(SOURCE.replace("VERSION", version).replace("SCORE", score))
            subprocess.run(["gcc", "-O1", "-o", str(d / name), str(d / f"{name}.c")], check=True)


@unittest.skipUnless(have_app(), "Craft Anything Flatpak not installed")
class Headless(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="ca-test-"))
        make_inputs(cls.d)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, True)

    def setUp(self):
        self.out = Path(tempfile.mkdtemp(prefix="ca-out-"))
        self.addCleanup(shutil.rmtree, self.out, True)

    def test_help_lists_every_command(self):
        out = ca().stdout
        for cmd in ("make", "check", "look", "kinds", "commands", "params"):
            self.assertIn(f"  {cmd}", out)

    def test_a_report_says_what_is_inside_a_zip_and_a_godot_pack(self):
        rep = self.out / "r.md"
        r = ca("make", "deep\nquestion What is in my packs?\ntriage assets.zip\nlist\nlist game.pck find=png", rep,
               cwd=self.d)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("assets.zip is a ZIP archive.", r.stdout)
        self.assertIn("textures/blue.png  (png, 78 B)", r.stdout)
        self.assertIn("Godot pack", r.stdout)
        self.assertIn("engine version 4.2.0", r.stdout)
        self.assertIn(f"saved {rep} (report:", r.stdout)
        text = rep.read_text()
        for part in ("**Question:** What is in my packs?", "## What we found", "## Details", "### line 4: list assets.zip",
                     "- sounds/beep.wav", "### line 5: list game.pck (find png)", "- textures/red.png", "## Evidence ledger"):
            self.assertIn(part, text)
        self.assertNotIn("project.godot  (", text)  # find=png left it out
        self.assertIn("3 detail sections (one per plan line)", ca("look", rep).stdout)

    def test_extract_takes_out_exact_files_into_a_folder(self):
        dst = self.out / "assets"
        r = ca("make", "deep\nextract assets.zip only=.png into=zip\nextract game.pck into=godot\n"
                       "extract game.pck only=.png into=textures", dst, cwd=self.d)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("2 file(s) into OUT/zip", r.stdout)
        self.assertIn("3 file(s) into OUT/godot", r.stdout)
        w, h, px = lite.decode_png((dst / "zip" / "textures" / "red.png").read_bytes())
        self.assertEqual((w, h, px[0], px[-1]), (16, 16, RED, RED))
        w, h, px = lite.decode_png((dst / "zip" / "textures" / "blue.png").read_bytes())
        self.assertEqual((w, h, set(px)), (32, 8, {BLUE}))
        self.assertFalse((dst / "zip" / "sounds").exists())  # only=.png
        self.assertTrue((dst / "textures" / "red.png").is_file())  # not textures/textures/red.png
        self.assertEqual((dst / "godot" / "sounds" / "beep.wav").read_bytes(), (self.d / "beep.wav").read_bytes())
        self.assertIn("config/name", (dst / "godot" / "project.godot").read_text())
        self.assertIn("## Details", (dst / "report.md").read_text())
        look = ca("look", dst).stdout
        self.assertIn("zip/textures/blue.png: a PNG picture, 32x8", look)
        self.assertIn("godot/sounds/beep.wav: a WAV sound, length 0.50 s", look)
        self.assertEqual([p.name for p in self.out.iterdir()], ["assets"])  # no .part folder left

    def test_a_folder_named_like_the_staging_folder_is_left_alone(self):
        theirs = self.out / ".results.part"
        theirs.mkdir()
        (theirs / "keep.txt").write_text("the user's")
        r = ca("make", "deep\nextract assets.zip only=readme", self.out / "results", cwd=self.d)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual((theirs / "keep.txt").read_text(), "the user's")
        self.assertTrue((self.out / "results" / "readme.txt").is_file())
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), [".results.part", "results"])

    def test_into_is_a_folder_inside_out(self):
        for into in (self.out / "abs", "../escape", "~/Documents", "a/../../escape"):
            r = ca("check", f"deep\nextract assets.zip into={into}", cwd=self.d)
            self.assertEqual(r.returncode, 1, f"{into}: {r.stdout}")
            self.assertIn(f'into= is a folder name inside OUT (e.g. into=textures), not "{into}"', r.stdout)
        for into in (self.out / "abs", "../escape"):
            r = ca("make", f"deep\nextract assets.zip into={into}", self.out / "x", cwd=self.d)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("nothing was saved", r.stdout)
            self.assertEqual(list(self.out.iterdir()), [])  # nothing written beside OUT either
        r = ca("check", "deep\nextract assets.zip into=zip/textures", cwd=self.d)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_saves_and_their_differences(self):
        r = ca("make", "deep\nsqlite save.db\ndiff save.db save2.db\ndiff assets.zip assets2.zip\n"
                       "diff red.png red2.png", "-", cwd=self.d)
        self.assertEqual(r.returncode, 0, r.stdout)
        for text in ("table players: 2 rows (id integer, name text, score int)", "1 | ann | 120", "2 | bob | 95",
                     "+ table inventory (0 rows)", "~ table players: rows 2 -> 3", "+ levels/one.json",
                     "- textures/blue.png", "~ readme.txt", "25.0% of the pixels differ", "changed area: x 0-15, y 0-3",
                     "nothing saved (OUT was -)"):
            self.assertIn(text, r.stdout)

    @unittest.skipUnless(shutil.which("gcc"), "needs gcc to build the test programs")
    def test_a_program_its_strings_code_and_a_new_build(self):
        rep = self.out / "p.html"
        r = ca("make", "deep\noverview hello\nstrings find=MyGame\nimports\nfunction score\nfind fps\n"
                       "diff hello hello2\nfinding Build 1.3 changes score() confidence=derived", rep, cwd=self.d)
        self.assertEqual(r.returncode, 0, r.stdout)
        for text in ("libraries: libc.so.6", "nx True, pie True", '"Hello from MyGame build 1.2"  used by main',
                     "printf  (libc.so.6)", "rdi + rdi * 2 + 1", 'string 0x', '"fps: 60"  used by main',
                     "~ score: 5 -> 8 bytes", "~ main:", "(strings differ)", "1 findings"):
            self.assertIn(text, r.stdout)
        page = rep.read_text()
        self.assertIn("<h2>Details</h2>", page)
        self.assertIn("Build 1.3 changes score()", page)
        self.assertIn("line 7: diff hello -&gt; hello2", page)

    @unittest.skipUnless(shutil.which("gcc"), "needs gcc to build the test programs")
    def test_run_needs_allow_run_and_shows_what_it_prints(self):
        r = ca("make", "run hello args=--fps", "-", cwd=self.d)
        self.assertIn("needs the line `allow-run`", r.stdout)
        r = ca("make", "allow-run\nrun hello args=--fps", "-", cwd=self.d)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("| fps: 60", r.stdout)
        self.assertIn("Exit code 0.", r.stdout)

    def test_every_mistake_is_reported_before_running(self):
        rep = self.out / "x.md"
        r = ca("make", "lsit assets.zip\nlist nothere.zip\nsqlite red.png\nstrings assets.zip limt=5\n"
                       "extract assets.zip\nstep core_target_triage pth=red.png\n"
                       "step core_archive_show path=assets.zip if_tampered=maybe\nstep rebuild_start request=x\n"
                       "step core_report_write path=/tmp/y.md\nreport everything", rep, cwd=self.d)
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED: 11 problem(s)", r.stdout)
        for text in ("which needs Deep mode: put the line `deep`", 'did you mean "list"', "no such file",
                     "sqlite reads sqlite, and red.png is a PNG picture", 'did you mean "limit"',
                     "extract writes files: make OUT a folder", 'did you mean "path"',
                     "if_tampered must be one of: fail, continue", 'leave out "rebuild_start"',
                     'leave out "core_report_write"', "the report is OUT", "nothing was saved"):
            self.assertIn(text, r.stdout)
        self.assertFalse(rep.exists())

    def test_clean_room_is_the_default(self):
        r = ca("make", "triage assets.zip", self.out / "c.md", cwd=self.d)
        self.assertEqual(r.returncode, 1)
        self.assertIn("only for files the user owns or has permission to inspect", r.stdout)
        self.assertFalse((self.out / "c.md").exists())

    def test_an_existing_out_needs_replace_and_inputs_are_never_overwritten(self):
        rep, plan = self.out / "o.json", "deep\ntriage red.png"
        r = ca("make", plan, rep, cwd=self.d)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("evidence records", r.stdout)
        self.assertIn('"records"', rep.read_text())
        self.assertIn("already exists: pick a new name (or add --replace", ca("make", plan, rep, cwd=self.d).stdout)
        self.assertEqual(ca("make", plan, rep, "--replace", cwd=self.d).returncode, 0)
        before = (self.d / "assets.zip").read_bytes()
        r = ca("make", "deep\nlist assets.zip", self.d / "assets.zip", "--replace", cwd=self.d)
        self.assertIn("can't save .zip", r.stdout)
        r = ca("make", "deep\ntext notes.md", self.d / "notes.md", "--replace", cwd=self.d)
        self.assertIn("OUT is one of the input files", r.stdout)
        self.assertEqual((self.d / "notes.md").read_text(), "# my notes\n")
        mine = self.out / "mine"
        mine.mkdir()
        (mine / "keep.txt").write_text("the user's")
        r = ca("make", "deep\nextract assets.zip", mine, "--replace", cwd=self.d)
        self.assertIn("a folder this tool didn't make", r.stdout)
        self.assertEqual((mine / "keep.txt").read_text(), "the user's")
        self.assertEqual((self.d / "assets.zip").read_bytes(), before)

    def test_lookups(self):
        self.assertIn("game_unity_list", ca("commands", "unity").stdout)
        out = ca("params", "core-archive-show").stdout
        self.assertIn("if_tampered?: fail|continue", out)
        self.assertIn("(needs the deep line)", out)
        self.assertIn("a PNG picture, 16x16, colour RGB", ca("look", self.d / "red.png").stdout)
        self.assertIn("a Godot pack (engine 4.2.0)", ca("look", self.d / "game.pck").stdout)
        self.assertIn("sqlite", ca("kinds").stdout)
        self.assertIn("no remote control", ca("start").stdout)

    def test_a_file_a_step_reads_is_an_input(self):
        d = self.out
        (d / "notes.md").write_text("# mine\n")
        (d / "glue.json").write_text('{"mine": 1}')
        (d / "mod.wasm").write_bytes(b"\0asm\1\0\0\0")
        r = ca("make", "deep\nstep core_text_read path=notes.md", d / "notes.md", "--replace", cwd=d)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("OUT is one of the input files", r.stdout)
        # a param that isn't a known path one, naming a file: still read, still guarded
        r = ca("make", f'deep\nstep formats_wasm_module_show path=mod.wasm js_glue_files=["{d / "glue.json"}"]',
               d / "glue.json", "--replace", cwd=d)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("OUT is one of the input files", r.stdout)
        self.assertEqual(((d / "notes.md").read_text(), (d / "glue.json").read_text()), ("# mine\n", '{"mine": 1}'))

    def test_a_step_writes_only_inside_out(self):
        prog = self.out / "prog"
        shutil.copy("/bin/true", prog)
        r = ca("check", f"allow-run\nstep native_window_capture program={prog} ui_tree={self.out / 'ui.json'}",
               cwd=self.d)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("ui_tree= is a name inside OUT", r.stdout)
        r = ca("check", "allow-run\nstep native_window_capture program=prog output=a ui_tree=a", cwd=self.out)
        self.assertIn("output= and ui_tree= name the same file", r.stdout)
        self.assertEqual(ca("check", "allow-run\nstep native_window_capture program=prog ui_tree=ui",
                            cwd=self.out).returncode, 0)
        r = ca("check", "deep\nstep core_archive_extract path=assets.zip", cwd=self.d)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('leave out "core_archive_extract": it leaves a copy of the archive in a temporary folder '
                      "outside OUT: use the plan word extract FILE", r.stdout)
        self.assertIn("ui_tree?: string (filled in by the tool: a name inside OUT)",
                      ca("params", "native_window_capture").stdout)

    def test_no_tool_a_step_can_reach_writes_outside_out(self):
        """Every Craft Anything tool lite.step_files reads as a writer, and every param its schema says it
        writes at, is refused or filled in inside OUT."""
        mod = load_ca()
        tools, _ = mod.catalog()
        for name, tool in tools.items():
            if any(name.startswith(p) for pre in mod.REFUSED for p in pre) or (
                    tool.get("annotations", {}).get("openWorldHint") and name not in mod.RUNS):
                continue
            props = mod.schema_of(tool)[0]
            outs = mod.out_keys(props)
            if lite.step_files(name, {}, tool.get("description")).writes:
                self.assertTrue(outs or name in mod.NOT_WRITERS, name)
            for k, p in props.items():
                if mod.WRITES_HERE.search(p.get("description") or "") and "string" in mod.prop_info(p, {})[0]:
                    self.assertIn(k, outs, f"{name} {k}")


class NoApp(unittest.TestCase):
    """ca.py's own logic, with made-up tools and a stand-in for the app."""

    def setUp(self):
        self.ca = load_ca()
        self.d = Path(tempfile.mkdtemp(prefix="ca-unit-"))
        self.addCleanup(shutil.rmtree, self.d, True)

    def check(self, tool, params, out_kind="folder"):
        chk = lite.Problems()
        item = self.ca.check_step({"_where": "line 1", "id": tool["name"], "params": params},
                                  {tool["name"]: tool}, {tool["name"]}, self.d, out_kind, chk)
        return item, [m.split(": ", 1)[1] for m in chk.items]

    def test_a_new_tool_that_writes_files_is_left_out(self):
        dump = {"name": "evidence_dump", "description": "Dump every record.",
                "inputSchema": {"properties": {"id": {"type": "string"}}}}
        item, problems = self.check(dump, {"id": "x"})
        self.assertIsNone(item)
        self.assertEqual(problems, ['leave out "evidence_dump": it writes files (its name says "evidence_dump"); '
                                    "only OUT is saved, and no other file is changed"])
        logged = {"name": "trace_record", "description": "Record a trace.", "inputSchema": {"properties": {
            "log": {"type": ["string", "null"], "description": "Also save the log here (an absolute path)."}}}}
        item, problems = self.check(logged, {"log": str(self.d / "log.txt")})
        self.assertEqual(problems, ["log= is a name inside OUT (e.g. log=textures), not a path: the files go in OUT"])
        item, problems = self.check(logged, {"log": "trace.txt"})
        self.assertEqual((problems, item["writes"]), ([], ["log"]))

    def test_long_calls_are_not_cut_off(self):
        seen = {}

        class FakeMcp:
            def __init__(self, cmd, app=None, timeout=900):
                seen["session"] = timeout

            def tool(self, name, args, timeout=None):
                seen[name] = timeout or seen["session"]
                return {"text": '{"summary": "ok", "result": {}}'}

        self.ca.Mcp = FakeMcp
        s = self.ca.Session(True, False)
        self.assertGreaterEqual(seen["session"], 4 * 3600)
        s.call("game_pak_extract", {"path": "/x.pak", "file": "Game/", "output": "/tmp/o"})
        s.call("native_source_folder_write", {"folder": "/tmp/o", "max_seconds": 20000})
        s.call("runtime_walkthrough_record", {"executable": "/x", "timeout_ms": 1000 * 30000})
        self.assertGreaterEqual(seen["game_pak_extract"], 4 * 3600)
        self.assertGreater(seen["native_source_folder_write"], 20000)
        self.assertGreater(seen["runtime_walkthrough_record"], 30000)


if __name__ == "__main__":
    unittest.main()
