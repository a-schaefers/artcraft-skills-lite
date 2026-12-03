"""Tests for anicraft-lite's ac.py, against the real AniCraft Flatpak.

    python3 -m unittest tests.test_ac                    headless tests (no window)
    AC_LIVE=1 python3 -m unittest tests.test_ac          also the live-app test (opens a window)

Skipped entirely when the Flatpak ai.storyteller.anicraft isn't installed.
Every test keeps its own ANICRAFT_LITE_STATE, so nothing touches ~/.cache or the user's app.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AC = ROOT / "anicraft-lite" / "scripts" / "ac.py"
FIGURE = ROOT / "tests" / "fixtures" / "figure.png"
sys.path.insert(0, str(ROOT / "shared"))
import lite  # noqa: E402

BALL = """stage 200x100 fps=10 frames=10 background=#ffffff
circle 10 at=20,50 color=#ff0000 name=ball
move to=180,50 frames=1-10
"""


def have_app() -> bool:
    return shutil.which("flatpak") is not None and subprocess.run(
        ["flatpak", "info", "ai.storyteller.anicraft"], capture_output=True).returncode == 0


def red_centre(path: Path):
    """Centre (x, y) of the strongly red pixels of a PNG, or None."""
    w, h, px = lite.decode_png(path.read_bytes())
    pts = [(i % w, i // w) for i, (r, g, b) in enumerate(px) if r > 200 and g < 80 and b < 80]
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)) if pts else None


@unittest.skipUnless(have_app(), "AniCraft Flatpak not installed")
class Headless(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ac-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.env = {**os.environ, "ANICRAFT_LITE_STATE": str(self.tmp / "state")}

    def ac(self, *args):
        return subprocess.run([sys.executable, str(AC), *map(str, args)], capture_output=True, text=True,
                              timeout=600, env=self.env)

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
        self.assertIn("3 PNG frames", r.stdout)
        self.assertAlmostEqual(red_centre(out / "frame_00001.png")[0], 16, delta=2)
        self.assertAlmostEqual(red_centre(out / "frame_00002.png")[0], 48, delta=2)
        self.assertAlmostEqual(red_centre(out / "frame_00003.png")[0], 48, delta=2)  # kept frame 2
        self.assertIn("transparent", self.ac("look", out, 1).stdout)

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
                "text Hi font=DejaVu")
        r = self.ac("make", plan, out)
        self.assertEqual(r.returncode, 1)
        for text in ('did you mean "frames"', 'did you mean "circle"', 'did you mean "color"',
                     "at must be X,Y", "frames must be A-B", "move needs to=X,Y", "to must be at most 100",
                     "effect must be one of", "text needs words", "no such file", 'did you mean "h"',
                     'leave out "file.export_gif"', '"wobble" is not a plan word', 'did you mean "DejaVu Sans"',
                     "nothing was saved"):
            self.assertIn(text, r.stdout)
        self.assertFalse(out.exists())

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
