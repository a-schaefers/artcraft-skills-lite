"""Tests for cadcraft-lite's cd.py, against the real CADCraft Flatpak.

    python3 -m unittest tests.test_cd                    headless tests (no window)
    CD_LIVE=1 python3 -m unittest tests.test_cd          also the live-app test (opens a window)

Skipped entirely when the Flatpak ai.storyteller.cadcraft isn't installed. Every drawing is made by
the tests themselves in a temporary folder (nothing in tests/fixtures is read or written), and checked
by reading the saved file back: coordinates, sizes, areas, PDF page geometry and PNG pixels.
"""
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CD = ROOT / "cadcraft-lite" / "scripts" / "cd.py"
sys.path.insert(0, str(ROOT / "shared"))
import lite  # noqa: E402

PLATE = """units mm
layer Cut color=red
rect 0,0 size=120x80 round=6 name=plate
hole 15,15 d=6 name=h1
holes 60,40 count=6 pcd=40 d=5 name=bolts
slot 40,70 80,70 w=6 name=slot
layer Notes color=yellow
text 60,-12 PLATE 3mm h=4 align=center
dims plate
expect plate width=120
expect slot area=268.2743
expect bolts count=6
"""


def have_app() -> bool:
    return shutil.which("flatpak") is not None and subprocess.run(
        ["flatpak", "info", "ai.storyteller.cadcraft"], capture_output=True).returncode == 0


def cd(*args, env=None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CD), *map(str, args)], capture_output=True, text=True,
                          timeout=600, env={**os.environ, **(env or {})})


def pdf_paths_mm(path: Path) -> list[float]:
    """Widths (mm) of the paths drawn on a CADCraft PDF page, after its clip rectangle."""
    data = path.read_bytes()
    out = []
    for m in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.S):
        s = zlib.decompress(m.group(1)).decode("latin1")
        s = s.split("BDC", 1)[1] if "BDC" in s else s
        for part in re.split(r"(?= [\d.]+ [\d.]+ m )", s):
            xs = [float(a) for a, _ in re.findall(r"([\d.]+) ([\d.]+) [ml]", part)]
            if len(xs) > 2:
                out.append(round((max(xs) - min(xs)) / 72 * 25.4, 2))
    return out


