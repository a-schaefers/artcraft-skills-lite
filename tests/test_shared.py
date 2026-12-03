"""The shared core: every skill's scripts/lite.py is a copy of shared/lite.py, and its plan
helpers behave. Headless and fast (no app needed)."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "shared"))
import lite  # noqa: E402


class Shared(unittest.TestCase):
    def test_every_copy_matches_the_core(self):
        core = (ROOT / "shared" / "lite.py").read_bytes()
        copies = sorted(ROOT.glob("*-lite/scripts/lite.py"))
        self.assertTrue(copies)
        for c in copies:
            self.assertEqual(c.read_bytes(), core, f"{c} is out of date: run python3 shared/sync.py")

    def test_settings_peel_off_the_end(self):
        opts, rest = lite.settings(" clip My File.mp4 from=1:05 to=20 title=\"a b\"")
        self.assertEqual(rest.strip(), "clip My File.mp4")
        self.assertEqual(opts, {"from": "1:05", "to": 20, "title": "a b"})
        opts, rest = lite.settings(" decal text=AMMO 42 at=right fade-in=2")
        self.assertEqual((rest.strip(), opts), ("decal", {"text": "AMMO 42", "at": "right", "fade-in": 2}))
        opts, rest = lite.settings(" template lower-third name=Ann Example title=Chief Baker bar_color=#ff8800")
        self.assertEqual((rest.strip(), opts), ("template lower-third",
                         {"name": "Ann Example", "title": "Chief Baker", "bar_color": "#ff8800"}))

    def test_prose_signatures_give_parameter_names(self):
        self.assertEqual(lite.prose_params("{control?: id, value?: number, values?: {id: n}, ids?: [photo]} — x"),
                         {"control", "value", "values", "ids"})
        self.assertEqual(lite.prose_params("{path?: file (.jpg/.png) | dir?, ids?}"), {"path", "dir", "ids"})
        self.assertIsNone(lite.prose_params("{kind, ...shape params}"))
        self.assertIsNone(lite.prose_params("{}"))
        self.assertEqual(lite.prose_params("{text?, name?, position? [x,y], box? (w,h), font?}"),
                         {"text", "name", "position", "box", "font"})
        self.assertEqual(lite.prose_params("{layer?, index?} | {layer?, above?: id|null} → {moved}"),
                         {"layer", "index", "above"})

    def test_problems_are_all_collected_with_did_you_mean(self):
        chk = lite.Problems()
        steps = lite.parse_steps("develop.set valu=1\nnope.cmd\n", chk)
        lite.check_steps(steps, {"develop.set": "{control?, value?}"}, chk)
        self.assertEqual(len(chk.items), 2)
        self.assertIn('did you mean "value"', chk.items[0])

    def test_make_takes_plan_and_out_in_either_order(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            plan = Path(d) / "plan.txt"
            plan.write_text("title Hi\n")
            out = str(Path(d) / "o.docx")
            for first in (True, False):
                want = [str(plan), out] if first else [out, str(plan)]
                self.assertEqual(lite.plan_and_out([str(plan), out], first), want)
                self.assertEqual(lite.plan_and_out([out, str(plan)], first), want)
                lines = "title Hi\np Body"
                want = [lines, out] if first else [out, lines]
                self.assertEqual(lite.plan_and_out([out, lines], first), want)
                self.assertEqual(lite.plan_and_out([lines, out], first), want)
                one = "title Hi there"  # one quoted line, no file
                want = [one, out] if first else [out, one]
                self.assertEqual(lite.plan_and_out([out, one], first), want)
                self.assertEqual(lite.plan_and_out([one, out], first), want)
            # an existing OUT (remade with --replace) opposite a one-line plan stays put
            Path(out).write_text("x")
            self.assertEqual(lite.plan_and_out(["title Hi there", out]), ["title Hi there", out])
            # a folder OUT with no ending is left alone
            self.assertEqual(lite.plan_and_out(["material bricks", "/tmp/x/bricks"]),
                             ["material bricks", "/tmp/x/bricks"])

    def test_every_skill_says_which_upstream_and_app_build_it_came_from(self):
        up = re.compile(r"upstream: midasmatterhorn/artcraft-skills@[0-9a-f]{40} [a-z-]+/$")
        app = re.compile(r"app: [A-Za-z ]+ \d+\.\d+\.\d+ \([0-9a-f]{9}\)$")
        skills = sorted(ROOT.glob("*-lite"))
        self.assertGreaterEqual(len(skills), 17)
        for d in skills:
            front = (d / "SKILL.md").read_text().split("\n---\n", 1)[0]
            meta = [line.strip() for line in front.splitlines() if line.startswith("  ")]
            ups = [m for m in meta if up.match(m)]
            apps = [m for m in meta if app.match(m)]
            self.assertTrue(ups and apps, f"{d.name}/SKILL.md needs metadata upstream: and app: lines")
            self.assertTrue(ups[0].endswith(" " + d.name.removesuffix("-lite") + "/"), d.name)
            files = [*(d / "scripts").glob("[a-z][a-z].py"), *(d / "references").glob("*.md")]
            for f in files:
                head = f.read_text().splitlines()[:4]
                for want in ups + apps:
                    self.assertTrue(any(want in line for line in head), f"{f} lacks: {want}")

    def test_guard_outputs_checks_every_target_against_every_input(self):
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            pic, part = Path(d) / "pic.png", Path(d) / "out-2.png"
            pic.write_bytes(b"x")
            part.write_bytes(b"y")
            run = lambda targets, *flags: subprocess.run(  # noqa: E731
                [sys.executable, "-c", "import sys, lite; lite.guard_outputs(sys.argv[1].split(','), "
                 f"[{str(pic)!r}])", ",".join(map(str, targets)), *flags],
                cwd=ROOT / "shared", capture_output=True, text=True)
            r = run([Path(d) / "out-1.png", pic], "--replace")  # an input, even with --replace
            self.assertIn("inputs are never overwritten", r.stdout)
            r = run([Path(d) / "out-1.png", part])  # an existing target needs --replace
            self.assertIn("already exists", r.stdout)
            self.assertEqual(run([Path(d) / "out-1.png", part], "--replace").returncode, 0)

    def test_png_round_trip(self):
        px = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (10, 20, 30)]
        self.assertEqual(lite.decode_png(lite.encode_png(2, 2, px)), (2, 2, px))

    def test_16_bit_and_alpha_pngs(self):
        import zlib
        chunk = lambda k, d: len(d).to_bytes(4, "big") + k + d + zlib.crc32(k + d).to_bytes(4, "big")  # noqa: E731
        row = b"\x00" + bytes([0xff, 0x01, 0x80, 0x02, 0x00, 0x00, 0xff, 0xff,   # 16-bit RGBA, 2 pixels
                                0x10, 0x00, 0x20, 0x00, 0x30, 0x00, 0x00, 0x00])
        png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", (2).to_bytes(4, "big") + (1).to_bytes(4, "big") + bytes([16, 6, 0, 0, 0]))
               + chunk(b"IDAT", zlib.compress(row)) + chunk(b"IEND", b""))
        self.assertEqual(lite.decode_png(png), (2, 1, [(255, 128, 0), (0, 0, 0)]))
        self.assertEqual(lite.png_alpha(png), 0.5)


if __name__ == "__main__":
    unittest.main()
