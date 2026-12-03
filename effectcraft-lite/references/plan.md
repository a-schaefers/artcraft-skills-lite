# effectcraft-lite plan words

A plan is lines; `#` starts a comment. Settings are `key=value` at the end of a line (a
value with spaces in quotes; `\n` in text makes a new line). Times are seconds. Later
lines draw on top of earlier ones. `effectcraft-lite check PLAN` reports every mistake.

## The canvas (first line)

| Line | Does |
|---|---|
| `comp WxH [fps=30] [seconds=] [background=#000000]` | the picture: 1920x1080 wide, 1080x1920 story, 1080x1080 square. Without `seconds`, it lasts until the last layer ends + 0.5 s (at least 5 s). Without a comp line: 1920x1080 |
| `template ID [control=value ...] [seconds=]` | a ready-made animation instead of a comp (`templates` lists IDs and controls). Control names: lower case, spaces as `_` (`bar_color=#ff3366`, `call_to_action="Shop now"`). Text controls take words, colour controls `#rrggbb` |

## Layers

Every layer gets a name: `text1`, `text2`, `shape1`, `image1`, `video1`, `solid1`, or
`name=`. Animation and effect lines use it; a line can only use layers made above it.

| Line | Settings |
|---|---|
| `text WORDS` | `size=` (pixels, default height/10; shrunk with a warning if it would run off), `color=#ffffff`, `font=` (`fonts`), `outline=#000000`, `animate=typewriter\|fade-up\|bounce\|tracking\|scramble\|blur\|jitter\|drop` (starts at `at`, lasts about 1.5-2 s) |
| `shape rect\|rounded\|ellipse\|star\|polygon` | `size=WxH` or `size=N` (default height/5), `color=#ffffff`, `outline=#` + `width=4` |
| `solid #RRGGBB` | the whole picture in one colour (use `opacity=` to darken a video under text) |
| `image FILE` | `size=40` (percent of the width, kept inside the height), `size=fit`, `size=fill` |
| `video FILE` | `size=fill` (default), `fit`, or a percent; its sound is kept |

Shared settings: `at=0` (when it appears), `for=` (how long; default to the end),
`where=` (`middle` default, `top`, `bottom`, `left`, `right`, `top-left`, `top-right`,
`bottom-left`, `bottom-right`, or `X,Y` pixels: the centre, or for text the middle of its
baseline), `opacity=0-100`, `shadow=true`, `glow=true`, `blend=Normal|Multiply|Screen|Add|
Overlay|SoftLight|HardLight|Darken|Lighten|Difference|ColorDodge|ColorBurn`.

## Animation

All take `at=` (default: when the layer appears), `for=` (default 1 s; fade 0.5 s) and
`ease=smooth` (default; `linear`, `in`, `out`, `hold`).

| Line | Does |
|---|---|
| `move NAME from=WHERE to=WHERE` | slide; WHERE is a `where` name, `off-left`/`off-right`/`off-top`/`off-bottom` (just outside the picture), or X,Y |
| `scale NAME FROM-TO` | percent of its size (`0-100` pops in, `140-100` punches in) |
| `spin NAME FROM-TO` | degrees (`0-360` one turn, `-90-0` swings in) |
| `fade NAME in`, `fade NAME out`, `fade NAME FROM-TO` | opacity; `out` ends when the layer ends |
| `wiggle NAME [speed=3] [amount=20]` | shakes its position for its whole life (speed: shakes a second, amount: pixels) |
| `blend NAME MODE` | blend mode, as the `blend=` setting |
| `effect NAME [on=LAYER] SETTING=VALUE ...` | any EffectCraft effect (`effects WORD`; `effects "Glow"` lists settings with ranges and choices). Default layer: the one on the line above. A `FROM-TO` number animates over `at`..`at+for`. Choices by their label (`operation="On Top"`), colours `#rrggbb`, points `X,Y` |

## Output

| Line | Does |
|---|---|
| `transparent` | no background colour: `.png`, a frames folder and `.mov` (ProRes 4444) keep the see-through parts |
| `still SECONDS` | which frame a `.png` OUT is |
| `step ID key=value` / `step ID {json}` | any EffectCraft command (`commands WORD`, `params ID`); layers by name. Rendering and saving steps are refused (OUT's ending decides) |

OUT: `.mp4` (H.264, with the video's sound), `.mov` (ProRes 422 HQ; 4444 with
`transparent`), `.webm`, `.gif` (at most 640 wide), `.png`, a name with no ending (a new
folder of `frame_00000.png`...), `.ecproj`.
