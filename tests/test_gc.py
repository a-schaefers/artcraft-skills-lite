"""Tests for figcraft-lite's gc.py, against the real FigCraft (any install: tests/installs.py).

    python3 -m unittest tests.test_gc                    headless tests (no window)
    GC_LIVE=1 python3 -m unittest tests.test_gc          also the live-app test (opens a window)

Skipped entirely when FigCraft isn't installed (the tool's own finder). figure.png (the 400x300
green figure on grey) is only ever read from a copy in a temp folder: fixtures are never handed to the app.
"""
import contextlib
import importlib.util
import io
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
GC = ROOT / "figcraft-lite" / "scripts" / "gc.py"
FIGURE = ROOT / "tests" / "fixtures" / "figure.png"
sys.path.insert(0, str(ROOT / "shared"))
import lite  # noqa: E402


sys.path.insert(0, str(Path(__file__).resolve().parent))
from installs import fake_install, have_app as _have_app, skip_text  # noqa: E402


def have_app() -> bool:
    return _have_app("figcraft")


def gc(*args, env=None, cwd=None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(GC), *map(str, args)], capture_output=True, text=True,
                          timeout=600, env={**os.environ, **(env or {})}, cwd=cwd)


def pixel(path: Path, x: int, y: int):
    w, h, px = lite.decode_png(path.read_bytes())
    return px[y * w + x]


def near(c, want, tol=6) -> bool:
    return all(abs(a - b) <= tol for a, b in zip(c, want))


