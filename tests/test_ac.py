"""Tests for anicraft-lite's ac.py, against the real AniCraft (any install: tests/installs.py).

    python3 -m unittest tests.test_ac                    headless tests (no window)
    AC_LIVE=1 python3 -m unittest tests.test_ac          also the live-app test (opens a window)

Skipped entirely when AniCraft isn't installed (the tool's own finder: Flatpak, AppImage, package...).
Every test keeps its own ANICRAFT_LITE_STATE, so nothing touches ~/.cache or the user's app.
"""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
AC = ROOT / "anicraft-lite" / "scripts" / "ac.py"
FIGURE = ROOT / "tests" / "fixtures" / "figure.png"
sys.path.insert(0, str(ROOT / "shared"))
import lite  # noqa: E402

BALL = """stage 200x100 fps=10 frames=10 background=#ffffff
circle 10 at=20,50 color=#ff0000 name=ball
move to=180,50 frames=1-10
"""


sys.path.insert(0, str(Path(__file__).resolve().parent))
from installs import fake_install, have_app as _have_app, skip_text  # noqa: E402


def have_app() -> bool:
    return _have_app("anicraft")



def red_centre(path: Path):
    """Centre (x, y) of the strongly red pixels of a PNG, or None."""
    w, h, px = lite.decode_png(path.read_bytes())
    pts = [(i % w, i // w) for i, (r, g, b) in enumerate(px) if r > 200 and g < 80 and b < 80]
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)) if pts else None


