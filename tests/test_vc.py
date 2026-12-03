"""Tests for vectorcraft-lite's vc.py, against the real VectorCraft Flatpak.

    python3 -m unittest tests.test_vc                    headless tests (no window)
    VC_LIVE=1 python3 -m unittest tests.test_vc          also the live-app test (opens a window)

Skipped entirely when the Flatpak ai.storyteller.vectorcraft isn't installed.
figure.png (copied into a temp folder for each test, never handed to the app itself) is the 400x300 drawing on grey #e0e0e0 (a green face in the middle, #50963c).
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
VC = ROOT / "vectorcraft-lite" / "scripts" / "vc.py"
FIGURE = ROOT / "tests" / "fixtures" / "figure.png"
sys.path.insert(0, str(ROOT / "shared"))
import lite  # noqa: E402

LOGO = """canvas 400x200
circle 100,100 80 fill=#ff6600 name=ring
circle 100,100 40 name=hole
subtract ring hole
text ACME size=60 font=Inter style=SemiBold color=#222222 at=290,100
"""


def have_app() -> bool:
    return shutil.which("flatpak") is not None and subprocess.run(
        ["flatpak", "info", "ai.storyteller.vectorcraft"], capture_output=True).returncode == 0


def vc(*args, env=None, cwd=None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(VC), *map(str, args)], capture_output=True, text=True,
                          timeout=600, env={**os.environ, **(env or {})}, cwd=cwd)


def pixels(path: Path):
    """(w, h, [(r, g, b, a)...]) of a PNG."""
    data = path.read_bytes()
    w, h, px = lite.decode_png(data)
    alphas = lite.png_alphas(data) or [255] * len(px)
    # decode_png composites over black; undo it for partly or fully opaque pixels
    out = [tuple(min(255, c * 255 // a) if a else 0 for c in p) + (a,) for p, a in zip(px, alphas)]
    return w, h, out


def at(img, x, y):
    w, _, px = img
    return px[y * w + x]


def near(c, hexcol, tol=40):
    want = tuple(int(hexcol[i:i + 2], 16) for i in (1, 3, 5))
    return all(abs(a - b) <= tol for a, b in zip(c[:3], want)) and c[3] > 200


@unittest.skipUnless(have_app(), "VectorCraft Flatpak not installed")
class Headless(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture_bytes = FIGURE.read_bytes()

    @classmethod
    def tearDownClass(cls):
        assert FIGURE.read_bytes() == cls.fixture_bytes, "tests/fixtures/figure.png was changed"

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vc-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.figure = self.tmp / "figure.png"  # fixtures are shared read-only inputs: the app gets a copy
        shutil.copy(FIGURE, self.figure)

    def test_help_lists_every_command(self):
        out = vc().stdout
        for cmd in ("make", "edit", "convert", "icons", "check", "look", "fonts", "effects", "traces", "commands",
                    "params", "start", "show", "do", "save", "quit"):
            self.assertIn(f"  {cmd}", out)

    def test_a_logo_saves_svg_and_png_with_the_hole_cut(self):
        svg, png = self.tmp / "logo.svg", self.tmp / "logo.png"
        r = vc("make", LOGO, svg, png)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn(f"saved {svg} (400x200", r.stdout)
        self.assertIn(f"saved {png} (400x200 px", r.stdout)
        text = svg.read_text()
        self.assertIn('id="ring"', text)
        self.assertIn('fill="#ff6600"', text)
        self.assertIn("font-family=\"Inter", text)
        img = pixels(png)
        self.assertTrue(near(at(img, 40, 100), "#ff6600"), at(img, 40, 100))  # the ring
        self.assertEqual(at(img, 100, 100)[3], 0)                              # the hole is see-through
        self.assertEqual(at(img, 5, 5)[3], 0)                                  # transparent canvas
        dark = [x for x in range(200, 400) if any(at(img, x, y)[3] > 200 and sum(at(img, x, y)[:3]) < 200
                                                  for y in range(60, 140))]
        self.assertTrue(dark and abs((dark[0] + dark[-1]) / 2 - 290) < 6, dark[:1] + dark[-1:])  # centred on 290

    def test_every_mistake_is_reported_before_drawing(self):
        out = self.tmp / "x.svg"
        r = vc("make", "canvas 512x512\ncircel 200\nrect 10,10 100 fill=#ff660\nstar 100 points=2\n"
                       "text Hi font=Intr\nsubtract ring hole\neffect star1 shadw\n"
                       "step shape.rectangle x=1 y=2 widht=3 height=4\nstep document.export path=/tmp/a.svg\n"
                       "export logo.png\nalign star1 middel", out)
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED: 13 problem(s)", r.stdout)
        for text in ('did you mean "circle"', 'size must be two numbers like 120,80, not "100"',
                     'fill must look like #ff6600', "points must be from 3 to 1000", 'did you mean "Inter"',
                     'nothing is named "ring" above this line', 'did you mean "shadow"', 'did you mean "width"',
                     'leave out "document.export"', '"export" is not a plan word', 'did you mean "middle"',
                     "line 11:", "nothing was drawn"):
            self.assertIn(text, r.stdout)
        self.assertFalse(out.exists())

    def test_an_existing_out_needs_replace_and_inputs_are_never_overwritten(self):
        svg = self.tmp / "a.svg"
        self.assertEqual(vc("make", "circle 100", svg).returncode, 0)
        r = vc("make", "circle 50", svg)
        self.assertIn("already exists: pick a new name (or add --replace", r.stdout)
        self.assertEqual(vc("make", "circle 50", svg, "--replace").returncode, 0)
        self.assertIn("never overwritten", vc("edit", svg, "circle 10", svg, "--replace").stdout)
        self.assertIn("can't save .bmp", vc("make", "circle 10", self.tmp / "x.bmp").stdout)

    def test_derived_out_names_never_overwrite_an_input(self):
        """sizes= and per-artboard names are computed up front and checked against every input, even
        with --replace, before anything is written."""
        src = self.figure.read_bytes()
        ic16 = self.tmp / "ic-16.png"
        shutil.copy(self.figure, ic16)
        r = vc("make", "canvas 64x64\nimage ic-16.png\noutput sizes=16,32", self.tmp / "ic.png", "--replace", cwd=self.tmp)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{ic16} is one of the input files: pick a new name, inputs are never overwritten", r.stdout)
        self.assertEqual(ic16.read_bytes(), src)
        self.assertFalse((self.tmp / "ic-32.png").exists())
        setb = self.tmp / "set-b.png"  # one file per artboard: set-Artboard-1.png and set-b.png
        shutil.copy(self.figure, setb)
        r = vc("make", "canvas 64x64\nimage set-b.png\nartboard b\ncircle 10", self.tmp / "set.png", "--replace", cwd=self.tmp)
        self.assertIn(f"{setb} is one of the input files", r.stdout)
        self.assertEqual(setb.read_bytes(), src)
        self.assertFalse((self.tmp / "set-Artboard-1.png").exists())
        pic16 = self.tmp / "pic-16.png"
        shutil.copy(self.figure, pic16)
        r = vc("edit", pic16, "output sizes=16,32", self.tmp / "pic.png", "--replace")
        self.assertIn(f"{pic16} is one of the input files", r.stdout)
        self.assertEqual(pic16.read_bytes(), src)
        self.assertFalse((self.tmp / "pic-32.png").exists())
        page = self.tmp / "page.svg"  # a picture an SVG links to is an input too
        page.write_text('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                        'width="64" height="64"><image xlink:href="pg-16.png" width="64" height="64"/></svg>')
        shutil.copy(self.figure, self.tmp / "pg-16.png")
        r = vc("make", "canvas 64x64\nimage page.svg\noutput sizes=16", self.tmp / "pg.png", "--replace", cwd=self.tmp)
        self.assertIn(f"{self.tmp / 'pg-16.png'} is one of the input files", r.stdout)
        self.assertEqual((self.tmp / "pg-16.png").read_bytes(), src)
        r = vc("make", "circle 10\noutput sizes=16", self.tmp / "d.png", "./d.png", cwd=self.tmp)
        self.assertIn("d-16.png would be written twice", r.stdout)
        self.assertFalse((self.tmp / "d-16.png").exists())

    def test_a_hard_link_to_the_input_is_refused(self):
        src = self.figure.read_bytes()
        link = self.tmp / "link.png"
        os.link(self.figure, link)
        for args in (("convert", self.figure, link), ("make", f"image {self.figure}", link),
                     ("icons", self.figure, self.tmp / "ic", "16")):
            if args[0] == "icons":
                (self.tmp / "ic").mkdir()
                os.link(self.figure, self.tmp / "ic" / "figure-16.png")
            r = vc(*args, "--replace")
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("is one of the input files", r.stdout)
            self.assertEqual(self.figure.read_bytes(), src)

    def test_live_save_refuses_the_started_file_before_connecting(self):
        state = self.tmp / "state"
        state.mkdir()
        (state / "state.json").write_text('{"port": 1, "pid": 0, "inputs": ["%s"]}' % self.figure)
        r = vc("save", self.figure, "--replace", env={"VECTORCRAFT_LITE_STATE": str(state)})
        self.assertIn(f"{self.figure} is one of the input files", r.stdout)

    def test_artboards_give_one_file_each_in_their_colours(self):
        plan = ("canvas 64x64\nartboard red\ncircle 24 fill=#ff0000\nartboard green\nrect 48,48 fill=#00ff00\n"
                "artboard blue\nstar 28 fill=#0000ff\n")
        r = vc("make", plan, self.tmp / "set.png", self.tmp / "set.svg", self.tmp / "set.pdf")
        self.assertEqual(r.returncode, 0, r.stdout)
        for name, col in (("red", "#ff0000"), ("green", "#00ff00"), ("blue", "#0000ff")):
            img = pixels(self.tmp / f"set-{name}.png")
            self.assertEqual(img[:2], (64, 64))
            self.assertTrue(near(at(img, 32, 32), col, 10), (name, at(img, 32, 32)))
            self.assertTrue((self.tmp / f"set-{name}.svg").exists())
        self.assertIn("set.pdf (3 page(s)", r.stdout)

    def test_sizes_2x_and_print_canvases(self):
        r = vc("make", "canvas 100x50\nrect 100,50 fill=#1e88e5\noutput sizes=16,200", self.tmp / "i.png")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(pixels(self.tmp / "i-16.png")[:2], (16, 8))
        self.assertEqual(pixels(self.tmp / "i-200.png")[:2], (200, 100))
        r = vc("make", "canvas 100x50\nrect 100,50 fill=#1e88e5", self.tmp / "b@2x.png", self.tmp / "b.jpg")
        self.assertIn("(200x100 px", r.stdout)
        self.assertEqual((self.tmp / "b.jpg").read_bytes()[:2], b"\xff\xd8")
        r = vc("make", "canvas a5\nrect 0,0 148,20 fill=#000000", self.tmp / "a5.png", self.tmp / "a5.pdf")
        self.assertIn("(1748x2480 px", r.stdout)  # 148x210 mm at 300 ppi
        self.assertEqual((self.tmp / "a5.pdf").read_bytes()[:4], b"%PDF")

    def test_edit_recolors_and_convert_and_icons(self):
        svg = self.tmp / "logo.svg"
        self.assertEqual(vc("make", LOGO, svg).returncode, 0)
        teal = self.tmp / "teal.png"
        r = vc("edit", svg, "recolor #ff6600 #00897b\nstyle ring stroke=#000000 weight=4", teal)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(near(at(pixels(teal), 40, 100), "#00897b"), at(pixels(teal), 40, 100))
        r = vc("convert", svg, self.tmp / "logo.eps", self.tmp / "logo.pdf", self.tmp / "big.png", "--size", "800")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn((self.tmp / "logo.eps").read_bytes()[:4], (b"%!PS", b"\xc5\xd0\xd3\xc6"))  # DOS EPS header
        self.assertEqual(pixels(self.tmp / "big.png")[:2], (800, 400))
        r = vc("icons", svg, self.tmp / "icons", "16,48")
        self.assertIn("not square", r.stdout)
        self.assertEqual(pixels(self.tmp / "icons" / "logo-48.png")[:2], (48, 48))

    def test_trace_turns_a_picture_into_shapes(self):
        out = self.tmp / "t.svg"
        r = vc("make", f"canvas 400x300\ntrace {self.figure} preset=logo name=fig\nrecolor fig #50963c #8e24aa", out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("traced figure.png:", r.stdout)
        png = self.tmp / "t.png"
        self.assertEqual(vc("make", f"canvas 400x300\ntrace {self.figure} preset=logo", png).returncode, 0)
        self.assertEqual(at(pixels(png), 5, 150)[3], 0)       # the grey background was left out
        self.assertTrue(near(at(pixels(png), 210, 200), "#50963c"), at(pixels(png), 210, 200))  # the face stays
        text = out.read_text()
        self.assertGreater(text.count("<path"), 5)
        self.assertIn("#8e24aa", text)
        look = vc("look", out).stdout
        self.assertIn("t.svg: 400x300 pixels", look)
        self.assertIn("#8e24aa", look)

    def test_trace_leaves_out_a_jpeg_background(self):
        """corner_color() read PNGs only, so a JPEG's green background was traced and kept."""
        jpg = self.tmp / "pic.jpg"
        r = vc("make", "canvas 400x300 bg=#00aa01\ncircle 80 fill=#e53935", jpg)
        self.assertEqual(r.returncode, 0, r.stdout)
        png = self.tmp / "t.png"
        r = vc("make", f"canvas 400x300\ntrace {jpg} preset=logo", png)
        self.assertEqual(r.returncode, 0, r.stdout)
        img = pixels(png)
        for x, y in ((5, 5), (395, 150), (200, 295)):
            self.assertEqual(at(img, x, y)[3], 0, (x, y, at(img, x, y)))  # the green background was left out
        self.assertTrue(near(at(img, 200, 150), "#e53935"), at(img, 200, 150))  # the red circle stays

    def test_sizes_scale_each_artboard_from_its_own_size(self):
        """sizes= and size= were scaled from the first artboard: a 48x48 one came out 12x12 and 24x24."""
        plan = ("canvas 64x64\nartboard big\ncircle 20 fill=#ff0000\nartboard small 48x48\ncircle 20 fill=#00ff00\n"
                "artboard wide 100x50\nrect 100,50 fill=#0000ff\noutput sizes=16,32")
        r = vc("make", plan, self.tmp / "ic.png")
        self.assertEqual(r.returncode, 0, r.stdout)
        for s in (16, 32):
            self.assertEqual(pixels(self.tmp / f"ic-{s}-big.png")[:2], (s, s))
            self.assertEqual(pixels(self.tmp / f"ic-{s}-small.png")[:2], (s, s))
            self.assertEqual(pixels(self.tmp / f"ic-{s}-wide.png")[:2], (s, s // 2))
            img = pixels(self.tmp / f"ic-{s}-small.png")
            self.assertTrue(near(at(img, s // 2, s // 2), "#00ff00", 10), at(img, s // 2, s // 2))
        r = vc("make", plan.replace("sizes=16,32", "size=200"), self.tmp / "one.png", self.tmp / "two@2x.png")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(pixels(self.tmp / "one-small.png")[:2], (200, 200))
        self.assertEqual(pixels(self.tmp / "one-wide.png")[:2], (200, 100))
        self.assertEqual(pixels(self.tmp / "two@2x-small.png")[:2], (400, 400))

    def test_raw_steps_that_write_files_are_refused(self):
        """Every step line goes through lite.step_files (and vc's own list): file.package and links.unembed
        write files but passed the old export/save/print check."""
        out = self.tmp / "x.png"
        r = vc("make", f"canvas 64x64\nstep file.package folder={self.tmp / 'pkg'}\n"
                       f"step links.unembed path={self.tmp / 'pixels.png'}\n"
                       f"step addon.document.batchTraceFolder folder={self.tmp} destinationFolder={self.tmp / 'd'}\n"
                       "step document.export path=a.svg", out, cwd=self.tmp)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('line 2: leave out "file.package": it writes files (its name says "package"); only OUT is '
                      "saved, and no other file is changed", r.stdout)
        self.assertIn('line 3: leave out "links.unembed": it writes the image\'s pixels to a file; only OUT is '
                      "saved, and no other file is changed", r.stdout)
        self.assertIn('line 4: leave out "addon.document.batchTraceFolder"', r.stdout)
        self.assertIn('line 5: leave out "document.export": OUT\'s ending decides the file', r.stdout)
        self.assertFalse(out.exists())
        self.assertFalse((self.tmp / "pkg").exists())
        # the raw steps SKILL.md teaches still run; a file a reading step names is an input
        r = vc("make", "canvas 64x64\nstep shape.star cx=32 cy=32 radius1=30 radius2=12 as=s\n"
                       "step paint.setFill ids=[$s] color=#ff0000", out, cwd=self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(near(at(pixels(out), 32, 32), "#ff0000"), at(pixels(out), 32, 32))
        r = vc("make", "canvas 64x64\nstep file.place path=figure.png", self.tmp / "figure.png", "--replace",
               cwd=self.tmp)
        self.assertIn("is one of the input files", r.stdout)

    def test_steps_inside_a_step_and_copying_steps_are_refused(self):
        """command.batch ran a nested document.export unchecked (it wrote sneak.png), script.startup.run's then=
        runs a script, and links.relink copy=true copies the picture into the document's folder."""
        sneak, out = self.tmp / "sneak.png", self.tmp / "x.png"
        batch = json.dumps({"commands": [{"command": "shape.star", "params": {"cx": 9, "cy": 9, "radius1": 5,
                                                                              "radius2": 2}},
                                         {"command": "document.export", "params": {"path": str(sneak)}}]})
        r = vc("make", f"canvas 64x64\ncircle 20 fill=#ff0000\nstep command.batch {batch}\n"
                       f"step perspective.draw command=document.export params={{\"path\":\"{sneak}\"}}\n"
                       "step script.startup.run reason=menu then={\"source\":\"1\"}\n"
                       f"step file.place path={self.figure} as=p\n"
                       f"step links.relink ids=[$p] path={self.figure} copy=true", out)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('line 3: leave out "command.batch": its step 2 "document.export": OUT\'s ending decides the '
                      'file', r.stdout)
        self.assertIn('line 4: leave out "perspective.draw": its step "document.export": OUT\'s ending decides',
                      r.stdout)
        self.assertIn('line 5: leave out "script.startup.run": it runs scripts, which can write any file; only OUT '
                      'is saved, and no other file is changed', r.stdout)
        self.assertIn('line 7: leave out "links.relink": copy=true copies the picture into the document\'s folder; '
                      'only OUT is saved, and no other file is changed', r.stdout)
        self.assertFalse(sneak.exists())
        self.assertFalse(out.exists())
        # a batch of drawing steps and a relink without copy still run
        r = vc("make", "canvas 64x64\nstep command.batch {\"commands\":[{\"command\":\"shape.star\",\"params\":"
                       "{\"cx\":32,\"cy\":32,\"radius1\":30,\"radius2\":12}}]}\n"
                       f"step file.place path={self.figure} as=p\nstep links.relink ids=[$p] path={self.figure} "
                       "copy=false", out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(out.exists())
        # a file a step inside a batch reads is an input too
        r = vc("make", "canvas 64x64\nstep command.batch {\"commands\":[{\"command\":\"file.place\",\"params\":"
                       "{\"path\":\"figure.png\"}}]}", self.figure, "--replace", cwd=self.tmp)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("is one of the input files", r.stdout)
        self.assertEqual(self.figure.read_bytes(), self.fixture_bytes)

    def test_text_fits_a_width_and_runs_off_warn(self):
        png = self.tmp / "w.png"
        r = vc("make", "canvas 400x100\ntext WIDE size=20 width=300 color=#000000\n"
                       "text A VERY LONG LINE THAT CANNOT FIT size=40 at=200,90", png)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("text2 runs off the canvas at the left and right", r.stdout)
        img = pixels(png)
        dark = [x for x in range(400) if any(at(img, x, y)[3] > 128 for y in range(0, 75))]
        self.assertTrue(296 <= dark[-1] - dark[0] <= 302, dark[-1] - dark[0])

    def test_sticker_puts_a_white_border_round_the_art(self):
        png = self.tmp / "s.png"
        r = vc("make", "canvas 200x200\ncircle 60 fill=#e53935 name=dot\nsticker dot border=12", png)
        self.assertEqual(r.returncode, 0, r.stdout)
        img = pixels(png)
        self.assertTrue(near(at(img, 100, 100), "#e53935"))
        self.assertTrue(near(at(img, 100, 34), "#ffffff", 10), at(img, 100, 34))  # inside the 12 px border
        self.assertEqual(at(img, 100, 10)[3], 0)

    def test_lookups(self):
        self.assertIn("Inter: Regular", vc("fonts", "Inter").stdout)
        self.assertIn("stylize.dropShadow", vc("effects", "shadow").stdout)
        self.assertIn("Flat Logo   (or: logo)", vc("traces").stdout)
        self.assertIn("radius1", vc("params", "shape.star").stdout)
        self.assertIn("shape.polygon", vc("commands", "shape").stdout)
        self.assertIn("figure.png (400x300 PNG): brightness", vc("look", self.figure).stdout)


@unittest.skipUnless(have_app() and os.environ.get("VC_LIVE"), "set VC_LIVE=1 to open VectorCraft")
class Live(unittest.TestCase):
    def test_start_show_do_save_quit(self):
        tmp = Path(tempfile.mkdtemp(prefix="vc-live-"))
        env = {"VECTORCRAFT_LITE_STATE": str(tmp / "state")}  # never the user's own app
        try:
            r = vc("start", "--port", "7971", env=env)
            self.assertIn("remote control on port 7971", r.stdout)
            r = vc("show", "canvas 200x200\ncircle 80 fill=#ff6600 name=dot", env=env)
            self.assertIn("names: dot", r.stdout)
            r = vc("show", "move dot by=10,0", env=env)  # names carry over
            self.assertIn("ok: 1 line(s)", r.stdout)
            self.assertIn('"id"', vc("do", "shape.star", "cx=50", "cy=50", "radius1=20", "radius2=8", env=env).stdout)
            r = vc("save", tmp / "live.png", env=env)
            self.assertIn("(200x200 px", r.stdout)
            self.assertTrue(near(at(pixels(tmp / "live.png"), 110, 100), "#ff6600"))
        finally:
            vc("quit", env=env)
            shutil.rmtree(tmp, True)


if __name__ == "__main__":
    unittest.main()
