<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a gridcraft/ -->
<!-- app: GridCraft 0.20.0 (e4f2aea7a) -->
# gridcraft-lite plan words (GridCraft 0.20.0)

A plan is lines, run top to bottom; `#` starts a comment, bullets and numbering are ignored.
Settings are `key=value` at the end of a line (a value with spaces may follow the last key:
`title=Sales by month`). `gridcraft-lite check PLAN [IN]` reports every mistake without running.
RANGE is `A1:D20`, `B2`, `A:C` (whole columns, as far as the data goes) or `Sheet2!A1:D9`.

## Sheets and cells

| Line | Does |
|---|---|
| `sheet NAME [color=#hex]` | the sheet the next lines work on. In a new workbook the first `sheet` line renames Sheet1; any other new name adds a sheet at the end; an existing name switches to it. `color` = tab colour |
| `row a, b, c` | one row, written under the previous `row` (first: A1, or under the data an edited sheet already has). Commas inside quotes or brackets don't split: `"Smith, Ann"`, `=IF(A2>0,1,2)`. A tab-separated line splits on tabs; `\| a \| b \|` (a markdown row) on bars, and `\|---\|` lines are skipped. Typed like Excel: `1200`, `$12.50`, `15%`, `2026-01-31`, `TRUE`; `'007` keeps text |
| `at A7` | the next `row` starts at A7 |
| `cell B7 VALUE` | one cell: text, number or `=formula` |
| `formula D2:D20 =B2*C2` | the formula in every cell, written for the first cell (references move like a fill; `$C$4` stays) |
| `expect CELL VALUE` | checked after the job: `expect D10 1850.5`, `expect D2 64.8%`, `expect B4 Scout`, `expect Sales!F2 250`. Numbers compare by exact value (1850.5 = $1,850.50; `5%` is 0.05, so a cell holding 0.054 fails it unless it shows 5%), text by what the cell shows. A wrong value fails the job and nothing is saved |

## Looks

| Line | Does |
|---|---|
| `header RANGE [fill=#DDEBF7] [color=#hex]` | bold, filled, medium line below |
| `bold RANGE` | bold on |
| `style RANGE ...` | `bold= italic= underline= strike= wrap=` (true/false), `fill=` (background, or none), `color=` (text), `size=`, `font=`, `align=left\|center\|right\|justify`, `valign=top\|middle\|bottom` |
| `format RANGE NAME [decimals=N] [symbol=€]` | general, number (#,##0.00), integer, currency, percent (0%), date (yyyy-mm-dd), short-date, long-date, time, datetime, text, scientific, fraction, accounting, comma; or any Excel code: `0.0%`, `$#,##0`, `dd/mm/yyyy`, `mmm yyyy`, `h:mm AM/PM` |
| `border RANGE [KIND] [style=] [color=]` | all (default), outside, thick-outside, bottom, top, left, right, inside, inside-horizontal, inside-vertical, thick-bottom, double-bottom, top-bottom, none; style thin/medium/thick/dashed/dotted/double/hair |
| `width A:D 15` / `width A 120px` / `width A:D auto` | column width in characters, pixels, or fit to content |
| `height 1 30` / `height 2:9 auto` | row height in points, or fit |
| `freeze A2` | rows above and columns left of the cell stay put; also `freeze top`, `freeze first-column`, `freeze none` |
| `merge A1:D1 [center=false]` | merge (and centre) |
| `hide C:D` / `hide 5:9` | hide columns or rows |

Colours: `#RRGGBB`, or red, green, blue, yellow, orange, purple, black, white, grey,
lightgrey, lightblue, lightgreen, lightred (pink), lightyellow, darkblue, darkgreen, darkred.

## Data

| Line | Does |
|---|---|
| `sort RANGE by=D [order=desc] [header=true]` | several keys: `by=D desc, B asc`. The first row is a header unless `header=false` |
| `filter RANGE [COND]` | AutoFilter buttons; COND: `D>100`, `D<=5`, `A=East,West`, `A<>West`, `D top 5`, `D bottom 10%`, `D above-average`, `D blanks`. Hidden rows still show in `read` |
| `dedupe RANGE [columns=A,C] [header=true]` | remove duplicate rows (compared on all columns, or the ones listed) |
| `trim [RANGE]` | spaces trimmed (and doubled inner spaces collapsed); `clean` also removes control characters; `upper`, `lower`, `proper` change case. No RANGE = the whole sheet. Formulas in the range become their values |
| `numbers RANGE` | numbers stored as text become numbers |
| `split A2:A50 [by=,] [into=B2]` | text to columns: by `,` `;` `space` `tab` or any one character; one column at a time. The parts go right from `into=` (default: the column itself, whose first part replaces it) |
| `replace RANGE OLD with=NEW [case=true] [whole=true]` | find and replace in the range |
| `total RANGE [function=sum\|average\|count\|min\|max] [direction=columns\|rows] [label=Total]` | a total under every number column (header row skipped), or with `direction=rows` one right of every row; label goes left of the totals, in the range's first column when that is a text column (else left of the range), for rows above them, in its header row (else above the range); it never covers a total or a filled cell (that fails the job). `percentTotal`/`runningTotal` write a block, so they take no label |
| `table RANGE [style=medium2] [name=Sales] [totals=true]` | an Excel table (banded, filter buttons); styles TableStyleLight1-21, Medium1-28, Dark1-11 |

## Rules (conditional formatting) and checks

| Line | Does |
|---|---|
| `highlight RANGE RULE [fill=] [color=] [bold=true]` | RULE: `>100` `>=` `<` `<=` `=Done` `<>x`, `between 10 and 20`, `contains TEXT`, `begins TEXT`, `ends TEXT`, `duplicates`, `unique`, `top 3`, `bottom 10%`, `above-average`, `below-average`, `blanks`, `no-blanks`, `errors`, `today`, `yesterday`, `last-7-days`, `this-week`, `this-month`..., `formula =$C2>100`. Without fill/color: light red fill, dark red text |
| `colorscale RANGE [colors=#F8696B,#FFEB84,#63BE7B]` | 2 or 3 colours, low to high |
| `databar RANGE [color=#638EC6]` | bars in the cells |
| `icons RANGE [set=3Arrows]` | sets: `gridcraft-lite lists icons` |
| `dropdown RANGE a,b,c` | a pick list (or `=$H$1:$H$9`) |
| `validate RANGE whole\|decimal\|date\|time\|length [min=] [max=] [message=]` | refuse other entries |
| `note B2 TEXT`, `link B2 URL [text=]`, `name NAME RANGE` | a note, a hyperlink, a defined name (`=SUM(NAME)`) |
| `sparkline B2:M2 at=N2 [type=line\|column\|winloss]` | a tiny chart in a cell |
| `page [landscape\|portrait] [paper=A4] [fit=width\|page] [gridlines=true] [repeat=1:1] [area=A1:F40] [header=] [footer=]` | print setup, used by `.pdf` |

## Charts and pivots

| Line | Does |
|---|---|
| `chart RANGE [type=column] [title=] [at=H2] [legend=bottom\|top\|left\|right\|none] [labels=true] [stacked=true\|percent] [markers=true] [smooth=true] [trend=linear] [xtitle=] [ytitle=] [colors=#hex,...\|theme] [width=480] [height=288]` | the range starts at the header row (the headers name the series). Types: column, bar, line, pie, doughnut, area, scatter, bubble, radar, combo, histogram, waterfall, funnel, treemap, sunburst, boxWhisker, stock. First column = labels, the rest = one series per column; skip columns with `,`: `A1:A9,C1:D9`. `Data!A1:B9` puts the chart on sheet Data. Bars get a colour palette (pie slices stay grey: see gotchas) |
| `pivot SOURCE rows=F[,F] values=F[,F] [columns=F] [filters=F] [func=sum\|count\|average\|max\|min\|...] [at=new\|H3\|Summary!A3] [chart=TYPE] [title=]` | SOURCE: a range with headers, or a table name. `func=sum,average` pairs with `values=Revenue,Units`. `at=new` (default) makes a sheet Pivot (Pivot2...), report at A3. `chart=` charts the report without its grand total |
| `step ID key=value` / `step ID {json}` | any GridCraft command (`commands WORD`, `params ID`); parameter names are checked. Save/export/open steps, and steps that may write a file (also a `macro.save` or button holding one), are refused: OUT's ending decides; while IN holds a macro or button that writes a file, `macro.run`/`control.press` are refused too. A file a step reads (`data.fromTextCsv path=`, `insert.picture path=`) is never OUT, even with `--replace` |
