# artcraft-skills-lite

Agent skills for ArtCraft's creative apps, written for **small local models** first.
Linux and Flatpak only. One skill so far: **photocraft-lite** (PhotoCraft, the image editor).

## Built on midasmatterhorn/artcraft-skills

This project exists because of **[midasmatterhorn/artcraft-skills](https://github.com/midasmatterhorn/artcraft-skills)**,
and if you run a large model, it is probably the one you want. It covers 19 ArtCraft apps,
on every platform they ship for, and each skill is audited against a pinned release: every
count and capability is re-measured, cited to the source file it comes from, and backed by
an `evidence.md` that says how. Its PhotoCraft skill is what taught us how to drive the app
at all: the control channel and its handshake, the command registry, the commands
automation refuses, and the rule to verify every result because the app is alpha. Most of
what is right here started there. It's MIT-licensed; go star it.

This repo is a different cut of the same ground, for a different reader. That depth makes
each upstream skill 45–60 KB, and a small local model spends much of its context reading it
before any work starts, then has to speak the control protocol by hand. So here:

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
upstream's `photocraft` skill: both can be installed, under different names. A good split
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

## Credits

- [midasmatterhorn/artcraft-skills](https://github.com/midasmatterhorn/artcraft-skills)
  (MIT): the thorough, evidence-backed skills for all 19 ArtCraft apps that this one
  stands on.
- [ArtCraft](https://getartcraft.com) and [storytold/photocraft](https://github.com/storytold/photocraft):
  the apps, and the signed Flatpak remote `install.sh` uses.
