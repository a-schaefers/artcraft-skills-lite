<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a vectorcraft/ -->
<!-- app: VectorCraft 0.25.1 (89be1ce0f) -->
# vectorcraft-lite plan words (VectorCraft 0.25.1)

A plan is lines, run top to bottom; `#` starts a comment. Settings are `key=value` at the end
of a line (the last one may hold spaces: `font=TeX Gyre Adventor`, or quote it). `check PLAN`
reports every mistake without drawing.

Positions and sizes are in canvas units (pixels; mm or inches on print canvases), `0,0` is the
top-left corner of the current artboard and y goes down. Font `size` and stroke `weight` are
points (on a pixel canvas 1 pt = 1 px). Angles are degrees clockwise.

Every drawn thing has a name: `name=N`, or automatic: the word and a number (`circle1`,
`rect2`, `text1`, `trace1`, `group1`, `sticker1`, `clip1`). Lines below it use the name; `all`
means every object, `ray*` every name starting with `ray`. A shape used up by `subtract`,
`unite`, `intersect`, `exclude` or `delete` is gone; the result keeps the first name.

## Canvas and pages

| Line | Does |
|---|---|
| `canvas WxH [unit=px\|mm\|in\|pt] [bg=#rrggbb]` | first line; `canvas 210x297mm` works too. Default 512x512 px, transparent |
| `canvas square\|instagram\|story\|hd\|youtube\|icon` | 1080x1080, 1080x1350, 1080x1920, 1920x1080, 1280x720, 1024x1024 px |
| `canvas a3\|a4\|a5\|letter\|poster\|card` | print sizes (mm or inches); PNGs from them are 300 ppi |
| `artboard NAME [WxH] [bg=#rrggbb]` | a new artboard right of the last (same size unless WxH); positions after it are inside it. The first `artboard` line before anything is drawn names the canvas instead |

## Shapes

| Line | Does |
|---|---|
| `rect X,Y W,H [radius=R]` | rectangle, X,Y its top-left corner; `rect W,H` is centred |
| `circle CX,CY R` | circle; `circle R` is centred |
| `ellipse CX,CY RX,RY` | ellipse; `ellipse RX,RY` is centred |
| `polygon CX,CY R [sides=6]` | regular polygon, a corner straight up; `sides=3` (or the word `triangle`) is a triangle |
| `star CX,CY R [inner=R2] [points=5]` | star, a point straight up; inner radius defaults to R/2 |
| `line X1,Y1 X2,Y2` | a line: black, weight 2, unless `stroke=`/`weight=` |
| `path DATA` | SVG path data: `M x y`, `L`, `H`, `V`, `C`, `S`, `Q`, `T`, `A`, `Z` (lowercase = relative) |

Style settings (shapes, and `style NAME ...` later):

| Setting | Does |
|---|---|
| `fill=#rrggbb\|none` | fill colour (default black). `#abc` and 20 names (red, white, navy, gold...) work too |
| `stroke=#rrggbb\|none weight=N` | outline colour and thickness (default: no outline) |
| `opacity=0-100` | see-through percent |
| `gradient=#a,#b[,#c...]` | gradient fill; top to bottom unless `angle=` (0 left to right, 90 bottom to top, -45 top-left to bottom-right); `radial=true` from the middle out |
| `dash=6,4` `cap=butt\|round\|square` `join=miter\|round\|bevel` | stroke details |
| `rotate=DEG` | turn it clockwise about its centre |
| `shadow=true\|#rrggbb` | a soft drop shadow |
| `name=N` | its name for later lines |

## Text

`text WORDS [settings]` — words need no quotes; `\n` starts a new line.

| Setting | Does |
|---|---|
| `at=X,Y` | where the middle of the letters goes (default: canvas centre). With `align=left` X is the left edge, `align=right` the right edge |
| `size=48` | points (0.1-1296) |
| `font=NAME style=STYLE` | `vectorcraft-lite fonts` lists families, `fonts NAME` its styles (Inter: Regular, Medium, SemiBold; Source Sans 3: Regular, Semibold, Bold, Italic) |
| `color=#rrggbb` | letter colour (default black) |
| `width=W` | sets the size so the letters are exactly W wide |
| `stroke=#rrggbb weight=N` | outlined letters (memes: white text, black stroke) |
| `tracking=200` | letter spacing in 1/1000 em |
| `opacity=` `rotate=` `shadow=true` | as for shapes |
| `arc=top\|bottom radius=R [center=X,Y]` | curved round a centre (default the canvas centre): top reads over the top, bottom along the bottom; R is the letters' inner edge, so both sit in the same ring |
| `on=PATHNAME` | along a drawn path (the path itself stops being visible) |
| `box=W,H` (with `at=X,Y` = top-left) | a paragraph wrapped in a W by H box |

## Pictures

