# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Agent skills for ArtCraft's apps, written for **small local models**: short SKILL.md, one
wrapper tool per app with plain output, tested recipes. Linux + Flatpak only. Skills:
`photocraft-lite` (PhotoCraft, Flatpak `ai.storyteller.photocraft`, tested with 0.23.1) and
`filmcraft-lite` (FilmCraft, `ai.storyteller.filmcraft`, tested with 0.21.0). Each is a
slimmed-down cut of the upstream midasmatterhorn/artcraft-skills (MIT, a sibling checkout
at `../artcraft-skills` is the reference for app internals); credit it in the README when
borrowing from it.

Conventions every skill follows (other tools, e.g. Workbench, rely on them): folder and
command named `<app>-lite`, SKILL.md well under 8 KB, `scripts/<x>.py` is the tool, it is
installed by `install.sh` (add new skills to its `all_skills` list).

There is no build or lint step. The tools are Python 3.11+, **standard library only**
(no Pillow; `fc.py` decodes PNG frames itself), so keep it that way.

## Tests

```sh
python3 -m unittest discover -s tests                       # headless, ~20 s
PC_LIVE=1 FC_LIVE=1 python3 -m unittest discover -s tests   # also the live apps (opens windows)
python3 -m unittest tests.test_fc.Headless.test_a_cut_keeps_only_the_part_asked_for  # one test
```

Tests run against the real Flatpaks and skip when one isn't installed. They assert on
exact output strings (error wording, `"  <subcommand>"` in help, `FAILED at step N` for
pc.py, `nothing was saved` for fc.py) and exact fixture colours, so changing message
wording means updating the tests. Fixtures are original generated media: `colors.mp4` is
4 s with one colour per second (red, green, blue, yellow; see `test_fc.py`'s docstring), so
`look` at a time proves which source second landed there. Don't commit copyrighted media;
the user's `~/Videos` files are fine for manual trials only.

## `photocraft-lite/scripts/pc.py`

- **Headless**: each call runs `flatpak run --command=photocraft-cli`. `run IN --cmd X
  --params JSON ... --out OUT` executes steps; `convert` flattens/exports; pixel checks
  convert to PAM and parse it in Python. `run` drops `ui.`/`app.` steps.
- **Live**: `start` launches the app with `--control-token-file`; state in
  `~/.cache/photocraft-lite/`; newline-delimited JSON-RPC over TCP, `auth` first.

## `filmcraft-lite/scripts/fc.py`

FilmCraft commands need ids from earlier results (`file.import` → item ids,
`timeline.place` → clip ids), and `filmcraft-cli run -` buffers all of stdin, so a static
step list can't chain them. So the model writes a declarative **plan** and `build()`
compiles it, reading ids as it goes.

The plan is **lines**, one item per line (`clip FILE from=1:05 to=1:20`, `text WORDS at=0`,
`step ID {json}` or `step ID key=value`), parsed by `parse_lines()`; the `KV` regex peels
settings off the line's end, so file names and text need no quotes. JSON object plans are
still accepted (for programs). The format and the checks come from 9B-model trials: a model
dropped the closing `]` of a JSON array, invented an `export` step and params, then spent
its time limit writing Python to debug its JSON. Hence `prepare()` (static) and
`check_media()` (after import: lengths, kinds, step ids and param names from the command
list, `$clipN` names) collect **every** problem into `Problems`, and `report()` prints them
all, sorted by line, with did-you-mean, before anything is built. Keep checks collecting,
never raising on the first problem. Export/save steps are refused: OUT's extension decides.

Pipeline:

- **Engine**: `Headless` keeps one `filmcraft-cli mcp` process (MCP over stdio) for the
  whole run: `command_run` for commands, `render_frame` for PNG frames. `Live` speaks the
  app's control channel (`engine.execute`, token on every line, token passed through the
  env var `FILMCRAFT_CONTROL_TOKEN`, never argv). Both expose `run(id, params)`, so `make`
  (headless) and `show` (live) share `build()`.
