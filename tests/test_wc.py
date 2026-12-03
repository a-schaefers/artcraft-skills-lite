"""Tests for wordcraft-lite's wc.py, against the real WordCraft Flatpak.

    python3 -m unittest tests.test_wc                    headless tests (no window)
    WC_LIVE=1 python3 -m unittest tests.test_wc          also the live-app test (opens a window)

Skipped entirely when the Flatpak ai.storyteller.wordcraft isn't installed. Fixtures are read-only: every
test copies figure.png (400x300, grey with a green face) into its own temp folder first, and the suite
checks the fixtures' bytes are unchanged at the end.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WC = ROOT / "wordcraft-lite" / "scripts" / "wc.py"
FIXTURES = ROOT / "tests" / "fixtures"
sys.path.insert(0, str(ROOT / "shared"))
import lite  # noqa: E402

CLI = ["flatpak", "run", "--die-with-parent", "--filesystem=home", "--filesystem=/tmp", "--command=wordcraft-cli",
       "ai.storyteller.wordcraft"]


def have_app() -> bool:
    return shutil.which("flatpak") is not None and subprocess.run(
        ["flatpak", "info", "ai.storyteller.wordcraft"], capture_output=True).returncode == 0


def wc(*args, env=None, cwd=None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(WC), *map(str, args)], capture_output=True, text=True, timeout=600,
                          env={**os.environ, **(env or {})}, cwd=cwd)


def inspect(path: Path) -> dict:
    out = subprocess.run(CLI + ["inspect", str(path)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def digest() -> dict:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(FIXTURES.iterdir()) if p.is_file()}


@unittest.skipUnless(have_app(), "WordCraft Flatpak not installed")
class Headless(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = digest()

    @classmethod
    def tearDownClass(cls):
        assert digest() == cls.before, "a test wrote into tests/fixtures"

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="wc-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.fig = self.tmp / "figure.png"
        shutil.copy(FIXTURES / "figure.png", self.fig)

    def make(self, name, plan, *extra):
        out = self.tmp / name
        r = wc("make", out, plan, *extra, cwd=self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(out.exists(), r.stdout)
        return out, r

    def test_help_lists_every_command(self):
        out = wc().stdout
        for cmd in ("make", "edit", "convert", "check", "read", "page", "styles", "fonts", "commands", "params",
                    "start", "show", "do", "save", "quit"):
            self.assertIn(f"  {cmd}", out)

    def test_a_report_has_its_styles_lists_table_picture_and_fields(self):
        plan = ("paper A4\nfooter Page {page} of {pages} align=center\ntitle Field Notes\ntoc levels=2\n"
                "h1 Summary\np Sales grew **12%** with *online* orders.\nfootnote Unaudited.\n"
                "bullet first\nbullet second level=2\nnumber one\nnumber two\n"
                "row Region | Q3\nrow North | 140\ncaption Sales\nimage figure.png width=50%\ncaption A face\n"
                "pagebreak\nh1 Next")
        out, r = self.make("r.docx", plan)
        self.assertIn("(2 page(s),", r.stdout)
        self.assertIn("A4 portrait", r.stdout)
        d = inspect(out)
        styles = [b.get("style") for b in d["blocks"]]
        self.assertEqual(styles[0], "Title")
        self.assertIn("Heading1", styles)
        para = next(b for b in d["blocks"] if b.get("text", "").startswith("Sales grew"))
        self.assertTrue(any(run["props"].get("bold") for run in para["runs"]))
        self.assertTrue(any(o.get("type") == "noteRef" for o in para.get("objects", [])))
        table = next(b for b in d["blocks"] if b.get("type") == "table")
        self.assertEqual(table["cells"], [["Region", "Q3"], ["North", "140"]])
        img = next(o for b in d["blocks"] for o in b.get("objects", []) if o.get("type") == "image")
        self.assertAlmostEqual(img["w"], (595.28 - 144) / 2, delta=1)  # half the A4 text width
        footer = next(p for p in d["parts"] if p["kind"] == "footer")
        self.assertEqual([f["code"] for f in footer["fields"]], ["PAGE", "NUMPAGES"])
        text = wc("read", out).stdout
        for want in ("1 title Field Notes", "Summary ... 1", "**12%**", "[footnote 1: Unaudited.]", "• first",
                     "  • second", "1. one", "2. two", "[Caption] Table 1: Sales",
                     "table 2x2", "[picture", "Figure 1: A face", "Next"):
            self.assertIn(want, text)

    def test_every_mistake_is_reported_before_running(self):
        out = self.tmp / "x.docx"
        plan = ("titel Report\np Hello size=big\nh1 Intro colour=red\nrow a | b | c\nrow d | e\nmargins 1\n"
                "paper A7\nstyle Heding 1 color=#ff0000\nDear Ann,\nstep text.insert txt=hi\n"
                "step file.saveAs path=/tmp/a.docx\nreplace Foo with=Bar\nimage missing.png")
        r = wc("make", out, plan, cwd=self.tmp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED: 12 problem(s)", r.stdout)
        for text in ('did you mean "title"', "size must be a number", 'did you mean "color"',
                     "this row has 2 cell(s) but the table's first row has 3", "margins needs a unit",
                     'paper "A7"?', 'did you mean "Heading 1"', "p Dear Ann,", 'did you mean "text"',
                     'leave out "file.saveAs"', '"Foo" not in any line above', "no such file", "nothing was saved"):
            self.assertIn(text, r.stdout)
        self.assertFalse(out.exists())

    def test_text_with_an_equals_sign_needs_quotes(self):
        r = wc("check", "p Einstein wrote E=mc2 in 1905.")
        self.assertIn('put the whole text in quotes', r.stdout)
        out, _ = self.make("q.docx", 'p "Einstein wrote E=mc2 in 1905." align=center')
        self.assertIn("p Einstein wrote E=mc2 in 1905.  (center)", wc("read", out).stdout)

    def test_edit_fills_tracks_comments_and_never_touches_in(self):
        tpl, _ = self.make("tpl.docx", "header {{company}} offer\np Dear {{name}},\np Reply by Friday.\n"
                                       "p Kind regards")
        before = tpl.read_bytes()
        out = self.tmp / "ann.docx"
        plan = ("fill name=Ann Lee company=Northwind\nauthor Claude\ntrack on\nreplace Friday with=Monday\n"
                "comment Check the day on=Monday\np Thanks. after=Reply by")
        r = wc("edit", tpl, out, plan)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("tracking changes, 1 comment(s)", r.stdout)
        self.assertEqual(tpl.read_bytes(), before)
        text = wc("read", out).stdout
        for want in ("header: 'Northwind offer'", "Dear Ann Lee,", "[+Monday]", "[-Friday]", "[+Thanks.]",
                     "comment 1: Check the day"):
            self.assertIn(want, text)
        lines = text.splitlines()
        self.assertLess(next(i for i, ln in enumerate(lines) if "Thanks" in ln),
                        next(i for i, ln in enumerate(lines) if "Kind regards" in ln))
        r = wc("edit", tpl, self.tmp / "x.docx", "fill nobody=x other=y")
        self.assertIn('line 1: "{{nobody}}", "{{other}}" not in the document (its placeholders: {{company}} {{name}})',
                      r.stdout)
        self.assertFalse((self.tmp / "x.docx").exists())

    def test_merge_makes_one_copy_per_row(self):
        tpl, _ = self.make("m.docx", "header For {{name}}\np Dear {{name}}, you owe {{total}}.")
        (self.tmp / "data.csv").write_text("name,total\nAnn,5\nBob,7\n")
        out = self.tmp / "letters.docx"
        r = wc("edit", tpl, out, "merge data.csv", cwd=self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("2 copies", r.stdout)
        d = inspect(out)
        texts = [b["text"].rstrip("\f") for b in d["blocks"]]
        self.assertEqual(texts, ["Dear Ann, you owe 5.", "Dear Bob, you owe 7."])
        self.assertEqual(sorted(p["text"] for p in d["parts"] if p["kind"] == "header"), ["For Ann", "For Bob"])
        (self.tmp / "bad.csv").write_text("name,amount\nAnn,5\n")
        r = wc("check", "p Dear {{name}}, {{total}}\nmerge bad.csv", cwd=self.tmp)
        self.assertIn('has no column "total"', r.stdout)

    def test_screenplay_words_indent_like_a_script(self):
        out, _ = self.make("s.docx", "scene INT. KITCHEN - NIGHT\naction Rain.\ncharacter Maya\nparen quietly\n"
                                     "dialogue You said nine.\ntransition CUT TO:")
        d = inspect(out)
        self.assertEqual([b["style"] for b in d["blocks"]],
                         ["SceneHeading", "Action", "Character", "Parenthetical", "Dialogue", "Transition"])
        self.assertEqual(d["blocks"][3]["text"], "(quietly)")
        self.assertEqual(d["sections"][0]["props"]["marginLeft"], 108)
        # Character sits 2.2in in: its picture has ink well right of the margin, the action line at the margin
        png = self.tmp / "s.png"
        self.assertEqual(wc("page", out, png).returncode, 0)
        w, h, px = lite.decode_png(png.read_bytes())

        def first_ink(y0, y1):
            xs = [x for y in range(y0, y1) for x in range(w) if sum(px[y * w + x]) < 300]
            return min(xs) if xs else None
        rows = [y for y in range(h) if any(sum(px[y * w + x]) < 300 for x in range(w))]
        bands, start = [], rows[0]
        for a, b in zip(rows, rows[1:]):
            if b - a > 3:
                bands.append((start, a + 1))
                start = b
        bands.append((start, rows[-1] + 1))
        scene, action, character = (first_ink(*bands[i]) for i in range(3))
        self.assertLess(abs(scene - action), 5)
        self.assertGreater(character - action, 2.0 * 72 * 1.5)  # page drawn at 1.5 px per point

    def test_every_output_ending_saves_that_format(self):
        plan = "title Hello\np World **bold**."
        for ext, magic in ((".docx", b"PK"), (".odt", b"PK"), (".pdf", b"%PDF"), (".rtf", b"{\\rtf"),
                           (".png", b"\x89PNG"), (".dotx", b"PK")):
            out, r = self.make("o" + ext, plan)
            self.assertTrue(out.read_bytes().startswith(magic), ext)
        out, _ = self.make("o.md", plan)
        self.assertEqual(out.read_text().split(), ["#", "Hello", "World", "**bold**."])
        out, _ = self.make("o.txt", plan)
        self.assertEqual(out.read_text().split(), ["Hello", "World", "bold."])
        self.assertIn("can't write .doc", wc("make", self.tmp / "o.doc", plan).stdout)
        self.assertIn("can't save .mov", wc("make", self.tmp / "o.mov", plan).stdout)

    def test_convert_markdown_and_refuse_pdf_input(self):
        md = self.tmp / "n.md"
        md.write_text("# Notes\n\n- one\n- two\n\n| A | B |\n|---|---|\n| 1 | 2 |\n")
        out = self.tmp / "n.docx"
        r = wc("convert", md, out)
        self.assertEqual(r.returncode, 0, r.stdout)
        text = wc("read", out).stdout
        for want in ("h1 Notes", "• one", "table 2x2"):
            self.assertIn(want, text)
        pdf = self.tmp / "n.pdf"
        self.assertEqual(wc("convert", out, pdf).returncode, 0)
        self.assertIn("can't open it", wc("read", pdf).stdout)

    def test_an_existing_out_needs_replace_and_inputs_are_never_overwritten(self):
        out, _ = self.make("o.docx", "p one")
        r = wc("make", out, "p two")
        self.assertIn("already exists: pick a new name (or add --replace", r.stdout)
        self.assertEqual(wc("make", out, "p two", "--replace").returncode, 0)
        self.assertIn("p two", wc("read", out).stdout)
        self.assertIn("never overwritten", wc("edit", out, out, "p three", "--replace").stdout)
        self.assertIn("never overwritten", wc("make", self.fig, "image figure.png", "--replace",
                                              cwd=self.tmp).stdout)

    def test_a_cover_fits_on_letter_paper_and_equations_read_back(self):
        # WordCraft's own cover spills onto a second Letter page; the tool trims its spacing
        out, r = self.make("c.docx", "cover title=Annual Review subtitle=2026 author=Ann\np Body\n"
                                     "equation \\frac{a}{b} = c^2")
        self.assertIn("(2 page(s),", r.stdout)
        self.assertIn("Letter portrait", r.stdout)
        text = wc("read", out).stdout
        for want in ("title Annual Review", "**Ann**", "[page break]", "p Body", "[equation a/b=c^2]"):
            self.assertIn(want, text)

    def test_a_step_missing_a_needed_parameter_and_two_footers_are_refused(self):
        r = wc("check", "footer Acme\npagenumbers total=true\np hi\nstep edit.replaceAll text=hi with_=yo")
        self.assertIn("FAILED: 2 problem(s)", r.stdout)
        self.assertIn("line 2: footer (line 1) already fills the footer", r.stdout)
        self.assertIn("line 4: edit.replaceAll needs with=...", r.stdout)
        self.assertIn("ok: 3 line(s)", wc("check", "footer Acme · Page {page} of {pages}\np hi\n"
                                                  "step styles.modify style=Normal chr={\"bold\":true}").stdout)

    def test_header_and_footer_text_can_be_filled_replaced_and_merged(self):
        # headers and footers are built before the body, so their words count wherever the line sits
        r = wc("check", "header {{company}} confidential\np Hello\nfill company=Acme")
        self.assertIn("ok: 3 line(s)", r.stdout)
        out, _ = self.make("h.docx", "header {{company}} confidential\np Hello\nfill company=Northwind\n"
                                     "replace Acme with=Contoso\nfooter Acme Ltd · Page {page}")
        text = wc("read", out).stdout
        self.assertIn("header: 'Northwind confidential'", text)
        self.assertIn("footer: 'Contoso Ltd · Page {page}'", text)
        self.assertNotIn("placeholders:", text)
        # format and comment search the body only: a header's words don't count for them
        r = wc("check", "header Acme\np Hello\nformat Acme bold=true")
        self.assertIn('line 3: "Acme" not in any line above', r.stdout)
        (self.tmp / "d.csv").write_text("company\nAcme\nGlobex\n")
        out, r = self.make("m.docx", "header {{company}} confidential\np Hello\nmerge d.csv")
        self.assertIn("2 copies", r.stdout)
        self.assertEqual(sorted(p["text"] for p in inspect(out)["parts"] if p["kind"] == "header"),
                         ["Acme confidential", "Globex confidential"])

    def test_list_settings_apply_to_every_item_and_only_to_it(self):
        out, _ = self.make("l.docx", "bullet One space-before=40 space-after=9 indent=1.5in first-line=0 tab=right\n"
                                     "bullet Two space-before=40 space-after=9 indent=1.5in first-line=0 tab=right\n"
                                     "bullet Three\nnumber A space-before=30 align=center\nnumber B")
        props = {b["text"]: b.get("props", {}) for b in inspect(out)["blocks"]}
        for item in ("One", "Two"):
            p = props[item]
            self.assertEqual((p.get("spaceBefore"), p.get("spaceAfter"), p.get("indentLeft"), p.get("indentFirst")),
                             (40, 9, 108, 0), item)
            self.assertEqual([t["align"] for t in p.get("tabs", [])], ["right"], item)
        self.assertEqual((props["A"].get("spaceBefore"), props["A"].get("align")), (30, "center"))
        for item in ("Three", "B"):  # nothing carried over from the item above
            self.assertEqual(sorted(props[item]), ["numbering", "style"], item)
        self.assertIn("2. B", wc("read", out).stdout)

    def test_after_words_are_checked_before_running(self):
        out = self.tmp / "a.docx"
        r = wc("make", out, "p Intro\np Later after=Nowhere")
        self.assertEqual(r.returncode, 1)
        self.assertIn('line 2: after="Nowhere": no line above writes those words', r.stdout)
        self.assertIn("nothing was saved", r.stdout)
        self.assertFalse(out.exists())
        self.assertIn("ok: 3 line(s)", wc("check", "p Intro\np Later after=Intro\np Gap after=12").stdout)
        tpl, _ = self.make("t.docx", "p Dear Ann,\np Kind regards")
        r = wc("check", "p Thanks. after=Dear Ann\nbullet x after=Nobody", tpl)
        self.assertIn('line 2: after="Nobody" is not in the document', r.stdout)
        self.assertNotIn("line 1", r.stdout)

    def test_raw_steps_that_write_or_move_files_are_refused(self):
        tpl, _ = self.make("in.docx", "p hello")
        out = self.tmp / "out.docx"
        # file.rename renames the open document's file on disk: it moved IN to renamed.docx
        r = wc("edit", tpl, out, "step file.rename name=renamed")
        self.assertIn('line 1: leave out "file.rename": it renames the document\'s file on disk', r.stdout)
        self.assertTrue(tpl.exists())
        self.assertFalse((self.tmp / "renamed.docx").exists())
        self.assertFalse(out.exists())
        # a step that reads a file still works, and that file is guarded like any input
        out, _ = self.make("p.docx", "p Hi\nstep insert.picture path=figure.png width=72")
        self.assertIn("[picture 72x54pt]", wc("read", out).stdout)
        before = self.fig.read_bytes()
        r = wc("make", self.fig, "p Hi\nstep insert.picture path=figure.png", "--replace", cwd=self.tmp)
        self.assertIn("is one of the input files: pick a new name, inputs are never overwritten", r.stdout)
        self.assertEqual(self.fig.read_bytes(), before)
        # the live `do` checks the same way
        sys.path.insert(0, str(WC.parent))
        import wc as tool
        doc = tool.Doc()
        try:
            chk = lite.Problems()
            doc.check_step(lite.parse_step("do", "file.rename name=x", chk), chk, [], None, "use save")
            doc.check_step(lite.parse_step("do", "styles.modify style=Normal chr={\"bold\":true}", chk), chk, [],
                           None, "use save")
            self.assertEqual(chk.items, ['do: leave out "file.rename": it renames the document\'s file on disk; '
                                         "only OUT is saved, and no other file is changed"])
        finally:
            doc.mcp.close()

    def test_a_macro_cannot_carry_a_refused_step(self):
        # tools.macros runs the steps it was given: each one is checked like a step line of its own
        tpl, _ = self.make("in.docx", "p hello")
        before = tpl.read_bytes()
        evil, out = self.tmp / "evil.pdf", self.tmp / "o.docx"
        js = lambda v: json.dumps(v, separators=(",", ":"))  # noqa: E731  (spaces would end the value)
        saves = js({"name": "m", "steps": [{"command": "file.exportPdf", "params": {"path": str(evil)}},
                                                   {"command": "file.saveAs", "params": {"path": str(tpl)}}]})
        r = wc("edit", tpl, out, f"p Added text\nstep tools.macros define={saves}\nstep tools.macros run=m")
        self.assertEqual(r.returncode, 1)
        self.assertIn('line 2: in the macro "m": leave out "file.exportPdf": OUT\'s ending decides', r.stdout)
        self.assertIn('line 2: in the macro "m": leave out "file.saveAs"', r.stdout)
        self.assertIn("nothing was saved", r.stdout)
        self.assertEqual(tpl.read_bytes(), before)
        self.assertFalse(evil.exists() or out.exists())
        # a macro inside a macro, a rename, a malformed definition, and running a macro no line defines
        inner = js({"name": "n", "steps": [{"command": "tools.macros", "params": {"define": {
            "name": "deep", "steps": [{"command": "file.rename", "params": {"name": "x"}}]}}}]})
        r = wc("check", f"p Hi\nstep tools.macros define={inner}\nstep tools.macros run=stored\n"
                        'step tools.macros define={"name":"b","steps":"file.save"}')
        self.assertIn('line 2: in the macro "n": in the macro "deep": leave out "file.rename"', r.stdout)
        self.assertIn('line 3: tools.macros run="stored": no step line above defines that macro, so its steps '
                      "can't be checked; define it first", r.stdout)
        self.assertIn('line 4: tools.macros define needs {"name": NAME, "steps": [{"command": ID, "params": '
                      "{...}}, ...]}", r.stdout)
        # run= and delete= take a macro's name as text: WordCraft ignores any other JSON value and runs nothing
        # (it only lists the macros), so each form is a plain problem, never a traceback
        r = wc("check", 'p Hi\nstep tools.macros run={"a":1}\nstep tools.macros run=["m"]\nstep tools.macros run=5\n'
                        'step tools.macros run=true\nstep tools.macros {"run": {"name": "m"}}\n'
                        'step tools.macros delete={"a":1}')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        for line, k, shown in ((2, "run", '{"a":1}'), (3, "run", '["m"]'), (4, "run", "5"), (5, "run", "true"),
                               (6, "run", '{"name":"m"}'), (7, "delete", '{"a":1}')):
            self.assertIn(f"line {line}: tools.macros {k}={shown} takes a macro's name as text: write it as "
                          f'{k}=NAME, or {k}="5" in quotes for a name that is a number', r.stdout)
        # a name that is a number, written in quotes, is text and runs
        five = js({"name": "5", "steps": [{"command": "styles.modify", "params": {"style": "Normal",
                                                                                   "chr": {"bold": True}}}]})
        r = wc("check", f'p Hi\nstep tools.macros define={five}\nstep tools.macros run="5"')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # a macro of allowed steps still runs
        ok = js({"name": "b", "steps": [{"command": "styles.modify",
                                                 "params": {"style": "Normal", "chr": {"bold": True}}}]})
        out, _ = self.make("ok.docx", f"p Hi\nstep tools.macros define={ok}\nstep tools.macros run=b")
        self.assertTrue(out.exists())
        # the live `do` checks the macro the app holds when no line above defined it
        sys.path.insert(0, str(WC.parent))
        import wc as tool
        doc = tool.Doc()
        try:
            doc.x("tools.macros", define={"name": "held", "steps": [{"command": "file.save", "params": {}}]})
            chk = lite.Problems()
            doc.check_step(lite.parse_step("do", f"tools.macros define={saves}", chk), chk, [], None, "use save")
            doc.check_step(lite.parse_step("do", "tools.macros run=held", chk), chk, [], None, "use save")
            self.assertEqual(len(chk.items), 3, chk.items)
            self.assertTrue(chk.items[2].startswith('do: in the macro "held": leave out "file.save"'), chk.items)
        finally:
            doc.mcp.close()

    def test_lookups(self):
        self.assertIn("Grid Table 4", wc("styles").stdout)
        self.assertIn("Liberation Serif", wc("fonts", "liberation").stdout)
        self.assertIn("edit.replaceAll", wc("commands", "replace").stdout)
        self.assertIn('"with"', wc("params", "edit.replaceAll").stdout)
        r = wc("page", self.make("p.docx", "title Hi")[0], self.tmp / "p.png")
        self.assertIn("page 1: brightness", r.stdout)


@unittest.skipUnless(have_app() and os.environ.get("WC_LIVE"), "set WC_LIVE=1 to open WordCraft")
class Live(unittest.TestCase):
    def test_start_show_save_quit(self):
        tmp = Path(tempfile.mkdtemp(prefix="wc-live-"))
        env = {"WORDCRAFT_LITE_STATE": str(tmp / "state")}  # never the user's own app
        try:
            r = wc("start", "--port", "7974", env=env)
            self.assertEqual(r.returncode, 0, r.stdout)
            r = wc("show", "title Live\np Typed into the **open** app.", env=env)
            self.assertIn("2 line(s) applied", r.stdout)
            self.assertIn("Typed into the open app.", wc("do", "document.text", env=env).stdout)
            r = wc("save", tmp / "live.docx", env=env)
            self.assertIn("saved", r.stdout)
            self.assertIn("p Typed into the **open** app.", wc("read", tmp / "live.docx").stdout)
        finally:
            wc("quit", env=env)
            shutil.rmtree(tmp, True)


if __name__ == "__main__":
    unittest.main()
