"""Tests for lightcraft-lite's lc.py, against the real LightCraft (any install: tests/installs.py).

    python3 -m unittest tests.test_lc                    headless tests (no window)
    LC_LIVE=1 python3 -m unittest tests.test_lc          also the live-app test (opens a window)

Skipped entirely when LightCraft isn't installed (the tool's own finder: Flatpak, AppImage, package...).
figure.png is the 400x300 drawing on grey #e0e0e0 (a green face in the middle).
"""
import contextlib
import importlib.util
import io
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
LC = ROOT / "lightcraft-lite" / "scripts" / "lc.py"
FIGURE = ROOT / "tests" / "fixtures" / "figure.png"
sys.path.insert(0, str(ROOT / "shared"))
import lite  # noqa: E402


sys.path.insert(0, str(Path(__file__).resolve().parent))
from installs import fake_install, found, have_app as _have_app, skip_text  # noqa: E402


def have_app() -> bool:
    return _have_app("lightcraft")


def lc(*args, env=None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(LC), *map(str, args)], capture_output=True, text=True,
                          timeout=600, env={**os.environ, **(env or {})})


def mean(path: Path, tmp: Path):
    """Average (r, g, b) of a picture, via LightCraft's own PNG render and lite's decoder."""
    if path.suffix != ".png":
        png = tmp / (path.stem + "-m.png")
        run = found("lightcraft").command("render", str(path), "-o", str(png))  # whichever install is found
        subprocess.run(run.argv, env=run.env, capture_output=True, check=True)
        path = png
    w, h, px = lite.decode_png(path.read_bytes())
    return w, h, [sum(p[i] for p in px) / len(px) for i in range(3)]


