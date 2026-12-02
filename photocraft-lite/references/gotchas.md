# Gotchas

Each one below happened while testing PhotoCraft 0.23.1. PhotoCraft is early alpha:
`ok` only means the command ran, not that the picture looks right. Check every result.

1. **Remove Background (`layer.removeBackground`) is unreliable.** On a drawing it deleted a
   pink hat and a white shirt along with the grey background. Use the "Cut out" recipe
   (`seeds` + magic wand) instead.

2. **A cut-out renames the layer.** When the first layer (called "Background") gets a mask, it
   becomes "Layer 0". Rename it AFTER the cut-out, never before.

3. **Resizing leaves no layer selected.** In the open app, the next layer command fails with
   "no active layer". Put `["layer.selectTop", {}]` after `image.imageSize`, or resize last.

4. **Stamp Visible skips clipped adjustments.** `layer.stampVisible` (Painterly) ignores
   adjustment layers made with `"clipToPrevious": true`: a recolor done that way vanishes in
   the painterly layer. Do recolors after Painterly, without `clipToPrevious`.

5. **Colour picks look at every layer by default.** `select.colorRange` samples the whole
   picture unless `"sampleAllLayers": false`; then it samples the selected layer only.
   Select the right layer first (`layer.select`).

6. **Adjustment layers change everything below them**, unless a selection was active when
   they were made (it becomes their mask). Make the selection first.

7. **A loose outline grabs neighbours.** A lasso a few pixels too wide copied bits of the
   surroundings, and their glow showed as a pale shape. Intersect the outline with the
   object's colour (see "Glow" recipe).

8. **`select.deselect` fails when nothing is selected**, e.g. right after
   `layer.layerMask.revealSelection`, which uses the selection up. Leave it out there.

9. **Names must be unique.** `layer.select {"name": ...}` picks the first match. Give every
   layer you make its own name.

10. **Text size is in points**, not pixels. Read the `bounds` in the result of `type.create`
    and change `size` if the text is too big or small.

11. **Live mode keeps going on errors.** In `do`, the steps before a failed one stay applied.
    Undo with `do edit.undo`, one step at a time. `run` never saves after a failure.

12. **The app is sandboxed (Flatpak).** It can read and write your home folder and `/tmp`
    only. `photocraft-lite` handles this for you; other paths fail.
