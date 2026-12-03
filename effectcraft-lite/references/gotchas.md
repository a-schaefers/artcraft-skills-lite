# effectcraft-lite gotchas (met in testing, EffectCraft 0.26.0)

1. **Text animations start at the layer's `at`** and take about 1.5-2 s (typewriter
   about 2 s). EffectCraft puts a text animation at its current time, so the tool moves
   that time to `at` first; a text shown for less than 2 s may not finish animating.
2. **Text width is estimated, not measured.** Capital letters are about 0.68 x size wide,
   lower case about 0.56. A text that would run off is shrunk with a warning; still
   check the result with `frame` or `sheet`.
3. **Two layers at the same `where` overlap.** `where=bottom` text and a `where=bottom`
   bar sit on top of each other; give one of them X,Y.
4. **EffectCraft's own trim command does nothing headless** (`layer.timing` with
   `op=trimInToTime`); the tool sets `in`/`out` directly. Use `at=`/`for=`, not steps.
5. **Effect settings are checked against EffectCraft's list**: out-of-range numbers,
   unknown choices and colour words such as `red` are refused before anything runs.
   `effects "NAME"` shows what each setting takes.
6. **`.gif` is made at most 640 pixels wide** (a 1920 GIF is huge); `info` on a GIF
   reports a frame rate of 100 (the GIF timing unit), not the real one.
7. **See-through output only in `.png`, frame folders and `.mov`.** `.mp4` and `.gif`
   always have a background; `.webm` came out without alpha in testing.
8. **Existing outputs are replaced** (inputs never are); a frames folder must be new or empty.
9. **A template's own layers can't be named in a plan**; change them through the
   template's controls, and add your own layers on top.
