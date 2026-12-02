# better-artcraft-skills

Agent skills for ArtCraft's creative apps, written for **small local models** first.
Linux and Flatpak only. One skill so far: **photocraft-lite** (PhotoCraft, the image editor).

## Why not the upstream skills

The community skills (midasmatterhorn/artcraft-skills) are accurate but built for big
models on macOS: 45–60 KB per skill, mostly version history and source citations, with
macOS launch and install steps. A small model loses most of its context to them, and then
has to speak PhotoCraft's control protocol by hand.

Here instead:

- **One tool, short commands.** `photocraft-lite` wraps the Flatpak: plain output, exit
  0 or 1, every failure says what to do next. No sockets, tokens or JSON-RPC for the model.
- **Headless first.** `run IN OUT STEPS` opens a picture, runs a list of commands and saves
  a new file, without a window. The live app is there when someone wants to watch.
- **Checks without vision.** `stats` (a 3x3 colour grid, transparency), `probe` (exact
  colours), `seeds` (where the flat background is) let a text-only model see enough to
  verify its own work.
- **Tested recipes, not a manual.** `references/recipes.md` has step lists that ran;
  `references/gotchas.md` has the app's traps, each one met in testing.
- **Small.** SKILL.md is about 3 KB; the references are read on demand.

## Install

```sh
./install.sh              # app + command + skill for Claude Code and OpenCode
./install.sh --opencode   # just OpenCode (or --claude)
./install.sh --skip-app   # PhotoCraft already installed
```

It adds ArtCraft's signed Flatpak remote (`artcraft-oci`) for your user if missing, installs
`ai.storyteller.photocraft`, links `~/.local/bin/photocraft-lite` to this clone, links the
skill into `~/.claude/skills/` and copies it into `~/.config/opencode/skills/`. After a
`git pull`, run it again to refresh the OpenCode copy. Updates to the app: `flatpak update`.

It never replaces a skill folder it didn't make (unless `--force`), so it won't clash with
the upstream `photocraft` skill: both can be installed, under different names.

## Use

```sh
photocraft-lite help
photocraft-lite stats ~/Pictures/cat.png
photocraft-lite run ~/Pictures/cat.png ~/Pictures/cat-edit.pcraft steps.json
photocraft-lite export ~/Pictures/cat-edit.pcraft ~/Pictures/cat-edit.png
```

`steps.json` is a list of `[command, params]` pairs; `tests/fixtures/demo-steps.json` is a
full example (cut-out, sky, shadow, glow, painterly, recolor, caption, resize).

## Layout

```
install.sh                       installer
photocraft-lite/SKILL.md         what the model reads first
photocraft-lite/references/      recipes.md, gotchas.md (read on demand)
photocraft-lite/scripts/pc.py    the tool (Python 3.11+, standard library only)
tests/test_pc.py                 tests against the real Flatpak
tests/fixtures/                  figure.png (an original test drawing), demo-steps.json
```

## Tests

```sh
python3 -m unittest discover -s tests            # headless, a few seconds
PC_LIVE=1 python3 -m unittest discover -s tests  # also the live app (opens a window)
```

They skip when the Flatpak isn't installed. Tested with PhotoCraft 0.23.1.

## When PhotoCraft updates

Run the tests. A recipe that breaks is a parameter or behaviour change: check it with
`photocraft-lite params ID`, fix the recipe, and add what you learned to `gotchas.md`.
Keep SKILL.md short: new detail goes in the references.
