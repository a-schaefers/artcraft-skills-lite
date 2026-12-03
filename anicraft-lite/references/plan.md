# anicraft-lite plan words

A plan is lines; `#` starts a comment. Settings are `key=value` at the end of a line (a
value with spaces in quotes: `font="DejaVu Serif"`). Frames count from 1. `at=X,Y` is the
centre of an object, from the top left of the stage. `anicraft-lite check PLAN` reports
every mistake without running.

## Stage and output

| Line | Does |
|---|---|
| `stage WxH [fps=24] [frames=N \| seconds=S] [background=#rrggbb\|none]` | the picture size (default 640x480), speed and length. Without frames/seconds the animation is as long as its last change. `none`: see-through PNG frames, sprite sheets, WebP, APNG and Lottie (GIF and MP4 can't be see-through) |
| `output [scale=1] [loop=true\|false\|N] [columns=8] [padding=0]` | saving: scale every frame, how a GIF/WebP/APNG loops, sprite-sheet columns and the gap between frames |

## Objects

Each object line is one object on its own layer; later lines are in front. Common
settings: `at=X,Y`, `name=` (to animate it later with `on=NAME`), `rotate=DEG`,
`opacity=0-100`, `size=PERCENT` (starting scale; for text, `size` is the font size).

| Line | Settings |
|---|---|
| `rect WxH` | `color=` (fill, default #3080ff), `stroke=#rrggbb`, `thick=2`, `radius=` (round corners) |
| `ellipse WxH`, `circle R` | `color=`, `stroke=`, `thick=` |
| `star R` | `points=5`, `inner=0.5` (how deep the points are, 0.05-1), `color=`, `stroke=` |
| `polygon R` | `sides=6`, `color=`, `stroke=` |
| `line X0,Y0 X1,Y1` | `color=` (default black), `thick=3` |
| `path SVG-DATA` | `color=`, `stroke=`, `thick=` (e.g. `path M10 10 L90 10 L50 80 Z`; its own coordinates, so no `at=`) |
| `text WORDS` | `size=32`, `color=#000000`, `font=` (`fonts`), `bold=true`, `italic=true`; `\n` breaks a line |
| `image FILE` | `.png .jpg .svg`; `width=W` (png/jpg) or `size=PERCENT` |

There is no stroke unless you give `stroke=`.

## Animation (the object above, or `on=NAME`)

Every line takes `frames=A-B` (default: every frame) and `ease=` (Linear, Smooth, or
Quad/Cubic/Quart/Quint/Sine/Back/Circ/Bounce/Elastic + In/Out/InOut; short: in, out,
inout, bounce, elastic, back). One ease per property per object: the last one given wins.
Before a change starts, the property holds its starting value (or `from=`).

| Line | Does |
|---|---|
| `move to=X,Y [from=X,Y]` | travel (the centre) |
| `spin [turns=1 \| degrees=360]` | turn, added to the current angle (negative: the other way) |
| `scale to=P [from=P]` | grow/shrink, percent of the drawn size; `to=5,100` scales width and height apart (a coin flip) |
| `fade to=0-100 [from=]` | opacity |
| `tint to=#rrggbb [amount=100]` | colour wash |
| `brightness to=-100..100` | darker/lighter |
| `shake [amount=6]` | jitter in place (uses position: not at the same time as a move) |
| `morph SHAPE SIZE [at=] [color=]` | the object (rect/ellipse/circle/star/polygon) turns into this shape (a shape tween); needs `frames=`; such an object can't also move, spin, scale, fade or have an effect |
| `effect glow\|shadow\|blur\|bevel [color=] [blur=8] [strength=100] [distance=4] [angle=45]` | a filter on the object (several allowed) |

Changes of the same property on one object must not overlap in time (`move` 1-12 then
`move` 13-24 is fine; `shake` during a `move` is not: use a second object or later frames).

## Frame by frame

```
frame 1
circle 10 at=16,32 color=#ff0000
frame 2
circle 10 at=32,32 color=#00ff00
frame 3 keep=true
text 3 at=10,10
frame end
```

Everything drawn after `frame N` goes into frame N of one "frames" layer (it lasts until
the next frame line). `keep=true` copies the previous frame first. `image FILE` works in
frames too (a sprite from separate pictures). Animation lines don't apply to these
drawings. `frame end` returns to normal objects (in front of the frames).

## Any AniCraft command

`step ID key=value ...` or `step ID {json}`: parameter names are checked against
`anicraft-lite params ID`. Saving/exporting steps are refused (OUT decides). Coordinates
in AniCraft commands are top-left based and frame numbers inside them start at 0.
