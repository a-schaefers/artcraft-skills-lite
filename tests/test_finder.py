"""The install finder (shared/lite.py's App, Install, Launch): every install of an app is found and
run, not only its Flatpak (the owner, 2026-12-03: "i dont know why it wouldn't be supportive of more
than one install method"). Fake binaries, AppImages, tarball folders and .app bundles on a temp PATH
and HOME: no real app is needed, and nothing outside the temp folder is read for an install."""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "shared"))
sys.path.insert(0, str(ROOT / "tests"))
import lite  # noqa: E402
import installs  # noqa: E402

VERSION = "photocraft-cli 0.23.1 (45066c482, 2026-11-12)"
CLEAR = ("ARTCRAFT_LITE_INSTALL", "PHOTOCRAFT_LITE_INSTALL", "PHOTOCRAFT_LITE_CLI", "PHOTOCRAFT_LITE_GUI")


def program(path: Path, says: str = VERSION) -> Path:
    """A stand-in binary: prints `says` (its --version line) and its own name and arguments."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!{sys.executable}\nimport sys\nprint({says!r}) if sys.argv[1:] == ['--version'] "
                    "else print(sys.argv)\n")
    path.chmod(0o755)
    return path


def appimage(path: Path, says: str = VERSION) -> Path:
    """A stand-in AppImage: `--appimage-extract` unpacks squashfs-root/usr/bin/{photocraft,photocraft-cli}
    into the current folder (as the real runtime does) and counts its runs in <path>.runs."""
    path.parent.mkdir(parents=True, exist_ok=True)
    cli = f"#!{sys.executable}\\nimport sys\\nprint({says!r}) if sys.argv[1:] == ['--version'] else print(sys.argv)\\n"
    path.write_text(f"""#!{sys.executable}
