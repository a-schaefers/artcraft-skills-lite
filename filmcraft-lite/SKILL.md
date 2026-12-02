---
name: filmcraft-lite
description: Make and edit videos with FilmCraft (ArtCraft's Premiere-like video editor, Flatpak on Linux) through one small tool, filmcraft-lite. Use when the user asks to cut, trim, join, speed up or slow down a video, make a slideshow from pictures and a song, add music or a title, make a GIF, take the sound out as MP3, or mentions FilmCraft.
---

# FilmCraft (lite)

You make videos by writing a PLAN (a short text file) and running the `filmcraft-lite`
tool in the shell. It prints a few plain lines and exits 0 on success, 1 on failure. If
`filmcraft-lite` is not found, run `python3 <this skill's folder>/scripts/fc.py` instead.

## Rules

1. Never overwrite the user's files. Always save to a new file name.
2. Use only `filmcraft-lite`. Do not write your own Python or ffmpeg code for the video.
3. Measure before you cut: `info` gives the length.
4. When `make` reports problems, fix those lines in the plan file and run it again.
   Never write a program to repair or debug a plan: rewrite the plan.
5. Check every result with `info` and `look` (or look at a `frame` if you can see images).

## The tool

```
filmcraft-lite info FILE                  length, size, frame rate, sound
filmcraft-lite look FILE SECONDS [...]    colours of the frame at each time (3x3 grid)
filmcraft-lite frame FILE SECONDS OUT.png save one frame as a picture
filmcraft-lite make PLAN OUT              build the plan, save OUT
filmcraft-lite export PROJECT.fcproj OUT  a saved project to a video
filmcraft-lite effects WORD               effect and transition names
```

OUT's ending decides how it is saved: `.mp4` (video), `.gif`, `.mp3`/`.wav`/`.m4a`/`.flac`
(sound only), or `.fcproj` (a project the user can open in FilmCraft). Not `.mov`/`.mkv`.

## The plan

One thing per line. Settings are `key=value` at the end of the line. Times are seconds
(`75`) or minutes (`1:15`). `#` starts a comment.

```
clip ~/Videos/holiday.mkv from=1:05 to=1:20
clip ~/Pictures/beach.jpg seconds=3
dissolve 0.5
fade 1
music ~/Music/song.mp3 from=30 volume=-8
text Day one at=0 for=3 where=bottom
```

- `clip FILE` lines play one after another. A video takes `from`/`to` (leave them out
  for all of it). A picture takes `seconds` (default 3). Also `speed=200` (percent),
  `mute=true`, `volume=-6` (dB), `fit=fill` (no black bars).
- `dissolve S`: cross-fade between clips. `fade S`: from and to black at the ends.
- `music FILE`: plays from `at=` (default 0), cut where the video ends.
- `text WORDS`: `at=`, `for=`, `where=top|middle|bottom`, `size=` (pixels), `color=#ffcc00`.
- `size 1080x1920` and `fps 30`: default is the first video's.
- `step ID {json}` or `step ID key=value`: any FilmCraft command (see recipes).

`make` checks every line before it runs anything and lists all the problems at once.

## How to do a job

1. `info` every input file: lengths, sizes, which have sound.
2. Pick a recipe from `references/recipes.md`. Write it to a file such as `plan.txt`
   with the real files (full paths, `~/...`) and times.
3. `make plan.txt OUT.mp4`. Each `ok` line says where a part landed in the video.
   On `FAILED`: fix the lines it names, run again (nothing was saved).
4. Check: `info OUT.mp4` (length and size as planned?) and `look OUT.mp4` at a time in
   each clip (black or wrong colours mean a wrong `from`).
5. Run `ls -l OUT.mp4` to see the file exists. Tell the user its name and what is in it.
   Mention anything that did not work. Never say it worked without steps 4 and 5.

## Watching it live (only if asked)

```
filmcraft-lite start           open the app (once)
filmcraft-lite show PLAN       build the plan in it
filmcraft-lite shot OUT.png    screenshot, to check
filmcraft-lite save OUT.fcproj save; then export it to make the video
filmcraft-lite quit            close the app (unsaved work is lost)
```

## Before you start, read

- `references/recipes.md`: tested plans for common jobs.
- `references/gotchas.md`: mistakes this app punishes. Read it once per job.
