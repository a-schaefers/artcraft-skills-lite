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
