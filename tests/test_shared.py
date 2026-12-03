"""The shared core: every skill's scripts/lite.py is a copy of shared/lite.py, and its plan
helpers behave. Headless and fast (no app needed)."""
import re
import sys
import unittest
from unittest import mock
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


# LightCraft 0.22.0's own docs (commands --json), for the write detector.
LC_DOCS = {
    "curve.exportPresets": "{path, names?: [name] (default: every user preset)} — writes a .lccurve JSON file → {path, count}",
    "keyword.export": "{path?} — the keyword list as a file (Lightroom Classic's format, which Capture One, Photo Supreme "
                      "and Bridge read) → {keywords, captureOneRefuses: keywords with ; , < > that Capture One's importer "
                      "refuses, unwritable: keywords left out because the format can't hold them, text when there is no path}",
    "keyword.import": "{path | text} — a keyword list (Lightroom Classic's format, also Capture One's and Photo Supreme's "
                      "Formatted Vocabulary File): adds the keywords the library doesn't have, gives those it has the "
                      "list's synonyms; one undo step → {added, updated}",
    "curve.importPresets": "{path | paths: [file]} — .lccurve JSON files ({format, version, presets: [...]}, an array of "
                           "presets, or one preset); same-named user presets are replaced → {imported: [name], failed: [[file, error]]}",
    "curve.savePreset": "{name} — the active photo's point curves under a name (replaces a user preset of that name; "
                        "built-in names are reserved), saved with the library",
    "print.exportPdf": "{path, ids?: photo ids (default selection)} → {path, pages, photos, bytes}; prints the current "
                       "print.get settings; replaces an existing output, never an original",
    "print.set": "{layout?: {style: singleImage|contactSheet, page: {paper}}, image?: {rotate?}}",
    "develop.set": "{control?, value?}",
    "mask.blend": "{path?, amount?}",
}

# Writers the verifier found the detector missed (real docs; PhotoCraft 0.23.1 unless noted).
WRITERS = {
    "file.export.quickExport": '{"path":str? (required unless Export Preferences › Location is "sameFolder" and the '
                               'document is saved)} → {path, format, bytes, warnings}',
    "layer.quickExportAsPng": '{"layer":id?,"path":text}',
    "file.export.artboardsToPdf": '{"path":str (.pdf),"artboards":[id]?,"quality":0..12=10} → {path, pages} (one raster '
                                  'page per board)',
    "layer.smartObjects.convertToLinked": '{"layer":id?,"path":str} (writes the contents there)',
    "file.saveTemplate": '{"path": string}',                                                   # WordCraft
    "file.saveACopy": '{"path":str (format from the extension),"quality":0..12?}',
    "file.bounce_mix": "{path, format?: wav|aiff|flac, bit_depth?: 16|24|32f, start?, end?}",  # SoundCraft
    "saveas": "{path, version?: 2000|2004|2007|2010|2013|2018, binary?: bool}",               # CadCraft
    "tableexport": '{handle, path? (.csv), separator?: "," | "\\t"} → {csv, rows, cols, path?}',  # CadCraft
    "folder.create": "{parent, name} — create a folder on disk inside `parent` (refused if the name is taken)",  # LightCraft
}
# Editing steps and in-app saves that must pass: (doc, params).
IN_APP_STEPS = {
    "brush.presets.save": ('{"name":string,"brush":{…BrushSettings}?=current brush}', {"name": "Soft"}),
    "document.presets.save": ('{"name":str,"settings":{"width":px,"height":px}}', {"name": "A4"}),
    "file.export.presets.save": ('{"name":str,"settings":{"format":"png|jpg|webp|tif|tga|ico"}}', {"name": "Web"}),
    "print.template.save": ("{name, folder?}: saves the layout, image settings, page and job (not the cells' photos or "
                            'the guides) in `folder` (default "User Templates"); an existing name (any case) is '
                            "replaced and stays in its folder unless `folder` is given → print.template.list",
                            {"name": "Proof", "folder": "User Templates"}),                    # LightCraft
    "track.bounce": ("{tracks?}", {"tracks": [1]}),                                            # SoundCraft
    "prop.set": ("{layer?, path|prop, value, time? (layer s by default)}", {"path": "transform/position", "value": [1, 2]}),
    "prop.addKey": ("{layer?, path|prop, time? (layer s by default), timeBase?: layer|comp, value?}",
                    {"path": "effects/blur/radius"}),                                          # EffectCraft
    "text.onPath": ("{text? (text layer), path? (vector or shape layer; default: the selected text and other layer), "
                    "start? (0..1 along the path), flip?}  the text follows the path", {"path": "Frame 1/Circle"}),
    "keyword.saveSet": ("{name, keywords?: [up to 9]} — the keyword set", {"name": "Trip"}),  # LightCraft
    "automation.write_range": ("{track?, param, start?, end?, value}", {"param": "volume", "value": 1}),
    "layerstate.save": ("{name, mask? (properties restoring sets)}", {"name": "plot"}),        # CadCraft
    "export.add": ("{ids?, setting? {size: 2x|512w|512h, suffix?, format?: png|jpg}}", {"ids": ["1:2"]}),  # FigCraft
    "export.presets": ("{} → [{name}]", {}),
    "pref.autoSave": ("{on?}", {"on": True}),
}

