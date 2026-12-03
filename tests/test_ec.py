"""Tests for effectcraft-lite's ec.py, against the real EffectCraft Flatpak.

    python3 -m unittest tests.test_ec                    headless tests (no window)
    EC_LIVE=1 python3 -m unittest tests.test_ec          also the live-app test (opens a window)

Skipped entirely when the Flatpak ai.storyteller.effectcraft isn't installed.
Fixtures: figure.png is the 400x300 drawing on grey #e0e0e0; colors.mp4 is 4 s at 320x180,
one colour per second (red, green, blue, yellow).
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EC = ROOT / "effectcraft-lite" / "scripts" / "ec.py"
FIXTURES = ROOT / "tests" / "fixtures"
FIGURE, COLORS = FIXTURES / "figure.png", FIXTURES / "colors.mp4"
sys.path.insert(0, str(ROOT / "shared"))
import lite  # noqa: E402


def have_app() -> bool:
    return shutil.which("flatpak") is not None and subprocess.run(
        ["flatpak", "info", "ai.storyteller.effectcraft"], capture_output=True).returncode == 0


def ec(*args, env=None, cwd=None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(EC), *map(str, args)], capture_output=True, text=True,
                          timeout=900, env={**os.environ, **(env or {})}, cwd=cwd)


def count(px, test) -> int:
    return sum(1 for p in px if test(p))


def centroid_x(w, px, test):
    xs = [i % w for i, p in enumerate(px) if test(p)]
    return sum(xs) / len(xs) if xs else None


RED = lambda p: p[0] > 200 and p[1] < 60 and p[2] < 60  # noqa: E731
WHITE = lambda p: min(p) > 200  # noqa: E731


@unittest.skipUnless(have_app(), "EffectCraft Flatpak not installed")
class Headless(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ec-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def frame(self, src, t):
        out = self.tmp / f"f{t}.png"
        out.unlink(missing_ok=True)
        r = ec("frame", src, t, out)
        self.assertEqual(r.returncode, 0, r.stdout)
        return lite.decode_png(out.read_bytes())

    def make(self, plan, name):
        out = self.tmp / name
        r = ec("make", plan, out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("saved", r.stdout)
        return out

    def test_help_lists_every_command(self):
        out = ec().stdout
        for cmd in ("make", "check", "info", "look", "frame", "sheet", "templates", "effects", "fonts", "commands",
                    "params", "start", "show", "do", "save", "quit", "--replace"):
            self.assertIn(f"  {cmd}", out)

    def test_text_shows_only_between_at_and_for(self):
        proj = self.make("comp 320x180 seconds=3\ntext HELLO at=1 for=1 size=60", "t.ecproj")
        whites = [count(self.frame(proj, t)[2], WHITE) for t in (0.5, 1.5, 2.5)]
        self.assertEqual(whites[0], 0)
        self.assertGreater(whites[1], 300)
        self.assertEqual(whites[2], 0)

    def test_move_slides_a_shape_across(self):
        proj = self.make("comp 320x180 seconds=2\nshape ellipse size=40 color=#ff0000 name=dot\n"
                         "move dot from=40,90 to=right at=0 for=1", "m.ecproj")
        w, _, a = self.frame(proj, 0)
        _, _, b = self.frame(proj, 1.5)
        self.assertLess(centroid_x(w, a, RED), 60)
        self.assertGreater(centroid_x(w, b, RED), 260)

    def test_effect_settings_and_fade(self):
        proj = self.make("comp 320x180 seconds=2\nshape rect size=100x100 color=#ff0000 name=box\n"
                         "effect Fill on=box color=#00ff00\nfade box in for=1", "e.ecproj")
        _, _, start = self.frame(proj, 0)
        _, _, end = self.frame(proj, 1.5)
        green = lambda p: p[1] > 200 and p[0] < 60  # noqa: E731
        self.assertEqual(count(start, green), 0)       # faded out at the start
        self.assertGreater(count(end, green), 9000)    # the Fill effect turned the red box green
        self.assertEqual(count(end, RED), 0)

    def test_template_controls_and_an_extra_layer(self):
        out = self.make('template lower-third name="Ada Lovelace" title=Mathematician bar_color=#ff3366\n'
                        "text NEW where=top-right at=1", "lt.png")
        self.assertTrue(out.exists())
        proj = self.make('template lower-third bar_color=#ff3366', "lt.ecproj")
        _, _, px = self.frame(proj, 3)
        pink = lambda p: p[0] > 230 and 30 < p[1] < 80 and 80 < p[2] < 130  # noqa: E731
        self.assertGreater(count(px, pink), 20000)

    def test_image_size_is_a_share_of_the_width(self):
        proj = self.make(f"comp 400x200 seconds=1\nimage {FIGURE} size=50", "i.ecproj")
        w, h, px = self.frame(proj, 0.5)
        row = [px[100 * w + x] for x in range(w)]
        lit = [x for x, p in enumerate(row) if sum(p) > 60]
        self.assertAlmostEqual(lit[-1] - lit[0], 200, delta=6)  # 50% of 400 px

    def test_video_background_plays(self):
        proj = self.make(f"comp 320x180 seconds=4\nvideo {COLORS} size=fill", "v.ecproj")
        _, _, a = self.frame(proj, 0.5)
        _, _, b = self.frame(proj, 2.5)
        self.assertGreater(count(a, lambda p: p[0] > 150 and p[2] < 80), 40000)  # red second
        self.assertGreater(count(b, lambda p: p[2] > 150 and p[0] < 80), 40000)  # blue second

    def test_every_mistake_is_reported_before_running(self):
        out = self.tmp / "x.mp4"
        r = ec("make", "comp 640x360 secs=3\ntext Hi animate=typewritr colour=#fff\nshape hexagon\n"
                       "move text9 to=middle\neffect Gausian Blur\neffect Glow radius=5000 operation=Sideways\n"
                       "step layer.newText txt=hi\nstep render.preRender\ntextt hello", out)
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED: 11 problem(s)", r.stdout)
        for text in ('did you mean "seconds"', 'did you mean "typewriter"', 'did you mean "color"',
                     'no layer named "text9"; did you mean "text1"', 'did you mean "Gaussian Blur"',
                     "Glow radius must be from 0 to 1000", "Glow operation must be one of: On Top, Behind, None",
                     'did you mean "text"', 'leave out "render.preRender"', "nothing was saved"):
            self.assertIn(text, r.stdout)
        self.assertFalse(out.exists())

    def test_outputs_by_ending(self):
        plan = "comp 200x100 seconds=1 fps=10\ntransparent\nshape ellipse size=50 color=#ff0000"
        png = self.make(plan, "s.png")
        self.assertGreater(lite.png_alpha(png.read_bytes()), 0.8)  # see-through around the dot
        r = ec("make", plan, self.tmp / "seq/")
        self.assertIn("(10 PNG frames", r.stdout)
        for name in ("a.mp4", "a.gif", "a.mov", "a.webm"):
            self.assertGreater(self.make("comp 160x90 seconds=1\ntext hi", name).stat().st_size, 1000)
        self.assertIn("can't save .mkv", ec("make", "text hi", self.tmp / "a.mkv").stdout)
        self.assertIn("never overwritten", ec("make", f"image {FIGURE}", FIGURE).stdout)

    def test_template_goes_see_through_over_video(self):
        pink = lambda p: p[0] > 230 and 30 < p[1] < 80 and 80 < p[2] < 130  # noqa: E731
        png = self.make("template lower-third name=Ada Lovelace title=Chief Baker bar_color=#ff3366\n"
                        "transparent\nstill 3", "lt.png")
        self.assertGreater(lite.png_alpha(png.read_bytes()), 0.8)  # its backdrop is gone
        self.assertGreater(count(lite.decode_png(png.read_bytes())[2], pink), 20000)
        big = self.make("template lower-third bar_color=#ff3366 scale=150\ntransparent\nstill 3", "big.png")
        self.assertGreater(count(lite.decode_png(big.read_bytes())[2], pink), 40000)  # 1.5 x 1.5 the bar
        proj = self.make(f"template lower-third bar_color=#ff3366\nvideo {COLORS}", "ltv.ecproj")
        _, _, px = self.frame(proj, 0.5)
        self.assertGreater(count(px, pink), 20000)                                    # the bar on top
        self.assertGreater(count(px, lambda p: p[0] > 150 and p[1] < 60 and p[2] < 40), 100000)  # red video under

    def test_transparent_needs_an_ending_that_keeps_it(self):
        r = ec("make", "transparent\ntext hi", self.tmp / "a.mp4")
        self.assertEqual(r.returncode, 1)
        self.assertIn("transparent can't be kept in .mp4: save as .mov", r.stdout)
        png = self.make("comp 200x100 seconds=1\ntransparent\nshape ellipse size=50 color=#ff0000", "dot.png")
        self.assertIn("dot.png: 200x100 picture", ec("info", png).stdout)
        self.assertRegex(ec("look", png).stdout, r"\d+% see-through")
        r = ec("make", "comp 200x100 seconds=3\ntext hi", self.tmp / "mid.png")
        self.assertIn("using the one at 1.5 s", r.stdout)

    def test_shake_only_in_its_window_and_slam(self):
        proj = self.make("comp 320x180 seconds=3\nshape rect size=40x40 color=#ff0000 name=box\n"
                         "shake box at=1 for=1 amount=30", "sh.ecproj")
        xs = [centroid_x(self.frame(proj, t)[0], self.frame(proj, t)[2], RED) for t in (0.5, 1.2, 1.4, 1.6, 2.5)]
        self.assertAlmostEqual(xs[0], 160, delta=1)
        self.assertAlmostEqual(xs[4], 160, delta=1)
        self.assertGreater(max(abs(x - 160) for x in xs[1:4]), 3)
        proj = self.make("comp 320x180 seconds=2\nshape rect size=40x40 color=#ff0000 name=box\nslam box at=0.5",
                         "sl.ecproj")
        sizes = [count(self.frame(proj, t)[2], RED) for t in (0.55, 1.5)]
        self.assertGreater(sizes[0], 4 * sizes[1])          # crashes in from big
        self.assertAlmostEqual(sizes[1], 1600, delta=200)   # settles at its own size

    def test_glow_shows_and_effect_values_are_sanity_checked(self):
        plain = self.make("comp 320x180 seconds=1 background=#0a1a3a\ntext NOVA size=60", "p.png")
        glow = self.make("comp 320x180 seconds=1 background=#0a1a3a\ntext NOVA size=60 glow=true", "g.png")
        halo = lambda p: 40 < p[0] < 200 and p[2] > 70  # noqa: E731  lighter than the background, not white
        a, b = (count(lite.decode_png(f.read_bytes())[2], halo) for f in (plain, glow))
        self.assertGreater(b, a + 1500)
        self.assertLess(count(lite.decode_png(glow.read_bytes())[2], WHITE), 4000)  # not burnt to white
        r = ec("check", "shape rect\neffect Gaussian Blur blurriness=5000")
        self.assertEqual(r.returncode, 0)
        self.assertIn("blurriness=5000 is far above the usual 0-100", r.stdout)

    def test_animate_speed_and_hidden_layers_noted(self):
        proj = self.make("comp 320x180 seconds=3\ntext HELLO size=60 animate=fade-up speed=3", "a.ecproj")
        self.assertGreater(count(self.frame(proj, 0.6)[2], WHITE), 300)  # 1.5 s / 3: done by 0.5 s
        r = ec("check", "comp 320x180 seconds=5\ntext BRAND for=3\ntext Hi at=1 for=1 animate=typewriter")
        self.assertIn("note: text1 disappears at 3 s (its for=) and nothing replaces it", r.stdout)
        self.assertIn("note: line 3: animate=typewriter takes 2 s but the text shows for 1 s", r.stdout)
        self.assertIn("ok:", r.stdout)

    def test_an_existing_out_needs_replace(self):
        out = self.make("comp 160x90 seconds=1\ntext hi", "same.png")
        r = ec("make", "comp 160x90 seconds=1\ntext ho", out)
        self.assertEqual(r.returncode, 1)
        self.assertIn("already exists: pick a new name (or add --replace to replace it)", r.stdout)
        self.assertEqual(ec("make", "comp 160x90 seconds=1\ntext ho", out, "--replace").returncode, 0)
        self.assertIn("never overwritten", ec("make", f"image {FIGURE}", FIGURE, "--replace").stdout)
        seq = self.tmp / "seq"
        self.assertEqual(ec("make", "comp 64x64 seconds=0.5 fps=4\ntext a", seq).returncode, 0)
        self.assertIn("already exists", ec("make", "comp 64x64 seconds=0.5 fps=4\ntext a", seq).stdout)
        self.assertIn("(2 PNG frames", ec("make", "comp 64x64 seconds=0.5 fps=4\ntext a", seq, "--replace").stdout)
        self.assertIn("already exists", ec("frame", COLORS, 1, out).stdout)

    def test_text_centres_on_xy_and_on_a_shape(self):
        proj = self.make("comp 400x200 seconds=1\ntext HELLO size=40 where=120,60", "c.ecproj")
        w, _, px = self.frame(proj, 0.5)
        ys = [i // w for i, p in enumerate(px) if WHITE(p)]
        self.assertAlmostEqual(sum(ys) / len(ys), 60, delta=3)            # the middle, not the baseline
        self.assertAlmostEqual(centroid_x(w, px, WHITE), 120, delta=4)
        proj = self.make("comp 400x200 seconds=3\nshape rounded size=120x50 color=#ff0000 where=top-right name=b\n"
                         "text LIVE size=30 on=b\npulse b amount=50 speed=0.5", "b.ecproj")
        w, h, a = self.frame(proj, 0)
        _, _, b = self.frame(proj, 1)                                     # the pulse at its biggest
        reds = [i for i, p in enumerate(a) if RED(p)]
        whites = [i for i, p in enumerate(a) if WHITE(p)]
        rx, ry = sum(i % w for i in reds) / len(reds), sum(i // w for i in reds) / len(reds)
        self.assertAlmostEqual(rx, 400 - 24 - 60, delta=3)                # a 6% margin from the right
        self.assertAlmostEqual(sum(i % w for i in whites) / len(whites), rx, delta=3)
        self.assertAlmostEqual(sum(i // w for i in whites) / len(whites), ry, delta=3)
        self.assertGreater(count(b, RED), 1.8 * count(a, RED))           # the badge grew...
        self.assertGreater(count(b, WHITE), 1.8 * count(a, WHITE))       # ...and its text with it

    def test_a_short_video_loops_holds_or_is_noted(self):
        r = ec("check", f"comp 320x180 seconds=6\nvideo {COLORS}")
        self.assertIn("video1 ends at 4 s but the video lasts 6 s", r.stdout)
        red, yellow = (lambda p: p[0] > 150 and p[1] < 80), (lambda p: p[0] > 150 and p[1] > 150 and p[2] < 80)
        loop = self.make(f"comp 320x180 seconds=6\nvideo {COLORS} loop=true", "l.ecproj")
        self.assertGreater(count(self.frame(loop, 4.5)[2], red), 40000)   # back to the first second
        hold = self.make(f"comp 320x180 seconds=6\nvideo {COLORS} hold=true", "h.ecproj")
        self.assertGreater(count(self.frame(hold, 5.5)[2], yellow), 40000)  # the last frame, frozen
        self.assertIn("4 s", ec("info", self.make(f"comp 320x180\nvideo {COLORS}", "auto.mp4")).stdout)

    def test_more_mistakes_caught(self):
        r = ec("check", "comp 640x360 seconds=3\ntext hi at=4\nshape circle name=c\nmove c from=left to=middle\n"
                        "effect Blurr\nstep export path=x.mp4")
        self.assertIn("FAILED: 4 problem(s)", r.stdout)
        for text in ("at=4 is past the end of the 3 s video", "did you mean from=off-left",
                     'no effect "Blurr"; did you mean "Gaussian Blur"', "OUT's ending decides the format"):
            self.assertIn(text, r.stdout)
        self.assertNotIn("circle", r.stdout)                              # circle is an ellipse
        self.assertIn("note: no comp line, so the picture is 1920x1080", ec("check", "text hi").stdout)
        r = ec("check", "comp 320x180 seconds=1\ntransparent\ntext hi", self.tmp / "t.gif")
        self.assertIn("transparent can't be kept in .gif", r.stdout)
        self.assertIn("t.mov can be saved", ec("check", "comp 320x180 seconds=1\ntransparent\ntext hi",
                                              self.tmp / "t.mov").stdout)

    def test_two_files_with_one_name_stay_apart(self):
        (self.tmp / "ia").mkdir()
        (self.tmp / "ib").mkdir()
        shutil.copy(FIGURE, self.tmp / "ia" / "logo.png")  # 400x300 grey drawing
        (self.tmp / "ib" / "logo.png").write_bytes(lite.encode_png(40, 30, [(255, 0, 0)] * 1200))  # red 40x30
        proj = self.make(f"comp 400x200 seconds=1\nimage {self.tmp}/ia/logo.png size=40 where=left\n"
                         f"image {self.tmp}/ib/logo.png size=40 where=right", "two.ecproj")
        w, h, px = self.frame(proj, 0.5)
        left = [p for i, p in enumerate(px) if i % w < w // 2]
        right = [p for i, p in enumerate(px) if i % w >= w // 2]
        grey = lambda p: all(215 < c < 230 for c in p)  # noqa: E731
        self.assertGreater(count(left, grey), 10000)              # the drawing, 160 px wide, on the left
        self.assertEqual(count(left, RED), 0)
        self.assertAlmostEqual(count(right, RED), 160 * 120, delta=800)  # the red one, scaled 4x, on the right
        self.assertEqual(count(right, grey), 0)

    def test_still_is_checked_against_the_real_length(self):
        r = ec("check", "comp 320x180\ntext HI for=8\nstill 7", self.tmp / "s.png")
        self.assertEqual(r.returncode, 0, r.stdout)              # no seconds=: 8.5 s, as the text needs
        r = ec("check", "comp 320x180\ntext HI for=8\nstill 9", self.tmp / "s.png")
        self.assertIn("still=9 is past the end (8.5 s)", r.stdout)

    def test_steps_that_write_files_are_refused_and_read_files_are_inputs(self):
        side, preset = self.tmp / "side.json", self.tmp / "a.ecpreset"
        out = self.tmp / "o.png"
        r = ec("make", f"comp 320x180 seconds=1\ntext hi\nstep file.exportLottie path={side}\n"
                       f"step anim.savePreset path={preset}\nstep file.incrementAndSave", out)
        self.assertEqual(r.returncode, 1)
        self.assertIn('line 3: leave out "file.exportLottie": it writes files (its name says "exportLottie"); '
                      "only OUT is saved, and no other file is changed", r.stdout)
        self.assertIn(f'line 4: leave out "anim.savePreset": path={preset} names a file that doesn\'t exist yet',
                      r.stdout)
        self.assertIn('line 5: leave out "file.incrementAndSave": it writes files', r.stdout)  # no doc: by its id
        self.assertFalse(side.exists() or preset.exists() or out.exists())
        r = ec("do", "comp.saveFrameAs", f"path={self.tmp / 'f.png'}",
               env={"EFFECTCRAFT_LITE_STATE": str(self.tmp / "state")})  # refused before any app is asked
        self.assertIn('leave out "comp.saveFrameAs": it writes files', r.stdout)
        pic = self.tmp / "pic.png"                                # a file only a reading step names
        shutil.copy(FIGURE, pic)
        r = ec("make", f'comp 320x180 seconds=1\nstep file.import paths=["{pic}"]', pic, "--replace")
        self.assertIn("is one of the input files: pick a new name, inputs are never overwritten", r.stdout)
        self.assertEqual(pic.read_bytes(), FIGURE.read_bytes())
        proj = self.make("comp 320x180 seconds=1\nshape rect size=40x40 color=#ff0000 name=box\n"
                         "step prop.set layer=box path=transform/rotation value=45", "rot.ecproj")
        w, _, px = self.frame(proj, 0.5)                           # a raw step still works: turned 45 degrees
        xs = [i % w for i, p in enumerate(px) if RED(p)]
        self.assertGreater(max(xs) - min(xs), 52)                  # 40 * 1.41 = 56 wide, not 40

    def test_steps_that_write_to_a_bare_name_are_refused(self):
        # file.collectFiles folder=coll wrote coll/Untitled Project.ecproj and coll/(Footage)/ next to the plan
        plan = self.tmp / "p.txt"
        plan.write_text("comp 320x180 seconds=1\ntext hi\n"
                        "step file.collectFiles folder=coll\n"
                        "step contentFill.generate outputDir=fill\n"
                        "step anim.savePreset path=look.ecpreset\n"
                        "step templates.create id=x footageDir=feet\n"
                        'step file.runScript steps=[{"command":"file.saveAs","params":{"path":"x.ecproj"}}]\n'
                        "step script.run code=1\n"
                        "step project.move folder=Bin\n")             # a folder of the project, not on disk
        r = ec("check", plan, self.tmp / "o.png", cwd=self.tmp)
        self.assertEqual(r.returncode, 1)
        tail = "; only OUT is saved, and no other file is changed"
        for line in ('line 3: leave out "file.collectFiles": folder=coll names a folder the step writes into',
                     'line 4: leave out "contentFill.generate": outputDir=fill names a folder the step writes into',
                     'line 5: leave out "anim.savePreset": path=look.ecpreset names a file that doesn\'t exist yet, '
                     'so the step would write it',
                     'line 6: leave out "templates.create": footageDir=feet names a folder the step writes into',
                     'line 7: leave out "file.runScript": it runs a script, which can save or write files',
                     'line 8: leave out "script.run": it runs a script, which can save or write files'):
            self.assertIn(line + tail, r.stdout)
        self.assertNotIn("line 9", r.stdout)
        r = ec("make", "comp 320x180 seconds=1\nstep file.collectFiles folder=coll", self.tmp / "c.ecproj",
               cwd=self.tmp)
        self.assertIn('leave out "file.collectFiles": folder=coll names a folder', r.stdout)
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), ["p.txt"])  # no coll/, no c.ecproj
        r = ec("do", "file.collectFiles", "folder=coll", cwd=self.tmp,
               env={"EFFECTCRAFT_LITE_STATE": str(self.tmp / "state")})  # refused before any app is asked
        self.assertIn('leave out "file.collectFiles": folder=coll names a folder', r.stdout)
        self.assertNotIn("not started", r.stdout)
        (self.tmp / "a.ecproj").write_text("{}")                  # a project a reading step names, by a bare name
        r = ec("make", "comp 320x180 seconds=1\nstep file.importProject path=a.ecproj", self.tmp / "a.ecproj",
               "--replace", cwd=self.tmp)
        self.assertIn("is one of the input files: pick a new name, inputs are never overwritten", r.stdout)
        self.assertEqual((self.tmp / "a.ecproj").read_text(), "{}")

    def test_scripts_helpers_and_effectcrafts_own_files_are_refused(self):
        # help.enableLogging wrote /tmp/Logs/EffectCraft Log.txt and contentFill.generate (no outputDir)
        # wrote /tmp/effectcraft-fill/S_Fill_1/fill_*.png headless; the others run scripts or native helpers,
        # delete EffectCraft's templates, stored files or disk cache, download into its folders, or change
        # its settings files
        script = "it runs a script, which can save or write files"
        window = "it works a script's window, and the script can then save or write files"
        helper = "it starts effect helper programs (native code), which can write files"
        own = "it adds or removes files in EffectCraft's own folders, which stay after this run"
        prefs = "it changes EffectCraft's own settings files, which stay after this run"
        refused = [("file.runStartupScripts", script), ("file.runShutdownScripts", script),
                   ("script.runTasks", script), ('window.scriptPanel name="Layer Tools.jsx"', script),
                   ("window.restoreScriptPanels", script), ("scriptui.click widget=ok", window),
                   ("scriptui.set widget=name value=x", window), ("scriptui.close", window),
                   ("scriptui.fileDialog paths=null", window),
                   ("effect.helpers.scan", helper), ("effect.helpers.load path=ofx", helper),
                   ("templates.delete id=user/a.ectemplate", own), ("storage.clear what=all", own),
                   ("library.refresh", own), ("library.preview id=glow", own),
                   ("prefs.set key=scripting.allowScriptsWriteFiles value=true", prefs), ("prefs.reset", prefs),
                   ("script.settings.save section=a key=b value=c", prefs),
                   ("comp.savePreset name=P width=10 height=10 pixelAspect=1 frameRate=30", prefs),
                   ("comp.deletePreset name=P", prefs), ("shortcuts.preset op=delete name=Mine", prefs),
                   ("window.saveWorkspaceAs name=Mine", prefs), ("mediaBrowser.addFavorite path=/tmp", prefs),
                   ("file.clearRecent", prefs),
                   ("help.enableLogging on=true", "it writes a log file"),
                   ("contentFill.generate", "it renders the fill as PNG files (in /tmp/effectcraft-fill when "
                                            "there is no outputDir=)"),
                   ("layer.newContentAwareFill", "it renders the fill as PNG files (in /tmp/effectcraft-fill "
                                                 "when there is no outputDir=)"),
                   ("file.collectFiles", "it copies the project and its footage into a folder"),
                   ("edit.purge", "it also deletes EffectCraft's disk cache files (what=memory only empties "
                                  "memory)"),
                   ("edit.purge what=disk", "what=disk deletes EffectCraft's disk cache files (what=memory only "
                                            "empties memory)")]
        plan = "comp 320x180 seconds=1\ntext hi name=t\n" + "".join(f"step {s}\n" for s, _ in refused) + \
            "step edit.purge what=memory\nstep prop.set layer=t path=transform/rotation value=10\n"
        r = ec("check", plan, self.tmp / "o.png", cwd=self.tmp)
        self.assertEqual(r.returncode, 1, r.stdout)
        for n, (s, why) in enumerate(refused, 3):
            self.assertIn(f'line {n}: leave out "{s.split()[0]}": {why}; only OUT is saved, and no other file '
                          "is changed", r.stdout)
        n = len(refused) + 3
        self.assertNotIn(f"line {n}:", r.stdout)                  # emptying the memory cache, and editing, pass
        self.assertNotIn(f"line {n + 1}:", r.stdout)
        r = ec("do", "file.runStartupScripts", env={"EFFECTCRAFT_LITE_STATE": str(self.tmp / "state")})
        self.assertIn(f'leave out "file.runStartupScripts": {script}', r.stdout)  # refused before any app is asked
        self.assertNotIn("not started", r.stdout)
        r = ec("do", "prefs.set", "key=autoSave.location", "value=custom",
               env={"EFFECTCRAFT_LITE_STATE": str(self.tmp / "state")})
        self.assertIn(f'leave out "prefs.set": {prefs}', r.stdout)

    def test_a_purge_of_the_disk_cache_is_refused_in_every_form(self):
        # headless (disk cache seeded with 9 frames): what= missing, null, a number, true/false, a list or an
        # object all purged "all" and deleted the files; so did "all", "memoryAndDisk" and "disk". Any other
        # string ("memory", "3d", "Disk", "", "null") is used as given and left the disk cache alone
        tail = "deletes EffectCraft's disk cache files (what=memory only empties memory); only OUT is saved, " \
               "and no other file is changed"
        refused = [("edit.purge what=null", "what=null is read as what=all: it also"),
                   ('edit.purge {"what": null}', "what=null is read as what=all: it also"),
                   ("edit.purge what=3", "what=3 is read as what=all: it also"),
                   ("edit.purge what=false", "what=false is read as what=all: it also"),
                   ('edit.purge what=["memory"]', 'what=["memory"] is read as what=all: it also'),
                   ('edit.purge {"what": {"a": 1}}', 'what={"a": 1} is read as what=all: it also'),
                   ("edit.purge what=all", "what=all"), ("edit.purge what=memoryAndDisk", "what=memoryAndDisk")]
        passed = ["edit.purge what=memory", "edit.purge what=3d", "edit.purge what=Disk", 'edit.purge what="null"']
        plan = "comp 320x180 seconds=1\n" + "".join(f"step {s}\n" for s, _ in refused) + \
            "".join(f"step {s}\n" for s in passed)
        r = ec("check", plan, self.tmp / "o.png", cwd=self.tmp)
        self.assertEqual(r.returncode, 1, r.stdout)
        for n, (s, why) in enumerate(refused, 2):
            self.assertIn(f'line {n}: leave out "edit.purge": {why} {tail}', r.stdout)
        for n in range(len(refused) + 2, len(refused) + 2 + len(passed)):
            self.assertNotIn(f"line {n}:", r.stdout)
        r = ec("do", "edit.purge", "what=null", env={"EFFECTCRAFT_LITE_STATE": str(self.tmp / "state")})
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('leave out "edit.purge": what=null is read as what=all', r.stdout)  # before any app is asked
        self.assertNotIn("not started", r.stdout)

    def test_lookups_and_seeing(self):
        self.assertIn("bar_color=", ec("templates").stdout)
        self.assertIn("blurriness", ec("effects", "Gaussian Blur").stdout)
        self.assertIn("Inter", ec("fonts", "Inter").stdout)
        self.assertIn("layer.newText", ec("params", "layer.newText").stdout)
        self.assertIn("colors.mp4: 320x180, 4 s, 30 fps", ec("info", COLORS).stdout)
        look = ec("look", COLORS, 0.5).stdout
        self.assertIn("0.5 s: brightness", look)
        r = ec("sheet", COLORS, self.tmp / "sheet.png", 4)
        self.assertIn("row 1: 0.5 s, 1.5 s, 2.5 s, 3.5 s", r.stdout)


@unittest.skipUnless(have_app() and os.environ.get("EC_LIVE"), "set EC_LIVE=1 to open EffectCraft")
class Live(unittest.TestCase):
    def test_start_show_save_quit(self):
        tmp = Path(tempfile.mkdtemp(prefix="ec-live-"))
        env = {"EFFECTCRAFT_LITE_STATE": str(tmp / "state")}  # never the user's own app
        try:
            r = ec("start", "--port", "19881", env=env)
            self.assertEqual(r.returncode, 0, r.stdout)
            r = ec("show", "comp 320x180 seconds=2\ntext LIVE size=60", env=env)
            self.assertIn("built in the open app", r.stdout)
            self.assertEqual(ec("do", "layer.setText", "layer=text1", "text=HELLO", env=env).returncode, 0)
            r = ec("save", tmp / "live.mp4", env=env)
            self.assertIn("saved", r.stdout)
            self.assertTrue((tmp / "live.mp4").exists())
        finally:
            ec("quit", env=env)
            shutil.rmtree(tmp, True)


if __name__ == "__main__":
    unittest.main()
