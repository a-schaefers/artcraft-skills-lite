"""Tests for texturecraft-lite's tc.py, against the real TextureCraft Flatpak.

    python3 -m unittest tests.test_tc                    headless tests (no window; needs a GPU or software adapter)
    TC_LIVE=1 python3 -m unittest tests.test_tc          also the live-app test (opens a window)

Skipped entirely when the Flatpak ai.storyteller.texturecraft isn't installed. Models are TextureCraft's
built-ins (the crate has three texture sets: Crate, Lid, Handle) and a 12-triangle box.obj written here.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TC = ROOT / "texturecraft-lite" / "scripts" / "tc.py"
FIGURE = ROOT / "tests" / "fixtures" / "figure.png"
sys.path.insert(0, str(ROOT / "shared"))
import lite  # noqa: E402


def have_app() -> bool:
    return shutil.which("flatpak") is not None and subprocess.run(
        ["flatpak", "info", "ai.storyteller.texturecraft"], capture_output=True).returncode == 0


def tc(*args, env=None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TC), *map(str, args)], capture_output=True, text=True,
                          timeout=900, env={**os.environ, **(env or {})})


def mean(path: Path):
    w, h, px = lite.decode_png(path.read_bytes())
    return [sum(p[i] for p in px) / len(px) for i in range(3)]


def box_obj(path: Path) -> None:
    """A cube with each face in its own UV cell, so a texture on it is easy to check."""
    v = [(-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1), (-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1)]
    faces = [(0, 1, 2, 3), (5, 4, 7, 6), (4, 0, 3, 7), (1, 5, 6, 2), (3, 2, 6, 7), (4, 5, 1, 0)]
    lines = ["o box"] + [f"v {x} {y} {z}" for x, y, z in v]
    for i in range(6):
        col, row = i % 3, i // 3
        lines += [f"vt {(col + u * 0.9 + 0.05) / 3:.4f} {(row + w * 0.9 + 0.05) / 2:.4f}"
                  for u, w in ((0, 0), (1, 0), (1, 1), (0, 1))]
    lines += ["f " + " ".join(f"{f[k] + 1}/{i * 4 + k + 1}" for k in range(4)) for i, f in enumerate(faces)]
    path.write_text("\n".join(lines) + "\n")


@unittest.skipUnless(have_app(), "TextureCraft Flatpak not installed")
class Headless(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="tc-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_help_lists_every_command(self):
        out = tc().stdout
        for cmd in ("make", "check", "info", "look", "render", "materials", "masks", "engines", "fonts", "commands",
                    "params", "start", "show", "do", "shot", "quit"):
            self.assertIn(f"  {cmd}", out)

    def test_a_material_reaches_every_texture_set_and_the_engine_names_the_files(self):
        out = self.tmp / "tex"
        r = tc("make", "mesh crate resolution=512\nmaterial steel_painted_rust\nengine godot\nsize 256", out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("saved 9 textures", r.stdout)
        for ts in ("Crate", "Lid", "Handle"):
            for m in ("albedo", "orm", "normal"):
                self.assertTrue((out / f"crate_{ts}_{m}.png").exists(), f"crate_{ts}_{m}.png")
            w, h, px = lite.decode_png((out / f"crate_{ts}_albedo.png").read_bytes())
            self.assertEqual((w, h), (256, 256))
            self.assertGreater(len(set(px[::97])), 20, f"{ts} albedo is flat: the material did not land")

    def test_set_limits_a_fill_and_its_colour_is_exact(self):
        out = self.tmp / "tex"
        r = tc("make", "mesh crate resolution=512\nfill color=#2050c0 roughness=0.2 set=Handle\nengine unreal\n"
               "size 256", out)
        self.assertEqual(r.returncode, 0, r.stdout)
        handle = mean(out / "crate_Handle_BaseColor.png")
        crate = mean(out / "crate_Crate_BaseColor.png")
        self.assertLess(abs(handle[0] - 0x20) + abs(handle[1] - 0x50) + abs(handle[2] - 0xc0), 30, handle)
        self.assertLess(max(crate) - min(crate), 10, "the Crate set should stay untouched grey")
        orm = mean(out / "crate_Handle_OcclusionRoughnessMetallic.png")
        self.assertLess(abs(orm[1] - 0.2 * 255), 15, orm)  # green = roughness

    def test_wear_pattern_and_text_decal_render(self):
        png = self.tmp / "p.png"
        r = tc("make", "mesh rounded_cube resolution=512\nfill color=#c03020 pattern=bricks scale=4\nwear edge_wear\n"
               "decal text=HELLO at=front color=#00ff00\ncamera yaw=30 pitch=20", png)
        self.assertEqual(r.returncode, 0, r.stdout)
        w, h, px = lite.decode_png(png.read_bytes())
        self.assertEqual((w, h), (960, 720))
        green = sum(1 for p in px if p[1] > 150 and p[0] < 100 and p[2] < 100)
        red = sum(1 for p in px if p[0] > 120 and p[1] < 80 and p[2] < 80)
        self.assertGreater(green, 200, "the green text decal is not on the front")
        self.assertGreater(red, 5000, "the red brick fill is missing")

    def test_a_model_file_becomes_a_textured_glb(self):
        box = self.tmp / "box.obj"
        box_obj(box)
        r = tc("info", box)
        self.assertIn("12 triangles, 1 texture set(s): Default", r.stdout)
        out = self.tmp / "box.glb"
        r = tc("make", f"mesh {box} resolution=512\nmaterial copper_patina\ndecal {FIGURE} at=front size=1", out)
        self.assertEqual(r.returncode, 0, r.stdout)
        data = out.read_bytes()
        self.assertTrue(data.startswith(b"glTF"))
        self.assertIn(b"image/png", data)
        proj = self.tmp / "box.tcraft"
        r = tc("make", f"mesh {box} resolution=512\nmaterial gold_dirty", proj)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("Default: 512 px, baked at 512", tc("info", proj).stdout)

    def test_every_mistake_is_reported_before_running(self):
        out = self.tmp / "x"
        r = tc("make", "mesh crat\nmaterial rusty_steel\nwear edgewear colour=#ff0000\nfill color=red roughness=2\n"
                       "decal text=HI at=side\nengine godott\nsize 1000\nbake resolution=4096\n"
                       "step layer.add.fill colour=#ff0000\nstep file.exportTextures dir=/tmp/x\nstep layer.add.fil", out)
        self.assertEqual(r.returncode, 1)
        for text in ('did you mean "crate"', 'did you mean "steel"', 'unknown setting "colour"', 'did you mean "edgeWear"',
                     "color must look like #ff8800", "roughness must be from 0 to 1", "at must be one of",
                     'did you mean "godot"', "size must be a power of two", "bake at 2048 at most",
                     'layer.add.fill has no parameter "colour"', 'leave out "file.exportTextures"',
                     'did you mean "layer.add.fill"', "nothing was saved"):
            self.assertIn(text, r.stdout)
        self.assertIn("FAILED: 13 problem(s)", r.stdout)
        self.assertFalse(out.exists())
        r = tc("check", "mesh crate\nmaterial steel set=Body")
        self.assertIn('no texture set "Body" (this model has: Crate, Lid, Handle)', r.stdout)
        self.assertIn("needs a mesh line first", tc("check", "material steel").stdout)
        self.assertIn("ok: ", tc("check", "mesh crate\nmaterial steel\nwear rust_leaks").stdout)

    def test_inputs_are_never_overwritten_and_odd_endings_refused(self):
        box = self.tmp / "box.obj"
        box_obj(box)
        self.assertIn("never overwritten", tc("make", f"mesh {box}\nfill color=#ffffff", box).stdout)
        self.assertIn("can't save .fbx", tc("make", "mesh cube\nfill color=#ffffff", self.tmp / "x.fbx").stdout)

    def test_no_file_the_plan_reads_is_overwritten_even_with_replace(self):
        """Every file a job writes (OUT, the textures in an OUT folder or beside a .obj/.usda, files a
        step saves) is checked against every file the plan reads (mesh, decals, step paths) first."""
        logo = self.tmp / "logo.png"
        shutil.copy(FIGURE, logo)
        before = logo.read_bytes()
        r = tc("make", f"mesh cube resolution=512\ndecal {logo} at=front", logo, "--replace")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{logo} is one of the input files: pick a new name, inputs are never overwritten", r.stdout)
        tex = self.tmp / "tex"  # a decal where the export writes crate_Crate_albedo.png
        tex.mkdir()
        inside = tex / "crate_Crate_albedo.png"
        shutil.copy(FIGURE, inside)
        r = tc("make", f"mesh crate resolution=512\ndecal {inside} at=front\nsize 256", tex, "--replace")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("is one of the input files", r.stdout)
        side = self.tmp / "out_Default_Height.png"  # a .obj writes OUT_<set>_*.png and OUT.mtl beside it
        shutil.copy(FIGURE, side)
        box = self.tmp / "box.obj"
        box_obj(box)
        r = tc("make", f"mesh {box} resolution=512\ndecal {side} at=front", self.tmp / "out.obj", "--replace")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{side} is one of the input files", r.stdout)
        self.assertIn("OUT writes out_Default_* files beside it", r.stdout)
        normal = self.tmp / "out_Default_Normal.png"  # one it surely writes
        shutil.copy(FIGURE, normal)
        r = tc("make", f"mesh {box}\ndecal {normal} at=front", self.tmp / "out.obj", "--replace")
        self.assertIn(f"{normal} is one of the input files", r.stdout)
        r = tc("make", f"mesh cube\nfill color=#ffffff\nstep resource.import path={logo}", logo, "--replace")
        self.assertIn("is one of the input files", r.stdout)
        kept = self.tmp / "kept.tcmat"  # a file a step saves is an output: an existing one needs --replace
        kept.write_text("mine")
        r = tc("make", f"mesh cube\nfill color=#ffffff\nstep material.save path={kept}", self.tmp / "p.png")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{kept} already exists", r.stdout)
        self.assertEqual(kept.read_text(), "mine")
        self.assertEqual(logo.read_bytes(), before)
        self.assertEqual(inside.read_bytes(), FIGURE.read_bytes())
        self.assertEqual(side.read_bytes(), FIGURE.read_bytes())
        self.assertFalse((self.tmp / "out.obj").exists())
        self.assertFalse((self.tmp / "p.png").exists())

    def test_a_udim_model_names_its_textures_too(self):
        """A UV-tiled set's planned names carry the tile (`udim_plane_Plane_BaseColor.1001.png`), yet a
        .usda writes untiled `udim_plane_Plane_BaseColor.png` beside it: both are guarded."""
        side = self.tmp / "udim_plane_Plane_BaseColor.png"
        shutil.copy(FIGURE, side)
        r = tc("make", f"mesh udim_plane resolution=512\ndecal {side} at=top", self.tmp / "out.usda", "--replace")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{side} is one of the input files", r.stdout)
        r = tc("make", "mesh udim_plane resolution=512", self.tmp / "out.usda")  # an existing one needs --replace
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{side} already exists", r.stdout)
        tex = self.tmp / "tex"  # a map export.plan leaves out (emission) still starts like the set's files
        tex.mkdir()
        inside = tex / "udim_plane_Plane_emission.1001.png"
        shutil.copy(FIGURE, inside)
        r = tc("make", f"mesh udim_plane resolution=512\nstep textureSet.channel.add channel=Emissive\n"
                       f"decal {inside} at=top", tex, "--replace")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{inside} is one of the input files, and OUT writes udim_plane_Plane_* files", r.stdout)
        self.assertEqual(side.read_bytes(), FIGURE.read_bytes())
        self.assertEqual(inside.read_bytes(), FIGURE.read_bytes())
        self.assertFalse((self.tmp / "out.usda").exists())

    def test_odd_step_paths_are_reported_not_crashed_on(self):
        r = tc("check", "mesh cube\nstep textureSet.meshMap.import files=5")
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        r = tc("check", 'mesh cube\nstep resource.import {"path": "a\\u0000b"}')
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("line 2: can't use the file name", r.stdout)
        self.assertIn("NUL", r.stdout)
        plan = self.tmp / "plan.txt"  # a plan file can hold one where a command line can't
        plan.write_text("mesh cube\ndecal a\0b.png at=front\n")
        r = tc("check", plan)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertIn("line 2: decal: can't use the file name", r.stdout)

    def test_lookups(self):
        self.assertIn("steel_painted_rust", tc("materials", "steel").stdout)
        self.assertIn("edge_wear", tc("masks").stdout)
        self.assertIn("crate: ", tc("info", "crate").stdout.replace("model crate:", "crate: "))
        self.assertIn("layer.add.fill {name?, color?", tc("params", "layer.add.fill").stdout)
        self.assertIn("DejaVu Sans", tc("fonts").stdout)
        r = tc("look", "crate")
        self.assertIn("crate rendered: brightness", r.stdout)


@unittest.skipUnless(have_app() and os.environ.get("TC_LIVE"), "set TC_LIVE=1 to open TextureCraft")
class Live(unittest.TestCase):
    def test_start_show_shot_quit(self):
        tmp = Path(tempfile.mkdtemp(prefix="tc-live-"))
        env = {"TEXTURECRAFT_LITE_STATE": str(tmp / "state")}  # never the user's own app
        try:
            self.assertEqual(tc("start", "crate", "--port", "7901", env=env).returncode, 0)
            r = tc("show", "material wood_weathered\ndecal text=LIVE at=front", env=env)
            self.assertIn("applied to the open project (Crate, Lid, Handle)", r.stdout)
            r = tc("shot", tmp / "shot.png", env=env)
            self.assertIn("saved", r.stdout)
            self.assertTrue((tmp / "shot.png").exists())
            self.assertIn('no parameter "colour"', tc("do", "layer.add.fill", "colour=#ff0000", env=env).stdout)
        finally:
            tc("quit", env=env)
            shutil.rmtree(tmp, True)


if __name__ == "__main__":
    unittest.main()
