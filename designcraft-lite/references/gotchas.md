<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a designcraft/ -->
<!-- app: DesignCraft 0.22.0 (1cb148f92) -->
# Gotchas (met in testing, DesignCraft 0.22.0)

The plan words handle all of these. They matter when you write `step` lines.

- **`type.para` / `type.char` need a selection.** Without one:
  `FAILED at line 3: command `type.para` is not available right now: select text or a text frame`.
  Put `step selection.set ids=["$a"]` (a frame with `name=a`) before it.
- **`align` has no `justify`.** `type.para: align: unknown variant `justify`, expected one of
  `left`, `center`, `right`, `leftJustified`, ...`. The plan word `align=justify` already means
  `leftJustified`.
- **Fill and stroke take swatch names, not hex.** The app answers
  "fill: no swatch named `#ff0000`; create one with `swatch.create`". In a plan, `#rrggbb` works
  (the tool makes the swatch); in a step, use a `color NAME #rrggbb` line and `fill=NAME`.
- **`text.thread` needs two of three:** `FAILED at line 2: text.thread: give two of from, to and rect`.
  Use `story ... name=a` and `more a` instead.
- **`transform.set bounds=` does nothing** (no error). Move with `transform.move dx= dy=`, size with
  `transform.set width= height=`.
- **`file.place` puts text into the selected frame** and ignores `rect` for pictures (it uses
  `x`, `y`, `width` and the picture's own shape). Run `edit.deselectAll` first. `image` does all this.
- **New boxes get a 1 pt black stroke.** `box` sets `stroke=none` unless you give `stroke=`.
- **Inter has no Bold.** You get `note: Inter has no "Bold"; DesignCraft uses SemiBold`
  (preflight in the app: "Missing font style: Inter Bold (using Inter SemiBold)").
  Use `font=Source Sans 3` (no quotes needed) for a real bold, or another font `fonts` lists with bold
  (the Flatpak's Liberation Sans or Carlito).
- **Only the fonts in `fonts` exist:** the app's own (Inter, Source Sans 3, Source Serif 4, Noto
  Hebrew/Devanagari), plus, with the Flatpak, its runtime's (Liberation, DejaVu, TeX Gyre, Caladea,
  Carlito, Free*): fonts installed on the computer are not visible there. Any other install (AppImage,
  package, tarball) uses the computer's fonts instead, so the list differs per machine. The tool
  refuses one that is not in `fonts`: `font "Helvetica" is not installed; list them: designcraft-lite fonts`.
- **Autoflow starts on a new page.** A story set to flow fills its frame, then adds whole pages; it
  does not use the empty columns left on the current page. Put a `more` frame there yourself.
- **Small pictures print soft:** `warning: line 5: figure.png: effective 66 ppi (< 150)` on PDFs.
  Use a bigger picture or a smaller frame; PNG/JPG previews don't warn.
- **A many-page PNG/JPG writes OUT-1.png, OUT-2.png...**, so `make p.png` with `image p-1.png`
  would write over its own picture. Refused, even with `--replace`: `p-1.png is one of the input
  files ... (p.png has several pages, so it is saved one file per page: p-1.png, p-2.png)`. A
  `.designcraft` links its pictures, so they count as inputs for `edit` and `sheet` too.
- **Steps that write files are refused**, whatever their name: export/save/print steps, a path
  param naming a new file (`book.new path=...`), and steps met writing without saying so in their
  id: `links.copyTo` and `links.unembed` (write pictures into `dir`), `library.add`/`remove`
  (rewrite the open .dclib), `book.paginate` (saves the chapter files), `script.run` (runs any
  command, `file.saveACopy` too). They read `leave out "ID": REASON; only OUT is saved`. Reading
  steps (`file.place`, `place.load files=[{path}]`, `style.load`) pass, and their files count as
  inputs, so OUT can't be one of them.
- **The open app:** with the Flatpak, killing the `flatpak` process alone leaves the window open;
  `quit` closes the whole process group that `start` began (any install). Never close DesignCraft windows you did not start.