@unittest.skipUnless(have_app(), skip_text("lightcraft"))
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

    def test_a_sheet_never_writes_through_a_hard_link_to_in(self):
        src = self.tmp / "in.png"
        shutil.copy(FIGURE, src)
        link = self.tmp / "sheet.png"
        os.link(src, link)  # another name for IN: writing it in place would change IN
        r = lc("looks", src, link, "moody", "--replace")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("is one of the input files", r.stdout)
        self.assertEqual(src.read_bytes(), FIGURE.read_bytes())

    def test_plan_steps_that_write_files_are_guarded_and_disk_changes_refused(self):
        src = self.tmp / "in.png"
        shutil.copy(FIGURE, src)
        out = self.tmp / "o.jpg"
        r = lc("edit", src, out, f"exposure 1\nstep keyword.export path={src}", "--replace")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"{src} is one of the input files", r.stdout)
        old = self.tmp / "p.txt"
        old.write_text("mine")
        r = lc("edit", src, out, f"exposure 1\nstep keyword.export path={old}")  # LightCraft would empty it
        self.assertIn("already exists: pick a new name (or add --replace", r.stdout)
        r = lc("edit", src, out, f"step keyword.import path={old}\nstep keyword.export path={old}", "--replace")
        self.assertIn(f"{old} is one of the input files", r.stdout)
        self.assertEqual(old.read_text(), "mine")
        r = lc("edit", src, out, "exposure 1\nstep photo.rename template=x-{name}\nstep photo.saveMetadataToFile")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('leave out "photo.rename"', r.stdout)
        self.assertIn('leave out "photo.saveMetadataToFile"', r.stdout)
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), ["in.png", "p.txt"])

    def test_batch_refuses_two_pictures_that_would_make_one_file(self):
        src, dst = self.tmp / "in", self.tmp / "out"
        src.mkdir()
        shutil.copy(FIGURE, src / "a.png")
        shutil.copy(FIGURE, src / "a.tif")
        r = lc("batch", src, dst, "exposure 1", "--as", "jpg")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("a.png and a.tif would both be saved as", r.stdout)
        self.assertFalse(dst.exists() and any(dst.iterdir()))

    def test_live_save_never_overwrites_the_file_start_opened(self):
        """No window: a state folder that says start opened FILE; save refuses FILE before any app is asked."""
        state = self.tmp / "state"
        state.mkdir()
        photo = self.tmp / "open.jpg"
        shutil.copy(FIGURE, photo)
        sys.path.insert(0, str(LC.parent))
        import lc as lcmod
        lcmod.STATE = state
        lcmod.write_state(1, 0, [photo])  # port 1: nothing listens there
        r = lc("save", photo, "--replace", env={"LIGHTCRAFT_LITE_STATE": str(state)})
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("is one of the input files", r.stdout)
        self.assertEqual(photo.read_bytes(), FIGURE.read_bytes())
        lcmod.remember([self.tmp / "imported.png"])  # files a do/show line imports count too
        self.assertEqual(lcmod.opened(), [photo, self.tmp / "imported.png"])

    def test_plans_refuse_turning_on_xmp_sidecars(self):
        """Automatic XMP writing replaced the user's own IN.xmp beside IN, without --replace."""
        src = self.tmp / "in.png"
        shutil.copy(FIGURE, src)
        side = self.tmp / "in.xmp"
        side.write_text("my own sidecar")
        out = self.tmp / "o.jpg"
        for step in ("library.xmpPreferences autoWrite=true", "library.toggleAutoWriteXmp", "library.retrySidecars"):
            r = lc("edit", src, out, f"step {step}\nexposure 1")
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn(f'leave out "{step.split()[0]}"', r.stdout)
        self.assertEqual(side.read_text(), "my own sidecar")
        self.assertFalse(out.exists())

    def test_live_save_says_so_when_the_app_does_not_answer(self):
        state = self.tmp / "state"
        state.mkdir()
        (state / "state.json").write_text('{"port": 1, "pid": 0, "open": []}')  # nothing listens on port 1
        r = lc("save", self.tmp / "new.png", env={"LIGHTCRAFT_LITE_STATE": str(state)})
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("LightCraft is not answering on port 1: run lightcraft-lite start", r.stdout)

    def test_step_paths_become_the_absolute_files_the_guard_checked(self):
        """The app doesn't expand ~ (it failed on ~/dir/t.mid): the tool passes the file it guarded."""
        sys.path.insert(0, str(LC.parent))
        import lc as lcmod
        steps = [{"command": "keyword.export", "params": {"path": "~/lc-x/k.txt"}},
                 {"command": "preset.import", "params": {"paths": ["rel.lcpreset"]}}]
        reads, writes = lcmod.step_files(steps)
        self.assertEqual(writes, [Path.home() / "lc-x" / "k.txt"])
        self.assertEqual(steps[0]["params"]["path"], str(Path.home() / "lc-x" / "k.txt"))
        self.assertEqual(steps[1]["params"]["paths"], [str(Path.cwd() / "rel.lcpreset")])

    def test_batch_outdir_must_be_in_the_sandbox_and_writable(self):
        """The Flatpak's sandbox has its own /var/tmp: a batch there 'saved' every picture into nothing. A
        native app writes there for real (2026-12-03, any install)."""
        src = self.tmp / "in"
        src.mkdir()
        shutil.copy(FIGURE, src / "a.png")
        outside = Path("/var/tmp") / f"lc-test-{os.getpid()}"
        self.addCleanup(shutil.rmtree, outside, True)
        r = lc("batch", src, outside, "exposure 0.3")
        if found("lightcraft").sandboxed:
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn(f"OUTDIR {outside} is outside your home folder and /tmp, where the app can't write",
                          r.stdout)
            self.assertNotIn("saved", r.stdout)
        else:
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertTrue(list(outside.iterdir()), r.stdout)
        locked = self.tmp / "locked"
        locked.mkdir(mode=0o555)
        self.addCleanup(locked.chmod, 0o755)
        r = lc("batch", src, locked / "sub", "exposure 0.3")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(f"can't write in OUTDIR {locked / 'sub'} (Permission denied)", r.stdout)
        self.assertNotIn("Traceback", r.stderr)

    def test_batch_goes_on_past_a_picture_it_cannot_read(self):
        src, dst = self.tmp / "in", self.tmp / "out"
        src.mkdir()
        shutil.copy(FIGURE, src / "a.png")
        (src / "b.jpg").write_text("not a picture")
        shutil.copy(FIGURE, src / "c.png")
        r = lc("batch", src, dst, "exposure 0.3")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("error: b.jpg: ", r.stdout)
        self.assertIn("done: 2 saved, 0 already there (delete them to redo), 1 failed: b.jpg", r.stdout)
        self.assertEqual(sorted(p.name for p in dst.iterdir()), ["a.jpg", "c.jpg"])

    def test_size_is_exact_after_turning_or_cropping(self):
        """SKILL.md: size WxH is exactly that many pixels, also after straighten, rotate or an exact crop."""
        for plan in ("straighten 3", "rotate left", "crop 0.1,0.1,0.9,0.9", "crop 4x5 angle=5"):
            out = self.tmp / "e.jpg"
            r = lc("edit", FIGURE, out, f"{plan}\nsize 540x675", "--replace")
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("(540x675,", r.stdout, plan)
            self.assertEqual(mean(out, self.tmp)[:2], (540, 675), plan)

    def test_start_refuses_a_busy_port(self):
        """Something already listens on the port: start must not launch the app and then drive that."""
        import socket
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen()
        self.addCleanup(srv.close)
        port = srv.getsockname()[1]
        fake = self.tmp / "bin"
        fake.mkdir()
        marker = self.tmp / "launched"
        for name in ("flatpak", "lightcraft", "lightcraft-cli"):  # never a real window, whichever install
            (fake / name).write_text(f"#!/bin/sh\ntouch {marker}\n")
            (fake / name).chmod(0o755)
        env = {"PATH": f"{fake}:{os.environ['PATH']}", "LIGHTCRAFT_LITE_STATE": str(self.tmp / "state")}
        r = lc("start", "--port", port, env=env)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"port {port} is already in use by another program: pick a free one with --port N", r.stdout)
        self.assertFalse(marker.exists())

    def test_area_and_crop_settings_are_applied_or_refused(self):
        sys.path.insert(0, str(LC.parent))
        import lc as lcmod
        chk = lite.Problems()
        steps, _ = lcmod.compile_plan("area center exposure=1 feather=0\ncrop 4x5 angle=5", chk)
        self.assertEqual(chk.items, [])
        self.assertEqual(steps[0]["params"]["feather"], 0)
        self.assertEqual([(s["command"], s["params"]) for s in steps[-2:]],
                         [("crop.aspect", {"aspect": [4.0, 5.0]}), ("crop.straighten", {"angle": 5})])
        chk = lite.Problems()
        lcmod.compile_plan("area top exposure=1 feather=20\narea 0.5,0.5,0.3 exposure=1 size=0.5\n"
                           "wb daylight temp=8000\nsize 1080 percent=50", chk)
        text = "\n".join(chk.items)
        self.assertIn("line 1: feather= is only for a circle", text)
        self.assertIn("line 2: area X,Y,R gives the circle's radius as R: drop size=", text)
        self.assertIn('line 3: "wb daylight" sets the white balance itself', text)
        self.assertIn("line 4: size takes a size or percent=, not both", text)

    def test_raw_steps_that_write_files_are_refused_and_read_files_are_inputs(self):
        """merge.panorama previewPath= writes a file, library.smartPreviewsLocation path= moves files into a
        folder: neither is in the tool's own lists, so lite.step_files catches them."""
        src = self.tmp / "in.png"
        shutil.copy(FIGURE, src)
        out = self.tmp / "o.jpg"
        r = lc("edit", src, out, f"step merge.panorama previewPath={self.tmp / 'pano.jpg'}\n"
                                 f"step library.smartPreviewsLocation path={self.tmp} existing=move\nexposure 1")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('line 1: leave out "merge.panorama": previewPath=', r.stdout)
        self.assertIn('line 2: leave out "library.smartPreviewsLocation": path=', r.stdout)
        self.assertIn("only OUT is saved, and no other file is changed", r.stdout)
        self.assertFalse(out.exists())
        # a reading step's existing file is an input: OUT can't be it, even with --replace
        r = lc("edit", src, src.with_suffix(".jpg"), f"step export.checkTarget path={src.with_suffix('.jpg')}")
        self.assertEqual(r.returncode, 0, r.stdout)
        r = lc("edit", src, src.with_suffix(".jpg"), f"step export.checkTarget path={src.with_suffix('.jpg')}",
               "--replace")
        self.assertIn("is one of the input files", r.stdout)
        # live `do` lines too, refused before any app is asked (nothing listens on port 1)
        state = self.tmp / "state"
        state.mkdir()
        (state / "state.json").write_text(f'{{"port": 1, "pid": 0, "open": ["{src}"]}}')
        env = {"LIGHTCRAFT_LITE_STATE": str(state)}
        r = lc("do", "merge.hdr", f"previewPath={self.tmp / 'hdr.jpg'}", env=env)
        self.assertIn('leave out "merge.hdr": previewPath=', r.stdout)
        r = lc("do", "photo.rename", "template=x-{name}", env=env)
        self.assertIn('leave out "photo.rename"', r.stdout)
        self.assertTrue(src.exists())
        # a raw step the SKILL teaches still runs
        r = lc("edit", src, out, "step develop.set control=light.exposure value=1")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(out.exists())

    def test_lookups(self):
        self.assertIn("light.exposure", lc("controls", "exposure").stdout)
        self.assertIn("teal-orange", lc("looks").stdout)
        self.assertIn("preset.apply", lc("params", "preset.apply").stdout)
        self.assertIn("figure.png (400x300 PNG): brightness", lc("look", FIGURE).stdout)