| Line | Does |
|---|---|
| `image FILE [at=X,Y] [width=W]` | places a picture (embedded). Default: fitted inside the canvas, centred; at= is its top-left |
| `trace FILE [preset=NAME] [colors=N] [at=X,Y] [width=W]` | places the picture and turns it into vector shapes (a group). Presets: logo (Flat Logo), color (6 Colors), colors (16 Colors), bw (Black and White Logo), photo, lineart, sketch, silhouette, outline, gray, or any name from `traces`. `colors=N` traces N colours. The picture's background (its top-left colour, where it touches the edge) is left out; `background=keep` keeps it |

## Combining and arranging

| Line | Does |
|---|---|
| `unite A B ...` | one shape of all; keeps A's look |
| `subtract A B ...` | A with B (and the rest) cut out |
| `intersect A B` / `exclude A B` | only the overlap / everything but the overlap |
| `divide A B ...` | cut into all the pieces (a group) |
| `group A B ... [name=G]` | one group (move/align/effect it as one) |
| `clip A B ... with=SHAPE` | only what is inside SHAPE shows |
| `sticker NAME ... [border=12] [color=#ffffff] [shadow=true]` | a die-cut border round the art (text included), grouped with it as `sticker1` |
| `align NAME ... HOW [HOW] [to=canvas\|together\|NAME]` | HOW: left, hcenter, right, top, vcenter (or middle), bottom, center (both). Default to the canvas (current artboard); `together` to their joint box; NAME to that object (which stays). Text aligns by its letters |
| `distribute A B C ... horizontal\|vertical [gap=N]` | equal gaps between the first and the last (3 or more), or exactly N apart starting at the first |
| `move NAME ... by=DX,DY` / `to=X,Y` / `center=X,Y` | shift, put the top-left corner at X,Y, or put the centre at X,Y |
| `rotate NAME ... DEG [around=X,Y]` | clockwise, about each one's centre |
| `scale NAME ... PCT [PCT_Y]` | about the centre; strokes scale too |
| `flip NAME ... horizontal\|vertical` | mirror left-right or top-bottom |
| `order NAME ... front\|back\|forward\|backward` | stacking order (later lines draw on top) |
| `copy NAME [count=N] [by=DX,DY] [rotate=DEG] [around=X,Y] [name=B]` | N copies, each one step further; named NAME-2, NAME-3 ... (or B-2 ...). `copy ray count=11 rotate=30 around=256,256` makes a sunburst |
| `delete NAME ...` | remove |

## Changing

| Line | Does |
|---|---|
| `style NAME ... SETTINGS` | new fill, stroke, gradient, opacity, shadow... |
| `effect NAME ... KIND [key=value ...]` | a live effect. Kinds: shadow, glow, inner-glow, blur, feather, round (corners), roughen, zigzag, pucker, twist, scribble, tweak, offset, halftone, grain, extrude (3D), revolve, warps: arc, arch, bulge, flag, wave, fish, rise, fisheye, inflate, squeeze, warp-twist, shell-upper, shell-lower; or any id from `effects`. Settings and ranges come from `effects WORD` (shadow: x y blur opacity color) |
| `recolor [NAME ...] #from #to [#from #to ...]` | swap colours everywhere (or in NAMEs); `look` lists the colours a file uses |
| `outline [NAME ...]` | text becomes shapes (send logos to print without fonts); no names: all text |

## Saving

OUT's ending decides each file; `make PLAN a.svg a.png a.pdf` saves all three from one run.

| Line | Does |
|---|---|
| `output size=PX` | PNG/JPG long side in pixels (of each artboard) |
| `output scale=N` / `ppi=N` | pixels per canvas pixel / per inch |
| `output sizes=16,32,64` | one raster file per size: `a-16.png`, `a-32.png` ... (every raster OUT; with artboards `a-16-NAME.png`, each artboard's long side) |
| `output background=#rrggbb` | fill transparent parts of PNG/JPG (JPG is white otherwise) |
| `output quality=1-100` | JPG quality; WebP becomes lossy at that quality |
| OUT named `a@2x.png`, `a@3x.png` | 2 or 3 times the pixels |

With several artboards, SVG, EPS and every raster format save one file per artboard,
`a-NAME.ext`; PDF and AI save one page per artboard.

## Raw commands

`step ID key=value ...` or `step ID {json}` runs any VectorCraft command (`commands WORD`,
`params ID`). Parameter names are checked against VectorCraft's list. `$NAME` stands for a
drawn object's id (`ids=[$a,$b]`); `as=NAME` names the object the command makes. Save and
export commands are refused: OUT decides. So is any other command that writes or changes a file
(`file.package`, `links.unembed`, `links.relink copy=true`, a script, a `path=` to a file that doesn't
exist yet...), also inside `command.batch`'s steps: `leave out
"ID": REASON; only OUT is saved, and no other file is changed`. A file a reading step names
(`file.place path=pic.png`) counts as an input, never overwritten. `do` checks the same.
