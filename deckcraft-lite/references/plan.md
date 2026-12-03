<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a deckcraft/ -->
<!-- app: DeckCraft 0.20.0 (92c3ac174) -->
# deckcraft-lite plan words

A plan is lines, read top to bottom; `#` starts a comment. Settings are `key=value` at the
end of a line. Slide words start a new slide; the lines under a slide add to it.
`deckcraft-lite check PLAN` reports every mistake without building (`check PLAN IN` for an
edit plan). Names come from DeckCraft itself: `deckcraft-lite list themes|transitions|
animations|shapes|icons|charts|diagrams|tables|places|targets`.

## Slide words (each starts a slide)

| Line | Makes |
|---|---|
| `title TEXT [sub=TEXT]` | a title slide (the first slide of a new deck is reused for it) |
| `section TEXT [sub=TEXT]` | a section divider |
| `slide TITLE [numbered=true]` | title and bullets: `- text` lines under it, two spaces (or `--`) per sub-level; no bullets = title only |
| `columns TITLE` | two columns: `left [HEADING]`, `- bullets`, `right [HEADING]`, `- bullets` (headings switch to the Comparison layout) |
| `image FILE [title=] [caption=] [fit=contain\|cover]` | a picture slide. No title or caption: the picture fills the slide (cover crops it; fit=contain shows it whole). caption= puts the text beside the picture |
| `meme FILE [top=TEXT] [bottom=TEXT]` | the picture filling the slide, bold white outlined text at the top and bottom |
| `quote TEXT [by=NAME]` | a big quote with its author |
| `big TEXT [label=TEXT] [title=TEXT]` | one big number or word in the theme's accent colour |
| `chart TYPE [TITLE] [legend=bottom\|right\|top\|left\|none] [values=true]` | a chart; data in `labels A, B, C` and one `series NAME 1, 2, 3` line per series (as many numbers as labels; numbers only, no units). Types: column stackedColumn percentColumn bar stackedBar percentBar line lineMarkers stackedLine area stackedArea pie doughnut scatter bubble radar filledRadar stock surface histogram pareto boxWhisker waterfall funnel treemap sunburst combo |
| `table [TITLE] [style=NAME]` | a table from `row A \| B \| C` lines (or Markdown `\| A \| B \|` lines); the first row is the header. Styles: none, grid, light1-3 / medium1-4 / dark1-2 with -accent1..6 or -tx1 (default medium2-accent1) |
| `diagram KIND [TITLE] [style=] [colors=]` | a diagram (SmartArt) of the `- item` lines under it (indent = sub-item). Kinds: cycle process list hierarchy pyramid matrix timeline venn funnel chevron gear orgChart target radial ... (`list diagrams`) |
| `blank` | an empty slide for `add` lines |

## On a slide (the lines under a slide word)

| Line | Does |
|---|---|
| `- TEXT` | a bullet (text as typed: no settings) |
| `notes TEXT` | speaker notes; several notes lines make several paragraphs (text as typed) |
| `transition KIND [option=] [duration=SECONDS] [after=SECONDS]` | how this slide comes in; `after=` advances on its own |
| `animate TARGET EFFECT [option=] [start=click\|with\|after] [duration=S] [delay=S]` | targets: title bullets body left right image chart table diagram quote number caption text shape icon everything. Bullets/left/right come one paragraph per click; `everything` animates all parts one after another. Effects: `list animations` (fade fly zoom wipe appear float grow spin pulse ... and exits fadeOut flyOut ...) |
| `add image FILE [at=] [fit=contain\|cover]` | a picture on the slide |
| `add text WORDS [at=] [size=PT] [color=#RRGGBB] [bold=true] [align=left\|center\|right]` | a text box (`\n` in WORDS = new line) |
| `add shape PRESET [at=] [text=] [fill=#RRGGBB] [color=#RRGGBB] [size=PT]` | a shape: rect roundRect ellipse star5 heart cloud rightArrow chevron wedgeRectCallout ... (`list shapes`) |
| `add icon NAME [at=] [color=#RRGGBB]` | a line icon, 70 of them: zap heart star lightbulb target users trending-up ... (no rocket; `list icons`) |
| `background #RRGGBB` / `background FILE` | this slide's background (a picture is cropped to fill) |
| `hide` | hidden in the show (still in the file) |
| `step ID key=value` / `step ID {json}` | any DeckCraft command on this slide; `$title $bullets $image $chart $table $diagram $text $shape $icon` stand for the ids the tool made (e.g. `step shape.rotate deg=15 ids=[$shape]`) |

`at=` places: left right top bottom (halves of the area under the title), center, full (the
whole slide), top-left top-right bottom-left bottom-right (small corners), or `X,Y,W,H` in
points (a 16x9 slide is 960x540). A picture or icon `at=left|right` next to bullets moves the
bullets to the other half. Colours: `#RRGGBB` or a theme colour `accent1`..`accent6`.

## For the whole deck (put them before the first slide)

| Line | Does |
|---|---|
| `theme NAME [colors=SCHEME] [fonts=SCHEME] [variant=1-4]` | DeckCraft Harbor Ember Meadow Nocturne Paper Coral Reef Slate; colour schemes add Grayscale Ocean Sunset Forest Berry; font schemes Inter Classic Geometric Editorial Humanist Friendly Neutral "Office Compatible" "Times / Arial" |
| `size 16x9\|4x3\|16x10\|a4\|letter\|9x16\|1x1\|4x5` or `size WxH` | slide size (WxH in points) |
| `transition KIND ...` | before the first slide: every slide (a slide's own line wins) |
| `background FILE\|#RRGGBB` | before the first slide: every slide (a slide's own line wins) |
| `footer TEXT`, `numbers` | footer text and slide numbers on every slide but the title slide |
| `pdf slides\|notes\|handouts [per=1\|2\|3\|4\|6\|9] [paper=letter\|a4\|legal\|a3] [orientation=]` | how a .pdf OUT is laid out |
| `gif [seconds=5] [width=960] [loop=true]` | a .gif OUT: seconds per slide (no transitions or animations in a GIF) |
| `png [scale=2]` | .png/.jpg OUT: pixels per point (2 = 1920x1080) |
| `step ID key=value` | before the first slide: a command run once, after the theme |

## Editing a deck (`edit IN OUT PLAN`, or `show` on the open app)

| Line | Does |
|---|---|
| `on N [title=NEW]` | the lines below change slide N (1 = first): `- bullets` replace its body text, notes replace its notes, plus transition, animate, add, background, hide, step |
| `delete N` | remove slide N (numbers are the deck's as opened; deletions happen last) |
| `replace OLD with=NEW` | replace text everywhere (footers too) |
| any slide word | a new slide at the end |

New slides in an edited deck don't get its footer or numbers by themselves: add `footer` /
`numbers` lines to the edit plan.

Not allowed: `step file.save`, `file.export` and the like (OUT's ending decides the file), nor
any other step that writes or changes a file (`file.recovery.save`, `review.addToDictionary`):
only OUT is saved. A file a step reads (`step insert.picture path=...`, or a path inside a list
such as insert.photoAlbum's `pictures`) is an input, so OUT can't replace it, even with `--replace`.
Limits the tool enforces so slides stay readable: 8 bullets a slide, 110 characters a
bullet, 70 a title.
