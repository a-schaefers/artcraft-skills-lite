"""Tests for lightcraft-lite's lc.py, against the real LightCraft Flatpak.

    python3 -m unittest tests.test_lc                    headless tests (no window)
    LC_LIVE=1 python3 -m unittest tests.test_lc          also the live-app test (opens a window)

Skipped entirely when the Flatpak ai.storyteller.lightcraft isn't installed.
figure.png is the 400x300 drawing on grey #e0e0e0 (a green face in the middle).
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LC = ROOT / "lightcraft-lite" / "scripts" / "lc.py"
FIGURE = ROOT / "tests" / "fixtures" / "figure.png"
sys.path.insert(0, str(ROOT / "shared"))
import lite  # noqa: E402


def have_app() -> bool:
    return shutil.which("flatpak") is not None and subprocess.run(
        ["flatpak", "info", "ai.storyteller.lightcraft"], capture_output=True).returncode == 0


def lc(*args, env=None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(LC), *map(str, args)], capture_output=True, text=True,
                          timeout=600, env={**os.environ, **(env or {})})


def mean(path: Path, tmp: Path):
    """Average (r, g, b) of a picture, via LightCraft's own PNG render and lite's decoder."""
    if path.suffix != ".png":
        png = tmp / (path.stem + "-m.png")
        subprocess.run(["flatpak", "run", "--die-with-parent", "--filesystem=home", "--filesystem=/tmp",
                        "--command=lightcraft-cli", "ai.storyteller.lightcraft", "render", str(path), "-o", str(png)],
                       capture_output=True, check=True)
        path = png
    w, h, px = lite.decode_png(path.read_bytes())
    return w, h, [sum(p[i] for p in px) / len(px) for i in range(3)]


@unittest.skipUnless(have_app(), "LightCraft Flatpak not installed")
class Headless(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lc-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_help_lists_every_command(self):
        out = lc().stdout
        for cmd in ("edit", "batch", "check", "look", "looks", "controls", "commands", "params", "start", "show",
                    "do", "save", "quit"):
            self.assertIn(f"  {cmd}", out)

    def test_a_portrait_size_is_exact_and_portrait(self):
        out = self.tmp / "p.jpg"
        r = lc("edit", FIGURE, out, "size 1080x1350")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("(1080x1350,", r.stdout)
        self.assertEqual(mean(out, self.tmp)[:2], (1080, 1350))

    def test_exposure_brightens_and_bw_drops_colour(self):
        _, _, before = mean(FIGURE, self.tmp)
        out = self.tmp / "b.png"
        r = lc("edit", FIGURE, out, "exposure 1\nbw")
        self.assertEqual(r.returncode, 0, r.stdout)
        _, _, after = mean(out, self.tmp)
        self.assertGreater(sum(after), sum(before) + 30)
        self.assertLess(max(after) - min(after), 3)  # grey: r = g = b

    def test_a_look_and_warmer_white_balance_change_the_colour(self):
        warm, cool = self.tmp / "w.png", self.tmp / "c.png"
        self.assertEqual(lc("edit", FIGURE, warm, "temp 12000").returncode, 0)
        self.assertEqual(lc("edit", FIGURE, cool, "temp 3500").returncode, 0)
        (_, _, w), (_, _, c) = mean(warm, self.tmp), mean(cool, self.tmp)
        self.assertGreater(w[0] - w[2], c[0] - c[2] + 40)  # warm: more red than blue
        r = lc("edit", FIGURE, self.tmp / "l.png", "look bw-sepia")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_area_top_darkens_only_the_top(self):
        out = self.tmp / "a.png"
        r = lc("edit", FIGURE, out, "area top exposure=-2")
        self.assertEqual(r.returncode, 0, r.stdout)
        w, h, px = lite.decode_png(out.read_bytes())
        top = sum(sum(px[y * w + 5]) for y in range(5, 15)) / 10
        bottom = sum(sum(px[y * w + 5]) for y in range(h - 15, h - 5)) / 10
        self.assertLess(top, bottom - 150)

    def test_every_mistake_is_reported_before_running(self):
        out = self.tmp / "x.jpg"
        r = lc("edit", FIGURE, out, "look tealorange\nexposur 0.4\ncontrast 500\ncrop 4:5\nsize big\n"
                                    "step develop.set control=light.exposure valu=1\nstep app.export path=/tmp/a.jpg")
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED: 7 problem(s)", r.stdout)
        for text in ('did you mean "teal-orange"', 'did you mean "exposure"', "contrast must be from -100 to 100",
                     'did you mean "4x5"', 'did you mean "value"', 'leave out "app.export"', "nothing was saved"):
            self.assertIn(text, r.stdout)
        self.assertFalse(out.exists())

    def test_an_existing_out_needs_replace(self):
        out = self.tmp / "o.jpg"
        self.assertEqual(lc("edit", FIGURE, out, "exposure 1").returncode, 0)
        r = lc("edit", FIGURE, out, "exposure 2")
        self.assertIn("already exists: pick a new name (or add --replace", r.stdout)
        self.assertEqual(lc("edit", FIGURE, out, "exposure 2", "--replace").returncode, 0)
        self.assertIn("never overwritten", lc("edit", FIGURE, FIGURE, "exposure 1", "--replace").stdout)

    def test_inputs_are_never_overwritten_and_odd_endings_refused(self):
        self.assertIn("never overwritten", lc("edit", FIGURE, FIGURE, "exposure 1").stdout)
        self.assertIn("can't save .bmp", lc("edit", FIGURE, self.tmp / "x.bmp", "exposure 1").stdout)

    def test_looks_sheet_and_batch(self):
        sheet = self.tmp / "s.png"
        r = lc("looks", FIGURE, sheet, "moody", "warm", "bw")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("row 1: moody, warm-glow, bw-high-contrast", r.stdout)
        src, dst = self.tmp / "in", self.tmp / "out"
        src.mkdir()
        shutil.copy(FIGURE, src / "a.png")
        shutil.copy(FIGURE, src / "b.png")
        r = lc("batch", src, dst, "look moody\nsize 200", "--as", "jpg")
        self.assertIn("done: 2 saved", r.stdout)
        self.assertIn("done: 0 saved, 2 already there", lc("batch", src, dst, "look moody").stdout)

    def test_lookups(self):
        self.assertIn("light.exposure", lc("controls", "exposure").stdout)
        self.assertIn("teal-orange", lc("looks").stdout)
        self.assertIn("preset.apply", lc("params", "preset.apply").stdout)
        self.assertIn("figure.png (400x300 PNG): brightness", lc("look", FIGURE).stdout)


@unittest.skipUnless(have_app() and os.environ.get("LC_LIVE"), "set LC_LIVE=1 to open LightCraft")
class Live(unittest.TestCase):
    def test_start_show_save_quit(self):
        tmp = Path(tempfile.mkdtemp(prefix="lc-live-"))
        env = {"LIGHTCRAFT_LITE_STATE": str(tmp / "state")}  # never the user's own app
        try:
            self.assertEqual(lc("start", FIGURE, "--port", "7994", env=env).returncode, 0)
            r = lc("show", "look moody\nexposure 0.3", env=env)
            self.assertIn("2 step(s) applied", r.stdout)
            r = lc("save", tmp / "live.jpg", env=env)
            self.assertIn("saved", r.stdout)
            self.assertTrue((tmp / "live.jpg").exists())
        finally:
            lc("quit", env=env)
            shutil.rmtree(tmp, True)


if __name__ == "__main__":
    unittest.main()
