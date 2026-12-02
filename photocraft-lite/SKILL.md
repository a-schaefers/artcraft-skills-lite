---
name: photocraft-lite
description: Edit pictures with PhotoCraft (ArtCraft's Photoshop-like app, Flatpak on Linux) through one small tool, photocraft-lite. Use when the user asks to edit, cut out, recolor, add a background, glow, shadow, filter, caption, resize or convert a picture, or mentions PhotoCraft.
---

# PhotoCraft (lite)

You edit pictures by running the `photocraft-lite` tool in the shell. It prints a few
plain lines and exits 0 on success, 1 on failure. If `photocraft-lite` is not found,
run `python3 <this skill's folder>/scripts/pc.py` instead: same commands.

## Rules

1. Never overwrite the user's picture. Always save to a new file name.
2. Work without a window (`run`) unless the user wants to watch the app.
3. Check every result (`stats`, `probe`, or look at it if you can see images).
4. One command at a time when unsure. If a step fails, read the error, fix only that step.
5. Do not guess command names or parameters: use `find` and `params`.

## The tool

```
photocraft-lite help                     all commands
photocraft-lite find WORD                command ids containing WORD
photocraft-lite params ID                the parameters of one command
photocraft-lite stats FILE               size, transparency, colours in a 3x3 grid
photocraft-lite probe FILE X,Y [X,Y...]  colour at points
photocraft-lite seeds FILE               points inside a flat background (for cutouts)
photocraft-lite run IN OUT STEPS         edit without a window, save OUT
photocraft-lite export IN OUT            flat copy, e.g. .pcraft to .png
```

STEPS is a `.json` file or the JSON in single quotes: a list of `[command, params]` pairs.
OUT ending `.pcraft` keeps the layers for later changes; `.png`/`.jpg` is flat.

## How to do a job

1. `stats IN` to learn the size and where the colours are. `probe IN X,Y` for exact colours.
2. Pick recipes from `references/recipes.md`. Copy their steps into one STEPS list.
   Put the points you measured in step 1 into them.
3. `run IN OUT.pcraft STEPS`. On `FAILED at step N`: fix step N, run again (nothing was saved).
4. `export OUT.pcraft OUT.png`, then `stats OUT.png` (or look at it). Compare with step 1.
5. Tell the user the new file names and what changed. Mention anything that did not work.

All coordinates are pixels of the ORIGINAL picture, so resize LAST (recipe "Resize").

## Watching it live (only if asked)

```
photocraft-lite start            open the app (once)
photocraft-lite open FILE        show the picture in it
photocraft-lite do STEPS         run steps there (same STEPS as run)
photocraft-lite layers           list layers, top first
photocraft-lite shot FILE.png    screenshot, to check your work
photocraft-lite save OUT         save (.pcraft or .png)
photocraft-lite quit             close the app (unsaved work is lost)
```

Live steps that fail leave the earlier steps applied; undo one with `do edit.undo`.

## Before you start, read

- `references/recipes.md`: tested step lists for common jobs.
- `references/gotchas.md`: mistakes this app punishes. Read it once per job.
