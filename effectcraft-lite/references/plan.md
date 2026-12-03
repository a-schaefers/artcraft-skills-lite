<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a effectcraft/ -->
<!-- app: EffectCraft 0.26.0 (c9339144c) -->
# effectcraft-lite plan words

A plan is lines; `#` starts a comment. Settings are `key=value` at the end of a line (the
last one's value may have spaces, `title=Chief Baker`; others need quotes; `\n` in text
makes a new line). Times are seconds. Later
lines draw on top of earlier ones. `effectcraft-lite check PLAN [OUT]` reports every mistake (with OUT, its name too). An OUT
that exists is refused unless the command line has `--replace`.

## The canvas (first line)

| Line | Does |
|---|---|
| `comp WxH [fps=30] [seconds=] [background=#000000]` | the picture: 1920x1080 wide, 1080x1920 story, 1080x1080 square. Without `seconds`, it lasts as long as its video, else until the last layer ends + 0.5 s (at least 5 s). Without a comp line: 1920x1080 (with a note) |
| `template ID [control=value ...] [seconds=]` | a ready-made animation instead of a comp (`templates` lists IDs and controls). Control names: lower case, spaces as `_` (`bar_color=#ff3366`, `call_to_action="Shop now"`). Text controls take words, colour controls `#rrggbb`. `scale=150` makes it bigger (the lower third grows from its bottom-left corner, others from the middle). Its backdrop layer is deleted with `transparent`, a `video` line (which goes under it) or `background=none`. Templates are finished designs: change words and colours, add layers on top; for your own layout use `comp` |

## Layers

Every layer gets a name: `text1`, `text2`, `shape1`, `image1`, `video1`, `solid1`, or
`name=`. Animation and effect lines use it; a line can only use layers made above it.

| Line | Settings |
|---|---|
| `text WORDS` | `size=` (pixels, default height/10; shrunk with a warning if it would run off), `color=#ffffff`, `font=` (`fonts`), `bold=true`, `outline=#000000`, `animate=typewriter\|fade-up\|bounce\|tracking\|scramble\|blur\|jitter\|drop` (starts at `at`; typewriter/scramble 2 s, tracking 1.6, fade-up/bounce 1.5, blur/drop 1.4), `speed=2` (twice as fast) |
| `shape rect\|rounded\|ellipse\|star\|polygon` (circle = ellipse, square = rect) | `size=WxH` or `size=N` (default height/5), `color=#ffffff`, `outline=#` + `width=4` |
| `solid #RRGGBB` | the whole picture in one colour (use `opacity=` to darken a video under text) |
| `image FILE` | `size=40` (percent of the width, kept inside the height), `size=fit`, `size=fill`, `under=true` (below every layer above it) |
| `video FILE` | `size=fill` (default), `fit`, or a percent; its sound is kept; `under=true` (the default after a template); `loop=true` repeats a video shorter than the comp, `hold=true` freezes its last frame (without either, `make` notes the black after it) |

Shared settings: `at=0` (when it appears), `for=` (how long; default to the end, and
after it the layer is gone: `make` notes one that vanishes with nothing after it),
`where=` (`middle` default; `top`, `bottom`, `left`, `right`, `top-left`, `top-right`,
`bottom-left`, `bottom-right` put the layer's edge 6% of the width from the side and 8%
of the height from the top or bottom, and corner/side text is aligned to that side; or
`X,Y` pixels from the top-left: where the layer's middle goes, for text the middle of its
capital letters), `on=SHAPE` (text or a layer centred on another layer, and parented to
it: it moves, scales, spins and pulses with it), `with=LAYER` (parented only), `opacity=0-100`, `shadow=true`, `glow=true` (a white halo behind it) or `glow=#66ccff`, `blend=Normal|Multiply|Screen|Add|
Overlay|SoftLight|HardLight|Darken|Lighten|Difference|ColorDodge|ColorBurn`.

## Animation

All take `at=` (default: when the layer appears), `for=` (default 1 s; fade 0.5 s) and
`ease=smooth` (default; `linear`, `in`, `out`, `hold`).

| Line | Does |
|---|---|
| `move NAME from=WHERE to=WHERE` | slide; WHERE is a `where` name, `off-left`/`off-right`/`off-top`/`off-bottom` (just outside the picture), or X,Y. `from=left` is refused (it means inside the picture; you want `off-left`) |
| `scale NAME FROM-TO` | percent of its size (`0-100` pops in, `140-100` punches in) |
| `spin NAME FROM-TO` | degrees (`0-360` one turn, `-90-0` swings in) |
| `fade NAME in`, `fade NAME out`, `fade NAME FROM-TO` | opacity; `out` ends when the layer ends |
| `wiggle NAME [speed=3] [amount=20] [what=position\|rotation\|scale]` | drifts (speed: moves a second, amount: pixels/degrees/percent): its whole life, or only from `at` for `for` seconds when either is given |
| `shake NAME [at=] [for=0.4] [amount=] [speed=18]` | a quick jolt, as on an impact (amount default height/40) |
| `pulse NAME [amount=10] [speed=1] [at=] [for=]` | grows to 100+amount% and back, `speed` times a second, from `at` to the end (or for `for` s); layers made `on=`/`with=` it pulse too |
| `slam NAME [at=] [for=0.35] [from=400]` | crashes in: from 400% to 88% at 55% of the time, then settles at 100% |
| `blend NAME MODE` | blend mode, as the `blend=` setting |
| `effect NAME [on=LAYER] SETTING=VALUE ...` | any EffectCraft effect (`effects WORD`; `effects "Glow"` lists settings with ranges and choices). Default layer: the one on the line above. A `FROM-TO` number animates over `at`..`at+for`. Choices by their label (`operation="On Top"`), colours `#rrggbb`, points `X,Y`. A number far above the usual range gets a warning. On a video or picture, blurs that have "Repeat Edge Pixels" get it on, so the edges don't go dark |

## Output

| Line | Does |
|---|---|
| `transparent` | no background colour: OUT must be `.mov` (ProRes 4444), `.webm` (VP9 alpha), `.png` or a frames folder; `.mp4`/`.gif` are refused |
| `still SECONDS` | which frame a `.png` OUT is (default the middle one) |
| `step ID key=value` / `step ID {json}` | any EffectCraft command (`commands WORD`, `params ID`); layers by name. A step that writes or changes a file is refused: only OUT is saved. That is render, save, export, `path=` to a new file, a `folder=` or `outputDir=`; a script (`script.run`, `file.runScript`, start-up scripts, script panels and their windows) or an effect helper program; Content-Aware Fill (it writes PNG files) and logging; anything that adds or removes files in EffectCraft's own folders (installs, downloads, `templates.delete`, `storage.clear`, `edit.purge` of the disk cache; `edit.purge what=memory` is fine) or changes its settings (`prefs.set`, presets, shortcuts, workspaces, favorites, recent lists). A file a step reads (`file.import paths=[...]`) is an input, never OUT |

OUT: `.mp4` (H.264, with the video's sound), `.mov` (ProRes 422 HQ; 4444 with
`transparent`), `.webm`, `.gif` (at most 640 wide), `.png`, a name with no ending (a new
folder of `frame_00000.png`...), `.ecproj`.
