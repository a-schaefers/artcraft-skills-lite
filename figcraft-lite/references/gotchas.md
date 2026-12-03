<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a figcraft/ -->
<!-- app: FigCraft 0.19.0 (929ccc1e7) -->
# figcraft-lite gotchas

Only traps met while testing with FigCraft 0.19.0, with the exact text you will see.

## When writing plans

- **A font only has the faces it has.** `textstyle Big size=48 weight=black` with Inter:
  `line 2: Inter has no Black face; it has: Regular, Italic, SemiBold, Bold`. Pick one of the
  faces it lists, or another font (`figcraft-lite fonts WORD`).
- **`width=fill` needs a parent with a width.** Inside a row that hugs its content there is
  nothing to fill, and the layer collapses to nothing. A screen, a `column` in a screen, a
  `card` in a column, or `width=600` give it a width. A row with `justify=between` (or center,
  end) takes its parent's width by itself.
- **No fill across a wrapping row.** `height=fill` on a layer in a `row wrap=true`:
  `FAILED at line 10: node.create: Fill container across a wrapping row is not offered`.
  Give that layer a number instead.
- **A layer name can match several layers.** `set Card fill=#eeeeee` on a design with three
  cards: `"Card" names 3 layers; say which with its path (Home/Card, Home/Row/Card,
  Home/Row/Card), or #N for the Nth: Card#2`. Write `Home/Card` or `Card#2`, or add
  `all=true` to change every one.
- **A text layer's name is its first line**, not its whole text. `tree` shows both:
  `text "Six Saturdays. / Six summits."  (name "Six Saturdays.")`. `set` finds it by either.
- **Template frames have long names**: `tree t1.figcraft Square` gives `no layer "Square";
  did you mean "Square · 1080 × 1080"?`. Copy the name from `info` or `tree`.
- **Big emoji draw cut off.** FigCraft 0.19.0 draws a colour emoji above 109 px as a cropped
  sliver (no error from the app), so the tool refuses it: `FigCraft draws an emoji cut off
  above 108 px: use size=108 or less for this line`. `icon 🔥` goes up to size=127.
- **Raw `step` lines are checked for names, not values.** A wrong value fails at run time with
  its line: `FAILED at line 4: layout.setTrack: \`index\` must be an integer in 0..2`, then
  `nothing was saved; fix that line and run again.` Look the command up with `params ID`.
- **The tool will not write over a file.** `already exists: pick a new name (or add --replace
  ...)`. `--replace` only for your own earlier output; `--on DOC` with OUT = DOC is refused
  (`OUT is one of the input files`), and so is any OUT (or a file a folder OUT would get) that is
  a picture the plan reads with `image`/`avatar`, even with `--replace`: before this check,
  `image pic.png` with `make plan.txt pic.png --replace` wrote the design over pic.png. The same
  holds for a raw `step`'s `path=`/`variables=` file, which FigCraft opens from the folder you run
  the tool in (not the plan's folder), and for the `NAME.variables.json` (else `variables.json`)
  FigCraft reads beside a REST `.json` DOC.
- **Some raw steps write files of their own.** `step data.fill {... "dir": "shots"}` exported a
  PNG per copy into `shots/`, and `step component.playground id=$C path=prev` wrote `prev`, both
  past the save/export refusals (they could replace your files). The tool now refuses them:
  `leave out dir= of "data.fill": FigCraft would write files there (...)`. Drop that setting:
  `data.fill` without `dir=` still makes the copies; save a `.figcraft`, then
  `figcraft-lite export OUT.figcraft shots/` gives a picture of each (`one.png`, `two.png`).
- **Screen names become file names in a folder OUT.** `Home Page` and `Home-Page` both make
  `Home-Page.png`; the second is saved as `Home-Page-2.png` with a warning (it used to replace the
  first). Give screens distinct names when the files matter.

## Warnings after a run (the file was saved; fix the plan and remake it)

- `warning: line 3: "This headline is far too long for the sc" runs past S's bottom edge by
  138 px (cut off): add width=fill so it wraps, or make it smaller`.
- `warning: line 1: Fixed-size frame clips children that reach 400×438 inside its 400×300;
  they are invisible (Page 1 / S)`: something in that screen is bigger than the screen.
- `warning: Contrast 4.45:1, needs 4.50:1 (667085 on EEF2FF)`: grey text on a tinted card;
  make the text darker.
- `warning: line 5: Body text at 10px is below the 11px floor`: fine for a parts sheet, too
  small for a real screen.

## Inside the tool (for whoever changes gc.py)

- `as` goes beside `command`/`params` in a `run` script, not in params:
  `unknown parameter \`as\` (it takes type, x, y, width, height, parent, ...)`.
- A drop shadow takes `offset: [x, y]`: `effects[0]: unknown properties: offsetY (a
  dropShadow takes blend, color, offset, radius, showBehind, spread, type, visible)`.
- `proto.interaction.add` wants `dest` beside `action`: `` `action`: missing field `dest` ``.
- `style.create` text styles silently ignore `fontWeight`; the weight goes in `fontStyle`
  ("Bold", "Semi Bold"), so the tool maps weights to the font's face names.
- `textAutoResize: truncate` turns a new text into a tiny fixed box that shows only "...";
  `maxLines` alone makes hugging text stop at N lines.
- A grid that hugs its content with `fr` column tracks collapses to width 0; the tool uses
  `auto` tracks unless the grid has a width.
- Variants must be created inside a parent frame, or they land on top of each other at the
  page's top level; the tool keeps them in a "Components" frame below the screens.
- `file.saveAs` renames the document after the file it saves to (a temp name showed up as the
  document name "0"); the tool saves under the final file name in a temp folder, then moves it.
- `node.create` texts default to 12 px; the tool makes them 16 unless a style says otherwise.
- Layer ids change when a `.fig`/`.penpot` file is opened, so `--on` edits find layers by name.
- Live app: it starts with `no open document` until `file.new` runs (`start` does that). The
  control token is read from `<control dir>/<PORT>.token` (`FIGCRAFT_CONTROL_DIR` moves the
  folder; the `FIGCRAFT_CONTROL_TOKEN` variable is ignored) and is sent with the first request
  only.
- Never hand a file from `tests/fixtures` to the app: tests copy it into a temp folder first.
