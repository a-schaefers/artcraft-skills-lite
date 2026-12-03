<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a photocraft/ -->
<!-- app: PhotoCraft 0.23.1 (e83520e2f) -->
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

12. **The app is sandboxed (Flatpak).** It can read and write your home folder and `/tmp`
    only. `photocraft-lite` handles this for you; other paths fail.

13. **A steps file is checked whole before anything runs.** `run`, `do` and `check` list
    every unknown command, unknown param and broken line at once, with a guess at what you
    meant. Rewrite those lines and run again. Never write code (Python, sed) to repair a
    steps file: a 9B model that did spent its whole time limit on it.

14. **There is no export step.** OUT's extension decides how `run` saves: `.pcraft` keeps the
    layers, `.png`/`.jpg`/`.webp` are flat. An `export`, `save` or `render` step is refused.

15. **Values with spaces**: the last `key=` on a line takes the rest of it (`mode=Soft Light`);
    quote the others: `name="Sky Fill" opacity=0.7`. Lists and numbers are written as JSON:
    `points=[[316,200]]`, `opacity=0.7`.

16. **`border` flattens the picture** (so a look can't tint it): put it last, and save to
    `.png`/`.jpg`. A `.pcraft` after `border` has one layer.

17. **A word after `image.trim` (or a free rotate, or crop to content) is refused**: the size
    can't be known before running. Put words first, or use two runs.

18. **`place` reads only your home folder and `/tmp`** (the Flatpak sandbox). Copy a logo from
    elsewhere first.

19. **An existing OUT is refused** unless you add `--replace` (an input never is, even with
    it): remaking your own preview after a fix needs it. `batch` skips outputs that exist.
