# artcraft-skills-lite

Agent skills for ArtCraft's creative apps, written for **small local models** first.
Linux and Flatpak only. The aim: a local model that can do anything these apps can, at an
expert's level, before anyone reaches for a hosted image or video generator.

## Which apps have a skill

Every app ArtCraft ships as a Flatpak has one: films, music, ads, memes, photos, 2D/3D
games, vector art, layout, UI design, PDFs, office documents, CAD, and inspecting files.

| App | Like | Skill | For |
|---|---|---|---|
| PhotoCraft | Photoshop | **photocraft-lite** | edit pictures: cut-outs, layers, text, memes, retouching |
| FilmCraft | Premiere Pro | **filmcraft-lite** | edit video: cuts, effects, titles, subtitles, narration, music |
| LightCraft | Lightroom | **lightcraft-lite** | develop photos: looks, light and colour, crops for social, batches |
| EffectCraft | After Effects | **effectcraft-lite** | motion graphics: animated titles, lower thirds, logo reveals, ad bumpers |
| AniCraft | Adobe Animate | **anicraft-lite** | 2D animation: tweens, stickers, game sprites and sprite sheets |
| SoundCraft | Audition / Logic Pro | **soundcraft-lite** | audio and music: podcasts, beats and melodies, game sounds, loudness |
| TextureCraft | Substance 3D Painter | **texturecraft-lite** | texture 3D models for game engines: smart materials, wear, decals |
| MaterialCraft | Substance 3D Designer | **materialcraft-lite** | tileable PBR materials for games: bricks, tiles, wood, stone... |
| VectorCraft | Illustrator | **vectorcraft-lite** | vector art: logos, icon sets, stickers, traced pictures, @2x/@3x exports |
| DesignCraft | InDesign | **designcraft-lite** | page layout: flyers, posters, menus, newsletters, business cards, print PDFs |
| FigCraft | Figma | **figcraft-lite** | UI design: app screens, game menus and HUDs, components, design tokens |
| PdfCraft | Acrobat Pro | **pdfcraft-lite** | PDFs: merge, split, stamp, number, fill forms, sign, redact, OCR, protect |
| WordCraft | Word | **wordcraft-lite** | documents: letters, CVs, reports with contents, screenplays, mail merge |
| DeckCraft | PowerPoint | **deckcraft-lite** | slide decks from an outline: charts, tables, diagrams, notes, transitions |
| GridCraft | Excel | **gridcraft-lite** | spreadsheets: budgets, trackers, checked formulas, charts, pivots, CSV cleanup |
| CADCraft | AutoCAD | **cadcraft-lite** | 2D drafting: floor plans, laser-cut DXF parts, dimensioned drawings, level blockouts |
| Craft Anything | | **craft-anything-lite** | inspect your own files, builds, game packs and saves; extract your assets; reports |

## Built on midasmatterhorn/artcraft-skills

