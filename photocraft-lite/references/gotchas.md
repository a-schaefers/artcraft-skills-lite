<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a photocraft/ -->
<!-- app: PhotoCraft 0.23.1 (45066c482) -->
# Gotchas

Each one below happened while testing PhotoCraft 0.23.1. PhotoCraft is early alpha:
`ok` only means the command ran, not that the picture looks right. Check every result.

1. **Remove Background (`layer.removeBackground`) is unreliable.** On a drawing it deleted a
   pink hat and a white shirt along with the grey background. Use the "Cut out" recipe
   (`seeds` + magic wand) instead.

2. **A cut-out renames the layer.** When the first layer (called "Background") gets a mask, it
   becomes "Layer 0". Rename it AFTER the cut-out, never before.

3. **Resizing leaves no layer selected.** In the open app, the next layer command fails with
   "no active layer". Put `layer.selectTop` after `image.imageSize`, or resize last.

4. **Stamp Visible skips clipped adjustments.** `layer.stampVisible` (Painterly) ignores
   adjustment layers made with `clipToPrevious=true`: a recolor done that way vanishes in
   the painterly layer. Do recolors after Painterly, without `clipToPrevious`.

5. **Colour picks look at every layer by default.** `select.colorRange` samples the whole
   picture unless `sampleAllLayers=false`; then it samples the selected layer only.
   Select the right layer first (`layer.select`).

6. **Adjustment layers change everything below them**, unless a selection was active when
   they were made (it becomes their mask). Make the selection first.

7. **A loose outline grabs neighbours.** A lasso a few pixels too wide copied bits of the
   surroundings, and their glow showed as a pale shape. Intersect the outline with the
   object's colour (see "Glow" recipe).

8. **`select.deselect` fails when nothing is selected**, e.g. right after
   `layer.layerMask.revealSelection`, which uses the selection up. Leave it out there.

9. **Names must be unique.** `layer.select name=...` picks the first match. Give every
   layer you make its own name.

10. **Text size is in points**, not pixels, and too big a caption still says `ok`: its
    edges are cut off, which `stats` can't show. `run` prints `warning: line N: the text runs
    off the picture` with a `size` that fits. Never ignore that warning.

11. **Live mode keeps the steps before an error.** In `do`, the steps before a failed one stay
    applied. Undo with `do edit.undo`, one step at a time. `run` never saves after a failure.

12. **The Flatpak is sandboxed.** It can read and write your home folder and `/tmp` only;
    other paths fail. Installed another way (AppImage, package, .tar.gz) it reads any path you
    can. Either way the open app writes only in your home folder: `save` and `shot` elsewhere
    go through `~/.cache/photocraft-lite/out` and are moved. `photocraft-lite` handles this.

13. **A steps file is checked whole before anything runs.** `run`, `do` and `check` list
    every unknown command, unknown param and broken line at once, with a guess at what you
    meant. Rewrite those lines and run again. Never write code (Python, sed) to repair a
    steps file: a 9B model that did spent its whole time limit on it.

14. **There is no export step.** OUT's extension decides how `run` saves: `.pcraft` keeps the
    layers, `.png`/`.jpg`/`.webp` are flat. An `export`, `save` or `render` step is refused, and
    so is every real command that writes a file of its own (`file.saveACopy`, `layer.exportAs`,
    `file.export.*`, `ui.screenshot`...) or runs other steps (`file.automate.batch`,
    `actions.play`): `file.saveACopy` once replaced an existing picture before a later step
    failed, and `run` said nothing was saved. In `do`, so are `ui.menu.invoke id=file.saveACopy`
    and a save shortcut (`ui.key keys=Ctrl+S`). A param called `output` or `out` is fine when it
    names no file (`select.refineEdge output=layerMask`, `path.convertPoint out=[1,2]`).
    A step that names a file it would write (`path=new.png` on a command that doesn't read
    files) is refused too, and a file a step reads (`mapPath=map.png`, a LUT's `file=`) is an
    input: OUT can't be it, even with `--replace`.

15. **Values with spaces**: the last `key=` on a line takes the rest of it (`mode=Soft Light`);
    quote the others: `name="Sky Fill" opacity=0.7`. Lists and numbers are written as JSON:
    `points=[[316,200]]`, `opacity=0.7`.

16. **`border` flattens the picture** (so a look can't tint it): put it last, and save to
    `.png`/`.jpg`. A `.pcraft` after `border` has one layer.

17. **A word after `image.trim` (or a free rotate, or crop to content) is refused**: the size
    can't be known before running. Put words first, or use two runs.

18. **With the Flatpak, `place` reads only your home folder and `/tmp`** (its sandbox). Copy
    a logo from elsewhere first. Another install reads any path you can.

19. **An existing OUT is refused** unless you add `--replace` (an input never is, even with
    it): remaking your own preview after a fix needs it. `batch` skips outputs that exist.
    A picture the steps read (`place logo.png`) is an input too, and so is the picture open in
    the app for `save`.

20. **A redaction on its own layer can be undone.** A pixelated copy on top of the picture
    left the face in the layer below: deleting the top layer of the `.pcraft` gave it back.
    `redact` now merges the visible layers into one (hidden layers are deleted) and pixelates
    that, so no layer keeps what it hides. Put it after the edits you want kept as layers.
    The file also kept copies outside the layers: the photo's EXIF (a camera puts a small
    thumbnail of the whole photo in it, face and all) and XMP (`xmp:Thumbnails`, the same) in
    every format, `.jpg`/`.png`/`.webp`/`.tif`/`.psd` included, and saved channels (a channel
    copied from Red is the photo in grey) in `.pcraft` and `.psd`. After a `redact`, `run` and
    live `save` drop the metadata, every saved channel and the Quick Mask from whatever they
    save, and say so (`dropped the picture's metadata`, `deleted 1 saved channel(s)`). Save
    a selection you need again after the redact, not before. A pattern defined from the photo
    (a pattern fill layer or a Pattern Overlay puts it in the document) is that area too, in
    `.pcraft` and `.psd`: every pattern goes (`dropped 1 pattern(s)`). Anything else in the
    file that still holds pixels outside the merged layer refuses the save (`redact can't
    clear ...`, nothing was saved). History and snapshots are never saved in the file.

21. **History brings a redaction back; a caption after it is not a copy.** After `redact`,
    `history.selectState state=0`, two `edit.undo`, or `history.selectSnapshot` of a snapshot
    taken before it put the face back, and the save still said the redaction was clean. Steps
    that reach history, snapshots or the clipboard (`history.*`, `edit.undo`/`redo`/`fade`/
    `paste`, `edit.fill contents=history`, `file.revert`, `paint.historyBrush`, `actions.play`,
    `file.scripts.browse` ...) are refused after a redact line, and in the open app after any
    `do` that redacted; so is a step that reads IN again (`place IN`). Put them before the
    redact. Behind that, `run` makes a redacted picture in parts: the steps after the redacts
    run in a new photocraft-cli on the scrubbed .pcraft, where no history holds the original,
    and the saved area is compared with IN before anything is written (`the redacted area ...
    shows the original picture again`, nothing was saved). The first fix of 20 refused every
    caption or logo after a redact (their own cache and source counted as leftovers): only the
    stores the picture had when it was redacted count now (the open app saves a copy at each
    redact to know them).
