<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a wordcraft/ -->
<!-- app: WordCraft 0.19.1 (1dc718877) -->
# Gotchas (met in testing, WordCraft 0.19.1)

## Formats

- WordCraft writes PDF but cannot open it. `read`, `edit` and `convert` of a .pdf stop with
  `error: WordCraft writes PDF but can't open it: use the .docx (or .md, .odt...) the PDF was
  made from` (the app's own words: ``unsupported format `.pdf` (not a document or text file)``).
  Make the .docx and the .pdf from the same plan, and check the .docx.
- It cannot write `.doc` either: use `.docx`.
- `.txt` output and `wordcraft-cli text` ignore a list restart: the plan's second list
  (`restart=true`) comes out as `4.` `5.` instead of `1.` `2.`. The .docx and the PDF are right.
- `.rtf` output loses the header and the Subtitle style (Subtitle comes back as a plain `p`).
- Markdown pictures (`![A figure](figure.png)`) are not embedded by `convert` or `insert`;
  only the alt text is kept, as a paragraph. Add pictures with `image FILE`.
- A `toc` saved as `.md` becomes a list of links to `#_Toc...` anchors.

## Text

- Autocorrect runs when Enter is pressed, even for raw text: `1/2` became `½` and a line's
  first letter was capitalised. The tool turns autocorrect off for its own session; in the
  open app (`show`, `do`) it is the app's setting.
- `align=justify` with a `\n` line break stretches the line before the break across the
  whole width (Word does the same). Use separate `p` lines in justified text.
- A text with `=` in it is read as a setting: `p Einstein wrote E=mc2` gives
  `"E=mc2 ..." reads as a setting: if it is part of your text, put the whole text in quotes`.
  `equation` lines are the exception: the whole line is the formula.
- Table cells are plain text: `**bold**` markers in a `row` are dropped, not applied.
- A font that isn't installed is drawn with a stand-in: Georgia shows as Caladea, whose
  lines break differently (`warning: font "Georgia" is not installed here: drawn as Caladea
  ...`). Arial, Times New Roman and Courier New get metric-compatible Liberation fonts. That is
  the Flatpak's font set; a native WordCraft uses your system's fonts, so `fonts` and the
  stand-ins are what your system has.

## Layout

- WordCraft's cover page is laid out for A4: on Letter its author and date spilled onto a
  second page (a blank document plus `insert.coverPage` gave 3 pages). The tool takes out
  spacer lines until it fits; a `step insert.coverPage` doesn't get that fix.
- `columns 2` also splits a cover page into columns, and a wide table from an
  inserted Markdown file overflowed its column.
- `pagenumbers` and `header`/`footer` write the same place; the later line would replace the
  earlier, so the tool refuses both: `footer (line 1) already fills the footer; the later line
  would replace it: use one footer line with {page} in its text`.
- The default paper follows the region: Letter here. Say `paper A4` when it matters.
- Paper names: A3 A4 A5 Letter Legal Executive Tabloid only. Others fail in the app with
  ``unknown paper `A6` `` (B5, B4, Ledger too); give a size: `paper 105x148mm`.

## Lists (inside the tool, for `step` users)

- `para.numbering` and `para.bullets` toggle: on a list paragraph they turn the list off.
- `para.numbering {"off": true}` leaves `num 0` on the paragraph, which also cancels the
  style's own indents, and new paragraphs after it inherit it. `para.style Normal` clears a list
  cleanly. `para.reset` does not clear numbering.
- A new numbered list right after another one joins it; `para.restartNumbering` starts at 1.

## Editing

- Unknown parameters are ignored by many commands. `step edit.replaceAll text=cats with_=dogs`
  deleted every "cats" (the text came out ` and `). The tool now refuses a step that leaves out
  a parameter the command needs: `edit.replaceAll needs with=...`.
- `file.rename name=x` renames the open document's file on disk, not just its title:
  `edit IN OUT` with that step moved IN to `x.docx`. The tool refuses it.
- A `key={json}` value with spaces in it stays text: `step tools.macros define={"name": "m", ...}`
  defined nothing (`no macro m` on the next line). Write the JSON with no spaces, or the whole
  step as one `{...}`: `step tools.macros {"define": {"name": "m", "steps": [...]}}`.
- `tools.macros run=` (and `delete=`) runs only a name written as text. `run=5`, `run={...}` or
  `run=[...]` ran nothing and raised no error (WordCraft just listed the macros). The tool refuses
  them; a name that is a number goes in quotes: `run="5"`.
- `styles.modify` takes `style=NAME` plus `chr={...}`/`para={...}`; it drops keys it doesn't
  know. Line spacing must be `{"rule":"multiple","value":2}`: a bare number fails with
  ``invalid type: floating point `2.0`, expected adjacently tagged enum LineSpacing``.
  Colours are hex: `"red"` fails with ``invalid value: string "red", expected `auto`, `RRGGBB` or `#RRGGBB` ``.
  The plan's `style` word does all this for you.
- `styles.create` applies the new style to the paragraph the caret is in, even with
  `fromSelection: false` (screenplay styles came out one line off until the tool created them
  all before any text).
- Find, replace and `select.text` search only the story the caret is in: the body, or a
  header, footer, footnote or comment. `replace` and `fill` visit each in turn; a raw
  `step select.text text=two` with no match fails with ``FAILED at line 2: `two` not found``.
- `insert FILE` into a paragraph with a style lost the file's first heading style, and into a
  non-empty paragraph merged the first heading into that paragraph. The tool inserts into an
  empty, cleared paragraph.
- With `track on`, deleting a paragraph that holds your own tracked insertion removes the
  insertion entirely (Word does too): a `replace` then a `delete ... paragraph=true` of the
  same paragraph shows only `[-the old text]`.
- A signature line added with `track on` is not marked as a tracked insertion.
- Fields (`{page}`, `toc` page numbers) are empty until updated; the tool updates all fields
  and the contents before saving.
- `mailings.insertField` accepts a field name that isn't a column without complaint; the tool
  checks `{{names}}` against the CSV first: `{{total}} is in the text but bad.csv has no column
  "total"`.
- Merging fills headers and footers too and gives each record its own section.
