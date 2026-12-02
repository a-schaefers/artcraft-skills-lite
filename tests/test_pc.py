"""Tests for photocraft-lite's pc.py, against the real PhotoCraft Flatpak.

    python3 -m unittest discover -s tests            headless tests (no window)
    PC_LIVE=1 python3 -m unittest discover -s tests  also the live-app tests (opens a window)

Skipped entirely when the Flatpak ai.storyteller.photocraft isn't installed.
The fixture figure.png is an original test drawing: grey background (#e0e0e0), a green
figure with a pink cap, a gold cross at the right, a blue stick at the left.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PC = ROOT / "photocraft-lite" / "scripts" / "pc.py"
FIXTURES = ROOT / "tests" / "fixtures"
FIGURE = FIXTURES / "figure.png"
DEMO = FIXTURES / "demo-steps.txt"      # the steps as lines, the format the skill teaches
DEMO_JSON = FIXTURES / "demo-steps.json"  # the same steps as a JSON list, still read
LIVE_PORT = 7899


def have_app() -> bool:
    return shutil.which("flatpak") is not None and subprocess.run(
        ["flatpak", "info", "ai.storyteller.photocraft"], capture_output=True).returncode == 0


def pc(*args, env=None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(PC), *map(str, args)], capture_output=True, text=True,
                          timeout=900, env=env)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def grid(stats_out: str) -> list[list[str]]:
    rows = stats_out.splitlines()[2:5]
    return [r.split() for r in rows]


def saturation(hexcol: str) -> float:
    r, g, b = (int(hexcol[i:i + 2], 16) for i in (1, 3, 5))
    return (max(r, g, b) - min(r, g, b)) / 255


@unittest.skipUnless(have_app(), "PhotoCraft Flatpak not installed")
class Headless(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pc-test-", dir="/tmp"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_help_lists_every_command(self):
        out = pc("help").stdout
        for word in ("find", "params", "stats", "probe", "seeds", "check", "run", "export",
                     "start", "open", "do", "layers", "shot", "save", "quit"):
            self.assertIn(f"  {word}", out)

    def test_find_names_the_glow_command(self):
        r = pc("find", "outerglow")
        self.assertEqual(r.returncode, 0)
        self.assertIn("layer.layerStyle.outerGlow", r.stdout)

    def test_params_of_an_unknown_command_fails_with_a_hint(self):
        r = pc("params", "no.such.command")
        self.assertEqual(r.returncode, 1)
        self.assertIn("pc.py find", r.stdout)

    def test_stats_reads_size_and_transparency(self):
        r = pc("stats", FIGURE)
        self.assertEqual(r.returncode, 0)
        self.assertIn("size 400x300, transparent 0.0%", r.stdout)
        self.assertEqual(grid(r.stdout)[1][1], "#5a9749")  # the green figure, centre cell

    def test_probe_reads_exact_colours_and_flags_points_outside(self):
        r = pc("probe", FIGURE, "5,5", "316,200", "999,1")
        self.assertIn("5,5: #e0e0e0 alpha 255", r.stdout)
        self.assertIn("316,200: #cdb844 alpha 255", r.stdout)
        self.assertIn("999,1: outside the 400x300 picture", r.stdout)

    def test_seeds_land_on_the_background(self):
        r = pc("seeds", FIGURE)
        self.assertEqual(r.returncode, 0)
        self.assertIn("background colour #e0e0e0", r.stdout)
        point = r.stdout.strip().splitlines()[-1].strip()
        self.assertIn("#e0e0e0", pc("probe", FIGURE, point).stdout)

    def test_the_demo_recipes_make_a_sky_a_grey_cap_and_a_caption(self):
        flat = self.tmp / "demo.png"  # straight to PNG: OUT's extension decides, no export step
        r = pc("run", FIGURE, flat, DEMO)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn(f"saved {flat}", r.stdout)
        s = pc("stats", flat).stdout
        self.assertIn("size 800x600", s)
        g = grid(s)
        self.assertNotEqual(g[0][0], "#e0e0e0")              # the grey background is gone
        self.assertGreater(saturation(g[1][1]), 0.3)          # the figure is still green
        # The cap, (210,60) before the 2x resize: pink #c09597 (red 43 over green) without the
        # recolor, #aea7a8 (7) with it. The 3x3 grid can't tell them apart: probe it.
        cap = pc("probe", flat, "420,120").stdout.split()[1]
        r, g_ = int(cap[1:3], 16), int(cap[3:5], 16)
        self.assertLess(r - g_, 15, f"cap is still pink: {cap}")

    def test_a_caption_that_runs_off_the_picture_is_named_with_a_size_that_fits(self):
        # A caption cut off at both sides still reads "ok", and a 3x3 grid can't show it
        # (filmcraft-lite's trials, 2026-12-02): run warns, with a size that fits the width
        steps = self.tmp / "steps.txt"
        steps.write_text('layer.selectTop\ntype.create x=200 y=290 text="A VERY LONG CAPTION THAT RUNS OFF" '
                         'align=center font=Inter size=40 color=#ffffff name=Caption\n')
        r = pc("run", FIGURE, self.tmp / "a.png", steps)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("warning: line 2: the text runs off the 400x300 picture", r.stdout)
        fit = r.stdout.split("make it smaller (size=")[1].split(")")[0]
        steps.write_text(steps.read_text().replace("size=40", f"size={fit}"))
        r = pc("run", FIGURE, self.tmp / "b.png", steps)
        self.assertNotIn("runs off", r.stdout)

    def test_run_never_overwrites_the_original(self):
        copy = self.tmp / "figure.png"
        shutil.copy(FIGURE, copy)
        before = sha(copy)
        r = pc("run", copy, copy, DEMO)
        self.assertEqual(r.returncode, 1)
        self.assertIn("never overwritten", r.stdout)
        self.assertEqual(sha(copy), before)

    def test_the_same_steps_as_a_json_list_make_the_same_picture_as_a_pcraft_kept_in_layers(self):
        lines, layered = self.tmp / "lines.png", self.tmp / "kept.pcraft"
        self.assertEqual(pc("run", FIGURE, lines, DEMO).returncode, 0)
        r = pc("run", FIGURE, layered, DEMO_JSON)
        self.assertEqual(r.returncode, 0, r.stdout)
        flat = self.tmp / "kept.png"
        self.assertEqual(pc("export", layered, flat).returncode, 0)
        self.assertEqual(pc("stats", lines).stdout, pc("stats", flat).stdout)

    def test_a_step_that_fails_in_photocraft_names_its_line_and_saves_nothing(self):
        out = self.tmp / "bad.png"
        steps = self.tmp / "steps.txt"
        steps.write_text("# select a layer that isn't there\nlayer.selectTop\n\nlayer.select name=Nope\n")
        r = pc("run", FIGURE, out, steps)
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED at line 4", r.stdout)
        self.assertFalse(out.exists())

    def test_every_mistake_is_reported_at_once_and_nothing_runs(self):
        # The 9B trial (2026-12-02): a JSON list missing its last bracket, a made-up command
        # and params, an export step, then its whole time limit spent writing code to repair it
        out = self.tmp / "bad.png"
        steps = self.tmp / "steps.txt"
        steps.write_text("\n".join([
            "- layer.selectTop",
            "select.magicWand x=338 y=104 mode=replace threshold=30",
            "layer.rename name=Subject",
            "layer.newFillLayer type=solid color=#ffffff",
            "layer.new.layer name=Clouds mode=Soft Light",
            'image.imageSize {"width": 900, "height": 675',
            "export path=figure-edit.png",
            "select.inverse invert=true",
        ]))
        r = pc("run", FIGURE, out, steps)
        self.assertEqual(r.returncode, 1)
        for msg in ['line 2: select.magicWand has no param "threshold"; did you mean "tolerance"?',
                    'line 3: no command "layer.rename"; did you mean "layer.renameLayer"',
                    'line 4: no command "layer.newFillLayer"; did you mean "layer.newFillLayer.gradient"',
                    'line 5: "name=Clouds mode=Soft Light" is not key=value',
                    "line 6: the {...} is not valid JSON",
                    'line 7: no step "export": OUT\'s extension decides how it is saved',
                    "line 8: select.inverse takes no params",
                    "FAILED: 7 problem(s) in the steps", "nothing was saved",
                    "Never write code to repair a steps file"]:
            self.assertIn(msg, r.stdout)
        self.assertNotIn("line 1:", r.stdout)               # a list bullet is fine
        self.assertFalse(out.exists())
        self.assertIn("FAILED: 7 problem(s)", pc("check", steps).stdout)  # check says the same
        r = pc("run", FIGURE, out, '[["layer.selectTop", {}]')  # a JSON list missing its last bracket
        self.assertEqual(r.returncode, 1)
        self.assertIn("not valid JSON (line 1, column", r.stdout)
        self.assertIn("one per line", r.stdout)
        r = pc("run", FIGURE, out, '[{"cmd": "layer.selectTop"}]')
        self.assertIn("line 1: is not [command, params]", r.stdout)
        r = pc("run", FIGURE, self.tmp / "x.svg", DEMO)
        self.assertEqual(r.returncode, 1)
        self.assertIn("OUT must end in one of .pcraft .png", r.stdout)


@unittest.skipUnless(have_app() and os.environ.get("PC_LIVE") == "1", "set PC_LIVE=1 (opens a window)")
class Live(unittest.TestCase):
    """One app, one walk through every live command. Uses its own state folder."""

    def test_start_open_do_layers_shot_save_quit(self):
        tmp = Path(tempfile.mkdtemp(prefix="pc-live-", dir="/tmp"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        env = dict(os.environ)
        try:
            r = pc("start", "--port", LIVE_PORT, env=env)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertEqual(pc("open", FIGURE, env=env).returncode, 0)
            r = pc("do", DEMO, env=env)
            self.assertEqual(r.returncode, 0, r.stdout)
            layers = pc("layers", env=env).stdout
            for name in ("Caption", "Recolor", "Painterly", "Glow", "Subject", "Clouds", "Sky"):
                self.assertIn(name, layers)
            self.assertEqual(pc("shot", tmp / "shot.png", env=env).returncode, 0)
            self.assertTrue((tmp / "shot.png").exists())
            self.assertEqual(pc("save", tmp / "live.png", env=env).returncode, 0)
            self.assertIn("size 800x600", pc("stats", tmp / "live.png").stdout)
            r = pc("do", "no.such.command", env=env)  # checked before it reaches the app
            self.assertEqual(r.returncode, 1)
            self.assertIn('line 1: no command "no.such.command"', r.stdout)
            r = pc("do", "layer.select", "name=Nope", env=env)  # one step as key=value; fails in the app
            self.assertEqual(r.returncode, 1)
            self.assertIn("FAILED at line 1", r.stdout)
        finally:
            pc("quit", env=env)


if __name__ == "__main__":
    unittest.main()
