<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a cadcraft/ -->
<!-- app: CADCraft 0.21.0 (8c0f7658a) -->
# cadcraft-lite plan words (CADCraft 0.21.0)

One thing per line, in order. `#` starts a comment; bullets and numbering are ignored.
Settings are `key=value` at the end of a line; a value with spaces may be quoted
(`title="Angle bracket"`), and the last setting on a line may run to its end unquoted.
`cadcraft-lite words WORD` prints one word's usage; `cadcraft-lite check PLAN` reports every
mistake in a plan at once.

## Points, names and targets

- A point is `X,Y` (`-10,2.5`), `@DX,DY` (from the last point of the plan) or `@LENGTH<ANGLE`
  (degrees counterclockwise from +X): `pline 0,0 @5000,0 @0,4000 @-5000,0 close`.
- `name=NAME` on any line that makes objects names them (letters, digits, `_`, `-`). A line
  can only use names made on earlier lines.
- NAMES (what changes act on) is `a` or `a,b,c`, or `all` (everything in model space), `last`
  (what the previous line made), or `layer:Cut` (everything on that layer; works on an
  existing drawing in `edit`).
- Every drawing line also takes `layer=NAME` (a layer made earlier) and `color=` for just
  that line's objects.

## Setup

| word | usage |
|---|---|
| `units` | `units mm\|cm\|m\|in\|ft` first; a new drawing is mm. In `edit`, the file's own units are kept (a units line only relabels them). |
| `layer` | `layer NAME [color=red\|1-255\|#rrggbb] [linetype=dashed] [weight=0.35]`: makes (or changes) the layer and draws the following lines on it. Colours: red yellow green cyan blue magenta white black grey lightgrey orange brown pink purple darkgreen darkblue darkred, an AutoCAD index 1-255, or #rrggbb. Linetypes (`names linetypes`): CENTER, DASHED, HIDDEN, DOT, DASHDOT, PHANTOM, BORDER, DIVIDE, ZIGZAG, FENCELINE1 and their 2/X2 variants (also dotted, dash, centerline, solid). Weight in mm. |
| `sheet` | `sheet A0..A6\|B3..B5\|Letter\|Legal\|Tabloid\|ANSI A..E\|ARCH A..E [portrait] [scale=1:50]`: the PDF paper (landscape unless portrait). `scale=` is paper:real (1:50, 1:100, 2:1); without it the drawing is fitted to the page. |
| `textsize` | `textsize H`: text and dimension height in drawing units. Default: 2.5 mm on paper at the sheet scale, else about 1/100 of the drawing's size. |
| `version` | `version 2000\|2004\|2007\|2010\|2013\|2018`: DXF/DWG version (default 2018). |

## Shapes

