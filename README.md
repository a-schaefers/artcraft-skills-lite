# artcraft-skills-lite

Agent skills for ArtCraft's creative apps, written for **small local models** first.
Linux and Flatpak only. The skills so far:

- **photocraft-lite**: PhotoCraft, the image editor.
- **filmcraft-lite**: FilmCraft, the video editor.

## Built on midasmatterhorn/artcraft-skills

This project exists because of **[midasmatterhorn/artcraft-skills](https://github.com/midasmatterhorn/artcraft-skills)**,
and if you run a large model, it is probably the one you want. It covers 19 ArtCraft apps,
on every platform they ship for, and each skill is audited against a pinned release: every
count and capability is re-measured, cited to the source file it comes from, and backed by
an `evidence.md` that says how. Its PhotoCraft and FilmCraft skills are what taught us how
to drive the apps at all: the control channels and their handshakes, the command
registries, the headless CLIs, and the rule to verify every result because the apps are
alpha. Most of what is right here started there. It's MIT-licensed; go star it.

This repo is a different cut of the same ground, for a different reader. That depth makes
each upstream skill 45–60 KB, and a small local model spends much of its context reading it
before any work starts, then has to speak the control protocol by hand. So here:

- **One tool per app, short commands.** `photocraft-lite` and `filmcraft-lite` wrap the
  Flatpaks: plain output, exit 0 or 1, every failure says what to do next. No sockets,
  tokens or JSON-RPC for the model.
- **Headless first.** `photocraft-lite run IN OUT STEPS` opens a picture, runs a list of
  commands and saves a new file, without a window. `filmcraft-lite make PLAN OUT` builds a
  video from a short plan, one line per clip, music or text, and exports it, so the
  model never handles the clip ids FilmCraft's commands need. The live apps are there
  when someone wants to watch.
- **Checks without vision.** `stats` (a 3x3 colour grid, transparency), `probe` (exact
  colours), `seeds` (where the flat background is) for pictures; `info` (length, size,
  sound), `look` (a frame's brightness and 3x3 colours at any second) and `scenes` (where
  the shots change) for video, plus `sheet` (a contact sheet) for models that can see. A
  text-only model can see enough to verify its own work.
- **Tested recipes, not a manual.** `references/recipes.md` has step lists that ran;
  `references/gotchas.md` has the app's traps, each one met in testing.
- **Small.** Each SKILL.md is 4–6 KB; the references are read on demand.

## Install

```sh
./install.sh                  # every skill: apps + commands, for Claude Code and OpenCode
./install.sh filmcraft-lite   # just one skill
./install.sh --opencode       # just OpenCode (or --claude)
./install.sh --skip-app       # the apps are already installed
```

It adds ArtCraft's signed Flatpak remote (`artcraft-oci`) for your user if missing, installs
each app (`ai.storyteller.photocraft`, `ai.storyteller.filmcraft`), links
`~/.local/bin/<skill>` to this clone, links each skill into `~/.claude/skills/` and copies it
into `~/.config/opencode/skills/`. After a `git pull`, run it again to refresh the OpenCode
copies. Updates to the apps: `flatpak update`.

It never replaces a skill folder it didn't make (unless `--force`), so it won't clash with
upstream's `photocraft` or `filmcraft` skills: both can be installed, under different names. A good split
is upstream's skills for your large model, these for your small ones.

## Use

```sh
photocraft-lite help
photocraft-lite stats ~/Pictures/cat.png
photocraft-lite run ~/Pictures/cat.png ~/Pictures/cat-edit.pcraft steps.json
photocraft-lite export ~/Pictures/cat-edit.pcraft ~/Pictures/cat-edit.png
```

`steps.json` is a list of `[command, params]` pairs; `tests/fixtures/demo-steps.json` is a
full example (cut-out, sky, shadow, glow, painterly, recolor, caption, resize).

```sh
filmcraft-lite help
filmcraft-lite info ~/Videos/holiday.mkv
filmcraft-lite make plan.txt ~/Videos/day-one.mp4
filmcraft-lite look ~/Videos/day-one.mp4 1 8 14
```

where `plan.txt` is

```
clip ~/Videos/holiday.mkv from=1:05 to=1:20
clip ~/Pictures/beach.jpg seconds=3
dissolve 0.5
music ~/Music/song.mp3 volume=-8
text Day one at=0 for=3
```

A plan is one thing per line: clips (videos with `from`/`to`, pictures with `seconds`)
played back to back, with settings as `key=value`. The rest is optional: `transition`,
`effect` (any FilmCraft effect, animated, or limited to a tracked area to blur a face),
`grade` (colour looks), `overlay` (picture-in-picture, logos, green screen), `music` (ducked
under speech), `voice` (text to speech), `text`, `subtitles`, and raw `step` commands.
Clips also take `reverse`, `freeze`, `zoom`/`pan` (Ken Burns) and `fit=blur` (a vertical
video with no black bars). There are no brackets to balance, and `make` checks every
line, effect name and effect setting before it runs anything, listing all the problems at
once (with "did you mean"). `filmcraft-lite/references/plan.md` describes every word, and
`recipes.md` has a tested plan for each common job.

## Layout

```
install.sh                       installer
<skill>/SKILL.md                 what the model reads first
<skill>/references/              recipes.md, gotchas.md (read on demand); filmcraft-lite
                                 also plan.md (every plan word) and live.md (the open app)
<skill>/scripts/                 the tool: pc.py, fc.py (Python 3.11+, standard library only)
tests/test_pc.py, test_fc.py     tests against the real Flatpaks
tests/fixtures/                  original test media: figure.png (a drawing), colors.mp4
                                 (one colour per second, a tone), tone.mp3, demo-steps.json
```

## Tests

```sh
python3 -m unittest discover -s tests                       # headless, about 20 seconds
PC_LIVE=1 FC_LIVE=1 python3 -m unittest discover -s tests   # also the live apps (opens windows)
```

Each app's tests skip when its Flatpak isn't installed. Tested with PhotoCraft 0.23.1 and
FilmCraft 0.21.0.

## When an app updates

Run the tests. A recipe that breaks is a parameter or behaviour change: check it with
`<skill> params ID`, fix the recipe (or the tool), and add what you learned to `gotchas.md`.
Keep SKILL.md short: new detail goes in the references.

## Credits

- [midasmatterhorn/artcraft-skills](https://github.com/midasmatterhorn/artcraft-skills)
  (MIT): the thorough, evidence-backed skills for all 19 ArtCraft apps that this one
  stands on.
- [ArtCraft](https://getartcraft.com), [storytold/photocraft](https://github.com/storytold/photocraft)
  and [storytold/filmcraft](https://github.com/storytold/filmcraft): the apps, and the
  signed Flatpak remote `install.sh` uses.
