"""Tests for materialcraft-lite's mc.py, against the real MaterialCraft, any install the tool finds.

    python3 -m unittest tests.test_mc                    headless tests (no window)
    MC_LIVE=1 python3 -m unittest tests.test_mc          also the live-app test (opens a window)

Skipped entirely when MaterialCraft isn't installed (tests/installs.py: the tool's own finder). Small
sizes (128/256 px) keep it quick; the recipes in references/recipes.md ran at full size.
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MC = ROOT / "materialcraft-lite" / "scripts" / "mc.py"
sys.path.insert(0, str(ROOT / "shared"))
import lite  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
from installs import found, have_app, needs_app  # noqa: E402

MATERIALS = ("bricks", "tiles", "planks", "cobble", "hex", "plates", "brushed", "weave", "ground", "concrete",
             "checker", "stripes", "sand")




def mc(*args, env=None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(MC), *map(str, args)], capture_output=True, text=True,
                          timeout=900, env={**os.environ, **(env or {})})


def mean(path: Path):
    w, h, px = lite.decode_png(path.read_bytes())
    return [sum(p[i] for p in px) / len(px) for i in range(3)]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@needs_app("materialcraft")
class Headless(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="mc-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def make(self, plan: str, out) -> subprocess.CompletedProcess:
        r = mc("make", plan, out)
        self.assertEqual(r.returncode, 0, r.stdout)
        return r

    def test_help_lists_every_command(self):
        out = mc().stdout
        for cmd in ("make", "check", "materials", "look", "tiles", "export", "info", "nodes", "commands", "params",
                    "start", "show", "do", "snap", "quit"):
            self.assertIn(f"  {cmd}", out)
        self.assertIn("--replace", out)

    def test_bricks_make_every_map_in_the_brick_colour(self):
        out = self.tmp / "b"
        r = self.make("material bricks rows=8 color=#a04a30 mortar=#c8c0b0 roughness=0.8\nsize 256", out)
        self.assertIn("saved 7 files", r.stdout)
        for m in ("basecolor", "normal", "roughness", "metallic", "height", "ambientocclusion"):
            self.assertTrue((out / f"bricks_{m}.png").exists(), m)
        self.assertTrue((out / "bricks.sbs").exists())
        red, green, blue = mean(out / "bricks_basecolor.png")
        self.assertGreater(red, green + 40)  # red bricks, light mortar
        self.assertAlmostEqual(mean(out / "bricks_roughness.png")[0] / 255, 0.82, delta=0.06)
        t = mc("tiles", out / "bricks_basecolor.png")
        self.assertEqual(t.returncode, 0, t.stdout)
        self.assertIn("tiles: yes", t.stdout)

    def test_a_setting_changes_only_its_own_map(self):
        a, b = self.tmp / "a", self.tmp / "b"
        self.make("material tiles roughness=0.2\nsize 128", a)
        self.make("material tiles roughness=0.7\nsize 128", b)
        self.assertEqual(digest(a / "tiles_basecolor.png"), digest(b / "tiles_basecolor.png"))
        self.assertEqual(digest(a / "tiles_height.png"), digest(b / "tiles_height.png"))
        self.assertLess(mean(a / "tiles_roughness.png")[0] + 60, mean(b / "tiles_roughness.png")[0])

    def test_every_material_builds_and_tiles(self):
        for name in MATERIALS:
            out = self.tmp / name
            self.make(f"material {name}\nsize 128", out)
            t = mc("tiles", out)  # every map in the folder
            self.assertEqual(t.stdout.count(": tiles ("), 6, t.stdout)
            self.assertIn("tiles: yes", t.stdout, f"{name}: {t.stdout}")

    def test_engines_pack_and_name_the_maps(self):
        g, u, un = self.tmp / "g", self.tmp / "u", self.tmp / "un"
        r = self.make("material bricks\nsize 128\nengine godot", g)
        self.assertIn("bricks_orm.png", r.stdout)
        ao, rough, metal = mean(g / "bricks_orm.png")
        self.assertGreater(ao, 150)  # R = AO (mostly unoccluded)
        self.assertAlmostEqual(rough / 255, 0.82, delta=0.06)  # G = roughness
        self.assertLess(metal, 3)  # B = metallic (bricks are not metal)
        self.make("material bricks\nsize 128\nengine unreal", un)
        _, _, gn = lite.decode_png((g / "bricks_normal.png").read_bytes())
        _, _, un_ = lite.decode_png((un / "bricks_Normal.png").read_bytes())
        i = max(range(len(gn)), key=lambda k: abs(gn[k][1] - 128))
        self.assertAlmostEqual(gn[i][1] + un_[i][1], 255, delta=3)  # DirectX: green flipped
        r = self.make("material plates\nsize 128\nengine unity", u)
        self.assertIn("plates_MetallicSmoothness.png", r.stdout)
        ms = u / "plates_MetallicSmoothness.png"
        alpha = lite.png_alphas(ms.read_bytes())
        smooth = sum(alpha) / len(alpha)
        self.assertAlmostEqual(smooth / 255, 0.7, delta=0.1)  # smoothness = 1 - roughness (about 0.3), in alpha
        self.assertAlmostEqual(mean(ms)[0], smooth, delta=3)  # metal = 1 in RGB (lite drops alpha over black)

    def test_every_mistake_is_reported_before_running(self):
        out = self.tmp / "x"
        r = mc("make", "material brick rows=8.5 colour=#a04a30 mortar=red roughness=2 shininess=0.3\nsize 1000\n"
                       "format bmp\n"
                       "engine godott\npreview ballz\nstep graph.node.add def=blur parms={}\nstep file.export dir=/tmp/x\n"
                       "wobble 3", out)
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED: 12 problem(s)", r.stdout)
        for text in ('did you mean "color"', 'no setting "shininess"; did you mean "roughness"', "roughness must be from 0 to 1", "rows must be a whole number",
                     "mortar must look like #a04a30", "size must be 128, 256", 'format must be one of',
                     'did you mean "godot"', 'did you mean "ball"', 'did you mean "params"',
                     'leave out "file.export"', '"wobble" is not a plan word', "nothing was saved"):
            self.assertIn(text, r.stdout)
        self.assertFalse(out.exists())
        self.assertIn("no material line", mc("check", "size 512").stdout)
        self.assertIn('moss is for bricks, cobble, ground', mc("check", "material planks moss=0.5").stdout)

    def test_a_failing_step_names_its_line(self):
        r = mc("make", "material bricks\nsize 128\nstep graph.node.param id=999 param=color value=#00ff00",
               self.tmp / "s")
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED at line 3", r.stdout)
        r = self.make("material bricks\nsize 128\nstep graph.node.param id=6 param=color value=#00ff00",
                      self.tmp / "s2")
        red, green, blue = mean(self.tmp / "s2" / "bricks_basecolor.png")
        self.assertGreater(green, red + 60)  # node 6 is the main colour

    def test_preview_package_export_and_info(self):
        png, pkg = self.tmp / "p.png", self.tmp / "b.sbs"
        r = self.make("material hex\nsize 128\npreview sphere", png)
        self.assertIn("preview on sphere", r.stdout)
        self.assertEqual(lite.decode_png(png.read_bytes())[:2], (768, 768))
        self.make("material bricks\nsize 128", pkg)
        info = mc("info", pkg).stdout
        self.assertIn("128 px", info)
        self.assertIn("inputs (export PKG OUT name=value): color, color2, mortar", info)
        r = mc("export", pkg, self.tmp / "blue", "color=#2040c0")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertRegex(r.stdout, r"bricks_basecolor.png  \(\d+ KB\)")
        red, green, blue = mean(self.tmp / "blue" / "bricks_basecolor.png")
        self.assertGreater(blue, red + 40)
        self.assertIn('did you mean "color"', mc("export", pkg, self.tmp / "x", "colour=#2040c0").stdout)

    def test_tiles_finds_a_seam_and_odd_outputs_are_refused(self):
        grad = self.tmp / "grad.png"
        grad.write_bytes(lite.encode_png(64, 64, [(x * 4, x * 4, y * 4) for y in range(64) for x in range(64)]))
        r = mc("tiles", grad)
        self.assertEqual(r.returncode, 1)
        self.assertIn("tiles: NO", r.stdout)
        self.assertIn("can't save .jpg", mc("make", "material bricks", self.tmp / "x.jpg").stdout)
        if found("materialcraft").sandboxed:  # only the Flatpak can't write there; natively it's the user's call
            self.assertIn("outside your home folder", mc("make", "material bricks", "/var/tmp/mc-x").stdout)

    def test_existing_outputs_are_refused_unless_replace(self):
        out, pkg = self.tmp / "o", self.tmp / "o" / "bricks.sbs"
        self.make("material bricks\nsize 128", out)
        before = digest(pkg)
        r = mc("make", "material bricks color=#2040c0\nsize 128", out)
        self.assertEqual(r.returncode, 1)
        self.assertIn("already exists: pick a new name (or add --replace", r.stdout)
        r = mc("export", pkg, out, "color=#2040c0")
        self.assertIn("inputs are never overwritten", r.stdout)
        self.assertEqual(mc("export", pkg, self.tmp / "e", "color=#2040c0").returncode, 0)
        self.assertIn("already exists", mc("export", pkg, self.tmp / "e", "color=#20c040").stdout)
        r = mc("export", pkg, self.tmp / "e", "color=#20c040", "--replace")
        self.assertEqual(r.returncode, 0, r.stdout)
        red, green, blue = mean(self.tmp / "e" / "bricks_basecolor.png")
        self.assertGreater(green, blue + 40)  # replaced by the second export
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), ["e", "o"])  # no staging folder left
        self.assertEqual(digest(pkg), before)  # the input is never touched

    def test_replace_removes_only_this_tools_old_maps(self):
        out = self.tmp / "o"
        self.make("material checker\nsize 128\npreview plane", out)
        (out / "notes.txt").write_text("mine")
        (out / "mine.png").write_bytes(lite.encode_png(4, 4, [(9, 9, 9)] * 16))
        r = mc("make", f"material bricks\nsize 128\nstep file.importBitmap path={out / 'checker_height.png'}",
               out, "--replace")  # --replace would remove that old map, but the plan reads it
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("checker_height.png is one of the input files", r.stdout)
        r = mc("make", "material bricks\nsize 128", out, "--replace")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("saved 7 files", r.stdout)
        self.assertIn("removed 8 older file(s) this tool had saved there: checker_basecolor.png", r.stdout)
        self.assertEqual(sorted(p.name for p in out.iterdir() if not p.name.startswith(".")),
                         sorted([f"bricks_{m}.png" for m in ("basecolor", "normal", "roughness", "metallic", "height",
                                                             "ambientocclusion")] + ["bricks.sbs", "mine.png",
                                                                                     "notes.txt"]))
        self.assertEqual((out / "notes.txt").read_text(), "mine")
        e = self.tmp / "e"  # export --replace clears an older make the same way, keeping other files
        self.make("material checker\nsize 128", e)
        (e / "notes.txt").write_text("mine")
        r = mc("export", out / "bricks.sbs", e, "color=#2040c0", "--replace")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("removed 7 older file(s)", r.stdout)
        self.assertEqual(sorted(p.name for p in e.iterdir() if not p.name.startswith(".")),
                         sorted([f"bricks_{m}.png" for m in ("basecolor", "normal", "roughness", "metallic", "height",
                                                             "ambientocclusion")] + ["notes.txt"]))

    def test_raw_steps_that_write_files_are_refused(self):
        r = mc("check", "material bricks\nstep file.sendToTextureCraft")  # writes into TextureCraft's library
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('line 2: leave out "file.sendToTextureCraft": it writes into TextureCraft\'s library folder',
                      r.stdout)
        self.assertIn("ok: bricks", mc("check", "material bricks\nstep graph.exposed.set id=color value=#406080\n"
                                                "step graph.node.param id=6 param=color value=#00ff00").stdout)
        env = {"MATERIALCRAFT_LITE_STATE": str(self.tmp / "state")}  # refused before any app is needed
        r = mc("do", "file.sendToTextureCraft", env=env)
        self.assertIn('leave out "file.sendToTextureCraft"', r.stdout)
        r = mc("do", "file.saveAs", f"path={self.tmp / 'x.sbs'}", env=env)
        self.assertIn('leave out "file.saveAs": it writes files', r.stdout)
        out = self.tmp / "o"  # a file a reading step names is an input: never overwritten, even with --replace
        self.make("material bricks\nsize 128", out)
        before = digest(out / "bricks_basecolor.png")
        r = mc("make", f"material bricks\nsize 128\nstep file.importBitmap path={out / 'bricks_basecolor.png'}",
               out, "--replace")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("bricks_basecolor.png is one of the input files", r.stdout)
        self.assertEqual(digest(out / "bricks_basecolor.png"), before)

    def test_moss_greens_the_gaps(self):
        a, b = self.tmp / "a", self.tmp / "b"
        self.make("material cobble mortar=#3e3a32\nsize 128", a)
        r = self.make("material cobble mortar=#3e3a32 moss=0.5\nsize 128", b)
        ra, ga, ba = mean(a / "cobble_basecolor.png")
        rb, gb, bb = mean(b / "cobble_basecolor.png")
        self.assertGreater(gb - rb, ga - ra + 10)  # greener
        self.assertGreater(mean(b / "cobble_roughness.png")[0], mean(a / "cobble_roughness.png")[0])  # moss is matte
        self.assertIn("moss_color", mc("info", b / "cobble.sbs").stdout)
        self.assertIn("tiles: yes", mc("tiles", b).stdout)

    def test_packed_maps_preview_like_separate_ones(self):
        plain, packed = self.tmp / "n.png", self.tmp / "g.png"
        self.make("material cobble color=#9aa888 color2=#7a9068\nsize 128\npreview plane", plain)
        self.make("material cobble color=#9aa888 color2=#7a9068\nsize 128\nengine godot\npreview plane", packed)
        for a, b in zip(mean(plain), mean(packed)):  # without preview_* outputs it rendered glossy, near white
            self.assertAlmostEqual(a, b, delta=3)

    def test_lookups(self):
        self.assertIn("bricks    running-bond brick wall", mc("materials").stdout)
        self.assertIn("mortar=#b8b0a0", mc("materials", "brick").stdout)
        self.assertIn("rivets=true", mc("materials", "plates").stdout)
        self.assertIn("pixel_processor", mc("nodes", "pixel").stdout)
        self.assertIn("graph.node.add", mc("params", "graph.node.add").stdout)
        self.assertIn('did you mean "graph.exposed.set"', mc("params", "graph.exposed.st").stdout)


@unittest.skipUnless(have_app("materialcraft") and os.environ.get("MC_LIVE"), "set MC_LIVE=1 to open MaterialCraft")
class Live(unittest.TestCase):
    def test_start_show_do_snap_quit(self):
        tmp = Path(tempfile.mkdtemp(prefix="mc-live-"))
        env = {"MATERIALCRAFT_LITE_STATE": str(tmp / "state")}  # never the user's own app
        try:
            r = mc("start", "--port", "47641", env=env)
            self.assertEqual(r.returncode, 0, r.stdout)
            r = mc("show", "material cobble cells=5\nsize 256\npreview sphere", env=env)
            self.assertIn("cobble is open in MaterialCraft", r.stdout)
            r = mc("do", "graph.exposed.set", "id=color", "value=#406080", env=env)
            self.assertEqual(r.returncode, 0, r.stdout)
            r = mc("snap", tmp / "snap.png", env=env)
            self.assertIn("saved", r.stdout)
            self.assertTrue((tmp / "snap.png").exists())
        finally:
            mc("quit", env=env)
            shutil.rmtree(tmp, True)


if __name__ == "__main__":
    unittest.main()