- **check_media()** imports every file once and reads each item's kind and length from
  `project.inspect` (trust FilmCraft's type, not the extension: an animated GIF is a Movie).
  `check_names()` checks effect/transition names and every effect setting against
  `effects.list detail=true` (`paramInfo`: type, min/max, choices; `check_param()`), looks
  against `lumetri.presets`, voices against `tts.voices`, fonts against `fonts.list`; each
  list is fetched once (`_CACHE`) and only when the plan needs it.
- **Build** (class): `file.newSequence` (plan size/fps, else the first video's; implausible
  rates such as a GIF's 1 fps fall back to 30), then a fixed track layout, since a missing
  track is an error and text placed on a busy track replaces what's there: V1 clips, V2 the
  sharp copy of `fit=blur` clips, one track per overlay, then text tracks reused once a text
  has ended (`text_tracks()`); A1 clip sound, A2+ music, then voices. Clips go back to back
  on V1 (cursor = each clip's real end from `sequence.inspect`, so speed/freeze shift later
  clips). Then joins (dissolve/transition lines), overlays, music, voices (`tts.create`, wavs
  in the state dir's `narration/`), ducking (`essentialSound` types + `generateDucking`),
  text, grades, effects, subtitles (`captions.import`, burned at export), raw `steps` with
  `$clipN`/`$audioN`/`$musicN`/`$textN`/`$overlayN`/`$voiceN` swapped for ids. `parts` and
  `spans` map plan targets (`("clip", 2)`) to clip ids and times for `on=`; `geom` keeps each
  picture clip's scale/centre/source size, because masks (`area=`) are in source pixels.
- FilmCraft facts the code relies on: keyframes need `"keyframe": true` on
  `effects.setParam`; subtitle `size` is for a 1080-line picture; Auto Reframe letterboxes at
  720x1280 and up (so there is no `fit=smart`); motion `position` is the centre in sequence
  pixels and `scale` a percent of the source. This build has no speech-to-text.
- A new plan setting goes in `SETTINGS` (per line word), `USAGE` (its one-line usage, shown
  with setting mistakes) and `prepare()`; a new line word in `WORDS`/`SINGLE`/`LISTS` (and
  `ALIASES` for forgiving synonyms).
- `FILMCRAFT_LITE_STATE` moves the live app's state folder: the live test uses it so it never
  drives (or quits) a FilmCraft the user has open.
- **Output**: by extension through `PRESETS` (.mp4, .mov = ProRes 422, audio formats),
  `.gif` by format+scale, `.fcproj` by `file.saveAs`; `quality` swaps the .mp4 preset,
  `loudness` sets `loudnessLufs`, subtitles set `burnCaptions`. Exports go to a hidden
  `.part` name and are renamed on success. H.264 exports always get `.mp4` appended, so
  `.mkv` is refused.

## Shared rules

- Never overwrite an input; refuse OUT == any input.
- Flatpak sandbox: tools pass `--filesystem=home --filesystem=/tmp`; paths elsewhere fail
  with a "copy it into your home folder" error.
- Output contract: a few plain lines, exit 0 or 1, errors naming the next thing to do.
  Adding a subcommand means updating `HELP`, the `need` arg-count dict and dispatch in
  `main`, the tool table in SKILL.md, and the test that lists every help command.

## Skill content

- SKILL.md is what the model reads first: keep it short and plain; new detail goes in
  `references/`. Each SKILL.md ends its job steps with an explicit check that the output
  exists: a small model trialled through Workbench claimed success for a file it never wrote.
- `references/recipes.md`: only plans/step lists that actually ran. filmcraft-lite also has
  `plan.md` (every word and setting: keep it in step with `SETTINGS`/`USAGE`) and `live.md`
  (editing the open app by clip id). `references/gotchas.md`:
  only traps met in testing.
- When an app updates: run the tests; a broken recipe is a parameter/behaviour change.
  Check it with `<skill> params ID`, fix the recipe or tool, record the lesson in
  `gotchas.md`, and update the tested version in the README, CLAUDE.md and references.
