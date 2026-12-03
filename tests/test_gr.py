"""Tests for gridcraft-lite's gr.py, against the real GridCraft Flatpak.

    python3 -m unittest tests.test_gr                    headless tests (no window)
    GR_LIVE=1 python3 -m unittest tests.test_gr          also the live-app test (opens a window)

Skipped entirely when the Flatpak ai.storyteller.gridcraft isn't installed. Workbooks are built
from plan lines in each test (no fixture files); results are checked by reading the saved files back
(cells as GridCraft shows them, formulas with their values, CSV/JSON contents, PDF pages, chart pixels).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GR = ROOT / "gridcraft-lite" / "scripts" / "gr.py"
sys.path.insert(0, str(ROOT / "shared"))
import lite  # noqa: E402

BUDGET = """sheet Budget
row Item, Category, Amount, Share
row Rent, Housing, 1200
row Food, Living, 450.5
row Transport, Living, 120
row Fun, Extra, 80
cell A6 Total
cell C6 =SUM(C2:C5)
formula D2:D5 =C2/$C$6
header A1:D1
format C2:C6 currency
format D2:D5 percent decimals=1
width A:D auto
freeze A2
chart A1:A5,C1:C5 type=column title=Spending
expect C6 1850.5
expect D2 64.8%
"""


def have_app() -> bool:
    return shutil.which("flatpak") is not None and subprocess.run(
        ["flatpak", "info", "ai.storyteller.gridcraft"], capture_output=True).returncode == 0


def gr(*args, env=None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(GR), *map(str, args)], capture_output=True, text=True,
                          timeout=600, env={**os.environ, **(env or {})})


@unittest.skipUnless(have_app(), "GridCraft Flatpak not installed")
class Headless(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="gr-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_help_lists_every_command(self):
        out = gr().stdout
        for cmd in ("make", "edit", "check", "read", "convert", "picture", "lists", "functions", "commands",
                    "params", "start", "show", "do", "save", "shot", "quit"):
            self.assertIn(f"  {cmd}", out)

    def test_a_budget_computes_and_reads_back(self):
        out = self.tmp / "budget.xlsx"
        r = gr("make", out, BUDGET)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("5 formula(s), 0 error(s); 2 expect line(s) ok", r.stdout)
        self.assertTrue(out.exists())
        r = gr("read", out)
        self.assertIn("frozen at A2", r.stdout)
        self.assertIn('chart 1 ColumnClustered "Spending"', r.stdout)
        self.assertIn("$1,850.50", r.stdout)               # currency as shown
        self.assertIn("64.8%", r.stdout)                   # percent with one decimal
        self.assertIn("D3 =C3/$C$6 -> 0.2434", r.stdout)   # the fill moved the reference down, kept $C$6
        self.assertIn("C6 =SUM(C2:C5) -> 1850.5", r.stdout)
        self.assertIn("errors: none", r.stdout)

    def test_every_mistake_is_reported_before_running(self):
        out = self.tmp / "x.xlsx"
        r = gr("make", out, "sheet Sales\nrow Region, Rep, Sales\nrow East, Ann, 1,200\ncell D2 =SUMM(C2:C3)\n"
                            "formula E2:E3 =IF(C2>1000,\"big\",\"small\"\nformat C2:C3 currancy\n"
                            "highlight C2:C3 > 100 fil=#ffcc00\nchart A1:C3 type=bars3d\nsort A1:C3 by=Z\n"
                            "colour A1 red\nstep home.bold rang=A1\nstep file.saveAs path=/tmp/x.xlsx\n"
                            "pivot A1:C3 rows=Regoin values=Sales")
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED: 11 problem(s) in the plan:", r.stdout)
        for text in ("a number like 1,200 splits at its comma", 'did you mean "SUM"', "1 ( but 0 )",
                     'did you mean "currency"', 'did you mean "fill"', 'did you mean "bar"',
                     "column Z is outside A1:C3", "use style RANGE color=#hex", 'did you mean "range"',
                     'leave out "file.saveAs"', 'no column "Regoin" in A1:C3; did you mean "Region"',
                     "nothing was saved"):
            self.assertIn(text, r.stdout)
        self.assertFalse(out.exists())

    def test_wrong_results_fail_and_save_nothing(self):
        out = self.tmp / "e.xlsx"
        r = gr("make", out, "row a, b\nrow 1, =A2/0\nrow 2, =Nope!A1\ncell C1 =AVERAGE(D1:D5)\nexpect A2 2")
        self.assertEqual(r.returncode, 1)
        self.assertIn("line 3: Sheet1!B3 shows #REF! (=Nope!A1); fix the formula", r.stdout)
        self.assertIn("line 5: expected Sheet1!A2 to be 2, but it shows 1", r.stdout)
        self.assertIn("warning: Sheet1!B2 shows #DIV/0!", r.stdout)
        self.assertIn("nothing was saved", r.stdout)
        self.assertFalse(out.exists())
        self.assertEqual(list(self.tmp.iterdir()), [])  # no .part file left behind

    def test_a_runtime_failure_names_the_plan_line(self):
        src = self.tmp / "in.csv"
        src.write_text("Region,Sales\nEast,5\n")
        r = gr("edit", src, self.tmp / "o.xlsx", "cell C1 note\npivot A1:B2 rows=Regoin values=Sales")
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED at line 2:", r.stdout)
        self.assertIn("no field `Regoin`", r.stdout)

    def test_cleaning_a_messy_csv(self):
        src = self.tmp / "messy.csv"
        src.write_text("name , city,amount,code\n  Ann Lee , paris ,  12,a-1\nBob,ROME,7,b-2\n"
                       "  Ann Lee , paris ,  12,a-1\nCy,,3.5,c-3\n")
        out = self.tmp / "clean.csv"
        r = gr("edit", src, out, "trim\nproper B2:B5\ndedupe A1:D5\nsplit D2:D4 by=- into=E2\nsort A1:F4 by=C desc")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(out.read_text().replace("\r", "").splitlines(),
                         ["name,city,amount,code,,", "Ann Lee,Paris,12,a-1,a,1", "Bob,Rome,7,b-2,b,2",
                          "Cy,,3.5,c-3,c,3"])
        self.assertEqual(src.read_text().splitlines()[1], "  Ann Lee , paris ,  12,a-1")  # IN untouched

    def test_json_records_pdf_and_chart_pictures(self):
        book = self.tmp / "b.xlsx"
        self.assertEqual(gr("make", book, BUDGET).returncode, 0)
        js = self.tmp / "b.json"
        r = gr("convert", book, js)
        self.assertIn("5 record(s) from Budget", r.stdout)
        data = json.loads(js.read_text())
        self.assertEqual(data[0], {"Item": "Rent", "Category": "Housing", "Amount": 1200,
                                   "Share": data[0]["Share"]})
        self.assertAlmostEqual(data[0]["Share"], 1200 / 1850.5)
        pdf = self.tmp / "b.pdf"
        r = gr("convert", book, pdf)
        self.assertIn("page(s)", r.stdout)
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF-"))
        png = self.tmp / "c.png"
        r = gr("picture", book, png)
        self.assertIn('chart 1 of 1 on Budget "Spending", 960x576', r.stdout)
        w, h, px = lite.decode_png(png.read_bytes())
        self.assertEqual((w, h), (960, 576))
        blue = sum(1 for p in px if abs(p[0] - 0x44) < 12 and abs(p[1] - 0x72) < 12 and abs(p[2] - 0xC4) < 12)
        self.assertGreater(blue, 5000)  # the bars in the first palette colour
        svg = self.tmp / "c.svg"
        self.assertEqual(gr("picture", book, svg).returncode, 0)
        self.assertIn(">Spending</text>", svg.read_text())

    def test_json_keeps_columns_with_repeated_or_blank_headers(self):
        # Item,Qty,Qty once became {"Item": "bolt", "Qty": 7}: the first Qty was lost, with no word said
        src = self.tmp / "dup.csv"
        src.write_text("Item,Qty,Qty,,D\nbolt,3,7,x,y\n")
        want = [{"Item": "bolt", "Qty": 3, "Qty_2": 7, "D_2": "x", "D": "y"}]  # a real header keeps its name
        js = self.tmp / "dup.json"
        r = gr("convert", src, js)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(json.loads(js.read_text()), want)
        self.assertIn('warning: column C repeats the header "Qty", so its key is "Qty_2"', r.stdout)
        self.assertIn('warning: column D has no header, so its key is "D_2"', r.stdout)
        self.assertNotIn("column E", r.stdout)
        js2 = self.tmp / "made.json"
        r = gr("make", js2, "row Item, Qty, Qty\nrow bolt, 3, 7")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(json.loads(js2.read_text()), [{"Item": "bolt", "Qty": 3, "Qty_2": 7}])
        self.assertIn('so its key is "Qty_2"', r.stdout)

    def test_a_pivot_with_its_chart(self):
        out = self.tmp / "p.xlsx"
        r = gr("make", out, "sheet Sales\nrow Region, Revenue\nrow East, 250\nrow West, 100\nrow East, 210\n"
                            "pivot A1:B4 rows=Region values=Revenue chart=column title=By region")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("pivot PivotTable1 on Pivot A3:B6", r.stdout)
        r = gr("read", out, "--sheet", "Pivot")
        self.assertIn('ColumnClustered "By region"', r.stdout)
        self.assertRegex(r.stdout, r"East\s+460")
        self.assertRegex(r.stdout, r"Grand Total\s+560")

    def test_an_existing_out_needs_replace_and_inputs_are_never_overwritten(self):
        out = self.tmp / "o.xlsx"
        self.assertEqual(gr("make", out, "cell A1 1").returncode, 0)
        r = gr("make", out, "cell A1 2")
        self.assertIn("already exists: pick a new name (or add --replace", r.stdout)
        self.assertEqual(gr("make", out, "cell A1 2", "--replace").returncode, 0)
        self.assertEqual(gr("edit", out, self.tmp / "o2.xlsx", "cell A2 =A1*2").returncode, 0)
        self.assertIn("A2 =A1*2 -> 4", gr("read", self.tmp / "o2.xlsx").stdout)
        self.assertIn("Sheet1: A1, 1 cells", gr("read", out).stdout)  # IN kept as it was
        r = gr("edit", out, out, "cell A1 3", "--replace")
        self.assertIn("never overwritten", r.stdout)
        self.assertIn("can't save .ods", gr("make", self.tmp / "x.ods", "cell A1 1").stdout)

    def test_lookups(self):
        self.assertIn("XLOOKUP(", gr("functions", "xlookup").stdout)
        self.assertIn("currency", gr("lists", "formats").stdout)
        self.assertIn("insert.chart", gr("commands", "chart").stdout)
        self.assertIn("type?: column|bar|line|pie", gr("params", "insert.chart").stdout)
        self.assertIn("ok: ", gr("check", BUDGET).stdout)


@unittest.skipUnless(have_app() and os.environ.get("GR_LIVE"), "set GR_LIVE=1 to open GridCraft")
class Live(unittest.TestCase):
    def test_start_show_save_quit(self):
        tmp = Path(tempfile.mkdtemp(prefix="gr-live-"))
        env = {"GRIDCRAFT_LITE_STATE": str(tmp / "state")}  # never the user's own app
        try:
            self.assertEqual(gr("start", "--port", "7977", env=env).returncode, 0)
            r = gr("show", "row Item, Qty\nrow Pens, 4\ncell B3 =B2*3\nexpect B3 12", env=env)
            self.assertIn("ok: the plan is in the open workbook", r.stdout)
            self.assertIn("1 expect line(s) ok", r.stdout)
            r = gr("save", tmp / "live.xlsx", env=env)
            self.assertIn("saved", r.stdout)
            self.assertIn("B3 =B2*3 -> 12", gr("read", tmp / "live.xlsx").stdout)
        finally:
            gr("quit", env=env)
            shutil.rmtree(tmp, True)


if __name__ == "__main__":
    unittest.main()