FAKE_MCP = r"""
import json, sys, time
sys.stderr.write(("log line, chatty " * 8 + "\n") * 1100)   # about 150 KB before the first answer
sys.stderr.flush()
for line in sys.stdin:
    msg = json.loads(line)
    if "id" not in msg:
        continue
    print("loading plugins...", flush=True)                 # log noise on stdout
    print("42", flush=True)                                  # JSON, but not a reply
    if msg["method"] == "tools/call":
        name = msg["params"]["name"]
        if name == "hang":
            time.sleep(120)
        if name == "die":
            print("fatal: out of cheese", flush=True)
            sys.exit(3)
        res = {"content": [{"type": "text", "text": "pong"}]}
    else:
        res = {"protocolVersion": "2024-11-05"}
    print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": res}), flush=True)
"""


def old_wav_levels(path, windows=0):
    """lite.wav_levels before it streamed (every sample in one list): the reference numbers."""
    import math
    import wave
    with wave.open(str(path), "rb") as f:
        ch, width, rate, n = f.getnchannels(), f.getsampwidth(), f.getframerate(), f.getnframes()
        raw = f.readframes(n)
    full = float(2 ** (8 * width - 1))
    vals = [int.from_bytes(raw[i:i + width], "little", signed=True) for i in range(0, len(raw) - width + 1, width)]
    db = lambda x: 20 * math.log10(x) if x > 0 else -120.0  # noqa: E731
    rms = lambda v: math.sqrt(sum(x * x for x in v) / len(v)) / full if v else 0.0  # noqa: E731
    out = {"seconds": n / rate, "rate": rate, "channels": ch, "bits": 8 * width,
           "peak_db": db(max((abs(x) for x in vals), default=0) / full), "rms_db": db(rms(vals))}
    if windows:
        step = max(1, len(vals) // windows)
        out["slices_db"] = [db(rms(vals[i:i + step])) for i in range(0, step * windows, step)]
    return out


class Core(unittest.TestCase):
    """Regressions found in review: each failed on the core before its fix."""

    def run_py(self, code, *args, env=None, timeout=60):
        import subprocess
        return subprocess.run([sys.executable, "-c", code, *map(str, args)], cwd=ROOT / "shared", env=env,
                              capture_output=True, text=True, timeout=timeout)

    def test_mcp_drains_stderr_skips_log_lines_and_times_out(self):
        import subprocess
        import tempfile
        import time
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / "fake_mcp.py"
            fake.write_text(FAKE_MCP)
            code = ("import sys, lite\n"
                    "m = lite.Mcp([sys.executable, sys.argv[1]])\n"
                    "print('answer', m.tool('ping', {})['text'], flush=True)\n"
                    "if sys.argv[2] == 'hang': m.tool('hang', {}, timeout=1)\n"
                    "elif sys.argv[2] == 'die': m.tool('die', {})\n")
            try:
                r = self.run_py(code, fake, "ping", timeout=30)
            except subprocess.TimeoutExpired:
                self.fail("Mcp hung: the server's stderr filled its pipe")
            self.assertEqual((r.returncode, r.stdout.strip(), r.stderr), (0, "answer pong", ""))
            t0 = time.monotonic()
            r = self.run_py(code, fake, "hang", timeout=30)
            self.assertLess(time.monotonic() - t0, 20)
            self.assertEqual(r.returncode, 1)
            self.assertIn("error: tools/call hang got no answer in 1 s", r.stdout)
            self.assertNotIn("Traceback", r.stderr)
            r = self.run_py(code, fake, "die", timeout=30)
            self.assertEqual(r.returncode, 1)
            self.assertIn("the app's MCP server stopped", r.stdout)
            self.assertIn("fatal: out of cheese", r.stdout)
            self.assertNotIn("Traceback", r.stderr)

    def test_step_writes_spots_raw_steps_that_write_files(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            precious, kw, pic = Path(d) / "precious.json", Path(d) / "words.txt", Path(d) / "pic.jpg"
            for f in (precious, kw, pic):
                f.write_text("keep me")
            new = Path(d) / "new.lccurve"
            sw = lite.step_writes
            # the review's case: keyword.export emptied an unrelated existing file
            self.assertIn("export", sw("keyword.export", {"path": str(precious)}, LC_DOCS["keyword.export"]))
            self.assertIsNotNone(sw("keyword.export", {}, LC_DOCS["keyword.export"]))
            # the doc alone says it writes, whatever the id
            self.assertIn("writes a .lccurve JSON file", sw("curve.presetsOut", {"path": str(new)},
                                                           LC_DOCS["curve.exportPresets"]))
            self.assertIsNotNone(sw("print.exportPdf", {"path": str(Path(d) / "p.pdf")}, LC_DOCS["print.exportPdf"]))
            # in-app saves and settings write no file
            for ident, params in (("curve.savePreset", {"name": "mine"}), ("print.set", {"layout": {}}),
                                  ("develop.set", {"control": "exposure", "value": 1})):
                self.assertIsNone(sw(ident, params, LC_DOCS[ident]), ident)
            # a reading command: an existing file is an input
            got = lite.step_files("keyword.import", {"path": str(kw)}, LC_DOCS["keyword.import"])
            self.assertEqual((got.writes, got.reads), (None, [kw.resolve()]))
            got = lite.step_files("curve.importPresets", {"paths": [str(kw), str(precious)]}, LC_DOCS["curve.importPresets"])
            self.assertEqual((got.writes, got.reads), (None, [kw.resolve(), precious.resolve()]))
            # a missing file a reading command names is left for the app to report (reading it harms nothing)
            self.assertEqual(lite.step_files("keyword.import", {"path": str(Path(d) / "gone.txt")},
                                             LC_DOCS["keyword.import"]), (None, []))
            # a command that is neither reads nor (by name or doc) writes: no file may be named, not even an input
            self.assertIn("one of the input files", sw("mask.blend", {"path": str(pic), "amount": 2},
                                                       LC_DOCS["mask.blend"], inputs=[pic]))
            self.assertIn("doesn't read", sw("mask.blend", {"path": str(precious)}, LC_DOCS["mask.blend"], inputs=[pic]))
            self.assertIn("doesn't exist", sw("mask.blend", {"path": str(new)}, LC_DOCS["mask.blend"], inputs=[pic]))
            self.assertIsNone(sw("mask.blend", {"path": "1.50"}, LC_DOCS["mask.blend"]))  # not a path
            self.assertIn("not a usable file name", sw("mask.blend", {"path": "a\0b.png"}, None))
            # relative paths are read from base (the plan's folder)
            self.assertEqual(lite.step_files("keyword.import", {"path": "words.txt"}, None, base=Path(d)).reads,
                             [kw.resolve()])
            # an import that mentions what another command writes is still a reading command (FigCraft)
            self.assertIsNone(sw("variable.import", {"variables": str(kw)},
                                 "{variables (the local variables JSON, as variable.export writes it: a path to a "
                                 "regular file; the modes variable.export lists under $extensions, else this file's "
                                 "collection's default mode)}"))
            # check_steps: by default (a doc known) refused with the line, reads added to inputs, the rest checked
            chk, inputs = lite.Problems(), [pic]
            steps = lite.parse_steps(f"keyword.export path={precious}\nkeyword.import path={kw}\n"
                                     "develop.set control=exposure value=1\ncurve.savePreset nam=x\n", chk)
            lite.check_steps(steps, LC_DOCS, chk, inputs=inputs)
            self.assertEqual(len(chk.items), 2, chk.items)
            self.assertTrue(chk.items[0].startswith('line 1: leave out "keyword.export": it writes files'), chk.items)
            self.assertIn("only OUT is saved, and no other file is changed", chk.items[0])
            self.assertIn('did you mean "name"', chk.items[1])
            self.assertEqual(inputs, [pic, kw.resolve()])
            # refuse_writes=False: names only, for a tool that guards step writes as outputs itself
            chk = lite.Problems()
            lite.check_steps(steps[:1], LC_DOCS, chk, refuse_writes=False)
            self.assertEqual(chk.items, [])
            # schemas with no doc (a {name: ...} dict) are judged only with refuse_writes=True (by the id alone)
            chk = lite.Problems()
            lite.check_steps(steps[:1], {"keyword.export": {"path": None}}, chk)
            self.assertEqual(chk.items, [])
            lite.check_steps(steps[:1], {"keyword.export": {"path": None}}, chk, refuse_writes=True)
            self.assertEqual(len(chk.items), 1)

    def test_step_writes_knows_writers_by_any_name_and_passes_in_app_saves(self):
        """The verifier's cases, with the apps' real docs (PhotoCraft 0.23.1, LightCraft, SoundCraft, WordCraft,
        EffectCraft, FigCraft, CadCraft)."""
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            pic = Path(d) / "in.png"
            pic.write_bytes(b"x")
            (Path(d) / "renders").mkdir()
            for ident, doc in WRITERS.items():  # writers whose path names one of the plan's inputs: still refused
                got = lite.step_files(ident, {"path": str(pic)}, doc, inputs=[pic], base=Path(d))
                self.assertIsNotNone(got.writes, ident)
                self.assertIsNotNone(lite.step_writes(ident, {}, doc), ident)  # and without any path
            for ident, (doc, params) in IN_APP_STEPS.items():  # editing steps and in-app saves pass
                self.assertIsNone(lite.step_writes(ident, params, doc, inputs=[pic], base=Path(d)), ident)
            # a/b is a file only when folder a exists; a known file ending always is
            self.assertIn("doesn't exist", lite.step_writes("prop.set", {"path": "renders/x"}, IN_APP_STEPS["prop.set"][0],
                                                            base=Path(d)))
            self.assertIn("doesn't exist", lite.step_writes("prop.set", {"path": "a/b.png"}, IN_APP_STEPS["prop.set"][0],
                                                            base=Path(d)))
            # check_steps by default: a writer is refused (with its line) even when its path is an input
            chk, steps = lite.Problems(), lite.parse_steps(f"layer.quickExportAsPng path={pic}\n"
                                                            "brush.presets.save name=Soft\n", lite.Problems())
            lite.check_steps(steps, {k: WRITERS.get(k) or IN_APP_STEPS[k][0] for k in
                                     ("layer.quickExportAsPng", "brush.presets.save")}, chk, inputs=[pic])
            self.assertEqual(chk.items, ['line 1: leave out "layer.quickExportAsPng": it writes files (its name says '
                                         '"quickExportAsPng"); only OUT is saved, and no other file is changed'])

    def test_wav_levels_stream_and_match_the_old_numbers(self):
        import math
        import struct
        import tempfile
        import wave
        with tempfile.TemporaryDirectory() as d:
            for width, ch in ((2, 2), (3, 1), (4, 2), (2, 1)):
                path = Path(d) / f"t{width}{ch}.wav"
                full = 2 ** (8 * width - 1) - 1
                frames = bytearray()
                for i in range(12345):  # a swelling 440 Hz tone, not a whole number of slices
                    v = int(full * (i / 12345) * math.sin(i * 2 * math.pi * 440 / 8000))
                    frames += v.to_bytes(width, "little", signed=True) * ch
                with wave.open(str(path), "wb") as w:
                    w.setnchannels(ch)
                    w.setsampwidth(width)
                    w.setframerate(8000)
                    w.writeframes(bytes(frames))
                for windows in (0, 7, 40000):
                    self.assertEqual(lite.wav_levels(path, windows), old_wav_levels(path, windows), (width, ch, windows))
                # read in blocks (a 10-minute WAV once took 577 MB as one list); small blocks cross slice edges
                asked, real, want = [], wave.Wave_read.readframes, old_wav_levels(path, 7)
                with mock.patch.object(lite, "WAV_BLOCK", 1000), \
                        mock.patch.object(wave.Wave_read, "readframes", lambda f, n: asked.append(n) or real(f, n)):
                    self.assertEqual(lite.wav_levels(path, 7), want)
                self.assertLessEqual(max(asked), 1000)
            silent = Path(d) / "silent.wav"
            with wave.open(str(silent), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(8000)
                w.writeframes(struct.pack("<4h", 0, 0, 0, 0))
            self.assertEqual(lite.wav_levels(silent, 3), old_wav_levels(silent, 3))

    def test_plan_and_out_never_reads_an_old_output_as_the_plan(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            old_out, typo = Path(d) / "out.md", Path(d) / "cv-typo.txt"
            old_out.write_text("the last output, remade with --replace")
            # the plan's name is mistyped: leave the order alone so the tool says "no such file"
            self.assertEqual(lite.plan_and_out([str(old_out), str(typo)], plan_first=False), [str(old_out), str(typo)])
            self.assertEqual(lite.plan_and_out([str(typo), str(old_out)], plan_first=True), [str(typo), str(old_out)])
            # a real plan file given second still moves first (an .md OUT opposite a .txt plan)
            plan, new_md = Path(d) / "plan.txt", Path(d) / "new.md"
            plan.write_text("title Hi\n")
            self.assertEqual(lite.plan_and_out([str(plan), str(new_md)], plan_first=False), [str(new_md), str(plan)])
            # a folder OUT (no ending) opposite plan words: either order
            for out in ("~/texout", d):
                self.assertEqual(lite.plan_and_out([out, "mesh cube size=2"], True), ["mesh cube size=2", out])
                self.assertEqual(lite.plan_and_out(["mesh cube size=2", out], True), ["mesh cube size=2", out])
                self.assertEqual(lite.plan_and_out(["mesh cube size=2", out], False), [out, "mesh cube size=2"])
                self.assertEqual(lite.plan_and_out([out, "a\nb"], True), ["a\nb", out])

    def test_home_through_a_symlink_is_still_home(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            real, link = Path(d) / "real-home", Path(d) / "home-link"
            real.mkdir()
            link.symlink_to(real)
            (real / "pic.png").write_bytes(b"x")
            code = ("import sys, lite\nfrom pathlib import Path\n"
                    "tmp = {Path('/tmp'), Path('/tmp').resolve()}\n"
                    "lite.ROOTS = tuple(r for r in lite.ROOTS if r not in tmp)  # as if home were not under /tmp\n"
                    "print(lite.resolve(sys.argv[1], Path.cwd(), 'picture'))\n"
                    "print(lite.out_path(sys.argv[2], []))\n")
            r = self.run_py(code, link / "pic.png", link / "out.png", env={**os.environ, "HOME": str(link)})
            self.assertEqual(r.stdout.split(), [str(real / "pic.png"), str(real / "out.png")], r.stdout + r.stderr)

    def test_number_like_text_keeps_its_spelling(self):
        import json
        opts, rest = lite.settings(" protect password=1.50 pin=007 big=1e3 zero=-0 n=NaN inf=Infinity size=2.5 on=true")
        self.assertEqual(rest.strip(), "protect")
        # still numbers (a raw app step sends 2.5, a tool's isinstance check passes), spelt as written
        self.assertEqual(opts, {"password": 1.5, "pin": "007", "big": 1000.0, "zero": 0, "n": "NaN",
                                "inf": "Infinity", "size": 2.5, "on": True})
        for k in ("password", "big", "zero", "size"):
            self.assertIsInstance(opts[k], (int, float), k)
        self.assertEqual([str(opts[k]) for k in ("password", "big", "zero", "size")], ["1.50", "1e3", "-0", "2.5"])
        self.assertEqual(f"{opts['password']} / {opts['password']:.1f}", "1.50 / 1.5")
        self.assertEqual(json.dumps({"radius": opts["password"], "z": opts["zero"]}), '{"radius": 1.5, "z": 0}')
        self.assertIs(type(opts["password"] + 1), float)
        opts, _ = lite.settings(" caption text=true price=9.90 none=null")
        self.assertEqual([lite.raw_value(opts, k) for k in ("text", "price", "none", "missing")],
                         ["true", "9.90", "null", None])
        self.assertEqual((opts["text"], opts["none"]), (True, None))  # flags still read as JSON
        self.assertEqual(lite.raw_value(dict(opts), "price"), "9.90")  # a plain copy keeps a number's spelling
        self.assertEqual(lite.raw_value({"a": True, "b": 2.5, "c": "x"}, "a"), "true")
        chk = lite.Problems()
        self.assertEqual(chk.number(opts, "price", "line 1"), 9.9)
        self.assertEqual(chk.number({"n": "007"}, "n", "line 1"), 7)
        self.assertEqual(chk.number({"n": "1e3"}, "n", "line 1"), 1000.0)
        self.assertEqual(chk.number(lite.settings(" x r=2.50")[0], "r", "line 1", low=0.1, high=1000), 2.5)
        self.assertEqual(chk.items, [])
        for bad in ("NaN", "Infinity", "-Infinity", "1e999", float("nan"), float("inf"), "abc"):
            chk = lite.Problems()
            self.assertEqual(chk.number({"n": bad}, "n", "line 1", default=3), 3, bad)
            self.assertEqual(len(chk.items), 1, bad)
        self.assertEqual(lite.settings(" x n=NaN big=1e999")[0], {"n": "NaN", "big": "1e999"})

    def test_install_never_replaces_a_command_it_did_not_make(self):
        import os
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as home:
            cmd = Path(home) / ".local" / "bin" / "photocraft-lite"
            cmd.parent.mkdir(parents=True)
            cmd.write_text("#!/bin/sh\necho the user's own tool\n")
            env = {**os.environ, "HOME": home}
            run = lambda *a: subprocess.run(["bash", str(ROOT / "install.sh"), "--skip-app", "--claude", *a,  # noqa: E731
                                             "photocraft-lite"], env=env, capture_output=True, text=True)
            r = run()
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(f"skip {cmd}: something else is there", r.stderr)
            self.assertFalse(cmd.is_symlink())
            self.assertIn("the user's own tool", cmd.read_text())
            ours = ROOT / "photocraft-lite" / "scripts" / "pc.py"
            r = run("--force")
            self.assertEqual(Path(os.readlink(cmd)), ours)
            r = run()  # our own link is refreshed quietly
            self.assertNotIn("skip", r.stderr)
            self.assertEqual(Path(os.readlink(cmd)), ours)
            cmd.unlink()
            cmd.symlink_to("/old/clone/photocraft-lite/scripts/pc.py")  # a link from an older clone is ours too
            run()
            self.assertEqual(Path(os.readlink(cmd)), ours)


if __name__ == "__main__":
    unittest.main()
