<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a effectcraft/ -->
<!-- app: EffectCraft 0.26.0 (c9339144c) -->
# effectcraft-lite gotchas (met in testing, EffectCraft 0.26.0)

1. **Text animations start at the layer's `at`** and take, at `speed=1`: typewriter
   and scramble 2 s, tracking 1.6 s, fade-up and bounce 1.5 s, blur and drop 1.4 s
   (jitter never stops). EffectCraft puts a text animation at its current time, so the
   tool moves that time to `at` first. `speed=2` halves the time; `make` notes an
   animation longer than the text's `for=`.
2. **Text width is estimated, not measured.** Capital letters are about 0.68 x size wide,
   lower case about 0.56. A text that would run off is shrunk with a warning; still
   check the result with `frame` or `sheet`.
3. **Two layers at the same `where` overlap.** `where=bottom` text and a `where=bottom`
   bar sit on top of each other; give one of them X,Y.
4. **EffectCraft's own trim command does nothing headless** (`layer.timing` with
   `op=trimInToTime`); the tool sets `in`/`out` directly. Use `at=`/`for=`, not steps.
5. **Effect settings are checked against EffectCraft's list**: out-of-range numbers,
   unknown choices and colour words such as `red` are refused before anything runs.
   `effects "NAME"` shows what each setting takes. The allowed range is often huge
   (Gaussian Blur blurriness 0-30000), so a value far above the usual one gets a
   warning (blurriness=5000 blurs the picture away).
6. **`.gif` is made at most 640 pixels wide** (a 1920 GIF is huge); `info` on a GIF
   reports a frame rate of 100 (the GIF timing unit), not the real one.
7. **See-through output only in `.mov`, `.webm`, `.png` and frame folders**, so
   `transparent` with `.mp4` or `.gif` is refused. The `.webm` is VP9 with an alpha
   track: ffprobe says `yuv420p` (plus `alpha_mode=1`), and ffmpeg's default decoder
   drops the alpha; `-c:v libvpx-vp9` before `-i` keeps it. `info`/`look` report
   "N% see-through".
8. **An existing OUT is refused** unless the command has `--replace` (inputs never are
   replaced). A frames folder holding anything but `frame_*.png` is always refused.
9. **A template's own layers can't be named in a plan**; change them through the
   template's controls, and add your own layers on top.
10. **Templates have an opaque backdrop** (a solid called Background, or "Preview
   Background (delete over footage)"). The tool deletes it for `transparent`, a `video`
   line, or `background=none`; `transparent` alone used to leave it there.
   Template text is small (the lower third's title is about 30 px at 1080p):
   `scale=150` precomposes the template and scales it from its corner.
11. **`for=` hides a layer after that time.** A trial lost its brand name at 3 s of a
   5 s video; `make` now notes a layer that vanishes with nothing after it.
12. **The Glow effect on top burns pictures to white** (intensity 2 solid white, 0.6
   still washed out, on Color Channels). `glow=true` uses Alpha Channel, Behind, which
   keeps the layer as it is and adds a halo.
13. **`info` on a picture** reads it through a scratch 5 s comp; it now says
   `400x300 picture`. A `.png` OUT with no `still` line is the middle frame.
14. **Text `where=X,Y` is the text's middle** (it was the baseline, so a "LIVE" placed at
   a badge's centre sat high and clipped at the top). Easiest: `text LIVE on=badge`.
15. **A video shorter than the comp leaves black** after it; `make` notes it. `loop=true`
   (time remapping + `loopOut("cycle")`) or `hold=true` (time remapping alone holds the
   last frame). Without `seconds=` the comp is as long as the video.
16. **Blurring a full-frame video darkens its edges** (the blur pulls in transparent
   pixels). The tool turns on Gaussian Blur's Repeat Edge Pixels for videos and pictures;
   for other blurs scale the video up a little (`size=110`).
17. **Expressions can't use `var`**: `var s = 1.5; ...` is silently ignored, so pulse is
   written as one `value * (...)` expression. `prop get` shows the un-evaluated value;
   judge expressions from rendered frames.
18. **`style=Bold`** is the only heavier weight (Black and ExtraBold render the same as
   Bold); `bold=true` uses it and widens the width estimate by 8%.
19. **EffectCraft names an imported item after its file**, so `ia/logo.png` and
   `ib/logo.png` were one item and both layers showed the first picture. The tool imports
   each file on its own and renames its item (`logo (2).png` for the second).
20. **A raw step can write a file of its own**: `step file.exportLottie path=side.json`
   wrote side.json even though the run then failed with "nothing was saved", and
   `step file.collectFiles folder=coll` wrote coll/ with a copy of the project and its
   footage. Some write to fixed places with no file setting at all: `contentFill.generate`
   wrote PNGs to /tmp/effectcraft-fill/, `help.enableLogging` a log to /tmp/Logs/.
   `make`, `show` and `do` refuse steps that write or change files (by name,
   description, a file `path=`, any `folder=`/`outputDir=` name), run scripts (start-up
   scripts, script panels and their windows too) or effect helpers, or change
   EffectCraft's own folders: installs, downloads, `templates.delete`, `storage.clear`,
   a disk-cache `edit.purge` (the app reads what= missing, `null`, a number or a list as
   all; `what=memory` is fine), and settings (`prefs.set`, presets, shortcuts, workspaces;
   headless keeps those for the run, the open app writes them to its settings files).
   `effectcraft-lite save OUT` is the live way to save.