@unittest.skipUnless(have_app(), "CADCraft Flatpak not installed")
class Headless(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cd-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def make(self, name, plan, *extra):
        out = self.tmp / name
        r = cd("make", out, plan, *extra)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(out.exists())
        return out, r.stdout

    def test_help_lists_every_command(self):
        out = cd().stdout
        for cmd in ("make", "edit", "convert", "check", "info", "view", "words", "names", "commands", "params",
                    "start", "show", "do", "save", "quit"):
            self.assertIn(f"  {cmd}", out)

    def test_a_laser_plate_reads_back_exactly(self):
        out, said = self.make("plate.dxf", PLATE)
        self.assertIn("saved", said)
        self.assertIn("expect slot (line 11): ok", said)
        info = cd("info", out, "--layer", "Cut").stdout
        self.assertIn("units mm", info)
        self.assertIn("Cut: red #ff0000", info)
        self.assertIn("closed, 8 vertices (4 arcs), from 0,0 to 120,80, area 9569.1", info)  # 120x80, r6 corners
        self.assertIn("centre 15,15, r 3 (d 6)", info)
        self.assertIn("centre 80,40, r 2.5 (d 5)", info)  # the bolt circle's first hole: pcd 40 around 60,40
        self.assertIn("centre 50,57.32, r 2.5", info)
        self.assertIn("closed, 4 vertices (2 arcs), from 40,67 to 80,73, area 268.27", info)
        self.assertEqual(len(re.findall(r" Circle +Cut ", info)), 7)
        notes = cd("info", out, "--layer", "Notes").stdout
        self.assertIn("measures 120", notes)
        self.assertIn("measures 80", notes)
        self.assertIn('"PLATE 3mm"', notes)

    def test_every_mistake_is_reported_before_drawing(self):
        out = self.tmp / "bad.dxf"
        r = cd("make", out, "units mm\nrectangle 0,0 10,10\nrect 0,0 size=100x60 roundd=5 name=p\ncircle 10,10\n"
                            "hatch p pattern=ansi99\noffset q distance=2\nlayer X linetype=dashd color=orang\n"
                            "step circle center=[0,0] radius=3 colour=red\nstep saveas path=/tmp/x.dxf\nsheet A9")
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED: 10 problem(s)", r.stdout)
        for text in ('"rectangle" is not a plan word: use rect', 'did you mean "round"', "circle needs r= or d=",
                     'did you mean "ANSI38"', 'no object named "q"', 'did you mean "orange"', 'did you mean "DASHED"',
                     'circle has no parameter "colour"', 'leave out "saveas"', 'paper "A9"', "nothing was saved"):
            self.assertIn(text, r.stdout)
        self.assertFalse(out.exists())

    def test_a_failed_expect_names_its_line_and_saves_nothing(self):
        out = self.tmp / "e.dxf"
        r = cd("make", out, "rect 0,0 size=10x10 name=a\nexpect a area=99")
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED at line 2: expected area 99, got 100", r.stdout)
        self.assertIn("nothing was saved", r.stdout)
        self.assertFalse(out.exists())

    def test_an_existing_out_needs_replace_and_inputs_are_never_overwritten(self):
        out, _ = self.make("o.dxf", "circle 0,0 r=5")
        r = cd("make", out, "circle 0,0 r=6")
        self.assertIn("already exists: pick a new name (or add --replace", r.stdout)
        self.assertEqual(cd("make", out, "circle 0,0 r=6", "--replace").returncode, 0)
        self.assertIn("r 6 (d 12)", cd("info", out).stdout)
        before = out.read_bytes()
        self.assertIn("never overwritten", cd("edit", out, out, "point 1,1", "--replace").stdout)
        self.assertIn("never overwritten", cd("convert", out, out, "--replace").stdout)
        self.assertEqual(out.read_bytes(), before)
        self.assertIn("can't save .bmp", cd("make", self.tmp / "x.bmp", "point 0,0").stdout)

    def test_a_floor_plan_has_openings_and_plots_at_scale(self):
        plan = ("units mm\nsheet A3 scale=1:50\nlayer Walls\n"
                "walls 0,0 6000,0 6000,4000 0,4000 close t=200 name=walls\n"
                "layer Doors color=green\ndoor 800,-100 w=900 wall=walls\n"
                "window 3000,4000 4500,4000 t=200 wall=walls\n"
                "window 0,1000 0,2500 t=200 wall=walls\n"  # a third cut in faces already broken
                "rect 0,0 6000,4000 name=room\nexpect room area=24000000\nerase room\n"
                "titleblock title=Studio by=Ann\n")
        dxf, _ = self.make("floor.dxf", plan)
        info = cd("info", dxf, "--all").stdout
        self.assertIn("from 800,0 to 800,-200, length 200", info)  # a jamb closes each side of the door
        self.assertIn("from 1700,0 to 1700,-200, length 200", info)
        self.assertIn("from 800,0 to 800,900, length 900", info)  # the leaf opens from the inside face
        self.assertIn("from 3000,4000 to 3000,4200, length 200", info)  # and of the window
        self.assertIn("from -200,2500 to 3000,4200", info)  # the outer face, cut by the windows and the door
        self.assertIn("from 1700,-200 to 6200,4200", info)
        self.assertIn("from -200,-200 to 800,1000", info)
        self.assertRegex(info, r"from (0,1000 to -200,1000|-200,1000 to 0,1000), length 200")
        pdf, said = self.make("floor.pdf", plan)
        self.assertIn("A3 landscape, 1:50, page 420 x 297 mm", said)
        widths = pdf_paths_mm(pdf)
        self.assertIn(400.0, widths)  # the frame: A3 less 10 mm each side, so 1:50 is exact on paper

    def test_scale_is_exact_in_any_units_and_paper(self):
        for units, size, paper, scale, want in (("m", "10x6", "A3", "1:50", 200.0), ("in", "4x2", "A4", "1:1", 101.6),
                                                ("mm", "100x50", "Letter", "1:2", 50.0)):
            pdf, _ = self.make(f"s-{units}.pdf", f"units {units}\nsheet {paper} scale={scale}\nrect 0,0 size={size}")
            self.assertIn(want, pdf_paths_mm(pdf), units)

    def test_a_tile_map_png_is_walls_and_floor(self):
        png, said = self.make("level.png", "units m\ntiles 0,0 size=2 rows=#####|#S..#|#####")
        self.assertIn("PNG", said)
        w, h, px = lite.decode_png(png.read_bytes())
        self.assertLess(sum(px[(h // 2) * w + w // 10]), 300)  # the left wall cell is filled
        self.assertGreater(sum(px[(h // 2) * w + w * 6 // 10]), 700)  # a floor cell is white
        dxf, _ = self.make("level.dxf", "units m\ntiles 0,0 size=2 rows=#####|#S..#|#####")
        info = cd("info", dxf).stdout
        self.assertIn("units m", info)
        self.assertIn('"S" at 3,3', info)

    def test_copies_arrays_and_mirrors_land_where_asked(self):
        plan = ("circle 10,10 r=2 name=c\narray c rows=2 cols=3 dx=20 dy=15 name=grid\nexpect grid count=5\n"
                "circle 100,0 r=2 name=p\narray p count=4 center=80,0 name=ring\n"
                "line 0,0 30,10 name=l\nmirror l 0,0 0,10\nrotate l angle=90 about=0,0 copy=true\n"
                "rect 200,0 size=50x30 name=r\noffset r distance=5 side=out name=big\nexpect big width=60\n"
                "step dimlinear object=$r at=[225,-20]\n")
        dxf, _ = self.make("t.dxf", plan)
        info = cd("info", dxf, "--all").stdout
        self.assertIn("centre 50,25, r 2", info)  # the array's last copy: 2 cols right, 1 row up
        self.assertIn("centre 80,20, r 2", info)  # the ring, a quarter turn round 80,0
        self.assertIn("from 0,0 to -30,10", info)  # the mirror image
        self.assertIn("from 0,0 to -10,30", info)  # the rotated copy
        self.assertIn("from 195,-5 to 255,35", info)  # the offset outline
        self.assertIn("measures 50", info)  # the raw step's dimension of $r

    def test_dwg_round_trip_keeps_every_object(self):
        dxf, _ = self.make("p.dxf", PLATE)
        dwg = self.tmp / "p.dwg"
        r = cd("convert", dxf, dwg)
        self.assertIn("DWG", r.stdout)
        back = self.tmp / "back.dxf"
        self.assertEqual(cd("convert", dwg, back).returncode, 0)
        a, b = cd("info", dxf).stdout, cd("info", back).stdout
        self.assertEqual(a.splitlines()[0].split(":", 1)[1], b.splitlines()[0].split(":", 1)[1])
        r = cd("edit", dwg, self.tmp / "e.dxf", "hatch layer:Cut pattern=solid\nerase layer:Notes")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("Hatch", r.stdout)
        self.assertNotIn("Dimension", r.stdout)

    def test_lookups(self):
        self.assertIn("ANSI31", cd("names", "patterns").stdout)
        self.assertIn("ARCH D", cd("names", "papers").stdout)
        self.assertIn("dims NAMES", cd("words", "dims").stdout)
        self.assertIn("pattern?", cd("params", "hatch").stdout)
        self.assertIn("arraypolar", cd("commands", "array").stdout)
        self.assertIn("ok: ", cd("check", PLATE).stdout)


@unittest.skipUnless(have_app() and os.environ.get("CD_LIVE"), "set CD_LIVE=1 to open CADCraft")
class Live(unittest.TestCase):
    def test_start_show_save_quit(self):
        tmp = Path(tempfile.mkdtemp(prefix="cd-live-"))
        env = {"CADCRAFT_LITE_STATE": str(tmp / "state")}  # never the user's own app
        try:
            self.assertEqual(cd("start", "--port", "7969", env=env).returncode, 0)
            r = cd("show", "units mm\nrect 0,0 size=80x50 name=p\nexpect p width=80", env=env)
            self.assertIn("expect p (line 3): ok", r.stdout)
            self.assertIn('"handle"', cd("do", "circle", "center=[40,25]", "radius=8", env=env).stdout)
            r = cd("save", tmp / "live.dxf", env=env)
            self.assertIn("saved", r.stdout)
            info = cd("info", tmp / "live.dxf").stdout
            self.assertIn("centre 40,25, r 8", info)
            self.assertIn("from 0,0 to 80,50", info)
        finally:
            cd("quit", env=env)
            shutil.rmtree(tmp, True)


if __name__ == "__main__":
    unittest.main()