import os, sys
assert sys.argv[1:] == ["--appimage-extract"], sys.argv
runs = {str(path)!r} + ".runs"
open(runs, "a").write("x")
for name in ("photocraft", "photocraft-cli"):
    p = os.path.join("squashfs-root", "usr", "bin", name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write("{cli}")
    os.chmod(p, 0o755)
""")
    path.chmod(0o755)
    return path


class Finder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name) / "home"
        self.bin = Path(self.tmp.name) / "bin"
        self.home.mkdir()
        self.bin.mkdir()
        env = {k: v for k, v in os.environ.items() if k not in CLEAR}
        env.update(HOME=str(self.home), PATH=str(self.bin))
        for p in (mock.patch.dict(os.environ, env, clear=True),
                  mock.patch.object(lite, "SEARCH_DIRS", ("~/Applications", "~/.local/bin", "~/.local/opt")),
                  mock.patch.object(lite, "MACOS", False),
                  mock.patch.object(lite, "MAC_DIRS", (str(self.home / "Mac"), "~/Applications")),
                  mock.patch.object(lite, "CURRENT", None),
                  mock.patch.dict(lite._VERSIONS, {}, clear=True)):
            p.start()
            self.addCleanup(p.stop)

    def app(self) -> lite.App:
        return lite.App("ai.storyteller.photocraft", "photocraft-cli")

    def fake_flatpak(self, installed=("ai.storyteller.photocraft",)) -> None:
        """`flatpak info <id>` exits 0 for these ids (user or system alike), 1 for the rest."""
        program(self.bin / "flatpak").write_text(
            f"#!{sys.executable}\nimport sys\nsys.exit(0 if sys.argv[1:2] == ['info'] and sys.argv[-1] in "
            f"{list(installed)!r} else 1)\n")

    def failing(self, fn) -> str:
        out = io.StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit):
            fn()
        return out.getvalue()

    # -- which install --

    def test_a_package_on_path_is_found_and_run_directly(self):
        cli, gui = program(self.bin / "photocraft-cli"), program(self.bin / "photocraft")
        a = self.app()
        i = a.install
        self.assertEqual((i.kind, i.where, i.cli, i.gui), ("native", str(cli), [str(cli)], [str(gui)]))
        self.assertEqual(a.version(), lite.Version("0.23.1", "45066c482", VERSION))
        self.assertEqual(a.cli("commands", "--json").strip(), str([str(cli), "commands", "--json"]))
        self.assertTrue(a.installed())

    def test_the_flatpak_comes_first_so_todays_users_see_no_change(self):
        program(self.bin / "photocraft-cli")
        self.fake_flatpak()
        i = self.app().install
        self.assertEqual((i.kind, i.where), ("flatpak", "the Flatpak ai.storyteller.photocraft"))
        self.assertEqual(i.cli, ["flatpak", "run", "--die-with-parent", "--filesystem=home", "--filesystem=/tmp",
                                 "--command=photocraft-cli", "ai.storyteller.photocraft"])
        self.assertEqual(i.gui, ["flatpak", "run", "--filesystem=home", "--filesystem=/tmp",
                                 "ai.storyteller.photocraft"])

    def test_install_kind_can_be_chosen_per_app_or_for_every_app(self):
        program(self.bin / "photocraft-cli")
        self.fake_flatpak()
        os.environ["ARTCRAFT_LITE_INSTALL"] = "native"
        self.assertEqual(self.app().install.kind, "native")
        os.environ["PHOTOCRAFT_LITE_INSTALL"] = "Flatpak"  # the app's own setting wins
        self.assertEqual(self.app().install.kind, "flatpak")
        self.fake_flatpak(installed=())
        self.assertIsNone(self.app().find())  # flatpak only, and there is none: never a native one instead
        os.environ["PHOTOCRAFT_LITE_INSTALL"] = "snap"
        with self.assertRaisesRegex(lite.Failed, "PHOTOCRAFT_LITE_INSTALL=snap: use flatpak or native"):
            self.app().find()
        self.assertFalse(self.app().installed())

    def test_paths_given_in_the_environment_win_and_find_their_sibling(self):
        self.fake_flatpak()
        cli = program(self.home / "src" / "build" / "photocraft-cli")
        gui = program(self.home / "src" / "build" / "photocraft")
        os.environ["PHOTOCRAFT_LITE_CLI"] = "~/src/build/photocraft-cli"
        i = self.app().install
        self.assertEqual((i.kind, i.cli, i.gui), ("native", [str(cli)], [str(gui)]))
        os.environ["PHOTOCRAFT_LITE_CLI"] = "~/src/build/nope-cli"
        with self.assertRaisesRegex(lite.Failed, "PHOTOCRAFT_LITE_CLI=~/src/build/nope-cli: no such program"):
            self.app().find()

    def test_the_newest_release_in_the_usual_folders_is_found(self):
        program(self.home / ".local" / "opt" / "photocraft-0.22.0-linux-x86_64" / "bin" / "photocraft-cli")
        new = program(self.home / ".local" / "opt" / "photocraft-0.23.1-linux-x86_64" / "bin" / "photocraft-cli")
        program(new.parent / "photocraft")
        appimage(self.home / "Applications" / "photocraft-0.23.1-linux-x86_64.AppImage")
        appimage(self.home / "Applications" / "photocraft-0.21.0-linux-x86_64.AppImage")
        i = self.app().install  # a folder before an AppImage of the same version: nothing to unpack
        self.assertEqual((i.kind, i.where, i.cli), ("native", str(new.parent.parent), [str(new)]))
        new.unlink()
        i = self.app().install
        self.assertEqual((i.kind, i.where), ("appimage", str(self.home / "Applications" /
                                                                "photocraft-0.23.1-linux-x86_64.AppImage")))

    def test_a_wrapper_that_runs_the_flatpak_is_not_a_native_install(self):
        wrapper = self.bin / "photocraft-cli"
        wrapper.write_text("#!/bin/sh\nexec flatpak run --command=photocraft-cli ai.storyteller.photocraft \"$@\"\n")
        wrapper.chmod(0o755)
        a = self.app()
        self.assertIsNone(a.find())
        self.assertIn(f"{wrapper} only runs the Flatpak", a.missing())

    def test_an_appimage_is_unpacked_once_and_run_from_the_cache(self):
        img = appimage(self.home / "Applications" / "photocraft-0.23.1-linux-x86_64.AppImage")
        a = self.app()
        i = a.install
        self.assertEqual(i.kind, "appimage")
        self.assertFalse((self.home / ".cache").exists())  # finding unpacks nothing
        root = Path(i.cli[0]).parents[2]
        self.assertEqual(root.name, "squashfs-root")
        self.assertEqual(root.parent.parent, self.home / ".cache" / "photocraft-lite" / "appimage")
        self.assertRegex(root.parent.name, r"^[0-9a-f]{12}$")
        self.assertEqual(i.gui, [str(root / "usr" / "bin" / "photocraft")])
        self.assertEqual(a.version().commit, "45066c482")
        self.assertEqual(self.app().install.cli, i.cli)  # a new run: the same folder, not unpacked again
        self.assertEqual(Path(str(img) + ".runs").read_text(), "x")
        appimage(img, says="photocraft-cli 0.24.0 (aaaaaaaaa, 2026-12-01)")  # updated in place
        os.utime(img, ns=(1, 1))
        i2 = self.app().install
        self.assertNotEqual(i2.cli, i.cli)
        self.assertFalse(root.parent.exists())  # the old AppImage's folder is gone
        self.assertEqual(i2.version().number, "0.24.0")

    def test_an_appimage_that_is_not_executable_is_named_in_the_message(self):
        img = appimage(self.home / "Applications" / "photocraft-0.23.1-linux-x86_64.AppImage")
        img.chmod(0o644)
        a = self.app()
        self.assertIsNone(a.find())
        self.assertIn(f"{img} isn't executable: chmod +x {img}", a.missing())

    def test_macos_finds_the_app_bundle_and_the_cli_zip(self):
        lite.MACOS = True
        gui = program(self.home / "Mac" / "PhotoCraft.app" / "Contents" / "MacOS" / "photocraft")
        cli = program(self.home / "Applications" / "photocraft-cli-0.23.1-macos-universal" / "photocraft-cli")
        i = self.app().install
        self.assertEqual((i.kind, i.where, i.cli, i.gui),
                         ("macos", str(self.home / "Mac" / "PhotoCraft.app"), [str(cli)], [str(gui)]))

    def test_nothing_found_says_what_was_looked_for_and_how_to_install(self):
        a = self.app()
        self.assertFalse(a.installed())
        out = self.failing(lambda: a.install)
        for want in ("error: PhotoCraft isn't installed: looked for the Flatpak ai.storyteller.photocraft",
                     "photocraft-cli on PATH", "~/Applications, ~/.local/bin, ~/.local/opt", "install.sh",
                     "https://github.com/storytold/photocraft/releases", ".AppImage", ".deb, .rpm or Arch package",
                     ".tar.gz", ".dmg", "PHOTOCRAFT_LITE_CLI"):
            self.assertIn(want, out)
        os.environ["ARTCRAFT_LITE_INSTALL"] = "flatpak"
        self.assertIn("is flatpak, so only that kind", self.app().missing())

    def test_an_install_without_its_cli_says_so(self):
        program(self.bin / "photocraft")
        i = self.app().install
        self.assertEqual(i.kind, "native")
        self.assertIn("found PhotoCraft at", self.failing(lambda: i.cli))
        self.assertFalse(self.app().installed())

    def test_titles_and_names(self):
        a = lite.App("ai.storyteller.craft-anything", "craft-anything-cli")
        self.assertEqual((a.name, a.gui_name, a.title, a.env_prefix),
                         ("craft-anything", "craft-anything", "Craft Anything", "CRAFT_ANYTHING"))
        self.assertEqual([lite.title(n) for n in ("cadcraft", "pdfcraft", "anicraft")],
                         ["CADCraft", "PdfCraft", "AniCraft"])

    # -- running it --

    def test_settings_become_flatpak_env_args_and_secrets_never_reach_argv(self):
        self.fake_flatpak()
        run = self.app().launch("--control", 7899, gui=True, env={"PHOTOCRAFT_CONFIG_DIR": "/s/config"},
                                secret_env={"PHOTOCRAFT_CONTROL_TOKEN": "s3cret"})
        self.assertEqual(run.argv, ["flatpak", "run", "--filesystem=home", "--filesystem=/tmp",
                                    "--env=PHOTOCRAFT_CONFIG_DIR=/s/config", "ai.storyteller.photocraft",
                                    "--control", "7899"])
        self.assertEqual((run.env["PHOTOCRAFT_CONFIG_DIR"], run.env["PHOTOCRAFT_CONTROL_TOKEN"]), ("/s/config", "s3cret"))
        self.assertEqual(run.env["HOME"], str(self.home))  # the rest of the environment carries over
        mcp = self.app().launch("mcp", "--headless")
        self.assertEqual(mcp.argv[:3], ["flatpak", "run", "--die-with-parent"])
        self.assertEqual(mcp.argv[-3:], ["ai.storyteller.photocraft", "mcp", "--headless"])
        tool = self.app().launch("-z", "2", tool="rsvg-convert")
        self.assertIn("--command=rsvg-convert", tool.argv)
        self.assertEqual(self.app().install.env({"A": 1}), (["--env=A=1"], {**os.environ, "A": "1"}))

    def test_natively_settings_go_in_the_process_environment_only(self):
        cli, gui = program(self.bin / "photocraft-cli"), program(self.bin / "photocraft")
        a = self.app()
        run = a.launch("--control", "7899", gui=True, env={"PHOTOCRAFT_CONFIG_DIR": "/s/config"},
                       secret_env={"PHOTOCRAFT_CONTROL_TOKEN": "s3cret"})
        self.assertEqual(run.argv, [str(gui), "--control", "7899"])
        self.assertEqual(run.env["PHOTOCRAFT_CONFIG_DIR"], "/s/config")
        self.assertEqual(a.launch("mcp").argv, [str(cli), "mcp"])
        self.assertEqual(a.flatpak("mcp", command="photocraft-cli"), [str(cli), "mcp"])  # the old name too
        self.assertEqual(a.install.env({"A": "1"})[0], [])
        with self.assertRaisesRegex(lite.Failed, "rsvg-convert is not installed"):
            a.launch("x.svg", tool="rsvg-convert")
        helper = program(self.bin / "rsvg-convert")
        self.assertEqual(a.launch("x.svg", tool="rsvg-convert").argv, [str(helper), "x.svg"])
        cli.write_text(f"#!{sys.executable}\nimport json, os, sys\nfor line in sys.stdin:\n"  # an MCP server
                       "    msg = json.loads(line)\n    if 'id' in msg:\n"
                       "        print(json.dumps({'jsonrpc': '2.0', 'id': msg['id'], 'result': "
                       "{'argv': sys.argv[1:], 'dir': os.environ.get('PHOTOCRAFT_CONFIG_DIR')}}), flush=True)\n")
        m = lite.Mcp(a.launch("mcp", env={"PHOTOCRAFT_CONFIG_DIR": "/s/config"}), a)  # argv and environment
        self.assertEqual(m.rpc("tools/list", {}), {"argv": ["mcp"], "dir": "/s/config"})
        m.close()

    # -- what the app can reach --

    def test_only_the_flatpak_is_limited_to_home_and_tmp(self):
        outside = Path("/usr/bin/env").resolve()
        self.fake_flatpak()
        self.app()
        self.assertTrue(lite.CURRENT.sandboxed())
        self.assertFalse(lite.in_sandbox(outside))
        with self.assertRaisesRegex(lite.Failed, "outside your home folder and /tmp"):
            lite.resolve(str(outside), Path.cwd(), "picture")
        self.assertIn("where the app can't write", self.failing(lambda: lite.out_path("/var/tmp/out.png", [])))
        self.fake_flatpak(installed=())
        program(self.bin / "photocraft-cli")
        self.app()
        self.assertFalse(lite.CURRENT.sandboxed())
        self.assertTrue(lite.in_sandbox(outside) and lite.in_sandbox("/var/tmp/x", home_only=True))
        self.assertEqual(lite.resolve(str(outside), Path.cwd(), "picture"), outside)
        if Path("/var/tmp").is_dir() and not Path("/var/tmp/lite-finder-out.png").exists():
            self.assertEqual(lite.out_path("/var/tmp/lite-finder-out.png", []), Path("/var/tmp/lite-finder-out.png"))

    def test_with_nothing_found_the_limits_stay(self):
        self.app()
        self.assertTrue(lite.CURRENT.sandboxed())
        self.assertFalse(lite.in_sandbox("/usr/bin/env"))


class Helper(unittest.TestCase):
    """tests/installs.py: the one "is <app> installed" every test file uses."""

    def test_the_helper_asks_the_tools_finder_and_skips_by_name(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.dict(os.environ, {"HOME": d, "PATH": d}, clear=False), \
                mock.patch.object(lite, "SEARCH_DIRS", ()), mock.patch.dict(installs._APPS, {}, clear=True):
            for k in ("ARTCRAFT_LITE_INSTALL", "NOSUCHCRAFT_LITE_INSTALL", "NOSUCHCRAFT_LITE_CLI"):
                os.environ.pop(k, None)
            before = lite.CURRENT
            self.assertFalse(installs.have_app("nosuchcraft"))
            self.assertIs(lite.CURRENT, before)  # a tool's own App stays the one in_sandbox asks
            self.assertIsNone(installs.found("nosuchcraft"))
            self.assertEqual(installs.skip_text("cadcraft"), "CADCraft isn't installed")

            @installs.needs_app("nosuchcraft")
            class T(unittest.TestCase):
                def test_x(self):
                    pass
            self.assertTrue(T.__unittest_skip__)
            self.assertEqual(T.__unittest_skip_why__, "NosuchCraft isn't installed")
            installs._APPS.clear()
            program(Path(d) / "nosuchcraft-cli")
            self.assertTrue(installs.have_app("nosuchcraft"))
            self.assertEqual(installs.found("nosuchcraft").kind, "native")


if __name__ == "__main__":
    unittest.main()
