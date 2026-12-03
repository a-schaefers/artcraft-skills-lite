<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a wordcraft/ -->
<!-- app: WordCraft 0.19.1 (5d658dc03) -->
# The plan, every word

One item per line: `word TEXT key=value ...`. Settings are peeled off the end of the line, so
text needs no quotes, unless it holds `=` itself: `p "E=mc2 is famous" align=center`.
Blank lines, `#` comments and leading `- ` bullets are ignored. `wordcraft-lite check PLAN`
lists every mistake at once; the tool also prints a word's usage when its line is wrong.

Lengths need a unit: `1in`, `2.5cm`, `20mm`, `72pt` (`0` alone is fine). Space before/after
is in points: `space-after=12`. Colours: `#C00000`, `C00000` or a name (black, white, red,
dark-red, green, blue, light-blue, navy, gray, orange, purple, teal, gold, auto).

## Text

| line | does |
|---|---|
| `title TEXT` / `subtitle TEXT` | the document title styles |
| `h1 TEXT` .. `h9 TEXT` | headings (also `heading TEXT level=2`); they feed the `toc` |
| `p TEXT` | a paragraph (Normal); `style=NAME` uses any paragraph style |
| `quote TEXT` | Quote style |
| `bullet TEXT [level=1-9]` | a bulleted list item |
| `number TEXT [level=] [restart=true] [kind=numbered\|upperLetter\|lowerLetter\|lowerRoman]` | a numbered list item; consecutive lines continue the list |

Inside text: `**bold**`, `*italic*`, `***both***`, `[words](https://...)` for a link, `\n` a
line break in the same paragraph, `\t` a tab, `{page}` `{pages}` `{date}` fields.

Settings on any text line: `align=left|center|right|justify`, `size=14`, `font=NAME`,
`color=`, `bold=true`, `italic=true`, `underline=true`, `highlight=yellow`, `caps=true`,
`space-before=PT`, `space-after=PT`, `indent=0.5in` (left indent), `first-line=0.5in`
(`first-line=0` cancels a style's first-line indent), `tab=right|dots|center` (one tab stop
at the right margin, the same with dot leaders, or the middle: `p Name\t2021 tab=right`),
`after=WORDS` (insert after the paragraph holding WORDS instead of at the end; for edits).

## Blocks

| line | does |
|---|---|
| `row A \| B \| C [style=TABLE STYLE] [header=false]` | consecutive rows make one table; same cell count in every row; the first row is a header row. A Markdown separator `\|---\|---\|` is skipped. `wordcraft-lite styles` lists table styles (e.g. `Grid Table 4 – Blue`, `Table Grid`) |
| `image FILE [width=50%\|3in] [align=center\|left\|right] [alt=TEXT]` | a picture, as wide as asked (at most the text width). PNG JPEG GIF WebP BMP TIFF WMF EMF |
| `caption TEXT [where=above\|below]` | right after an image (below, "Figure 1: ...") or table (above, "Table 1: ...") |
| `toc [levels=3] [title=Contents]` | a table of contents, filled when the document is saved |
| `pagebreak` | a new page |
| `line` | a horizontal rule (a bottom border on an empty paragraph) |
| `footnote TEXT` / `endnote TEXT` | a note on the end of the text line above it |
| `equation LATEX` | a display equation; the whole line is the formula: `equation \frac{a}{b} = c^2` |
| `date [format=MMMM d, yyyy]` | today's date as text |
| `signature [name=] [title=]` | an `X ____` signature line with name and title under it |
| `cover title= [subtitle=] [author=]` | a cover page, always placed first |
| `insert FILE` | a .md .txt .docx .odt .html .rtf file's content (Markdown headings, lists, tables, quotes kept) |

## Whole document (may stand anywhere; applied before the text)

