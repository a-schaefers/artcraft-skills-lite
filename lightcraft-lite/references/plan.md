<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a lightcraft/ -->
<!-- app: LightCraft 0.22.0 (84fad67b6) -->
# lightcraft-lite plan words

A plan is lines, applied top to bottom; `#` starts a comment. Settings are `key=value` at
the end of a line. `lightcraft-lite check PLAN` reports every mistake without running.

| Line | Does |
|---|---|
| `look NAME [strength=0-200]` | a LightCraft preset (`looks` lists them; 100 = as designed). Short names: warm, cool, vintage, fade, bw, noir, sepia, vivid, teal-orange, cinematic, moody |
| `profile NAME [amount=0-200]` | the base rendering (color, neutral, vivid, mono, film.*, cine.*...) |
| `CONTROL VALUE` | one slider. Short names: exposure (stops -5..5), contrast, highlights, shadows, whites, blacks, saturation, vibrance, texture, clarity, dehaze, vignette (-100..100), grain, noise (0..100), sharpen (0..150), temp (kelvin 2000..50000; higher is warmer), tint (-150..150). Any id from `controls`: `mixer.blue.sat -40`, `grading.highlights.hue 45`, `geometry.vertical 20`, `lensBlur.amount 50` |
| `auto` | LightCraft's automatic tone |
| `bw` | black and white |
| `wb MODE` / `wb temp=K tint=N` | white balance: asShot, auto, daylight, cloudy, shade, tungsten, fluorescent, flash, or custom |
| `crop WxH` | a shape, as written (4x5 portrait, 9x16 story, 16x9 wide, 1x1); `original`, `free` |
| `crop X0,Y0,X1,Y1 [angle=DEG]` | an exact crop, fractions 0-1 from the top left (a shape takes `angle=` too: the largest crop of it that fits, turned) |
| `straighten DEG` / `straighten auto` | level the picture (-45..45) |
| `rotate left\|right`, `flip horizontal\|vertical` | quarter turns, mirror |
| `area center\|top\|bottom\|left\|right [size=0.35] SETTINGS` | a local change: a soft circle in the middle, or a gradient from an edge (size = how far it reaches); a circle also takes `feather=0-100` (default 50, 0 = a hard edge) |
| `area X,Y,R [feather=] SETTINGS` | a soft circle at X,Y (0-1) with radius R (fraction of the long edge; no size=) |
| area SETTINGS | exposure, contrast, highlights, shadows, whites, blacks, temp, tint, texture, clarity, dehaze, hue, saturation, sharpness, noise; `invert=true` changes everything else |
| `heal X,Y [size=0.03]` | remove a spot (LightCraft picks the source) |
| `dust` | find and heal sensor dust |
| `curve master\|red\|green\|blue X,Y X,Y ...` | a tone curve, points 0-1 (S-curve: 0,0 0.25,0.2 0.75,0.85 1,1) |
| `grade shadows\|midtones\|highlights\|global HUE SAT [lum=]` | colour grading wheels (hue 0-360: 30 orange, 200 teal) |
| `size N` | long edge in pixels (enlarges too) |
| `size WxH` | exactly W by H; crops to that shape (inside the plan's own crop, after straighten/rotate) |
| `size percent=50` | scale (not with a size: `size 1080 percent=50` is refused) |
| `quality 1-100` | JPEG/WebP/AVIF quality |
| `watermark TEXT [where=bottom-right] [size=0.035] [opacity=0.7]` | text on the saved picture; where: top-left, top, top-right, left, middle, right, bottom-left, bottom, bottom-right |
| `metadata all\|copyright\|none` | what camera data to keep |
| `step ID key=value` / `step ID {json}` | any LightCraft command (`commands WORD`, `params ID`); its parameter names are checked |

Not allowed in a plan: `step app.export` and `step export.contactSheet` (OUT's ending and the size
lines decide saving), and the steps that change files beside the photo: `photo.rename`,
`photo.renamePreview`, `photo.moveToFolder`, `photo.saveMetadataToFile`, `photo.convertToDng`,
`photo.duplicate`, `photo.editExternal`, the `folder.create/rename/move/synchronize` steps,
`library.toggleAutoWriteXmp`, `library.xmpPreferences autoWrite=true`, `library.retrySidecars`,
`library.autoImport` and `library.import mode=move`. A step that writes a file (`keyword.export
path=...`) never writes over an input, and over an existing file only with `--replace`. Any other
step that would write or change a file (`merge.panorama previewPath=...`,
`library.smartPreviewsLocation path=...`) is refused; a file a step reads counts as an input.

`batch` goes on past a picture LightCraft can't read, then lists the failed ones and exits 1;
run it again after fixing them (saved pictures are skipped). OUTDIR must be in your home
folder or /tmp.