This project exists because of **[midasmatterhorn/artcraft-skills](https://github.com/midasmatterhorn/artcraft-skills)**,
and if you run a large model, it is probably the one you want. It covers 19 ArtCraft apps,
on every platform they ship for, and each skill is audited against a pinned release: every
count and capability is re-measured, cited to the source file it comes from, and backed by
an `evidence.md` that says how. Its PhotoCraft and FilmCraft skills are what taught us how
to drive the apps at all: the control channels and their handshakes, the command
registries, the headless CLIs, and the rule to verify every result because the apps are
alpha. Most of what is right here started there. It's MIT-licensed; go star it.

Every skill here is based on upstream at commit
[`3d9d630`](https://github.com/midasmatterhorn/artcraft-skills/tree/3d9d6302cac836ad379337ae9ba7afe9cbdac01a)
(v2.3.0, 2026-11-28). Each skill's files say so in two machine-readable lines, in the
SKILL.md frontmatter's `metadata`, as `#` comments at the top of the tool, and as HTML
comments at the top of each reference:

```
upstream: midasmatterhorn/artcraft-skills@<full sha> <app>/
app: <App> <version> (<Flatpak commit, 9 characters>)
```

`upstream` is the upstream folder the skill drew on, at that commit; `app` is the build the
tests passed against. Comparing that folder at the sha with upstream's HEAD shows what
upstream learned since.

This repo is a different cut of the same ground, for a different reader. That depth makes
each upstream skill 45–60 KB, and a small local model spends much of its context reading it
before any work starts, then has to speak the control protocol by hand. So here:

- **One tool per app, short commands.** Each `<app>-lite` command wraps its Flatpak:
  plain output, exit 0 or 1, every failure says what to do next. No sockets, tokens or
  JSON-RPC for the model.
- **Plans, not programs.** The model writes a few plain lines (`look moody`, `crop 4x5`;
  `text SALE at=0 animate=typewriter`; `notes lead C4 E4 G4`; `material bricks rows=8`)
  and the tool checks **every** line against the app's own command, effect, preset and
  parameter lists before anything runs, reporting all the mistakes at once with "did you
  mean" and the word's usage. Raw app commands stay available as `step ID key=value`
  lines, checked the same way.
- **Headless first.** `photocraft-lite run IN OUT STEPS` opens a picture, runs its steps
  (one command per line, params as `key=value`) and saves a new file, without a window. `filmcraft-lite make PLAN OUT` builds a
  video from a short plan, one line per clip, music or text, and exports it, so the
  model never handles the clip ids FilmCraft's commands need. The live apps are there
  when someone wants to watch.
- **Words for whole jobs.** `fit 1080x1080`, `look vintage`, `caption "SALE"`,
  `place logo.png where=bottomRight`, `vignette`, `redact X Y W H`, `border`, `enhance`: one
  line each, sized from the picture so the model does no arithmetic, and `photocraft-lite
  batch` runs a steps file over many pictures. The look names match filmcraft-lite's.
- **Checks without vision.** `stats` (a 3x3 colour grid, transparency), `probe` (exact
  colours), `seeds` (where the flat background is) for pictures; `info` (length, size,
  sound), `look` (a frame's brightness and 3x3 colours at any second) and `scenes` (where
  the shots change) for video, plus `sheet` (a contact sheet) for models that can see. A
  text-only model can see enough to verify its own work.
- **Tested recipes, not a manual.** `references/recipes.md` has step lists that ran;
  `references/gotchas.md` has the app's traps, each one met in testing.
- **Small.** Each SKILL.md is 3–7 KB; the references are read on demand.
- **Trialled.** Each skill was tried by a separate, smaller model reading only its
  SKILL.md, and the gaps it hit were fixed.

## Install

```sh
./install.sh                  # every skill: apps + commands, for Claude Code and OpenCode
./install.sh filmcraft-lite   # just one skill
./install.sh --opencode       # just OpenCode (or --claude)
./install.sh --skip-app       # the apps are already installed
```

It adds ArtCraft's signed Flatpak remote (`artcraft-oci`) for your user if missing, installs
each app (`ai.storyteller.<app>`), links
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
photocraft-lite run ~/Pictures/cat.png ~/Pictures/cat-edit.png steps.txt
```

`steps.txt` has one command per line, its params after it as `key=value`
(`select.magicWand x=338 y=104 tolerance=18`); `tests/fixtures/demo-steps.txt` is a full
example (cut-out, sky, shadow, glow, painterly, recolor, caption, resize). Every command and
param is checked before anything runs, and every mistake is listed at once. OUT's
extension decides the format: `.pcraft` keeps the layers, `.png` is flat.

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

The other tools work the same way (`<skill> help` lists the commands):

```sh
lightcraft-lite edit ~/Pictures/cat.jpg ~/Pictures/cat-post.jpg "look moody
size 1080x1350"
effectcraft-lite make "template lower-third name=Ann Example title=Chief Baker" lt.mp4
anicraft-lite make plan.txt coin.png            # a sprite sheet + coin.json frame map
soundcraft-lite make plan.txt intro.wav         # then: soundcraft-lite levels intro.wav
texturecraft-lite make plan.txt ~/game/textures # textures for the plan's engine
materialcraft-lite make "material bricks rows=8" ~/game/bricks
vectorcraft-lite make logo.txt logo.svg logo@2x.png
designcraft-lite make flyer.txt flyer.pdf       # then: designcraft-lite look flyer.pdf
figcraft-lite make menu.txt menu.png            # a game title menu with its HUD
pdfcraft-lite make "open a.pdf
add b.pdf
numbers" both.pdf
wordcraft-lite make cv.txt cv.docx              # then: wordcraft-lite read cv.docx
deckcraft-lite make pitch.txt pitch.pptx        # then: deckcraft-lite outline pitch.pptx
gridcraft-lite make budget.txt budget.xlsx      # `expect B10 1250` lines check the sums
cadcraft-lite make plate.txt plate.dxf          # then: cadcraft-lite info plate.dxf
craft-anything-lite make "deep
extract" ~/game/build.pck ~/game/assets   # your own pack only
```

(Plans are files or quoted lines; `<skill> help` shows each tool's exact arguments.)

## Layout

```
install.sh                       installer
<skill>/SKILL.md                 what the model reads first
<skill>/references/              recipes.md, gotchas.md (read on demand); filmcraft-lite
                                 also plan.md (every plan word) and live.md (the open app)
<skill>/scripts/                 the tool (pc.py, fc.py, lc.py, ec.py, ac.py, sc.py, tc.py, mc.py, vc.py,
                                 dc.py, gc.py, pf.py, wc.py, kc.py, gr.py, cd.py, ca.py;
                                 Python 3.11+, standard library only) and lite.py
shared/lite.py                   the core every tool but fc.py shares (plan lines, collected problems,
                                 did-you-mean, MCP/control channels, PNG/WAV checks); copied
                                 into each skill by shared/sync.py
tests/test_<x>.py                tests against the real Flatpaks; test_shared.py checks the copies
tests/fixtures/                  original test media: figure.png (a drawing), colors.mp4
                                 (one colour per second, a tone), tone.mp3, demo-steps.txt (.json)
```

## Tests

```sh
python3 -m unittest discover -s tests          # headless, a few minutes for all apps
FC_LIVE=1 python3 -m unittest tests.test_fc    # also one app's live test (opens a window);
                                               # PC_ LC_ EC_ AC_ SC_ TC_ MC_ VC_ DC_ GC_ PF_
                                               # WC_ KC_ GR_ CD_LIVE likewise (Craft Anything
                                               # has no live control)
```

Each app's tests skip when its Flatpak isn't installed; live tests run their own copy of
the app on their own port, never the one you have open. Tested with PhotoCraft 0.23.1,
FilmCraft 0.21.0, LightCraft 0.22.0, EffectCraft 0.26.0, AniCraft 0.3.0, SoundCraft 0.21.0,
TextureCraft 0.6.1, MaterialCraft 0.4.1, VectorCraft 0.25.1, DesignCraft 0.22.0,
FigCraft 0.19.0, PdfCraft 0.23.2, WordCraft 0.19.1, DeckCraft 0.20.0, GridCraft 0.20.0,
CADCraft 0.21.0 and Craft Anything 0.6.1.

## When an app updates

Run the tests. A recipe that breaks is a parameter or behaviour change: check it with
`<skill> params ID`, fix the recipe (or the tool), and add what you learned to `gotchas.md`.
Keep SKILL.md short: new detail goes in the references.

## Credits

- [midasmatterhorn/artcraft-skills](https://github.com/midasmatterhorn/artcraft-skills)
  (MIT): the thorough, evidence-backed skills for all 19 ArtCraft apps that this one
  stands on.
- [ArtCraft](https://getartcraft.com) and the [storytold](https://github.com/storytold) apps:
  the apps, and the signed Flatpak remote `install.sh` uses.
