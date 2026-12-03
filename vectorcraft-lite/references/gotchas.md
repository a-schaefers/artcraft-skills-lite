<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a vectorcraft/ -->
<!-- app: VectorCraft 0.25.1 (513f45a44) -->
# vectorcraft-lite gotchas (met in testing, VectorCraft 0.25.1)

1. **New shapes take the last paint used.** VectorCraft's default is a white fill and a 1 pt
   black stroke, and every paint command also changes that default, so the next shape copied
   the previous one's look. The tool paints every shape itself: black fill, no stroke, unless
   the line says otherwise (`fill=none` for an outline only).
2. **Text boxes are line boxes, not letters.** `text.create` reports a box from the font's
   ascent to descent, so text centred by it sat too high. The tool measures an outlined copy,
   so `at=X,Y` is the middle of the letters and `width=` is the letters' own width.
3. **Some colour names work, most don't**: `red` is taken, `teal` fails with
   `bad color "teal"`. The tool turns 20 common names and `#abc` into `#rrggbb` first.
4. **A missing font is drawn in Source Sans 3 with only a warning** (`fonts that aren't
   available are drawn in the fallback font, Source Sans 3: Comic Sans`). The tool checks
   `font=` and `style=` against `fonts` before drawing. Which fonts exist depends on the
   install: the Flatpak sees only its own; a native VectorCraft sees your system's too.
5. **`recolor.apply` needs a selection** (`select artwork to recolour, or give a colour
   group`); the tool selects the named objects (or everything) first.
6. **`type.createOutlines` takes no ids** (`unknown parameter ids; the command takes no
   parameters`): it outlines the selection. The tool selects each text first.
7. **Subtract (Minus Front) cuts with whatever is in front**, by stacking order, not by the
   order you name them. The tool brings the cutting shapes to the front first.
8. **Rotation directions differ**: `object.rotate` turns counter-clockwise, `shape.*`
   rotation clockwise, gradient `angle` counter-clockwise (90 runs bottom to top). Plan
   words are clockwise; a gradient runs top to bottom unless `angle=` (0 = left to right).
9. **Text that doesn't fit an arc or box is cut off** (export note: `1 text object doesn't
   fit its frame: the text past the end of the frame isn't drawn in the export`). The tool
   warns at the line: make the text smaller or the radius/box bigger.
10. **Nothing stops art running off the canvas**, and a 3x3 colour grid can't show a cut-off
    edge. After drawing, the tool warns `NAME runs off the canvas at the right (box ...)`;
    for text add `width=` to fit it.
11. **`distribute` keeps the first and last in place**, so overlapping shapes got negative
    gaps (they piled up). Spread them first, or give `gap=N`.
12. **Exports replace existing files silently**, and several artboards come out as
    `NAME-ARTBOARD.ext`. The tool exports into a scratch folder and refuses an existing OUT
    (or any of its per-artboard files) unless `--replace`.
    The derived names once overwrote an input: `image ic-16.png` + `output sizes=16,32` saved to
    `ic.png --replace` wrote `ic-16.png` over the picture it had read. Now every file a job will
    write (sizes=, per-artboard names) is worked out before drawing and checked against every
    input (pictures, traced files, IN, files an SVG links to), and again with the names the app
    really used before anything is moved into place.
13. **EPS has no transparency**: `transparency is flattened into opaque art and images (EPS
    has none)`; shadows and opacity become flat pictures. Use PDF or SVG when they matter.
14. **The control token must be 64 hex characters** (`vectorcraft: control token must
    contain exactly 64 hexadecimal characters`), and every connection must send `auth` first
    (`authentication required`). `start` makes one and passes it in the environment only.
15. **Killing the wrong PID leaves the window open**: the Flatpak launcher's PID was gone
    while bwrap and the app ran on in its process group. `quit` kills the process group of
    the app that `start` launched, nothing found by name (natively that PID is the app itself).
16. **Text on a path hides the path** (`on=`): the path becomes the baseline and loses its
    paint. Draw a second copy if the curve should show.
17. **Traces keep the picture's background**: a trace came out as a full grey rectangle behind
    the art and covered the badge text round it. ImageTrace's `ignoreWhite`/`ignoreColor`
    leave it out for the colour presets, but Flat Logo (`preset=logo`) traced it anyway. The
    tool deletes the traced shapes in the corner colour that touch the edge (`background=keep`
    keeps them), and `look` then reports the result as mostly transparent.
    A JPEG's background was kept anyway (a green one stayed `#00aa01`, 0% transparent): the
    corner colour was read from PNGs only, and a JPEG's traced background is never one exact
    colour (`#3565cc` for `#3366cb`). The tool now reads other pictures' corner through the app
    and drops edge shapes within a few levels of it.
18. **`output sizes=` (and `size=`) with artboards of different sizes**: every artboard was
    scaled by the first one's long side, so a 48x48 artboard beside a 64x64 one came out 12x12
    and 24x24 for `sizes=16,32`. The tool now exports each artboard at its own scale
    (`a-16-NAME.png`).
19. **Raw steps that write files**: `step file.package` (copies the document into a folder) and
    `step links.unembed path=...` (writes the image's pixels) passed the old export/save/print
    check: only OUT may be written. Every `step`/`do` now goes through the shared writer check
    plus a list of VectorCraft writers whose description doesn't say "writes".
    Two more got past that first check: `step command.batch {"commands":[{"command":"document.export",...}]}`
    wrote its file (only the outer id was judged), and `step links.relink ... copy=true` copied the
    picture into the edited document's folder. The steps inside `command.batch` and `perspective.draw`
    are now checked as step lines, `copy=true` is refused, and so are `script.run`/`script.startup.run`.