| word | usage |
|---|---|
| `line` | `line P P [P ...]`: separate line segments, point to point. |
| `pline` | `pline P P ... [close] [round=R] [width=W]`: one polyline; `round` fillets every corner. |
| `rect` | `rect X1,Y1 X2,Y2` or `rect X,Y size=WxH` (X,Y is the lower-left corner) or `rect X,Y size=WxH center`; `round=R`, `chamfer=D`, `angle=DEG` (turns it about its first corner, or about its centre with `center`; the size stays exact). Bare words (`center`, a pline's or walls' `close`, a sheet's `portrait`) may go anywhere on the line. |
| `circle` | `circle X,Y r=R` or `d=D`. |
| `hole` | `hole X,Y d=D`: a circle (same as circle; reads better for parts). |
| `holes` | `holes X,Y count=N pcd=D d=D [start=DEG]` (bolt circle: N holes on a pitch circle of diameter pcd round X,Y, the first at `start`, default 0 = +X) or `holes X,Y rows=N cols=N dx=D dy=D d=D` (a grid from X,Y). |
| `slot` | `slot X1,Y1 X2,Y2 w=W`: a rounded slot; the points are the centres of its round ends (overall length = distance + W). |
| `arc` | `arc X,Y r=R from=DEG to=DEG` (counterclockwise) or `arc P1 P2 P3` (through three points). |
| `polygon` | `polygon X,Y sides=N r=R [edge=true] [angle=DEG]`: r to the corners, or to the flats with edge=true (a nut across flats = 2r). |
| `ellipse` | `ellipse X,Y rx=A ry=B [angle=DEG]`. |
| `point` | `point X,Y`. |
| `text` | `text X,Y WORDS [h=H] [align=left\|center\|right\|middle\|TL..BR] [angle=DEG] [width=W]`: `\n` in WORDS (or width=) makes a paragraph text. |
| `leader` | `leader X,Y X,Y [X,Y] WORDS`: arrow at the first point, words at the last. |

## Buildings, sites and game maps

| word | usage |
|---|---|
| `walls` | `walls P P ... [close] t=200 [side=...]`: closed walls default to `side=out` (the points are the room's inside face, so the room keeps its exact size; `in` and `center` also work); open walls default to `side=center` (the points are the centre line; `left`/`right` too) and get end caps. |
| `door` | `door X,Y w=900 [angle=0] [swing=left\|right] [wall=NAME]`: hinge at X,Y; the opening runs from X,Y along `angle` for w; the leaf swings to the left (or right) of that direction. `wall=` cuts the opening out of the two nearest faces of those walls, closes it with jambs, and hangs the leaf from the face on its swing side, so the hinge may be on either face or the wall's centre line. |
| `window` | `window X1,Y1 X2,Y2 wall=NAME`: cuts the opening through the nearest two faces of those walls (the points may be on either face or the centre line) and draws a frame across the whole wall with a centre line. Without wall=: `window X1,Y1 X2,Y2 t=200`, a frame t deep to the left of X1,Y1 -> X2,Y2. |
| `grid` | `grid X,Y cols=N rows=N size=S` (or `w= h=` for oblong cells): grid lines from the bottom-left corner. |
| `tiles` | `tiles X,Y size=S rows=ROW\|ROW\|...`: one character per cell, the top row first; `#` is a wall (a solid filled square, runs merged), `.` `_` `-` or space is floor, any other character is a label in its cell. `fill=false` leaves walls unfilled. A frame goes round the whole map. |
| `north` | `north X,Y [size=S]`: a north arrow. |

## Notes and sheets

| word | usage |
|---|---|
| `dim` | `dim X1,Y1 X2,Y2 [offset=D] [aligned=true] [text=WORDS]`: horizontal when the points are further apart in X, else vertical; `offset` from the points to the dimension line, + above/right, - below/left (default 3 text heights above/right). `aligned=true` measures along the line (+ to its left). |
| `dims` | `dims NAMES [offset=D]`: overall width below and height on the left of their outline. |
| `dimradius` / `dimdiameter` | `dimradius NAME [at=X,Y]`: one per circle or arc named. |
| `dimangle` | `dimangle VX,VY X1,Y1 X2,Y2 [r=R]`: the angle at the vertex between the two points. |
| `hatch` | `hatch NAMES [pattern=ANSI31] [scale=S] [angle=DEG]` (closed objects; holes inside them stay open when they are part of NAMES or found as islands), or `hatch at=X,Y[;X,Y]` (pick inside the area). Patterns (`names patterns`): SOLID ANSI31-38 LINE NET NET3 DOTS DASH BRICK SQUARE CROSS EARTH GRASS HONEY ZIGZAG AR-CONC AR-SAND. Default scale follows the text size. |
| `titleblock` | `titleblock [title=] [by=] [date=] [number=] [material=] [company=] [scale=1:50]`: needs a sheet line. Draws a frame 10 mm inside the paper and a title box at the bottom right, on layer TBLOCK, centred on the drawing (run last, whatever its line). `scale=` is the sheet's plot scale (the same as `sheet ... scale=`; the two may not disagree). Without one the tool picks the standard scale that fits the whole drawing (1:1, 1:2, 1:5, 1:10, 1:20, 1:25, 1:50, 1:100...), and sizes text and dimensions for it even when they come before the lines that make the drawing bigger. The PDF then plots exactly that frame at the scale it prints in the box. |

## Changes

| word | usage |
|---|---|
| `move` | `move NAMES by=DX,DY` |
| `copy` | `copy NAMES by=DX,DY [count=N] [name=NEW]`: count copies, each by=DX,DY further. |
| `rotate` | `rotate NAMES angle=DEG [about=X,Y] [copy=true] [name=NEW]`: about defaults to their centre. |
| `scale` | `scale NAMES factor=F [about=X,Y] [copy=true]` |
| `mirror` | `mirror NAMES X1,Y1 X2,Y2 [keep=false] [name=NEW]`: the copy is named; originals stay unless keep=false. |
| `offset` | `offset NAME distance=D [side=out\|in\|X,Y] [name=NEW]`: a parallel copy outside/inside (or towards a point). |
| `array` | `array NAMES rows=N cols=N dx=D dy=D` or `array NAMES count=N center=X,Y [angle=360] [rotate=false]`: real copies (not an associative array), named NEW; the originals keep their names. |
| `fillet` / `chamfer` | `fillet NAME r=R`, `chamfer NAME d=D`: every corner of a polyline or rect. |
| `erase` / `explode` | `erase NAMES`; `explode NAMES [name=NEW]` (the pieces get the new name, and the old names now mean the pieces). |
| `block` | `block NAME from=NAMES [base=X,Y]`: the objects become a block (and one reference named NAME; their old names now mean that reference). |
| `insert` | `insert BLOCK at=X,Y [scale=S] [angle=DEG] [name=NEW]`, or `insert FILE.dxf at=...` (another drawing as a block; it is an input, so OUT can't be that file). |

## Checks

| word | usage |
|---|---|
| `measure` | `measure NAMES`: after drawing, prints count, size (width x height of the outline), radius, length (open shapes) or area and perimeter (closed ones). |
| `expect` | `expect NAME area= perimeter= length= width= height= radius= count= [tol=0.01]`: checked where it stands in the plan; a wrong value stops with `FAILED at line N: expected ..., got ...` and nothing is saved. |

## Raw commands

`step ID key=value ...` or `step ID {json}` runs any CADCraft command (`commands WORD`,
`params ID`). Parameter names are checked against CADCraft's list. A value `$NAME` becomes
the handle of the named object (or all its handles for a `handles` parameter):
`step dimlinear object=$plate at=[60,-15]`. Saving/exporting commands are refused: OUT's
ending decides the file. A file a step reads (`file=`, `path=`, `patternFile=`) is found beside
the plan, else in the current folder, and is an input (never OUT). A file a step writes
(`dataextraction file=`, `layout option=saveas path=`) is in the current folder, as OUT is, and
is checked like OUT: never an input, and an existing one needs `--replace`. Any other step that
may write or change a file is refused (lite's raw-step check: its name, its description, or a
file name given to a command that doesn't read files), and so are `lisp`, `script` and `appload`
code that opens files or runs a saving command (`(open F "w")` wrote a file headless). The xrefs
and images of a drawing a plan inserts, attaches or imports are inputs too.

## Output

`.dxf` `.dwg` `.dwt`: saved, then re-read and summarised (objects, layers, size). `.pdf`: the
sheet (default A4, fitted, landscape when the drawing is wide), at its exact scale. `.svg`:
CADCraft's SVG export. `.png`: a white-background picture, 2000 px on its long side.