@unittest.skipUnless(have_app(), skip_text("figcraft"))
class Headless(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gc-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def plan(self, text: str, name="plan.txt") -> Path:
        p = self.tmp / name
        p.write_text(text)
        return p

    def test_help_lists_every_command(self):
        out = gc().stdout
        for cmd in ("make", "check", "export", "info", "tree", "look", "audit", "code", "tokens", "sizes", "icons",
                    "fonts", "templates", "commands", "params", "start", "show", "do", "save", "quit"):
            self.assertIn(f"  {cmd}", out)

    def test_shapes_land_where_the_plan_says_in_exact_colours(self):
        plan = self.plan("screen S size=200x100 fill=#ff0000 layout=none\n"
                         "  rect 50x40 at=20,30 fill=#0000ff\n"
                         "  circle 20 at=150,10 fill=#00ff00\n")
        out = self.tmp / "s.png"
        r = gc("make", plan, out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn(f"saved {out} (200x100 px", r.stdout)
        self.assertTrue(near(pixel(out, 5, 5), (255, 0, 0)))
        self.assertTrue(near(pixel(out, 45, 50), (0, 0, 255)))
        self.assertTrue(near(pixel(out, 160, 20), (0, 255, 0)))
        self.assertTrue(near(pixel(out, 100, 80), (255, 0, 0)))

    def test_auto_layout_stacks_with_padding_and_gap(self):
        plan = self.plan("screen S size=300x200 padding=20 gap=10 fill=#ffffff\n"
                         "  rect 100x30 fill=#111111 name=First\n"
                         "  row gap=8\n"
                         "    rect 40x40 fill=#ff0000 name=A\n"
                         "    rect 40x40 fill=#00ff00 name=B\n")
        doc = self.tmp / "s.figcraft"
        self.assertEqual(gc("make", plan, doc).returncode, 0)
        tree = gc("tree", doc).stdout
        self.assertIn('rectangle "First"  100x30 at 20,20', tree)
        self.assertIn('frame "Row"  88x40 at 20,60', tree)  # 20 + 30 + gap 10
        self.assertIn('rectangle "B"  40x40 at 48,0', tree)  # 40 + gap 8

    def test_every_mistake_is_reported_at_once_and_nothing_is_saved(self):
        plan = self.plan("color primary #3366ff\n"
                         "screen Home size=iphon fill=primery\n"
                         "  txt Hello\n"
                         "  text Hi wieght=bold\n"
                         "  button Go go=Nowhere\n"
                         "  icon hom\n"
                         "  step file.export path=/tmp/x.png\n"
                         "  step node.sett ids=[1]\n"
                         "  bar 1.5\n"
                         "text orphan\n")
        out = self.tmp / "bad.png"
        r = gc("make", plan, out)
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED: 10 problem(s) in the plan:", r.stdout)
        for frag in ('line 2: size=iphon: not a size; did you mean "iphone"?', 'did you mean "primary"?',
                     'line 3: "txt" is not a plan word; did you mean "text"?',
                     'line 4: unknown setting "wieght"; did you mean "weight"?', 'line 5: go=Nowhere: no screen',
                     'line 6: no icon "hom"; did you mean "home"?', 'line 7: leave out "file.export"',
                     'line 8: no command "node.sett"; did you mean "node.set"?', "line 9: bar 1.5",
                     'line 10: "text" must be inside a screen', "nothing was saved"):
            self.assertIn(frag, r.stdout)
        self.assertFalse(out.exists())

    def test_a_runtime_failure_names_the_line_and_saves_nothing(self):
        plan = self.plan("screen S size=200x100\n  grid cols=2 name=G\n    rect 10x10\n"
                         "  step layout.setTrack ids=[$G] axis=columns index=0.5 sizing=fixed\n")
        out = self.tmp / "f.figcraft"
        r = gc("make", plan, out)
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED at line 4:", r.stdout)
        self.assertIn("nothing was saved", r.stdout)
        self.assertFalse(out.exists())

    def test_an_existing_out_needs_replace_and_inputs_are_never_overwritten(self):
        plan = self.plan("screen S size=100x100 fill=#00ff00\n")
        out = self.tmp / "o.png"
        self.assertEqual(gc("make", plan, out).returncode, 0)
        r = gc("make", plan, out)
        self.assertEqual(r.returncode, 1)
        self.assertIn("already exists: pick a new name (or add --replace", r.stdout)
        self.assertEqual(gc("make", plan, out, "--replace").returncode, 0)
        doc = self.tmp / "d.figcraft"
        self.assertEqual(gc("make", plan, doc).returncode, 0)
        before = doc.read_bytes()
        r = gc("make", self.plan("set S fill=#ff0000\n", "e.txt"), doc, "--on", doc, "--replace")
        self.assertEqual(r.returncode, 1)
        self.assertIn("OUT is one of the input files", r.stdout)
        r = gc("export", doc, doc, "--replace")
        self.assertIn("OUT is one of the input files", r.stdout)
        self.assertEqual(doc.read_bytes(), before)

    def test_screens_whose_names_make_one_file_are_both_saved(self):
        # "Home Page" and "Home-Page" both slug to Home-Page.png: the second used to replace the first
        # while the message counted two files.
        plan = self.plan("screen Home Page size=100x100 fill=#ff0000\nscreen Home-Page size=100x100 fill=#0000ff\n")
        shots = self.tmp / "shots"
        r = gc("make", plan, f"{shots}/")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(sorted(p.name for p in shots.iterdir()), ["Home-Page-2.png", "Home-Page.png"])
        self.assertIn("(2 files: Home-Page-2.png, Home-Page.png)", r.stdout)
        self.assertIn('warning: "Home Page" and "Home-Page" both make Home-Page.png: "Home-Page" is saved as '
                      'Home-Page-2.png', r.stdout)
        self.assertTrue(near(pixel(shots / "Home-Page.png", 50, 50), (255, 0, 0)))
        self.assertTrue(near(pixel(shots / "Home-Page-2.png", 50, 50), (0, 0, 255)))
        doc = self.tmp / "h.figcraft"
        self.assertEqual(gc("make", plan, doc).returncode, 0)
        r = gc("export", doc, f"{self.tmp}/again/")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(sorted(p.name for p in (self.tmp / "again").iterdir()), ["Home-Page-2.png", "Home-Page.png"])

    def test_a_file_the_plan_reads_is_never_an_out_even_with_replace(self):
        pic = self.tmp / "pic.png"
        shutil.copy(FIGURE, pic)  # a copy: the app never sees the fixture itself
        before = pic.read_bytes()
        plan = self.plan("screen Home size=400x300\n  image pic.png 200x150\n")
        for extra in ((), ("--replace",)):  # inputs are checked first: no "add --replace" advice
            r = gc("make", plan, pic, *extra)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn(f"{pic} is one of the input files: pick a new name", r.stdout)
        shots = self.tmp / "shots"
        shots.mkdir()
        face = shots / "Home.png"
        shutil.copy(FIGURE, face)
        r = gc("make", self.plan("screen Home size=400x300\n  avatar shots/Home.png size=80\n", "a.txt"),
               f"{shots}/", "--replace")  # the folder OUT's Home.png is the avatar the plan reads
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{face} is one of the input files", r.stdout)
        r = gc("make", self.plan("screen Home size=100x100\n", "b.txt"), f"{shots}/", shots / "Home.png")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{face} would be written twice", r.stdout)
        self.assertEqual(pic.read_bytes(), before)
        self.assertEqual(face.read_bytes(), before)

    def test_a_raw_step_reads_its_path_from_the_working_folder_and_it_is_never_an_out(self):
        # The app opens a raw step's relative path from the working folder, not the plan's: the guard
        # once looked next to the plan (sub/other/pic.png) and let --replace write over other/pic.png.
        (self.tmp / "sub").mkdir()
        (self.tmp / "other").mkdir()
        pic = self.tmp / "other" / "pic.png"
        shutil.copy(FIGURE, pic)
        before = pic.read_bytes()
        plan = self.plan("screen Home size=400x300\nstep file.placeImage path=other/pic.png\n", "sub/r.txt")
        r = gc("make", plan, "other/pic.png", "--replace", cwd=self.tmp)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{pic} is one of the input files", r.stdout)
        # a `variables` path (file.import, variable.import) is read too
        var = self.tmp / "vars.json"
        vjson = '{"meta": {"variableCollections": {}, "variables": {}}}'
        var.write_text(vjson)
        plan = self.plan("screen Home size=100x100\nstep variable.import variables=vars.json\n", "sub/v.txt")
        r = gc("make", plan, "vars.json", "--replace", cwd=self.tmp)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{var} is one of the input files", r.stdout)
        self.assertEqual(pic.read_bytes(), before)
        self.assertEqual(var.read_text(), vjson)

    def test_a_rest_json_doc_reads_the_variables_file_beside_it_which_is_never_an_out(self):
        doc = self.tmp / "d.json"
        doc.write_text('{"name": "d", "document": {"id": "0:0", "type": "DOCUMENT", "children": [{"id": "0:1", '
                       '"type": "CANVAS", "name": "Page 1", "children": [{"id": "1:1", "type": "FRAME", "name": "F", '
                       '"absoluteBoundingBox": {"x": 0, "y": 0, "width": 100, "height": 100}, "children": []}]}]}}')
        side = self.tmp / "d.variables.json"
        side.write_text('{"meta": {"variableCollections": {"VC:1": {"id": "VC:1", "name": "Brand", "modes": '
                        '[{"modeId": "1:0", "name": "Default"}], "defaultModeId": "1:0", "variableIds": ["V:1"]}}, '
                        '"variables": {"V:1": {"id": "V:1", "name": "accent", "variableCollectionId": "VC:1", '
                        '"resolvedType": "COLOR", "valuesByMode": {"1:0": {"r": 1, "g": 0, "b": 0, "a": 1}}}}}}')
        before = side.read_text()
        r = gc("tokens", doc, self.tmp / "t.css")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("--accent: #FF0000;", (self.tmp / "t.css").read_text())  # FigCraft read the file beside it
        r = gc("tokens", doc, side, "--replace")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{side} is one of the input files", r.stdout)
        self.assertEqual(side.read_text(), before)

    def test_only_names_one_layer_of_the_on_doc_or_the_components_frame(self):
        doc = self.tmp / "d.figcraft"
        r = gc("make", self.plan("component Chip fill=#00ff00 padding=8\n  text chip\n"
                                 "screen A size=100x100 fill=#ffffff\n  text Hi\n"
                                 "screen B size=100x100 fill=#ffffff\n  text Hi\n"), doc)
        self.assertEqual(r.returncode, 0, r.stdout)
        # "Hi" is a text in both screens: once an IndexError traceback
        edit = self.plan("set A fill=#ff0000\n", "e.txt")
        out = self.tmp / "e.png"
        r = gc("make", edit, out, "--on", doc, "--only", "Hi")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn('--only: "Hi" names 2 layers; say which with its path (A/Hi, B/Hi), or #N for the Nth: Hi#2',
                      r.stdout)
        self.assertNotIn("nothing to picture", r.stdout)
        r = gc("make", edit, out, "--on", doc, "--only", "A")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(near(pixel(out, 50, 5), (255, 0, 0)))
        # SKILL.md: pictures leave out the Components frame, `--only Components` shows it (make refused it,
        # with 'did you mean "Components"?')
        plan = self.plan("component Chip fill=#00ff00 padding=8\n  text chip\nscreen S size=100x100\n", "c.txt")
        parts = self.tmp / "parts.png"
        r = gc("make", plan, parts, "--only", "Components")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        w, h, px = lite.decode_png(parts.read_bytes())
        self.assertNotEqual((w, h), (100, 100))  # the parts sheet, not screen S
        self.assertTrue(any(near(c, (0, 255, 0)) for c in px))  # the green chip
        r = gc("make", plan, self.tmp / "x.png", "--only", "Componets")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('--only: no screen "Componets"; did you mean "Components"?', r.stdout)
        self.assertNotIn("nothing to picture", r.stdout)

    def test_raw_steps_that_write_files_are_refused_and_taught_steps_still_run(self):
        # data.fill dir= exported a picture per copy into the folder and component.playground path= wrote its
        # preview, past the refusal list: both could replace the user's files
        (self.tmp / "shots").mkdir()
        r = gc("check", self.plan(
            "component Chip fill=#00ff00 padding=8\n  text chip\n"
            "screen Card size=100x60\n  text x name=T\n  use Chip name=C\n"
            'step data.fill {"id": "$Card", "rows": [{"T": "a", "name": "one"}], "dir": "shots"}\n'
            "step component.playground id=$C path=prev\n"
            "step variable.export path=vars.json\n"
            "step file.saveVersion name=v1\n"
            'step data.fill {"id": "$Card", "rows": [{"T": "b", "name": "two"}]}\n'), cwd=self.tmp)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("FAILED: 3 problem(s) in the plan:", r.stdout)
        self.assertIn('line 6: leave out dir= of "data.fill": FigCraft would write files there (export each copy '
                      'there as <name>.<format>); only OUT is saved', r.stdout)
        self.assertIn('line 7: leave out path= of "component.playground": FigCraft would write files there '
                      '(write the preview there as a PNG); only OUT is saved', r.stdout)
        self.assertIn('line 8: leave out path= of "variable.export"', r.stdout)
        self.assertEqual(list((self.tmp / "shots").iterdir()), [])
        # live `do` gets the same check, before any app is looked for
        r = gc("do", "data.fill", "id=1", "rows=[]", "dir=shots", env={"FIGCRAFT_LITE_STATE": str(self.tmp / "st")})
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('do: leave out dir= of "data.fill"', r.stdout)
        r = gc("do", "file.save", "path=x.figcraft", env={"FIGCRAFT_LITE_STATE": str(self.tmp / "st")})
        self.assertIn('do: leave out "file.save": save the open design with: figcraft-lite save OUT', r.stdout)
        # the step lines SKILL.md and the recipes teach still run (an in-app save too)
        out = self.tmp / "ok.figcraft"
        r = gc("make", self.plan("screen S size=200x100\n  grid cols=2 name=G\n    rect 10x10\n"
                                 "  step layout.setTrack ids=[$G] axis=columns index=0 sizing=fixed\n"
                                 "step file.saveVersion name=v1\n", "ok.txt"), out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(out.exists())

    def test_components_variants_and_copies_with_overrides(self):
        plan = self.plan("variants Button\n"
                         "  variant state=normal fill=#0000ff padding=10,20\n    text Button color=#ffffff\n"
                         "  variant state=hover fill=#ff0000 padding=10,20\n    text Button color=#ffffff\n"
                         "screen S size=300x200 fill=#ffffff\n"
                         "  use Button Sign in state=hover\n")
        doc, png = self.tmp / "c.figcraft", self.tmp / "c.png"
        r = gc("make", plan, doc, png)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("components: Button (state=normal|hover)", gc("info", doc).stdout)
        tree = gc("tree", doc, "S").stdout
        self.assertIn('instance of Button (state=hover)', tree)
        self.assertIn('text "Sign in"', tree)
        self.assertTrue(near(pixel(png, 27, 27), (255, 0, 0)))  # the hover variant's red, at padding 24

    def test_tokens_dark_mode_links_and_text_styles(self):
        plan = self.plan("color brand #0f766e dark=#2dd4bf\ntextstyle Title size=30 weight=bold\n"
                         "screen A size=200x200 fill=brand\n  text Hi style=Title\n  button Next go=B\n"
                         "screen B size=200x200 fill=brand mode=dark\n  button Back go=back\n")
        doc, png = self.tmp / "t.figcraft", self.tmp / "t.png"
        r = gc("make", plan, doc, png)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(near(pixel(png, 5, 5), (0x0f, 0x76, 0x6e)))
        self.assertTrue(near(pixel(png, 305, 5), (0x2d, 0xd4, 0xbf)))  # B, 100 px right of A, in dark mode
        info = gc("info", doc).stdout
        self.assertIn("brand=#0f766e", info)
        self.assertIn("Title (Inter 30 Bold)", info)
        self.assertIn("click → prototype link", gc("tree", doc).stdout)
        css = self.tmp / "t.css"
        self.assertEqual(gc("tokens", doc, css).returncode, 0)
        self.assertIn("--brand: #2DD4BF", css.read_text())

    def test_editing_a_fig_file_changes_text_and_keeps_the_rest(self):
        fig = self.tmp / "a.fig"
        self.assertEqual(gc("make", self.plan("screen Home size=300x200\n  text Old title size=24\n  text Keep me\n"),
                            fig).returncode, 0)
        out = self.tmp / "b.figcraft"
        r = gc("make", self.plan("set Old title text=New title color=#ff0000\nscreen Extra size=100x100\n", "e.txt"),
               out, "--on", fig)
        self.assertEqual(r.returncode, 0, r.stdout)
        tree = gc("tree", out).stdout
        self.assertIn('text "New title"', tree)
        self.assertIn("Inter 24", tree)
        self.assertIn('text "Keep me"', tree)
        self.assertIn('frame "Extra"', tree)
        r = gc("check", self.plan("set Olde title text=x\n", "f.txt"), "--on", fig)
        self.assertIn('no layer "Olde title" in the document; did you mean "Old title"?', r.stdout)

    def test_pdf_svg_and_a_folder_at_two_scales(self):
        plan = self.plan("screen One size=120x80 fill=#ff0000\nscreen Two size=120x80 fill=#0000ff\n")
        pdf, svg, folder = self.tmp / "p.pdf", self.tmp / "p.svg", self.tmp / "frames"
        r = gc("make", plan, pdf, svg)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("(2 pages,", r.stdout)
        self.assertTrue(svg.read_text().startswith("<svg"))
        doc = self.tmp / "p.figcraft"
        gc("make", plan, doc)
        r = gc("export", doc, f"{folder}/", "--scale", "1,2")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["One.png", "One@2x.png", "Two.png", "Two@2x.png"])
        self.assertEqual(lite.decode_png((folder / "Two@2x.png").read_bytes())[:2], (240, 160))
        self.assertTrue(near(pixel(folder / "Two.png", 10, 10), (0, 0, 255)))

    def test_a_picture_goes_in_and_text_off_the_screen_is_warned(self):
        pic = self.tmp / "figure.png"
        shutil.copy(FIGURE, pic)  # a copy: the app never sees the fixture itself
        plan = self.plan("screen S size=400x300 padding=0 fill=#000000\n  image figure.png 400x300\n"
                         "  text This headline is far too long for the screen size=60 at=0,0\n")
        out = self.tmp / "i.png"
        r = gc("make", plan, out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertRegex(r.stdout, r"warning: line 3: \"This headline.*runs past S's (right|bottom) edge by \d+ px")
        g = pixel(out, 200, 160)  # the green figure in the middle
        self.assertGreater(g[1], g[0] + 30)
        self.assertGreater(g[1], g[2] + 30)

    def test_an_emoji_too_big_to_draw_whole_is_refused(self):
        r = gc("check", self.plan("screen S size=400x300\n  text \U0001F950 size=120\n  icon \U0001F525 size=120\n"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED: 1 problem(s) in the plan:", r.stdout)
        self.assertIn("line 2: FigCraft draws an emoji cut off above 108 px: use size=108", r.stdout)

    def test_look_tree_and_code_describe_a_design(self):
        plan = self.plan("screen Card size=200x100 fill=#ffffff\n  text Price size=20 weight=bold\n")
        doc = self.tmp / "l.figcraft"
        gc("make", plan, doc)
        look = gc("look", doc).stdout
        self.assertIn("Card (200x100): brightness", look)
        self.assertEqual(len(re.findall(r"#[0-9a-f]{6}", look)), 10)  # average + 3x3
        html = self.tmp / "c.html"
        self.assertEqual(gc("code", doc, "Card", html).returncode, 0)
        self.assertIn("Price", html.read_text())


def load_gc():
    """gc.py imported in this process under its own name (no app is run: the test replaces subprocess.Popen)."""
    spec = importlib.util.spec_from_file_location("gc_under_test", GC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class StartWithoutTheApp(unittest.TestCase):
    """start's launch line on each kind of install, with a stand-in install and Popen: nothing opens."""

    def test_the_control_folder_goes_in_the_flatpak_args_or_the_native_apps_environment(self):
        # any install (2026-12-03): --env=K=V is Flatpak's; a native app reads its own environment
        self.addCleanup(setattr, lite, "CURRENT", lite.CURRENT)  # the stand-in App must not outlive the test
        for kind in ("native", "flatpak"):
            with self.subTest(kind):
                tmp = Path(tempfile.mkdtemp(prefix="gc-nolive-"))
                self.addCleanup(shutil.rmtree, tmp, True)
                doc = tmp / "d.figcraft"
                doc.write_text("")  # never opened: Popen is fake
                with socket.socket() as s:
                    s.bind(("127.0.0.1", 0))
                    port = s.getsockname()[1]
                calls, socks = [], []

                def popen(cmd, *a, **kw):  # the "app" opens its port and writes its token, as the window would
                    calls.append((list(cmd), dict(kw.get("env") or os.environ)))
                    sock = socket.socket()
                    sock.bind(("127.0.0.1", port))
                    sock.listen()
                    socks.append(sock)
                    (tmp / "state" / "control" / f"{port}.token").write_text("t")
                    return mock.Mock(pid=999999)
                env = fake_install(tmp, "figcraft", kind)
                with mock.patch.dict(os.environ, env):
                    mod = load_gc()
                    mod.STATE = tmp / "state"
                    self.assertEqual(mod.APP.install.kind, kind)  # found before Popen is replaced
                    with mock.patch("subprocess.Popen", popen), contextlib.redirect_stdout(io.StringIO()):
                        mod.cmd_start(str(doc), port)
                for sock in socks:
                    sock.close()
                (cmd, cenv), = calls
                ctl = str(tmp / "state" / "control")
                self.assertEqual(cmd[0], "flatpak" if kind == "flatpak" else env["FIGCRAFT_LITE_GUI"])
                self.assertEqual(f"--env=FIGCRAFT_CONTROL_DIR={ctl}" in cmd, kind == "flatpak", cmd)
                self.assertEqual(cenv["FIGCRAFT_CONTROL_DIR"], ctl)
                self.assertEqual(cmd[-3:], ["--control", str(port), str(doc.resolve())])


@unittest.skipUnless(have_app() and os.environ.get("GC_LIVE"), "set GC_LIVE=1 to drive the open app")
class Live(unittest.TestCase):
    def test_start_show_save_quit(self):
        tmp = Path(tempfile.mkdtemp(prefix="gc-live-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        env = {"FIGCRAFT_LITE_STATE": str(tmp / "state")}  # its own app, never the user's
        try:
            r = gc("start", "--port", "7973", env=env)
            self.assertEqual(r.returncode, 0, r.stdout)
            plan = tmp / "p.txt"
            plan.write_text("screen Live size=200x100 fill=#00ff00\n  text Hello\n")
            r = gc("show", plan, env=env)
            self.assertIn("applied to the open design", r.stdout)
            self.assertIn('"total": 1', gc("do", "node.find", "name=Hello", env=env).stdout)
            out = tmp / "live.png"
            r = gc("save", out, env=env)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertTrue(near(pixel(out, 150, 80), (0, 255, 0)))
        finally:
            self.assertIn("closed", gc("quit", env=env).stdout)
