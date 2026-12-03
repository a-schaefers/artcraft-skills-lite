"""Tests for deckcraft-lite's kc.py, against the real DeckCraft Flatpak.

    python3 -m unittest tests.test_kc                    headless tests (no window)
    KC_LIVE=1 python3 -m unittest tests.test_kc          also the live-app test (opens a window)

Skipped entirely when the Flatpak ai.storyteller.deckcraft isn't installed.
figure.png (copied to a temp folder before use) is the 400x300 drawing on grey #e0e0e0 (a green face in the middle).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KC = ROOT / "deckcraft-lite" / "scripts" / "kc.py"
FIGURE = ROOT / "tests" / "fixtures" / "figure.png"
sys.path.insert(0, str(ROOT / "shared"))
import lite  # noqa: E402

PLAN = """theme Ember
transition fade
footer Acme
numbers

title Acme Rockets sub=Series A
notes Hello everyone.

slide The problem
- Launches cost $10M
- Rockets fly once
  - even small ones
animate bullets fly

big 10x label=cheaper

chart column Revenue
labels 2024, 2025, 2026
series Sales 1, 3, 9

table Plan
row Quarter | Goal
row Q1 | First flight

diagram cycle Loop
- Launch
- Land
- Refuel
"""


def have_app() -> bool:
    return shutil.which("flatpak") is not None and subprocess.run(
        ["flatpak", "info", "ai.storyteller.deckcraft"], capture_output=True).returncode == 0


def kc(*args, env=None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(KC), *map(str, args)], capture_output=True, text=True,
                          timeout=600, env={**os.environ, **(env or {})})


def region(png: Path, x0, y0, x1, y1):
    """Average (r, g, b) of a box given in fractions of the picture."""
    w, h, px = lite.decode_png(png.read_bytes())
    cells = [px[y * w + x] for y in range(int(y0 * h), int(y1 * h)) for x in range(int(x0 * w), int(x1 * w))]
    return [sum(c[i] for c in cells) / len(cells) for i in range(3)]


@unittest.skipUnless(have_app(), "DeckCraft Flatpak not installed")
class Headless(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="kc-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.plan = self.tmp / "plan.txt"
        self.plan.write_text(PLAN)
        self.figure = self.tmp / "figure.png"  # a copy: fixtures are read-only inputs shared by every skill
        shutil.copy(FIGURE, self.figure)

    def test_help_lists_every_command(self):
        out = kc().stdout
        for cmd in ("make", "edit", "check", "outline", "look", "sheet", "list", "commands", "params", "start",
                    "show", "do", "save", "quit"):
            self.assertIn(f"  {cmd}", out)

    def test_a_pptx_reads_back_as_the_plan(self):
        out = self.tmp / "deck.pptx"
        r = kc("make", out, self.plan)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("(6 slides, theme Ember, 1 with notes", r.stdout)
        o = kc("outline", out).stdout
        for line in ("footer Acme", "numbers", "title Acme Rockets sub=Series A    # slide 1", "notes Hello everyone.",
                     "slide The problem    # slide 2", "- Launches cost $10M", "  - even small ones",
                     "animate bullets fly", "transition fade", "add text 10x", "chart column",
                     "labels 2024, 2025, 2026", "series Sales 1, 3, 9", "row Quarter | Goal", "row Q1 | First flight",
                     "diagram cycle", "- Refuel"):
            self.assertIn(line, o)

    def test_pictures_per_slide_show_the_theme_and_the_picture(self):
        out = self.tmp / "s.png"
        r = kc("make", out, "theme Nocturne\npng scale=0.5\nbig 10x label=cheaper\nimage " + str(self.figure) +
               "\nslide Light\n- on a white theme\nbackground #FFFFFF")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("saved 3 pictures, s-01.png to s-03.png", r.stdout)
        self.assertIn("480x270", r.stdout)
        first, second, third = (self.tmp / f"s-0{i}.png" for i in (1, 2, 3))
        self.assertLess(sum(region(first, 0, 0, 0.1, 0.1)), 120)  # Nocturne: a dark slide
        r_, g_, b_ = region(first, 0.4, 0.2, 0.6, 0.5)  # the big number in the accent violet
        self.assertGreater(b_, g_ + 10)
        self.assertGreater(sum(region(third, 0, 0, 0.1, 0.1)), 740)  # its own white background
        g = region(second, 0.4, 0.45, 0.6, 0.65)  # the picture fills the slide: green face in the middle
        self.assertGreater(g[1], g[0] + 30)
        self.assertGreater(sum(region(second, 0.9, 0.0, 1.0, 0.1)), 600)  # grey #e0e0e0 to the edge

    def test_pdf_notes_gif_and_outline_files(self):
        pdf = self.tmp / "d.pdf"
        r = kc("make", pdf, PLAN + "pdf notes\n")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn(", notes,", r.stdout)
        self.assertEqual(len(re.findall(rb"/Type\s*/Page[^s]", pdf.read_bytes())), 6)
        gif = self.tmp / "d.gif"
        r = kc("make", gif, "gif seconds=2 width=480\n" + PLAN)
        self.assertIn("6 frames 480x270, 2 s each", r.stdout)
        self.assertEqual(gif.read_bytes()[:6], b"GIF89a")
        md = self.tmp / "d.md"
        self.assertEqual(kc("make", md, self.plan).returncode, 0)
        self.assertIn("The problem\n\tLaunches cost $10M", md.read_text())
        self.assertIn("can't export video", kc("make", self.tmp / "d.mp4", self.plan).stdout)

    def test_every_mistake_is_reported_before_running(self):
        out = self.tmp / "x.pptx"
        bad = ("- loose bullet\ntheme Embr\ntitle Hi subtitle=There\nslide S\nanimate fly bullets\n"
               "chart colum Sales\nlabels a, b, c\nseries S 1, 2\ntable T\nrow a | b\nrow c\n"
               "image missing.png\nadd icon rocket at=middle\nstep file.save path=/tmp/x.pptx\n"
               "step slide.new titel=x\npicture foo.png\ntransition fade duration=700\nvalues=true\n")
        r = kc("make", out, bad)
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED: 14 problem(s)", r.stdout)
        for text in ("line 1: a - bullet line belongs under", 'did you mean "Ember"', 'unknown setting "subtitle"',
                     "write the target first: animate bullets fly", 'did you mean "column"',
                     'series "S" has 2 numbers but labels has 3', "this row has 1 cells but the first row has 2",
                     "no such file", 'no icon "rocket"', 'leave out "file.save"', 'did you mean "title"',
                     '"picture" is not a plan word: use image FILE', "duration is in seconds",
                     '"values=true" is a setting', "nothing was saved"):
            self.assertIn(text, r.stdout)
        self.assertFalse(out.exists())

    def test_an_existing_out_needs_replace(self):
        out = self.tmp / "o.pptx"
        self.assertEqual(kc("make", out, self.plan).returncode, 0)
        r = kc("make", out, self.plan)
        self.assertIn("already exists: pick a new name (or add --replace", r.stdout)
        self.assertEqual(kc("make", out, self.plan, "--replace").returncode, 0)
        png = self.tmp / "p.png"
        self.assertEqual(kc("make", png, "png scale=0.25\nslide One\nslide Two").returncode, 0)
        self.assertIn("p-01.png already exists", kc("make", png, "png scale=0.25\nslide One\nslide Two").stdout)

    def test_inputs_are_never_overwritten(self):
        deck = self.tmp / "in.pptx"
        self.assertEqual(kc("make", deck, self.plan).returncode, 0)
        before = deck.read_bytes()
        for extra in ((), ("--replace",)):
            r = kc("edit", deck, deck, "slide More", *extra)
            self.assertIn("never overwritten", r.stdout)
        self.assertEqual(deck.read_bytes(), before)

    def test_edit_changes_slides_by_number(self):
        deck = self.tmp / "in.pptx"
        self.assertEqual(kc("make", deck, self.plan).returncode, 0)
        out = self.tmp / "v2.pptx"
        fix = "on 2 title=The real problem\n- Too expensive\nnotes New notes.\ndelete 3\nreplace Acme with=Zenith\n" \
              "slide Questions?\n- ask away"
        self.assertIn("1 new slide(s), 1 changed", kc("check", fix, deck).stdout)
        r = kc("edit", deck, out, fix)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("(6 slides,", r.stdout)
        o = kc("outline", out).stdout
        for line in ("title Zenith Rockets", "slide The real problem    # slide 2", "- Too expensive", "notes New notes.",
                     "slide Questions?    # slide 6"):
            self.assertIn(line, o)
        self.assertNotIn("10x", o)
        self.assertIn("use it with edit IN OUT PLAN", kc("check", "on 2\nnotes x").stdout)
        self.assertIn("write: on 2 title=New", kc("check", "on 2\ntitle New", deck).stdout)

    def test_a_slides_own_background_wins_over_the_decks(self):
        out = self.tmp / "bg.png"
        r = kc("make", out, "png scale=0.25\nbackground #000000\nslide Black\nslide Red\nbackground #FF0000")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertLess(sum(region(self.tmp / "bg-01.png", 0, 0, 0.1, 0.1)), 30)  # the deck's black
        red = region(self.tmp / "bg-02.png", 0, 0, 0.1, 0.1)  # its own red
        self.assertGreater(red[0], 200)
        self.assertLess(red[1] + red[2], 60)
        deck = self.tmp / "in.pptx"
        self.assertEqual(kc("make", deck, "slide One\nslide Two").returncode, 0)
        r = kc("edit", deck, self.tmp / "e.png", "png scale=0.25\nbackground #000000\non 2\nbackground #FF0000")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertLess(sum(region(self.tmp / "e-01.png", 0, 0, 0.1, 0.1)), 30)
        red = region(self.tmp / "e-02.png", 0, 0, 0.1, 0.1)
        self.assertGreater(red[0], 200)
        self.assertLess(red[1] + red[2], 60)

    def test_raw_steps_that_write_files_are_refused(self):
        out = self.tmp / "w.pptx"
        r = kc("make", out, "slide One\nstep file.recovery.save\nstep review.addToDictionary word=Zenith")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('line 2: leave out "file.recovery.save": it writes files (its name says "save"); only OUT is '
                      "saved, and no other file is changed", r.stdout)
        self.assertIn('line 3: leave out "review.addToDictionary": it adds the word to your spelling dictionary '
                      "file; only OUT is saved, and no other file is changed", r.stdout)
        self.assertFalse(out.exists())
        # the raw steps plan.md teaches still run, and a picture a step reads is an input
        r = kc("make", out, f"blank\nadd shape star5 at=center\nstep shape.rotate deg=15 ids=[$shape]\n"
                            f"step insert.picture path={self.figure}")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("add image", kc("outline", out).stdout)

    def test_pictures_a_plan_reads_are_never_overwritten(self):
        pic = self.tmp / "s-01.png"  # the name the first slide of OUT s.png would get
        shutil.copy(FIGURE, pic)
        before = pic.read_bytes()
        for plan in (f"png scale=0.25\nslide One\nstep insert.picture path={pic}\nslide Two",
                     f"png scale=0.25\nimage {pic}\nslide Two"):
            r = kc("make", self.tmp / "s.png", plan, "--replace")
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn(f"{pic} is one of the input files: pick a new name, inputs are never overwritten", r.stdout)
            self.assertEqual(pic.read_bytes(), before)

    def test_a_picture_in_a_list_param_is_an_input(self):
        pic = self.tmp / "s-01.png"  # insert.photoAlbum names its pictures inside pictures=[{path}]
        shutil.copy(FIGURE, pic)
        before = pic.read_bytes()
        r = kc("make", self.tmp / "s.png", 'png scale=0.25\nslide One\nstep insert.photoAlbum '
               f'{{"pictures":[{{"path":"{pic}"}}]}}\nslide Two', "--replace")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{pic} is one of the input files: pick a new name, inputs are never overwritten", r.stdout)
        self.assertEqual(pic.read_bytes(), before)

    def test_slides_a_step_adds_never_overwrite_an_input(self):
        pic = self.tmp / "s-03.png"  # only the slide step.duplicate adds would be named s-03.png
        shutil.copy(FIGURE, pic)
        before = pic.read_bytes()
        r = kc("make", self.tmp / "s.png", f"png scale=0.25\nslide One\nimage {pic} title=Pic\nstep slide.duplicate",
               "--replace")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{pic} is one of the input files: pick a new name, inputs are never overwritten", r.stdout)
        self.assertEqual(pic.read_bytes(), before)
        self.assertFalse((self.tmp / "s-01.png").exists())  # nothing was saved

    def test_one_slide_png(self):
        r = kc("make", self.tmp / "one.png", "png scale=0.25\nslide One")  # one slide: DeckCraft names it one.png
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("saved 1 picture, one-01.png in", r.stdout)
        self.assertTrue((self.tmp / "one-01.png").exists())

    def test_lookups_and_look(self):
        self.assertIn("Coral Reef", kc("list", "themes").stdout)
        self.assertIn("timeline", kc("list", "diagrams").stdout)
        self.assertIn("push", kc("list", "transitions").stdout)
        self.assertIn("waterfall", kc("list", "charts").stdout)
        self.assertIn("transition.set", kc("commands", "transition").stdout)
        self.assertIn("transition.set: {kind:", kc("params", "transition.set").stdout)
        deck = self.tmp / "l.pptx"
        self.assertEqual(kc("make", deck, "theme Paper\nslide White\n- page").returncode, 0)
        r = kc("look", deck)
        self.assertIn('slide 1 "White" (Title and Content, 2 shapes): brightness', r.stdout)
        sheet = self.tmp / "sheet.png"
        r = kc("sheet", self.plan.with_name("l.pptx"), sheet)
        self.assertIn("row 1: 1 White", r.stdout)
        self.assertTrue(sheet.exists())


@unittest.skipUnless(have_app() and os.environ.get("KC_LIVE"), "set KC_LIVE=1 to open DeckCraft")
class Live(unittest.TestCase):
    def test_start_show_save_quit(self):
        tmp = Path(tempfile.mkdtemp(prefix="kc-live-"))
        env = {"DECKCRAFT_LITE_STATE": str(tmp / "state")}  # never the user's own app
        try:
            r = kc("start", "--port", "7975", env=env)
            self.assertIn("remote control on port 7975", r.stdout)
            r = kc("show", "theme Harbor\ntitle Live deck\nslide Two\n- a point\nnotes said live", env=env)
            self.assertIn("the open deck now has 2 slide(s)", r.stdout)
            r = kc("do", "slide.go", "index=0", env=env)
            self.assertIn('"index": 0', r.stdout)
            r = kc("save", tmp / "live.pptx", env=env)
            self.assertIn("(2 slides, theme Harbor, 1 with notes", r.stdout)
            self.assertIn("- a point", kc("outline", tmp / "live.pptx").stdout)
        finally:
            kc("quit", env=env)
            shutil.rmtree(tmp, True)


if __name__ == "__main__":
    unittest.main()
