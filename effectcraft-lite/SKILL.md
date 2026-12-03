---
name: effectcraft-lite
description: Make motion graphics with EffectCraft (ArtCraft's After Effects-like compositor, Flatpak on Linux) through one small tool, effectcraft-lite. Use for animated titles, lower thirds, logo reveals, ad and commercial bumpers, social-media promos (square, 9:16 stories), kinetic typography, animated text over video, glowing or blurred effects, sliding or spinning shapes, transparent overlays (.mov/.png) for a video editor, animated stickers, GIFs and PNG frame sequences for games - or when the user mentions EffectCraft or After Effects.
---

# EffectCraft (lite)

You make motion graphics by writing a PLAN (short lines of text) and running the
`effectcraft-lite` tool in the shell. It prints a few plain lines and exits 0 on success,
1 on failure. If `effectcraft-lite` is not found, run
`python3 <this skill's folder>/scripts/ec.py` instead.

## Rules

1. Never overwrite the user's files. Always save to a new file name.
2. Use only `effectcraft-lite`. Do not write your own Python, JavaScript or ffmpeg code.
3. When `make` reports problems, fix those lines in the plan file and run it again.
   Never write a program to repair or debug a plan: rewrite the plan.
4. Check every result with `info`, `look` or `sheet`.

## The tool

```
effectcraft-lite make PLAN OUT           build the plan, save OUT
effectcraft-lite check PLAN              report every mistake without running
effectcraft-lite info FILE               size, length, frame rate
effectcraft-lite look FILE SECONDS...    colours of the frame at each time (3x3 grid)
effectcraft-lite frame FILE SECONDS OUT.png   one frame as a picture
effectcraft-lite sheet FILE OUT.png [N]  N frames in one picture
effectcraft-lite templates               ready-made animations and their controls
effectcraft-lite effects [WORD]          effect names; an exact name lists its settings
effectcraft-lite fonts [WORD] | commands [WORD] | params ID
```

OUT's ending decides the file: `.mp4`, `.mov` (ProRes, for editors), `.webm`, `.gif`,
`.png` (one frame; add a line `still 2` for the time), a name with no ending (a folder of
PNG frames), or `.ecproj` (a project the user can open in EffectCraft).

## The plan

One thing per line; later lines draw on top. Settings are `key=value` at the end of the
line; a value with spaces goes in quotes. Times are seconds. `#` starts a comment.

```
comp 1080x1920 seconds=5 background=#0b1020
video ~/Videos/beach.mp4 size=fill
solid #000000 opacity=40
text NEW DROP size=180 animate=bounce at=0.3 glow=true
shape rect size=700x14 color=#ff3366 name=bar
move bar from=off-left to=540,1150 at=0.5 for=0.8
image ~/Pictures/logo.png size=25 where=top name=logo
effect Gaussian Blur on=logo blurriness=40-0 at=0 for=0.8
fade logo in
```

- `comp WxH [fps=30] [seconds=] [background=#]`, or `template ID control=value ...`
  first (`templates` lists them: lower-third, title-card, logo-reveal, kinetic-type,
  social-square, vertical-story, slideshow, text-orbit-3d). Lines after a template add
  layers on top of it.
- Layers (named text1, shape1, image1, video1, solid1 unless `name=`):
  `text WORDS`, `shape rect|rounded|ellipse|star|polygon`, `solid #RRGGBB`,
  `image FILE`, `video FILE`. They take `at=` `for=` (when they show), `where=`
  (middle, top, bottom-left, ... or X,Y pixels), `opacity=`, `shadow=true`,
  `glow=true`, `blend=Screen`. Text: `size= color= font= outline=#000000
  animate=typewriter|fade-up|bounce|tracking|scramble|blur|jitter|drop`.
  Image/video: `size=40` (% of the width), `size=fit`, `size=fill`.
- Animation: `move NAME from=WHERE to=WHERE` (also off-left, off-right, off-top,
  off-bottom), `scale NAME 0-100`, `spin NAME 0-360`, `fade NAME in|out|0-100`,
  `wiggle NAME [speed=3] [amount=20]`. All take `at= for=` and `ease=smooth|linear|in|out|hold`.
- `effect NAME on=LAYER setting=value`: any of 308 effects (`effects glow`); a FROM-TO
  value (`blurriness=40-0`) animates it over `at=`..`for=`.
- `transparent` (no background, for .png, folders and .mov), `still SECONDS`.
- `step ID key=value`: any EffectCraft command (`commands WORD`, `params ID`).

More: `references/plan.md` (every word), `references/recipes.md` (tested jobs),
`references/gotchas.md` (traps).

## A job, start to finish

1. For a user's video or picture: `effectcraft-lite info FILE` (size, length).
2. Write the plan to a file, then `effectcraft-lite make PLAN OUT`.
3. `effectcraft-lite info OUT` must print OUT's size and length. If it says "no such
   file", the job failed: read the error and fix the plan.
4. `effectcraft-lite look OUT 0.5 2` (or `sheet OUT /tmp/s.png` if you can see images)
   to check things appear when they should.

## The open app (when the user wants to watch)

`effectcraft-lite start` opens EffectCraft (its own window), `show PLAN` builds a plan
in it, `do ID key=value` runs one command, `save OUT` renders it (as make's OUT),
`quit` closes the app that `start` opened.