| line | does |
|---|---|
| `paper A4\|Letter\|Legal\|A3\|A5\|Executive\|Tabloid` or `paper 6x9in` | page size (the default is Letter) |
| `landscape` / `portrait` | orientation |
| `margins 1in` or `margins normal\|narrow\|moderate\|wide\|mirrored` `[top=] [bottom=] [left=] [right=]` | margins |
| `columns 2 [gap=0.5in] [line=true]` | text in columns |
| `header TEXT [align=]` / `footer TEXT [align=]` | on every page; `{page}` `{pages}` `{date}` become fields |
| `pagenumbers [where=bottom\|top] [align=] [total=true]` | page numbers ("Page 1 of 3" with total) |
| `font NAME [size=11] [headings=NAME]` | body font and size, and the headings' font |
| `spacing 1.15\|1.5\|2` | line spacing of the body |
| `style NAME [font=] [size=] [color=] [bold=] [italic=] [caps=] [align=] [space-before=] [space-after=] [spacing=] [indent=] [first-line=]` | change a style; `style Normal first-line=0.5in space-after=0` for an essay |
| `theme NAME` | colours and fonts: Craft, Studio, Gallery, Atelier, Darkroom, Sketchbook |
| `styleset default\|basic\|lines\|shaded\|casual\|centered\|minimalist\|title` | a style set |
| `watermark TEXT [color=]` | diagonal text behind every page |
| `properties [title=] [author=] [subject=] [keywords=] [comments=] [category=]` | file properties |
| `template letter\|resume\|report\|sample` | start from WordCraft's own sample document (make only), then change it with `replace` |

## Changing what is written

These work on text already in the document: with `make`, put them after the lines that
write it; with `edit`, they work on IN, and `check PLAN IN` reports every OLD, WORDS or
`{{KEY}}` that IN doesn't contain, listing the placeholders it does have.

| line | does |
|---|---|
| `replace OLD with=NEW [case=true] [whole=true]` | every match, body, headers, footers and notes; fails when there is none |
| `fill KEY=VALUE ...` | every `{{KEY}}` becomes VALUE (headers too); fails when one is missing |
| `merge DATA.csv` | one copy of the document per row, every `{{column}}` filled; all copies in OUT. Also .tsv .xlsx .ods |
| `delete TEXT [paragraph=true]` | remove the text, or the whole paragraph holding it |
| `format WORDS [bold=] [italic=] [underline=] [color=] [highlight=] [size=] [font=] [all=true]` | format the first (or every) occurrence |
| `comment TEXT on=WORDS` | a comment on WORDS |
| `author NAME` | who comments and tracked changes are by |
| `track on\|off` | lines after it become tracked changes |
| `accept all` / `reject all` | resolve tracked changes |
| `tidy` | remove double spaces, leading spaces and blank paragraphs |

## Screenplay

`scene INT. KITCHEN - NIGHT`, `action TEXT`, `character NAME`, `paren TEXT` (brackets added),
`dialogue TEXT`, `transition CUT TO:`. The first one sets the page up: Courier 12, left
margin 1.5in, the usual indents (character 2.2in, dialogue 1in in, transition right).

## Raw commands

`step ID key=value ...` or `step ID {json}` runs one WordCraft command where the line falls.
`wordcraft-lite commands WORD` finds ids, `wordcraft-lite params ID` shows parameters. A
value in JSON (`para={"lineSpacing":{"rule":"multiple","value":2}}`) is read as JSON. Save
and export commands are refused: OUT's ending decides the format. So is any step that would
write, rename or change another file (`file.rename` renames the open file on disk); a file a
step reads (`step insert.picture path=photo.png`) is guarded like any input, never OUT.
`step tools.macros define=...` is checked step by step the same way, and `run=NAME` needs a
macro an earlier step line defines (the name as text: `run="5"` for a number).

## Reading back

`wordcraft-lite read FILE` prints: pages, words, paper, margins; properties; header and
footer text with fields as `{page}`; then each paragraph numbered with its kind (`title`,
`h1`, `p`, `quote`, `[Style Name]`), list labels as they show (`1.`, `a)`, `•`), runs as
`**bold**` `*italic*` `[link](url)`, `[picture WxHpt "alt"]`, `[footnote 1: text]`,
`[equation ...]`, tables as `table 3x2 (style): a | b / c | d`, `[+inserted]` `[-deleted]`
tracked text, comments, and any `{{placeholders}}` left.
