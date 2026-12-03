"""Tests for pdfcraft-lite's pf.py, against the real PdfCraft Flatpak.

    python3 -m unittest tests.test_pf                    headless tests (no window)
    PF_LIVE=1 python3 -m unittest tests.test_pf          also the live-app test (opens a window)

Skipped entirely when the Flatpak ai.storyteller.pdfcraft isn't installed. The PDFs are made
here, in a temp folder, from plain text (report.txt: three pages, a name, an email, a phone
number and a card number on them); figure.png is copied there first, so tests/fixtures is
never handed to the app.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PF = ROOT / "pdfcraft-lite" / "scripts" / "pf.py"
FIGURE = ROOT / "tests" / "fixtures" / "figure.png"
sys.path.insert(0, str(ROOT / "shared"))
import lite  # noqa: E402

REPORT = ("Quarterly Report\n\nThis is page one. Contact Ann Example at ann@example.com or 555-123-4567.\f"
          "Page two: the budget is 12,000 dollars.\fPage three: the end. Card 4111 1111 1111 1111.")


def have_app() -> bool:
    return shutil.which("flatpak") is not None and subprocess.run(
        ["flatpak", "info", "ai.storyteller.pdfcraft"], capture_output=True).returncode == 0


def pf(*args, env=None, cwd=None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(PF), *map(str, args)], capture_output=True, text=True,
                          timeout=600, env={**os.environ, **(env or {})}, cwd=cwd)


def pages_text(path: Path, password=None) -> list[str]:
    out = pf("text", path, *(["--password", password] if password else [])).stdout
    return [p.split("\n", 1)[1].strip() if "\n" in p else "" for p in out.split("--- page ")[1:]]


@unittest.skipUnless(have_app(), "PdfCraft Flatpak not installed")
class Headless(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp(prefix="pf-test-"))
        (cls.dir / "report.txt").write_text(REPORT)
        (cls.dir / "appendix.txt").write_text("Appendix A\fAppendix B")
        shutil.copy(FIGURE, cls.dir / "figure.png")  # never hand tests/fixtures to the app
        for out, plan in (("report.pdf", "open report.txt\ntitle Quarterly Report"),
                          ("appendix.pdf", "open appendix.txt"),
                          ("form.pdf", "blank\ntext Name: page=1 at=72,100\n"
                                       "field name type=text page=1 rect=120,95,400,115\n"
                                       "field agree type=checkbox page=1 rect=120,125,135,140\n"
                                       "field country type=combo page=1 rect=120,155,250,175 options=US|UK|DE\n"
                                       "field sig type=signature page=1 rect=300,300,500,350")):
            r = pf("make", cls.dir / out, plan, cwd=cls.dir)
            assert r.returncode == 0, r.stdout
        cls.report, cls.appendix, cls.form = cls.dir / "report.pdf", cls.dir / "appendix.pdf", cls.dir / "form.pdf"

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, True)

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pf-t-", dir=self.dir))

    def test_help_lists_every_command(self):
        out = pf().stdout
        for cmd in ("make", "edit", "check", "info", "text", "look", "sheet", "names", "newid", "commands", "params",
                    "start", "show", "do", "save", "quit"):
            self.assertIn(f"  {cmd}", out)

    def test_merge_reorder_and_number_pages(self):
        out = self.tmp / "m.pdf"
        r = pf("make", out, f"open {self.report}\nadd {self.appendix}\ndelete 2\nkeep 4,1-3\nnumbers")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("(4 page(s)", r.stdout)
        text = pages_text(out)
        self.assertEqual([t.splitlines()[0] for t in text], ["Appendix B", "Quarterly Report", "Page three: the end. "
                                                             "Card 4111 1111 1111 1111.", "Appendix A"])
        self.assertTrue(text[0].endswith("Page 1 of 4") and text[3].endswith("Page 4 of 4"), text)

    def test_redact_really_removes_the_words(self):
        out = self.tmp / "r.pdf"
        r = pf("edit", self.report, out, "redact pattern=email\nredact Ann Example\nredact pattern=credit-card")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("redaction audit clean", r.stdout)
        text = "\n".join(pages_text(out))
        for gone in ("ann@example.com", "Ann Example", "4111"):
            self.assertNotIn(gone, text)
        self.assertIn("555-123-4567", text)  # not asked for, still there

    def test_every_mistake_is_reported_before_running(self):
        out = self.tmp / "x.pdf"
        plan = ("open report.pdf\nadd apendix.pdf\ndelete 7\nrotate 45\nwatermrk DRAFT\nhighlight Quartely Report\n"
                "redact pattern=emails\nfill Name = Ann\ntext Hello page=2 at=700,100\nstamp aproved\n"
                "step doc_save path=/tmp/a.pdf\nstep page_rotate degree=90\nexport pdf")
        r = pf("make", out, plan, cwd=self.dir)
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED: 13 problem(s)", r.stdout)
        for text in ("line 2: file: no such file", "page 7 is past the end (the document has 3 page(s) here)",
                     'rotate "45"?', 'did you mean "watermark"', 'did you mean "Quarterly Report"',
                     'did you mean "email"', 'there is no form field "Name"', "at=700,100 is off the page",
                     'did you mean "approved"', 'leave out "doc_save"', 'did you mean "degrees"',
                     "page_rotate needs degrees=", '"export" is not a plan word', "nothing was saved"):
            self.assertIn(text, r.stdout)
        self.assertFalse(out.exists())

    def test_forms_are_filled_and_checked(self):
        out = self.tmp / "f.pdf"
        r = pf("edit", self.form, out, "fill name = Ann Example\nfill agree = yes\nfill country = UK")
        self.assertEqual(r.returncode, 0, r.stdout)
        info = pf("info", out).stdout
        for line in ('name (text, page 1) = "Ann Example"', "agree (checkbox, page 1) = true",
                     'country (combo: US|UK|DE, page 1) = "UK"', "empty signature field: sig"):
            self.assertIn(line, info)
        r = pf("edit", self.form, self.tmp / "g.pdf", "fill agree = maybe\nfill country = FR\nfill nam = Ann")
        self.assertIn("FAILED: 3 problem(s)", r.stdout)
        for text in ('"agree" is a check box: write fill agree = yes (or no), not "maybe"', 'choices: US, UK, DE',
                     'no form field "nam"; did you mean "name"?'):
            self.assertIn(text, r.stdout)

    def test_password_then_unlock(self):
        locked, opened = self.tmp / "l.pdf", self.tmp / "o.pdf"
        r = pf("edit", self.report, locked, "password open1234 owner=boss5678 printing=none")
        self.assertIn("password-protected", r.stdout)
        self.assertIn("is password-protected: add --password PW", pf("info", locked).stdout)
        self.assertIn("printing none", pf("info", locked, "--password", "open1234").stdout)
        self.assertIn("add --password PW", pf("edit", locked, opened, "unlock").stdout)
        r = pf("edit", locked, opened, "unlock", "--password", "boss5678")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("no password", pf("info", opened).stdout)
        self.assertTrue(pages_text(opened)[0].startswith("Quarterly Report"))

    def test_pages_as_pictures_and_a_red_watermark(self):
        r = pf("edit", self.report, self.tmp / "p.png", "watermark DRAFT color=red opacity=1\ndpi 36")
        self.assertEqual(r.returncode, 0, r.stdout)
        names = sorted(p.name for p in self.tmp.glob("p-*.png"))
        self.assertEqual(names, ["p-1.png", "p-2.png", "p-3.png"])
        w, h, px = lite.decode_png((self.tmp / "p-2.png").read_bytes())
        self.assertEqual((w, h), (306, 396))  # 612x792 points at 36 dpi
        red = sum(1 for c in px if c[0] > 180 and c[1] < 120 and c[2] < 120)
        self.assertGreater(red / len(px), 0.02)
        r = pf("edit", self.report, self.tmp / "one.png", "keep 2\ndpi 72")
        self.assertIn("one.png", r.stdout)
        self.assertEqual(lite.decode_png((self.tmp / "one.png").read_bytes())[:2], (612, 792))

    def test_split_and_text_export(self):
        r = pf("edit", self.report, self.tmp / "part.pdf", "split every=2")
        self.assertIn("part-1.pdf (2 page(s)", r.stdout)
        self.assertIn("part-2.pdf (1 page(s)", r.stdout)
        r = pf("edit", self.report, self.tmp / "r.md", "keep 2")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("12,000 dollars", (self.tmp / "r.md").read_text())

    def test_split_parts_keep_the_password(self):
        r = pf("edit", self.report, self.tmp / "sp.pdf", "password samplekey\nsplit every=2")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("sp-1.pdf (2 page(s), ", r.stdout)
        self.assertEqual(r.stdout.count("password-protected"), 2, r.stdout)
        for part in ("sp-1.pdf", "sp-2.pdf"):
            self.assertIn("is password-protected: add --password PW", pf("text", self.tmp / part).stdout)
        self.assertTrue(pages_text(self.tmp / "sp-1.pdf", "samplekey")[0].startswith("Quarterly Report"))
        locked = self.tmp / "locked.pdf"
        self.assertEqual(pf("edit", self.report, locked, "password samplekey").returncode, 0)
        r = pf("edit", locked, self.tmp / "lp.pdf", "split every=1", "--password", "samplekey")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("split can't keep the file's password on the parts", r.stdout)
        self.assertEqual(list(self.tmp.glob("lp*")), [])

    def test_redact_page_takes_only_that_page(self):
        two = self.tmp / "two.pdf"
        (self.tmp / "two.txt").write_text("Repeated word on page one.\fRepeated word on page two.")
        self.assertEqual(pf("make", two, f"open {self.tmp / 'two.txt'}").returncode, 0)
        out = self.tmp / "r.pdf"
        r = pf("edit", two, out, "redact Repeated page=1")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("redaction audit clean", r.stdout)
        self.assertEqual(pages_text(out), ["word on page one.", "Repeated word on page two."])
        r = pf("edit", two, self.tmp / "w.pdf", "redact page=2")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(pages_text(self.tmp / "w.pdf"), ["Repeated word on page one.", "(no text on this page)"])
        r = pf("check", f"open {two}\nredact Repeated page=1 pages=1-2\nredact pattern=email page=3")
        self.assertIn("give page= or pages=, not both", r.stdout)
        self.assertIn("page: page 3 is past the end", r.stdout)

    def test_every_part_is_checked_before_the_first_is_saved(self):
        (self.tmp / "part-2.pdf").write_text("mine")
        r = pf("edit", self.report, self.tmp / "part.pdf", "split every=1")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("part-2.pdf already exists: pick a new name (or add --replace", r.stdout)
        self.assertFalse((self.tmp / "part-1.pdf").exists())
        (self.tmp / "pg-3.png").write_text("mine")
        r = pf("edit", self.report, self.tmp / "pg.png", "dpi 18")
        self.assertIn("pg-3.png already exists", r.stdout)
        self.assertEqual(sorted(p.name for p in self.tmp.glob("pg*")), ["pg-3.png"])
        self.assertEqual((self.tmp / "pg-3.png").read_text(), "mine")

    def test_split_parts_and_pictures_never_overwrite_inputs(self):
        doc1, logo = self.tmp / "doc-1.pdf", self.tmp / "logo.png"
        shutil.copy(self.report, doc1)
        shutil.copy(FIGURE, logo)
        shutil.copy(FIGURE, self.tmp / "p-2.png")
        before = {p: p.read_bytes() for p in (doc1, logo, self.tmp / "p-2.png")}
        for args in (("edit", doc1, self.tmp / "doc.pdf", "split every=1"),
                     ("make", logo, f"open {self.report}\nkeep 1\nwatermark image={logo}"),
                     ("make", logo, f"open {self.report}\nkeep 1\nbackground image={logo}"),
                     ("make", logo, f"open {self.report}\nkeep 1\nstamp image={logo} page=1"),
                     ("make", logo, f"open {self.report}\nkeep 1\nsign image={logo} page=1"),
                     ("make", self.tmp / "p.png", f"open {self.report}\nimage {self.tmp / 'p-2.png'} page=1")):
            r = pf(*args, "--replace")
            self.assertEqual(r.returncode, 1, (args, r.stdout))
            self.assertIn("inputs are never overwritten", r.stdout)
        self.assertEqual({p: p.read_bytes() for p in before}, before)
        self.assertFalse((self.tmp / "doc-2.pdf").exists() or (self.tmp / "p-1.png").exists())

    def test_pictures_become_pages_fitted_to_a4(self):
        out = self.tmp / "photos.pdf"
        r = pf("make", out, "open figure.png fit=a4\nadd figure.png", cwd=self.dir)
        self.assertEqual(r.returncode, 0, r.stdout)
        info = pf("info", out).stdout
        self.assertIn("2 page(s), 793.72x595.29 points", info)  # 400x300 picture, fitted to A4 landscape
        self.assertIn("2: 400x300", info)

    def test_ocr_makes_a_scan_searchable(self):
        scan_png, scan = self.tmp / "scan.png", self.tmp / "scan.pdf"
        self.assertEqual(pf("edit", self.report, scan_png, "keep 1\ndpi 150").returncode, 0)
        self.assertEqual(pf("make", scan, f"open {scan_png} fit=letter").returncode, 0)
        self.assertEqual(pages_text(scan), ["(no text on this page)"])
        r = pf("edit", scan, self.tmp / "s.pdf", "redact Ann Example")
        self.assertIn("pictures with no text (scans)", r.stdout)
        out = self.tmp / "ocr.pdf"
        r = pf("edit", scan, out, "ocr")
        self.assertIn("OCR read", r.stdout)
        self.assertIn("Quarterly Report", pages_text(out)[0])

    def test_typed_and_digital_signatures(self):
        r = pf("edit", self.report, self.tmp / "s.pdf", "sign Ann Example page=3 where=bottom-right")
        self.assertEqual(r.returncode, 0, r.stdout)
        out = pf("look", self.tmp / "s.pdf", "3").stdout
        ink = out.split("ink by area: ")[1].split("   ")[0].split(" / ")
        self.assertNotEqual(ink[2].split()[-1], "0%")  # the bottom-right of page 3 has ink now
        idf = self.tmp / "id.p12"
        self.assertIn("self-signed digital ID", pf("newid", "Ann Example", idf, "pw123456").stdout)
        r = pf("edit", self.form, self.tmp / "d.pdf", f"fill name = Ann\ndigital id={idf} password=pw123456 field=sig")
        self.assertIn("digitally signed by Ann Example", r.stdout)
        self.assertIn("signature: Ann Example, field sig", pf("info", self.tmp / "d.pdf").stdout)

    def test_step_lines_are_checked_and_run(self):
        out = self.tmp / "st.pdf"
        r = pf("edit", self.report, out, "step page_rotate degrees=90 pages=1-2\nstep doc_set_info key=Subject value=Tests here")
        self.assertEqual(r.returncode, 0, r.stdout)
        info = pf("info", out).stdout
        self.assertIn("1: 792x612 turned 90; 2: 792x612 turned 90", info)
        self.assertIn("subject: Tests here", info)

    def test_an_existing_out_needs_replace_and_inputs_are_never_overwritten(self):
        out = self.tmp / "o.pdf"
        self.assertEqual(pf("edit", self.report, out, "numbers").returncode, 0)
        r = pf("edit", self.report, out, "watermark X")
        self.assertIn("already exists: pick a new name (or add --replace", r.stdout)
        self.assertEqual(pf("edit", self.report, out, "watermark X", "--replace").returncode, 0)
        before = self.report.read_bytes()
        self.assertIn("never overwritten", pf("edit", self.report, self.report, "numbers", "--replace").stdout)
        self.assertIn("never overwritten", pf("make", self.appendix, f"open {self.report}\nadd {self.appendix}",
                                              "--replace").stdout)
        self.assertEqual(self.report.read_bytes(), before)
        self.assertIn("can't save .bmp", pf("edit", self.report, self.tmp / "x.bmp", "numbers").stdout)

    def test_lookups(self):
        self.assertIn("approved", pf("names").stdout)
        self.assertIn("degrees: integer (needed)", pf("params", "page_rotate").stdout)
        self.assertIn("doc_watermark", pf("commands", "watermark").stdout)
        self.assertIn("report.pdf: 3 page(s), 612x792 points (Letter)", pf("info", self.report).stdout)
        self.assertIn("ok: 2 line(s), nothing wrong found; the result will have 4 page(s)",
                      pf("check", f"open {self.report}\nadd {self.report} pages=1").stdout)

    def test_redaction_audit_searches_bookmarks_comments_attachments_and_patterns(self):
        src, note = self.tmp / "src.pdf", self.tmp / "Ann Example.txt"
        note.write_text("notes")
        plan = (f"open {self.report}\nbookmark Ann Example notes page=2\n"
                "note Ask Ann Example or ann@example.com page=1 where=top-right")
        self.assertEqual(pf("make", src, plan).returncode, 0)
        out = self.tmp / "r.pdf"
        r = pf("edit", src, out, "redact Ann Example\nredact pattern=email")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("redaction audit clean", r.stdout)
        self.assertIn("line 1: took Ann Example out of 1 bookmark title, 1 comment (now [redacted])", r.stdout)
        info = pf("info", out).stdout
        self.assertIn("bookmarks: [redacted] notes (p2)", info)
        self.assertIn('p1 Text "Ask [redacted] or [redacted]"', info)
        # what can't be taken out is a WARNING, never "clean": an attachment's name, a pattern added later
        withatt = self.tmp / "att.pdf"
        self.assertEqual(pf("edit", src, withatt, f'step attachment_add path="{note}"').returncode, 0)
        r = pf("edit", withatt, self.tmp / "r2.pdf", "redact Ann Example")
        self.assertNotIn("redaction audit clean", r.stdout)
        self.assertIn('WARNING: redaction audit: still found "Ann Example" in attachment name "Ann Example.txt"', r.stdout)
        r = pf("edit", self.report, self.tmp / "r3.pdf", "redact pattern=email\ntext mail bob@example.org page=2 where=top")
        self.assertNotIn("redaction audit clean", r.stdout)
        self.assertIn("WARNING: redaction audit: still in the text: pattern=email (page(s) 2)", r.stdout)

    def test_numeric_passwords_are_used_as_written_and_never_shown(self):
        out = self.tmp / "n.pdf"
        r = pf("edit", self.report, out, "step doc_protect open_password=1.50")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("password-protected", r.stdout)
        self.assertTrue(pages_text(out, "1.50")[0].startswith("Quarterly Report"))
        self.assertIn("wrong password", pf("text", out, "--password", "1.5").stdout)
        r = pf("check", f"open {self.report}\nstep doc_protect open_password=1.50 printing=never")
        self.assertIn("doc_protect printing: must be one of: none, low, high", r.stdout)
        self.assertNotIn("1.5", r.stdout)
        r = pf("check", f"open {out} password=2.75")
        self.assertIn("the password is wrong", r.stdout)
        self.assertNotIn("2.75", r.stdout)

    def test_passwords_can_stay_off_the_command_line(self):
        locked, pw = self.tmp / "l.pdf", self.tmp / "pw.txt"
        self.assertEqual(pf("edit", self.report, locked, "password open1234").returncode, 0)
        pw.write_text("open1234\n")
        self.assertIn("password-protected (AES", pf("info", locked, "--password-file", pw).stdout)
        r = pf("text", locked, "2", env={"PDFCRAFT_PASSWORD": "open1234"})
        self.assertIn("12,000 dollars", r.stdout)
        r = pf("edit", locked, self.tmp / "o.pdf", "unlock", env={"PDFCRAFT_PASSWORD": "open1234"})
        self.assertEqual(r.returncode, 0, r.stdout)
        r = pf("edit", self.tmp / "o.pdf", self.tmp / "p.pdf", "numbers", env={"PDFCRAFT_PASSWORD": "open1234"})
        self.assertEqual(r.returncode, 0, r.stdout)  # set for the shell, it does no harm to an open file
        pw.write_text("pw123456\n")
        r = pf("newid", "Ann Example", self.tmp / "id.p12", "--password-file", pw)
        self.assertIn("self-signed digital ID", r.stdout)
        self.assertIn("newid needs the ID's password", pf("newid", "Ann Example", self.tmp / "id2.p12").stdout)
        self.assertIn("can't read --password-file", pf("info", locked, "--password-file", self.tmp / "none").stdout)

    def test_a_protect_step_is_read_back_with_its_password(self):
        out = self.tmp / "ps.pdf"
        r = pf("edit", self.report, out, "step doc_protect open_password=abcd1234 permissions_password=boss5678\n"
                                         "split every=2")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(r.stdout.count("password-protected"), 2, r.stdout)
        self.assertIn("is password-protected: add --password PW", pf("text", self.tmp / "ps-2.pdf").stdout)
        self.assertTrue(pages_text(self.tmp / "ps-2.pdf", "boss5678")[0].startswith("Page three"))  # copy=false

    def test_lines_that_would_do_nothing_are_refused(self):
        r = pf("check", f"open {self.report}\ncompress\nsplit every=1")
        self.assertIn("line 2: compress and split can't go together", r.stdout)
        for out, plan, msg in (("c.txt", "compress", "line 1: compress makes a smaller PDF: OUT ends in .txt"),
                               ("c.png", "compress\ndpi 18", "line 1: compress makes a smaller PDF: OUT ends in .png"),
                               ("c.pdf", "dpi 100", "line 1: dpi sets the size of .png/.jpg/.tif pages"),
                               ("c.png", "quality 50", "line 1: quality is for .jpg pages")):
            r = pf("edit", self.report, self.tmp / out, plan)
            self.assertEqual(r.returncode, 1, (plan, r.stdout))
            self.assertIn(msg, r.stdout)
        self.assertEqual(list(self.tmp.glob("c*")), [])

    def test_open_pages_may_not_repeat_a_page(self):
        r = pf("check", f"open {self.report} pages=1,1")
        self.assertIn("open pages= lists a page twice", r.stdout)
        self.assertEqual(pf("make", self.tmp / "d.pdf", f"open {self.report} pages=1,1").returncode, 1)
        r = pf("make", self.tmp / "d.pdf", f"open {self.report} pages=1\nduplicate 1")
        self.assertIn("(2 page(s)", r.stdout)

    def test_steps_and_menu_commands_that_write_files_are_refused(self):
        dic = self.tmp / "ocr-dictionary-en.txt"
        r = pf("check", f"open {self.report}\nstep ocr_dictionary path={dic} add=[\"secret\"]\n"
                        f'step command_run id=export.text params={{"doc":2,"path":"{self.tmp / "leak.txt"}"}}\n'
                        f"step ocr_recognize out={self.tmp / 'e.pdf'} output_mode=editable\n"
                        "step page_rotate degrees=90 pages=1")
        self.assertIn("FAILED: 3 problem(s)", r.stdout)
        for text in ('line 2: leave out "ocr_dictionary": it writes the OCR dictionary file at path; only OUT is '
                     'saved, and no other file is changed', 'line 3: leave out "command_run"',
                     'line 4: leave out "ocr_recognize": with out='):
            self.assertIn(text, r.stdout)
        self.assertFalse(dic.exists())
        extra = self.tmp / "extra.pdf"
        shutil.copy(self.appendix, extra)
        r = pf("edit", self.report, extra, f"step page_insert_file path={extra} at=1", "--replace")
        self.assertIn("is one of the input files: pick a new name, inputs are never overwritten", r.stdout)
        self.assertEqual(extra.read_bytes(), self.appendix.read_bytes())
        env = {"PDFCRAFT_LITE_STATE": str(self.tmp / "state")}  # no app is started: refused before asking it
        r = pf("do", "file.save_as", env=env)
        self.assertIn('not running "file.save_as": it writes files', r.stdout)
        self.assertIn("the app is not started", pf("do", "view.next_page", env=env).stdout)
        sys.path.insert(0, str(PF.parent))
        try:
            import pf as tool
        finally:
            sys.path.remove(str(PF.parent))
        self.assertEqual(tool.do_refusal("page.extract", {}, {"tool": "page_extract", "label": "Extract pages"}),
                         "it runs page_extract, which writes files")
        self.assertIsNone(tool.do_refusal("view.zoom.in", {}, {"tool": None, "label": "Zoom in"}))


@unittest.skipUnless(have_app() and os.environ.get("PF_LIVE"), "set PF_LIVE=1 to open PdfCraft")
class Live(unittest.TestCase):
    def test_start_show_save_quit(self):
        tmp = Path(tempfile.mkdtemp(prefix="pf-live-"))
        env = {"PDFCRAFT_LITE_STATE": str(tmp / "state")}  # never the user's own app
        try:
            (tmp / "a.txt").write_text("Live page one\fLive page two")
            self.assertEqual(pf("make", tmp / "a.pdf", f"open {tmp / 'a.txt'}").returncode, 0)
            r = pf("start", tmp / "a.pdf", "--port", "7976", env=env)
            self.assertIn("remote control on port 7976", r.stdout)
            r = pf("show", "numbers\nwatermark DRAFT", env=env)
            self.assertIn("showing the result", r.stdout)
            self.assertIn('"ran": "view.next_page"', pf("do", "view.next_page", env=env).stdout)
            r = pf("save", tmp / "live.pdf", env=env)
            self.assertIn("saved", r.stdout)
            self.assertTrue(pages_text(tmp / "live.pdf")[1].endswith("Page 2 of 2"))
        finally:
            pf("quit", env=env)
            shutil.rmtree(tmp, True)


if __name__ == "__main__":
    unittest.main()
