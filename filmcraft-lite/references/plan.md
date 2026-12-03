<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a filmcraft/ -->
<!-- app: FilmCraft 0.21.0 (1d72183db) -->
# Every plan word and setting

A plan is one thing per line: a word, then its file or words, then `key=value` settings
at the end of the line. A value with spaces goes in quotes (`font="DejaVu Sans"`, or a
whole text with `=` in it: `text "E=mc2"`). Times are seconds (`75`, `2.5`) or minutes
(`1:15`). Pictures are measured in pixels of the finished video, from its top-left corner.
`make` checks everything first and names each mistake with its line and a "did you mean".

## Clips: the main picture, played one after another

`clip FILE`

| setting | meaning |
|---|---|
| `from=` `to=` | the part of a video to use, in that file's own time (default: all of it) |
| `seconds=` | how long a picture shows (default 3); for a video, the length from `from` |
| `speed=` | percent: 200 is twice as fast (half as long), 50 is slow motion |
| `reverse=true` | plays it backwards (its sound too) |
| `freeze=S` | holds its last frame S seconds more |
| `mute=true` | no sound from this clip; `volume=-6` is quieter (dB), `volume=6` louder |
| `fit=` | `fit` the whole picture (bars if the shape differs; default), `fill` (crop the middle, no bars; add `pan` to move across), `blur` (the whole picture over a blurred copy of itself: no black bars), `none` (original pixel size) |
| `zoom=` | percent of the fitted size: `zoom=120`, or `zoom=100-150` to push in over the clip (`150-100` pulls out) |
| `pan=` | `left`, `right`, `up` or `down`: travel across the zoomed picture (zooms to 120 when no zoom is given). With `zoom`, this is a Ken Burns move for pictures |
| `rotate=` | degrees, clockwise |
| `flip=` | `horizontal` (mirror) or `vertical` |

## Between clips

- `dissolve S`: a cross-fade of S seconds at every cut.
- `fade S`: from black at the start and to black at the end (sound fades too).
- `transition NAME after=1 for=0.5`: a named transition after clip line 1 (`after=1,3`,
  default `all` cuts). Short names: `dissolve`, `black`, `white`, `flash`, `zoom`,
  `glitch`, `wipe`, `slide`, `push`, `whip`, `spin`, `blur`; any other transition from
  `filmcraft-lite effects WORD` by its full name (`transition Page Peel`). Its settings
  go on the line too (`transition Dip to Color color=#ff0000`).

## Effects

`effect NAME on=TARGETS SETTING=VALUE ...`

- NAME: any video or sound effect (`filmcraft-lite effects blur` finds names;
  `filmcraft-lite effects "Gaussian Blur"` lists its settings with ranges and choices).
- `on=`: `all` clips (default), clip lines by number (`on=2`, `on=1,3`), or `text1`,
  `overlay1` (picture effects), `music1`, `voice1` (sound effects). A sound effect on a
  clip changes that clip's sound.
- A number setting takes `FROM-TO` to animate it over the target: `blurriness=0-40`.
  Choices take their name (`dimensions=Horizontal`), colours `#rrggbb`, switches `true`.
- `area=X,Y,W,H`: only that part of the picture (left, top, width, height in pixels);
  `shape=ellipse` for a round area; `follow=true` tracks what is in the area through the
  clip (a face, a sign); `invert=true` applies the effect everywhere except the area.

Some effects: Gaussian Blur, Mosaic (pixelate), Black & White, Brightness & Contrast,
Color Grading, Vignette, Noise (grain), Sharpen, Camera Shake, RGB Split, Glint, Lens
Flare, Light Leaks, Echo Glow, Replicate (a grid of copies), Mirror, Posterize Time,
Strobe Light, Warp Stabilizer. Sound: Studio Reverb, Analog Delay, Pitch Shifter
(`semitones=-5`), Distortion, DeNoise, Enhance Speech, Highpass, Lowpass.

## Colour

`grade LOOK on=TARGETS`: `warm`, `cool`, `vintage`, `fade`, `bw`, `noir`, `sepia`,
`vivid`, `teal-orange`, or a FilmCraft preset name (`filmcraft-lite looks`: Night
Exterior, Cross Processed, Cold Mono ...). `on=` takes clip and overlay numbers
(default all clips). A look has no strength setting.

## Overlays: a second picture on top

`overlay FILE` (a video or a picture, over the clips, under the text)

| setting | meaning |
|---|---|
| `at=` `for=` | when it shows in the new video (default: from 0, to the end or its own end) |
| `from=` `to=` | the part of an overlay video to use |
| `where=` | `top-left`, `top`, `top-right` (default), `left`, `middle`, `right`, `bottom-left`, `bottom`, `bottom-right`, or `full` |
| `size=` | percent of the video's width (default 30; never taller than the video) |
| `opacity=` | 0 to 100 |
| `key=` | `green` or `blue` (green screen), a colour `#00ff00`, `black` (drops dark parts) or `white` (drops light parts) |
| `blend=` | a blend mode: Screen, Multiply, Overlay, Soft Light, Difference ... |
| `volume=` | its sound in dB; without it the overlay is silent |
| `rotate=` | degrees |

## Sound

- `music FILE from=S at=S volume=DB fade=S duck=true`: `from` is where in the song,
  `at` where in the video; cut at the video's end with a 1 s fade (`fade=0`: none).
  `duck=true` lowers it while voice lines or the clips' own sound play.
- `voice WORDS at=S voice=basic-female pace=1 pitch=default volume=DB`: text to speech.
  Voices: `filmcraft-lite voices` (basic-female, basic-male are always there). `pace`
  0.5 to 2, `pitch` extra-low, low, default, high, extra-high. `[pause 1s]` in the words
  pauses. The `ok` line says where it ends.
- `loudness -14`: the whole mix to this loudness (LUFS) when saving: -14 for the web,
  -16 for podcasts, -23 for broadcast.

## Words on the picture

- `text WORDS at=S for=S where=top|middle|bottom size=PX color=#ffffff font=NAME box=true
  in=ANIM out=ANIM`: white bold text with a black outline, centred. Too wide: made smaller
  to fit (the `ok` line says so). `box=true` puts it on a dark box. `in`/`out`:
  `typewriter`, `pop`, `fade`, or any transition name. Fonts: `filmcraft-lite fonts`.
- `subtitles FILE.srt size=PX color=#ffffff where=bottom box=true font=NAME`: a subtitle
  file, burned into the picture. One subtitles line per plan.

## The whole video

- `size 1080x1920` and `fps 30`: default is the first video's (else 1920x1080, 30).
- `quality high|medium|low`: for `.mp4` (default medium).
- `step ID key=value ...` or `step ID {json}`: any FilmCraft command, after everything
  else is built. Names stand for what the plan made: `$clip1` (picture), `$audio1` (its
  sound), `$music1`, `$text1`, `$overlay1`, `$voice1`. `filmcraft-lite find WORD` and
  `filmcraft-lite params ID` look commands up.