def load_lc():
    """lc.py imported in this process under its own name (no app is run: the test replaces subprocess.Popen)."""
    spec = importlib.util.spec_from_file_location("lc_under_test", LC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class StartWithoutTheApp(unittest.TestCase):
    """start's launch line on each kind of install, with a stand-in install and Popen: nothing opens."""

    def test_the_config_folder_goes_in_the_flatpak_args_or_the_native_apps_environment(self):
        # any install (2026-12-03): --env=K=V is Flatpak's; a native app reads its own environment
        self.addCleanup(setattr, lite, "CURRENT", lite.CURRENT)  # the stand-in App must not outlive the test
        for kind in ("native", "flatpak"):
            with self.subTest(kind):
                tmp = Path(tempfile.mkdtemp(prefix="lc-nolive-"))
                self.addCleanup(shutil.rmtree, tmp, True)
                with socket.socket() as s:
                    s.bind(("127.0.0.1", 0))
                    port = s.getsockname()[1]
                calls, socks = [], []

                def popen(cmd, *a, **kw):  # the "app" opens its port, as the window would
                    calls.append((list(cmd), dict(kw.get("env") or os.environ)))
                    sock = socket.socket()
                    sock.bind(("127.0.0.1", port))
                    sock.listen()
                    socks.append(sock)
                    return mock.Mock(pid=999999)
                env = fake_install(tmp, "lightcraft", kind)
                with mock.patch.dict(os.environ, env):
                    mod = load_lc()
                    mod.STATE = tmp / "state"
                    self.assertEqual(mod.APP.install.kind, kind)  # found before Popen is replaced
                    with mock.patch("subprocess.Popen", popen), contextlib.redirect_stdout(io.StringIO()):
                        mod.cmd_start(None, port)
                for sock in socks:
                    sock.close()
                (cmd, cenv), = calls
                cfg = str(tmp / "state" / "config")
                self.assertEqual(cmd[0], "flatpak" if kind == "flatpak" else env["LIGHTCRAFT_LITE_GUI"])
                self.assertEqual(f"--env=LIGHTCRAFT_CONFIG_DIR={cfg}" in cmd, kind == "flatpak", cmd)
                self.assertEqual(cenv["LIGHTCRAFT_CONFIG_DIR"], cfg)
                self.assertEqual(cmd[-4:], ["--memory", "--no-demo", "--control", str(port)])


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
