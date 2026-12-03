<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a cadcraft/ -->
<!-- app: CADCraft 0.21.0 (8c0f7658a) -->
# cadcraft-lite gotchas (met in testing, CADCraft 0.21.0)

1. **A PDF's plot scale is not what it looks like.** CADCraft's `plot` ignores `scale` unless
   `fit` is false, and reads `scale: "1:50"` as paper units per *raw* drawing unit, the paper
   unit being mm on ISO papers and inches on ANSI/ARCH ones. A 10 x 6 m drawing (units m) at
   "1:50" on A3 came out 0.2 mm wide; an inch drawing at "1:1" on A4 came out 4 mm wide. The tool
   works the number out itself from `units` and the paper, so `sheet A3 scale=1:50` is real 1:50
   (checked: 10 m -> 200 mm, 4 in -> 101.6 mm, 40 ft at 1:48 on ARCH D -> 254 mm).
2. **Linetypes must be loaded before a layer can use them**: `invalid parameters for
   layer.new: linetype DASHED is not loaded (load it with LINETYPE)`. The tool loads them all.
   The library is metric (ISO): at LTSCALE 1 a CENTER dash is about 32 units, so a 200 mm line
   looked solid. The tool sets LTSCALE so dashes are a few millimetres on paper.
3. **Colour names are only the 7 AutoCAD ones** (red yellow green cyan blue magenta white, plus
   black): `invalid parameters for layer: bad colour` for orange or gray. The tool maps grey,
   orange, brown, pink... to colour numbers and #rrggbb to `r,g,b`.
4. **Paper names**: `plot` refused the exact name its own plotter lists, `unknown paper size
   ISO A3 (420.00 x 297.00 MM)`, but takes `A3`, `Letter`, `Tabloid`, `ANSI B`, `ARCH D`.
5. **Dimension and text sizes are in drawing units**: the metric style's text is 2.5 units, so
   on a 10 m plan in mm the dimension text was 2.5 mm tall, invisible. Setting DIMSCALE (setvar,
   then `dimstyle.update`) did not change dimensions already drawn; `dimstyle.overrides {scale}`
   before drawing does. The tool sizes text and dimensions at the first annotation line: 2.5 mm on
   paper at the sheet scale, else about 1/100 of the drawing (`textsize H` overrides).
6. **An associative array swallows its source**: `arrayrect` made one anonymous block reference
   (`*U2`) holding the original circle, and a second array of that circle then `created: 0`.
   Laser and CNC software wants real circles, so the tool's `array` makes plain copies.
7. **Unknown handles are ignored silently**: `mirror {"handles": ["107"]}` on a handle that did
   not exist answered `{"handles": []}`, no error, and `move` of an erased handle answered
   `{"moved": 0}`. The tool keeps names for handles itself: after `explode` or `block` a name
   means the pieces or the block reference, a handle a raw step erased is dropped, and a name with
   nothing left stops with `has no objects left (erased or exploded?)`.
8. **`{last}` only works in `cadcraft-cli run --cmd`**, not over MCP: `handle: "{last}" is not
   an object handle (a hex string such as "1A2")`. Use names (and `$NAME` in step lines).
9. **Exporting PNG gives the dark canvas** (`save`/`export` to .png: average colour #212830).
   The tool renders PNGs with a white background instead.
10. **A reopened drawing is on its last current layer**: in an `edit` without a layer line, a new
    hatch landed on Notes and `erase layer:Notes` then deleted it. The tool starts edits on layer 0.
11. **Breaking a wall can renumber it**: after a door's `break` turned a closed wall open, a second
    break on that face replaced the polyline with new handles (100 became 111). The tool follows
    the handles `break` returns, so several openings in one wall work.
12. **SVG and PDF are pictures, not drawings**: converting the 131 x 95 mm plate to SVG and back
    gave 76 polylines 415 x 306 in size; a PDF read back gives paper-sized geometry on layers
    PDF_Geometry / PDF_Solid Fills. Keep DXF/DWG for anything that must stay exact.
13. **Read-back quirks**: arc angles come back in radians (the tool's `info` prints degrees); a
    centred text's insertion point is moved to its left baseline when the DXF is re-read (its
    alignment point keeps the position you gave, and `info` prints that).
14. **The live app**: CADCraft makes its own control token, `cadcraft-control-PORT.token`. The
    Flatpak writes it in the app's own runtime folder
    (`/run/user/UID/.flatpak/ai.storyteller.cadcraft/xdg-run/`), and there `flatpak run` returns at
    once with the app in its own session, so killing the launcher's process group does nothing.
    Installed any other way it is in `$XDG_RUNTIME_DIR` (else `~/.cache`; the app logs the path
    in the state folder's `app.log`; seen there with the 0.21.0 AppImage), and the process start
    launches is the app itself. The tool quits with the control channel's `app.quit`, then by the
    app's PID, and deletes the token file the app leaves behind.
15. **`cadcraft-cli convert` replaces an existing OUT without asking** (only inputs are guarded by
    `--in-place`). The tool refuses an existing OUT unless `--replace`.
16. **`insert FILE.dxf` reads the file at run time, and the save can then write over it**:
    `make lib.dxf "insert lib.dxf at=100,0" --replace` replaced lib.dxf with a drawing of one
    block reference to itself. The tool counts every file a plan reads (`insert FILE`, a raw
    step's `file=`/`path=`/`patternFile=`/`template=`) as an input, and refuses it as OUT.
17. **The headless app reads a step's relative `file=` from the folder the tool started in, not
    the plan file's folder**: with `sub/plan.txt` holding `step insert file=lib.dxf`, the app
    read `./lib.dxf` while the check looked at `sub/lib.dxf`. The tool now hands the app the
    absolute path it checked (beside the plan first, else the current folder).
18. **`dataextraction file=` (and `layout option=saveas path=`) writes over an existing file
    without asking**: a `t.csv` was replaced. The tool checks such files with OUT before
    anything runs: an existing one needs `--replace`, and an input is never one of them.
19. **A rotated corner-form `rectang` is skewed**: `{p1, p2, rotation: 30}` for 40 x 20 came out
    40 x 24.64 with area 119.62, and at rotation 90 it was not turned at all; the centre form
    `{p1, dimensions, center: true, rotation}` turns exactly (area 800). The tool always sends a
    turned rect in the centre form, its centre turned about the first corner.
20. **LISP and scripts write files**: `lisp {"code": "(open \"/tmp/x.txt\" \"w\") ..."}` and a `.scr`
    holding those lines (`script {path}`) wrote the file headless. The tool refuses such code (and
    `(command "saveas" ...)`, save lines in a script).
21. **Inserting a drawing reads its xrefs too**: `insert xr.dxf` brought in the layers of the
    drawings xr.dxf xrefs (`lib|Defpoints`). The tool reads an inserted DXF's xref and image paths
    (BLOCK records flagged 4, IMAGEDEF file names) and counts them as inputs.
