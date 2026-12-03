<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a gridcraft/ -->
<!-- app: GridCraft 0.20.0 (e4f2aea7a) -->
# gridcraft-lite gotchas (met in testing, GridCraft 0.20.0)

1. **GridCraft ignores parameters it doesn't know**, with no error (`home.bold bogus=1` just
   toggled the selection). The tool checks every `step` parameter name against `commands --json` first.
2. **`home.bold`, `home.italic`... toggle when `on` is left out**: a second bold on a bold
   cell turned it off (`{"on":false}`). Plan words always send `on`.
3. **Unknown number-format names are kept as format codes**: `format: "Bogus"` was stored as
   `num_fmt "Bogus"` with no error (and `iconSet set=bogus` was accepted too). `format` checks names and only passes things
   that look like codes (`0.0%`, `dd/mm/yyyy`).
4. **`range.fill` writes the formula relative to the active cell**, not the range's first
   cell: `=C2/$C$6` filled over D2:D5 came out `=F3/$C$6`. `formula` selects the range with
   its first cell active first.
5. **Typed input drops leading zeros** (`007` becomes 7) and reads `1,200` as two cells in a
   `row` line (the comma splits). The tool warns about the zeros (write `'007`) and refuses a
   row that is longer than the header and holds a `1,200`-like number.
6. **A text column inside a chart range makes an empty series**: `chart A1:C5 type=pie` with
   a text column B drew a blank pie. Ranges can skip columns: `chart A1:A5,C1:C5`; the tool
   names the text column when the plan typed it.
7. **Charts are grey by default** (theme Craft), `chart.changeColors palette=colorful` stays
   grey and themes (`pageLayout.theme`) don't change them; an explicit `colors` list works, so
   `chart` sends a palette. **On a pie only the first slice takes a colour**, so pies stay grey
   and `colors=` on a pie is refused.
8. **A multi-area range can't carry sheet names** (`Units!A1:A6,Units!H1:H6`: "no sheet named
   `Units!A1:A6,Units`"). `chart Units!A1:A6,Units!H1:H6` puts the chart on Units and sends the
   ranges without the prefix.
9. **`insert.pivotTable` makes the report sheet active**, and its default "new" sheet gets a
   name like Sheet1 (even next to a renamed sheet). The tool re-activates the plan's sheet and
   names new report sheets Pivot, Pivot2... A chart over a pivot's cells includes the Grand
   Total row; `pivot ... chart=column` uses `insert.pivotChart`, which leaves it out.
   `insert.pivotChart pivot=P1` fails ("P1 is not in a PivotTable": read as cell P1).
10. **`data.filter` toggles** AutoFilter: a second call removes it. `filter` only turns it on
    when the sheet has none. Filtered-out rows still appear in `sheet.read` (and `read`).
11. **No headless picture of a sheet or chart** (`screenshot`: "no UI in headless mode").
    Charts come out of `file.exportHtml` as inline SVG; `rsvg-convert` turns them into PNG at 2x:
    the Flatpak runtime's, or with GridCraft installed any other way your system's (librsvg).
    Without it a `.png` chart is refused with that said; a `.svg` chart still works.
12. **`gridcraft-cli run --script -` doesn't read stdin** ("-: No such file or directory");
    `/dev/stdin` works. Steps that return nothing print no line, so results can't be matched
    by order; failures say `step N` instead, which the tool maps to the plan line.
13. **CSV/TSV saves write what cells show** (`$1,200.50`), with CRLF line ends; `.json` OUT is
    made from `file.exportCsv values=true` (raw numbers, ISO dates) as records, because
    GridCraft's own `.json` is an internal dump. Row 1 gives the keys: a header seen twice
    (`Item,Qty,Qty`) once kept only the last column's value, so a repeat is now `Qty_2` and a
    blank header its column letter, each with a `warning:` line.
14. **`trim` etc. work through formulas** (TRIM in a scratch sheet, pasted back as values),
    so formulas inside the trimmed range become values, and empty cells become empty text.
15. **Live screenshots need the window on screen**: `ui.screenshot` answered "no frame was
    presented before the screenshot timeout" while the window was covered. Port 7967 was once
    taken for a moment by something else ("Address already in use" in the app log): `start`
    checks the log and asks for `--port N`.
16. **`file.close force` / killing the app discards unsaved changes**: `save OUT` before `quit`.
17. **A macro can write files**: `macro.save` with a `file.exportCsv` step and
    `"permissions": ["file.exportCsv"]`, then `macro.run`, wrote the CSV headless (without the
    permission: "Step 1 (file.exportCsv) writes a file"). Scripts can't (`automate.runScript`:
    "it reaches outside the workbook"). So a `step` that holds a refused step is refused too.
    A macro or button stored in IN does the same (`macro.run`, `macro.debug` and `control.press`
    wrote the CSV; `macro.check` only dry-runs): while IN holds one, a plan runs none of IN's
    macros, buttons or scripts.
18. **`sheet.read` of an empty sheet returns `"range": null`**: a plan whose only data went to
    a new sheet (`step data.fromTextCsv ... sheet=Data`) once crashed the read-back.
19. **`insert.picture path=` reads its picture**, though neither its id nor its params say so: the
    file-writer check once refused it as a step that might change that file.