@unittest.skipUnless(have_app(), skip_text("anicraft"))
class Headless(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ac-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.env = {**os.environ, "ANICRAFT_LITE_STATE": str(self.tmp / "state")}

    def ac(self, *args, cwd=None):
        return subprocess.run([sys.executable, str(AC), *map(str, args)], capture_output=True, text=True,
                              timeout=600, env=self.env, cwd=cwd)

    def test_help_lists_every_command(self):
        out = self.ac().stdout
        for cmd in ("make", "check", "export", "info", "look", "frame", "sheet", "commands", "params", "eases",
                    "fonts", "formats", "guide", "start", "show", "do", "save", "quit"):
            self.assertIn(f"  {cmd}", out)

    def test_a_ball_moves_where_asked(self):
        out = self.tmp / "ball.gif"
        r = self.ac("make", BALL, out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("(200x100, 10 frame(s) at 10 fps", r.stdout)
        self.assertTrue(out.exists())
        for n, x in ((1, 20), (10, 180)):
            f = self.tmp / f"f{n}.png"
            self.assertEqual(self.ac("frame", out, n, f).returncode, 0)
            cx, cy = red_centre(f)
            self.assertAlmostEqual(cx, x, delta=2)
            self.assertAlmostEqual(cy, 50, delta=2)
        self.assertRegex(self.ac("look", out, 1).stdout, r"centre (19|20|21),(49|50|51)")

    def test_a_change_holds_its_start_until_it_begins(self):
        plan = BALL.replace("frames=1-10\n", "frames=6-10\n")
        out = self.tmp / "late.anicraft"
        self.assertEqual(self.ac("make", plan, out).returncode, 0)
        for n in (1, 5):
            f = self.tmp / f"l{n}.png"
            self.ac("frame", out, n, f)
            self.assertAlmostEqual(red_centre(f)[0], 20, delta=2)
        f = self.tmp / "l10.png"
        self.ac("frame", out, 10, f)
        self.assertAlmostEqual(red_centre(f)[0], 180, delta=2)

    def test_sprite_sheet_and_its_frame_map(self):
        out = self.tmp / "coin.png"
        r = self.ac("make", "stage 64x64 fps=12 frames=12 background=none\ncircle 26 at=32,32 color=#f5c518\n"
                            "scale to=5,100 frames=1-6\nscale to=100,100 frames=7-12\noutput columns=6", out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("sheet 384x128, 6 columns x 2 rows", r.stdout)
        w, h, _ = lite.decode_png(out.read_bytes())
        self.assertEqual((w, h), (384, 128))
        self.assertGreater(lite.png_alpha(out.read_bytes()), 0.2)  # see-through
        frames = json.loads(out.with_suffix(".json").read_text())["frames"]
        self.assertEqual(len(frames), 12)
        self.assertEqual(frames["coin_0007"]["frame"], {"x": 0, "y": 64, "w": 64, "h": 64})

    def test_frame_by_frame_to_a_folder_of_pngs(self):
        out = self.tmp / "frames"
        plan = ("stage 64x64 fps=8 background=none\nframe 1\ncircle 10 at=16,32 color=#ff0000\n"
                "frame 2\ncircle 10 at=48,32 color=#ff0000\nframe 3 keep=true\nrect 8x8 at=32,8 color=#000000")
        r = self.ac("make", plan, str(out) + "/")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("3 PNG frames: frame_00001.png, frame_00002.png, frame_00003.png", r.stdout)
        self.assertAlmostEqual(red_centre(out / "frame_00001.png")[0], 16, delta=2)
        self.assertAlmostEqual(red_centre(out / "frame_00002.png")[0], 48, delta=2)
        self.assertAlmostEqual(red_centre(out / "frame_00003.png")[0], 48, delta=2)  # kept frame 2
        self.assertIn("transparent", self.ac("look", out, 1).stdout)

    def test_replacing_a_frames_folder_leaves_only_the_new_frames(self):
        out = self.tmp / "frames"
        four = "stage 64x64 fps=8 frames=4\ncircle 10 color=#ff0000\nmove to=50,32 frames=1-4"
        self.assertEqual(self.ac("make", four, str(out) + "/").returncode, 0)
        self.assertEqual(len(list(out.glob("frame_*.png"))), 4)
        (out / "notes.txt").write_text("mine")  # not one of the tool's frames: kept
        r = self.ac("make", four.replace("frames=4", "frames=2").replace("1-4", "1-2"), out, "--replace")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("2 PNG frames: frame_00001.png, frame_00002.png)", r.stdout)
        self.assertEqual(sorted(f.name for f in out.glob("frame_*.png")), ["frame_00001.png", "frame_00002.png"])
        self.assertEqual((out / "notes.txt").read_text(), "mine")

    def test_raw_steps_that_write_files_are_refused(self):
        sw, mac = self.tmp / "sw.json", self.tmp / "macros"
        mac.mkdir()
        plan = (f"stage 64x64 frames=2\nstep swatch.export path={sw}\n"
                f"step macro.rename folder={mac} name=a to=b\nstep file.autosave dir={mac}\n")
        r = self.ac("make", plan, self.tmp / "a.gif")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('line 2: leave out "swatch.export": it writes files (its name says "export"); '
                      "only OUT is saved, and no other file is changed", r.stdout)
        self.assertIn('line 3: leave out "macro.rename": it changes files or settings outside the animation', r.stdout)
        self.assertIn('line 4: leave out "file.autosave": dir=', r.stdout)
        self.assertFalse(sw.exists())
        self.assertFalse((self.tmp / "a.gif").exists())
        r = self.ac("do", "swatch.export", f"path={sw}")  # the open app too, checked before connecting
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('leave out "swatch.export": it writes files', r.stdout)
        self.assertNotIn("not started", r.stdout)
        self.assertIn("save the open document with: anicraft-lite save OUT.anicraft",
                      self.ac("do", "file.save_as", f"path={self.tmp / 'x.anicraft'}").stdout)
        # a reading step's existing file is an input, whatever its key (folder=, not only path=)
        frames = self.tmp / "frames"
        frames.mkdir()
        (frames / "frame_00001.png").write_bytes(FIGURE.read_bytes())
        r = self.ac("make", f"stage 64x64 frames=2\nstep macro.list folder={frames}", frames, "--replace")
        self.assertIn(f"{frames} is one of the input files", r.stdout)
        # a normal raw step still draws
        out = self.tmp / "r.gif"
        r = self.ac("make", "stage 64x64 frames=2\nstep draw.rect x=22 y=22 w=20 h=20 fill=#ff0000", out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.ac("frame", out, 1, self.tmp / "r1.png")
        cx, cy = red_centre(self.tmp / "r1.png")
        self.assertAlmostEqual(cx, 32, delta=2)
        self.assertAlmostEqual(cy, 32, delta=2)

    def test_every_output_kind(self):
        for name in ("a.webp", "a.apng", "a.mp4", "a.svg", "a.json", "a.anicraft"):
            r = self.ac("make", BALL, self.tmp / name)
            self.assertEqual(r.returncode, 0, f"{name}: {r.stdout}")
            self.assertTrue((self.tmp / name).stat().st_size > 0)
        self.assertIn("can't save .mov", self.ac("make", BALL, self.tmp / "a.mov").stdout)
        r = self.ac("export", self.tmp / "a.anicraft", self.tmp / "b.gif")
        self.assertIn("10 frame(s)", r.stdout)

    def test_picture_text_effect_and_morph(self):
        out = self.tmp / "mix.gif"
        plan = (f"stage 200x150 fps=10 frames=10\nimage {FIGURE} width=100 at=50,75\n"
                "move to=150,75 frames=1-10\ntext Hi size=30 at=100,20\nfade from=0 to=100 frames=1-5\n"
                "star 20 at=170,30 color=#ffcc00\neffect glow color=#ff0000\n"
                "rect 20x20 at=20,130 color=#0000ff\nmorph circle 15 at=60,130 frames=1-10")
        r = self.ac("make", plan, out)
        self.assertEqual(r.returncode, 0, r.stdout)
        info = self.ac("info", out).stdout
        self.assertIn("linear tween", info)  # the morph's shape tween
        self.assertIn("motion(x/y)", info)
        self.assertIn("motion(alpha)", info)

    def test_text_too_wide_warns_with_a_size(self):
        r = self.ac("make", "stage 200x100\ntext THIS IS FAR TOO LONG size=40", self.tmp / "t.gif")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("warning: line 2: the text is", r.stdout)
        self.assertIn("use size=", r.stdout)

    def test_every_mistake_is_reported_before_running(self):
        out = self.tmp / "x.gif"
        plan = ("stage 320x240 fps=12 frame=24\ncirle 20\ncircle 20 at=40 colour=#ff0000\n"
                "move to=280 frames=12-1 ease=quadinout\nfade to=150\neffect sparkle\ntext\nimage nothere.png\n"
                "step draw.rect x=1 y=2 w=3 hh=4\nstep file.export_gif path=/tmp/x.gif\nwobble\n"
                "text Hi font=DejaVu\nstar 10 color=red\nscale to=50 frames=1-40 ease=Bouncy")
        r = self.ac("make", plan, out)
        self.assertEqual(r.returncode, 1)
        for text in ('did you mean "frames"', 'did you mean "circle"', 'did you mean "color"',
                     "at must be X,Y", "frames must be A-B", "move needs to=X,Y", "to must be at most 100",
                     "effect must be one of", "text needs words", "no such file", 'did you mean "h"',
                     'leave out "file.export_gif"', '"wobble" is not a plan word', 'did you mean "DejaVu Sans"',
                     "red is color=#ff0000", 'did you mean "BounceOut"',
                     "nothing was saved"):
            self.assertIn(text, r.stdout)
        lines = r.stdout.splitlines()
        self.assertEqual(sum(1 for x in lines if x.strip().startswith("line 5:")), 1)  # fade to=150: one message
        self.assertNotIn("Words:", next(x for x in lines if '"cirle"' in x))
        r = self.ac("check", "stage 100x100 frames=24\ncircle 5\nmove to=9,9 frames=1-40")
        self.assertIn("line 3: this uses frame 40 but the stage has frames=24", r.stdout)
        self.assertFalse(out.exists())

    def test_pivot_turns_about_the_point_given(self):
        out = self.tmp / "leg.gif"
        plan = ("stage 100x100 fps=10 frames=10\nrect 10x60 at=50,50 color=#ff0000 name=leg pivot=top\n"
                "spin degrees=90 frames=1-10")
        self.assertEqual(self.ac("make", plan, out).returncode, 0)
        self.ac("frame", out, 10, self.tmp / "f10.png")
        x, y = red_centre(self.tmp / "f10.png")
        self.assertAlmostEqual(x, 25, delta=3)  # turned about its top (50,20), not its centre
        self.assertAlmostEqual(y, 20, delta=3)

    def test_wiggle_loops_without_a_doubled_frame(self):
        out = self.tmp / "walk"
        plan = ("stage 100x100 fps=12 frames=12 background=none loop=true\n"
                "rect 10x50 at=50,45 color=#ff0000 pivot=top\nwiggle degrees=30 times=1")
        r = self.ac("make", plan, str(out) + "/")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("12 frame(s)", r.stdout)
        self.assertIn("loops without a doubled frame", r.stdout)
        self.assertEqual(len(list(out.glob("*.png"))), 12)
        c = [red_centre(out / f"frame_{n:05}.png") for n in (1, 4, 7, 10, 12)]
        self.assertAlmostEqual(c[0][0], c[2][0], delta=1)       # back at the start halfway
        self.assertLess(c[1][0], c[0][0] - 5)                   # swings one way...
        self.assertGreater(c[3][0], c[0][0] + 5)                # ...then the other
        self.assertGreater(c[4][0], c[0][0] + 2)                # frame 12 is not frame 1 again

    def test_look_one_object_and_transparency(self):
        out = self.tmp / "b.gif"
        self.ac("make", "stage 200x100 frames=10\nrect 200x20 at=100,90 color=#00aa00\n" + BALL.split("\n", 1)[1], out)
        r = self.ac("look", out, 1, 10, "--only", "ball").stdout
        self.assertIn("solid background", r)
        self.assertIn("ball: x 10-29", r)
        self.assertIn("ball: x 170-189", r)
        self.assertIn('no object named "bal"', self.ac("look", out, 1, "--only", "bal").stdout)
        sheet = self.tmp / "s.png"
        self.ac("make", BALL.replace("#ffffff", "none"), sheet)
        self.assertRegex(self.ac("look", sheet).stdout, r"s.png \(the saved file\): \d+% transparent")
        self.assertIn("no such file", self.ac("look", self.tmp / "nope.gif").stdout)

    def test_overlapping_changes_are_refused(self):
        r = self.ac("check", BALL + "shake frames=3-6\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("overlaps an earlier change of the same object's position", r.stdout)
        self.assertIn("needs something drawn above it", self.ac("check", "move to=1,1").stdout)

    def test_inputs_are_never_overwritten(self):
        doc = self.tmp / "d.anicraft"
        self.assertEqual(self.ac("make", BALL, doc).returncode, 0)
        self.assertIn("never overwritten", self.ac("make", "circle 5", doc, "--on", doc).stdout)
        self.assertIn("never overwritten", self.ac("export", doc, doc).stdout)
        r = self.ac("make", "circle 5 at=100,20 color=#00ff00", self.tmp / "d2.anicraft", "--on", doc)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("10 frame(s)", r.stdout)

    def test_a_sprite_sheet_never_replaces_a_frame_map_it_was_not_given(self):
        out, fmap = self.tmp / "coin.png", self.tmp / "coin.json"
        fmap.write_text('{"mine": true}')
        r = self.ac("make", "stage 64x64 frames=2\ncircle 10", out)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{fmap} already exists: pick a new name (or add --replace to replace it)", r.stdout)
        self.assertEqual(fmap.read_text(), '{"mine": true}')
        self.assertFalse(out.exists())
        doc = self.tmp / "coin.anicraft"
        self.assertEqual(self.ac("make", "stage 64x64 frames=2\ncircle 10", doc).returncode, 0)
        r = self.ac("export", doc, out)
        self.assertIn(f"{fmap} already exists", r.stdout)
        self.assertEqual(fmap.read_text(), '{"mine": true}')
        r = self.ac("make", "stage 64x64 frames=2\ncircle 10", out, "--replace")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("coin_0001", fmap.read_text())

    def test_every_picture_the_plan_reads_is_an_input(self):
        hero = self.tmp / "hero.png"
        shutil.copyfile(FIGURE, hero)
        before = hero.read_bytes()
        plan = self.tmp / "fr.txt"
        plan.write_text("stage 64x64\nframe 1\nimage hero.png width=30\nframe 2\ncircle 10\n")
        r = self.ac("make", plan, hero, "--replace")  # a picture inside a frame block
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{hero} is one of the input files: pick a new name, inputs are never overwritten", r.stdout)
        lottie = self.tmp / "plan.json"  # the plan file itself, as OUT
        lottie.write_text("stage 64x64\ncircle 10\n")
        self.assertIn("never overwritten", self.ac("make", lottie, lottie, "--replace").stdout)
        self.assertEqual(lottie.read_text(), "stage 64x64\ncircle 10\n")
        r = self.ac("make", f"stage 64x64\nstep file.import path={hero}", hero, "--replace")  # a raw step's file
        self.assertIn("never overwritten", r.stdout)
        frames = self.tmp / "frames"
        frames.mkdir()
        f1 = frames / "frame_00001.png"
        shutil.copyfile(FIGURE, f1)
        r = self.ac("make", f"stage 64x64 frames=2\nimage {f1} width=30", frames, "--replace")  # a frame it writes
        self.assertIn(f"{f1} is one of the input files", r.stdout)
        r = self.ac("sheet", frames, f1, "--replace")
        self.assertIn(f"{f1} is one of the input files", r.stdout)
        r = self.ac("frame", frames, 1, f1, "--replace")
        self.assertIn(f"{f1} is one of the input files", r.stdout)
        self.assertEqual(hero.read_bytes(), before)
        self.assertEqual(f1.read_bytes(), FIGURE.read_bytes())

    def test_a_raw_steps_file_is_an_input_from_the_folder_the_command_runs_in(self):
        victim = self.tmp / "victim.png"
        shutil.copyfile(FIGURE, victim)
        (self.tmp / "sub").mkdir()
        plan = self.tmp / "sub" / "rs.txt"  # the plan elsewhere: AniCraft reads path= from the current folder
        plan.write_text("stage 64x64\nstep file.import path=victim.png\n")
        r = self.ac("make", plan, "victim.png", "--replace", cwd=self.tmp)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{victim} is one of the input files: pick a new name, inputs are never overwritten", r.stdout)
        self.assertEqual(victim.read_bytes(), FIGURE.read_bytes())
        self.assertFalse((self.tmp / "victim.json").exists())

    def test_a_name_too_long_is_a_plain_error(self):
        doc = self.tmp / "d.anicraft"
        self.assertEqual(self.ac("make", "stage 64x64 frames=2\ncircle 10", doc).returncode, 0)
        long = self.tmp / ("a" * 300 + ".png")
        for args in (("sheet", doc, long), ("frame", doc, 1, long)):
            r = self.ac(*args)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertNotIn("Traceback", r.stderr)
            self.assertIn("can't write", r.stdout)
            self.assertIn("pick another name", r.stdout)

    def test_sheet_and_lookups(self):
        out = self.tmp / "b.gif"
        self.ac("make", BALL, out)
        r = self.ac("sheet", out, self.tmp / "s.png", 4)
        self.assertIn("row 1: frames 1, 4, 7, 10", r.stdout)
        self.assertIn("BounceOut", self.ac("eases").stdout)
        self.assertIn("DejaVu Sans", self.ac("fonts").stdout)
        self.assertIn("sprite sheet", self.ac("formats").stdout)
        self.assertIn("motion.set_key", self.ac("params", "motion.set_key").stdout)
        self.assertIn("tween", self.ac("guide", "motion", "tween").stdout.lower())


def load_ac():
    """ac.py imported in this process (no app is run: the tests below replace subprocess.Popen)."""
    spec = importlib.util.spec_from_file_location("ac_under_test", AC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Fake:
    """Stands in for subprocess.Popen: records each command line and its environment, never runs it.
    listen=PORT makes the 'app' open that port, as the started window would."""

    def __init__(self, listen: int | None = None):
        self.calls, self.listen, self.socks = [], listen, []

    def __call__(self, cmd, *a, **kw):
        self.calls.append((list(cmd), dict(kw.get("env") or os.environ)))
        if self.listen is None:
            raise RuntimeError("stop here")
        s = socket.socket()
        s.bind(("127.0.0.1", self.listen))
        s.listen()
        self.socks.append(s)
        return mock.Mock(pid=999999)

    def close(self):
        for s in self.socks:
            s.close()


class LiveWithoutTheApp(unittest.TestCase):
    """The live commands' launch lines, checked without opening anything (a stand-in install: native
    unless a test asks for the Flatpak)."""

    def setUp(self, kind: str = "native"):
        self.tmp = Path(tempfile.mkdtemp(prefix="ac-nolive-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        env = mock.patch.dict(os.environ, fake_install(self.tmp, "anicraft", kind))
        env.start()
        self.addCleanup(env.stop)
        self.ac = load_ac()
        self.ac.STATE = self.tmp / "state"
        self.doc = self.tmp / "d.anicraft"
        self.doc.write_text("")  # never opened: Popen is fake
        self.out = io.StringIO()

    def start(self, port: int, fake: Fake):
        with mock.patch("subprocess.Popen", fake), mock.patch.dict(os.environ), \
                contextlib.redirect_stdout(self.out):
            self.ac.cmd_start(str(self.doc), port)

    def test_the_control_token_is_never_on_a_command_line(self):
        for kind in ("native", "flatpak"):  # any install (2026-12-03): the token rides the environment on both
            with self.subTest(kind):
                self.doCleanups()
                self.setUp(kind)
                self.assertEqual(self.ac.APP.install.kind, kind)
                port = free_port()
                fake = Fake(listen=port)
                self.addCleanup(fake.close)
                self.start(port, fake)
                token = json.loads((self.ac.STATE / "state.json").read_text())["token"]
                (cmd, env), = fake.calls
                self.assertEqual(cmd[0], "flatpak" if kind == "flatpak" else os.environ["ANICRAFT_LITE_GUI"])
                self.assertFalse([a for a in cmd if token in a], cmd)  # ps shows argv to every user
                self.assertEqual(env["ANICRAFT_CONTROL_TOKEN"], token)
                self.assertEqual(cmd[-2:], ["--control", str(port)])
                bridge = Fake()
                with mock.patch("subprocess.Popen", bridge), mock.patch.dict(os.environ):
                    with self.assertRaises(RuntimeError):
                        self.ac.Live()
                    self.assertNotIn("ANICRAFT_CONTROL_TOKEN", os.environ)  # the bridge's alone, not every child's
                (cmd, env), = bridge.calls
                self.assertFalse([a for a in cmd if token in a], cmd)
                self.assertEqual(env["ANICRAFT_CONTROL_TOKEN"], token)
                self.assertIn("--bridge", cmd)
                reads = [cmd[i + 1] for i, a in enumerate(cmd) if a == "--automation-read-root"]
                # natively the app reads what you can (the tool lets any path through); the Flatpak home and /tmp
                self.assertEqual(reads, [str(Path.home()), "/tmp"] + (["/"] if kind == "native" else []))

    def test_start_refuses_a_busy_port(self):
        port = free_port()
        other = socket.socket()  # another program listening there
        other.bind(("127.0.0.1", port))
        other.listen()
        self.addCleanup(other.close)
        fake = Fake(listen=None)
        with self.assertRaises(SystemExit) as e:
            self.start(port, fake)
        self.assertEqual(e.exception.code, 1)
        self.assertIn(f"error: port {port} is busy: pick another with --port N", self.out.getvalue())
        self.assertEqual(fake.calls, [])  # nothing launched
        self.assertFalse((self.ac.STATE / "state.json").exists())


@unittest.skipUnless(have_app() and os.environ.get("AC_LIVE"), "set AC_LIVE=1 to open AniCraft")
class Live(unittest.TestCase):
    def test_start_show_save_quit(self):
        tmp = Path(tempfile.mkdtemp(prefix="ac-live-"))
        env = {**os.environ, "ANICRAFT_LITE_STATE": str(tmp / "state")}  # never the user's own app
        ac = lambda *a: subprocess.run([sys.executable, str(AC), *map(str, a)], capture_output=True,  # noqa: E731
                                       text=True, timeout=600, env=env)
        try:
            self.assertEqual(ac("start", "--port", "9881").returncode, 0)
            r = ac("show", "circle 30 at=100,100 color=#ff0000\nmove to=300,100 frames=1-12")
            self.assertIn("step(s) applied", r.stdout)
            r = ac("save", tmp / "live.anicraft")
            self.assertIn("saved", r.stdout)
            self.assertIn("motion(x/y)", ac("info", tmp / "live.anicraft").stdout)
        finally:
            ac("quit")
            shutil.rmtree(tmp, True)


if __name__ == "__main__":
    unittest.main()
