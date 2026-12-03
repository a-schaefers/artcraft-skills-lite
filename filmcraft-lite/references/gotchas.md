<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a filmcraft/ -->
<!-- app: FilmCraft 0.21.0 (47fe40129) -->
# Gotchas

Each one below happened while testing FilmCraft 0.21.0. FilmCraft is early alpha: `ok`
only means the command ran, not that the video looks right. Check every result.

1. **Videos are `.mp4`, or `.mov` for ProRes.** H.264 always gets `.mp4` (FilmCraft adds
   it to any other name), so `.mkv` is refused. `.mov` is ProRes 422: high quality, about
   ten times bigger. Give users `.mp4` unless they ask for an editing format.

2. **`from`/`to` are times in the file, not in the new video.** `from=20:00 to=20:05` (or
   `from=1200 to=1205`) is twenty minutes into that file. The `ok` lines show where each
   part landed in the new video; `text` and `music` times (`at=`) are in the new video.

3. **A black frame is not always a mistake.** Many videos start or end in black, and
   `fade` makes the first and last second black on purpose. Look at a time in the middle
   of each clip before deciding a cut is wrong.

4. **Pictures and odd-sized videos are fitted to the frame** (black bars at the sides or
   top). `fit=fill` fills the frame and crops the rest; `fit=none` keeps the
   original pixel size, so a small picture stays small.

5. **The first video decides the size and frame rate.** A phone video first makes the
   whole video tall. Add a `size 1920x1080` line (and `fps 30`) to choose.

6. **Text does not wrap.** Text too wide for the picture is made smaller to fit, and the
   `ok` line says so (`size 56 was wider than the picture: made it 48`). If that makes it
   too small, split it into two text lines (`where=top` and `where=bottom`). Text that
   contains `=` goes in quotes: `text "E=mc2" at=0`. `look` can't see text: check it with
   `frame` if you can see images.

7. **`speed` changes the length.** The clip after it moves up to close the gap; read
   the `ok` lines for where each clip landed.

8. **Music is cut at the end of the video**, never looped. For a longer song, make the
   video longer or pick a `from` near its best part.

9. **A GIF has no sound**, is at most 480 pixels on its long side and 15 frames a second,
   and still gets big fast: 2.3 s of a phone video is about 2 MB. Keep GIFs under 5 s.
   `info` shows no frame rate for a GIF: FilmCraft misreads it.

10. **The Flatpak is sandboxed.** It can read and write your home folder and `/tmp` only: copy
    files from elsewhere (a USB stick under `/media`) into home first. FilmCraft installed any
    other way (AppImage, package, .tar.gz) reaches every file you can, and uses your system's fonts.

11. **Live mode keeps going on errors.** `show` checks the plan first like `make`, but if
    FilmCraft itself fails halfway, the clips before it stay in the app. Fix the plan and
    run `show` again: it starts a new project.

12. **A plan that won't run is rewritten, not repaired by code.** `make` lists every
    problem with its line number. Fix those lines with your editor and run `make` again.
    Writing Python to find a plan's mistakes wastes the time `make` already saves.

13. **There is no speech-to-text.** This FilmCraft build has no transcription, so
    subtitles can't be made from speech, and pauses or filler words can't be cut
    automatically. Subtitles come from an `.srt` file the user has.

14. **Only two voices are installed:** `basic-female` and `basic-male`, robotic but
    clear. The natural voices (`filmcraft-lite voices` lists them) are a 335 MB download
    in FilmCraft that only the user should decide on.

15. **Text and subtitles share the edges.** Subtitles sit at the bottom (or `where=top`):
    put `text` lines at the other edge or in the middle, or they overlap.

16. **`follow=true` drifts.** Tracking keeps an area roughly on a moving face but can lag
    when the head turns. Make the area bigger than the face, and check with `sheet` at
    several times. A dark, flat area (hair, background) loses the track at once: the
    `warning:` line says so.

17. **`area` is in pixels of the finished video**, from its top-left corner, at the
    start of the clip. A zoomed or panned clip moves the area with its picture.

18. **A look has no strength.** `grade` applies FilmCraft's preset fully. For a lighter
    touch use `effect Color Grading` with its own settings (`saturation=80`).

19. **The preview misses some things.** `look` and `frame` on a project or the open app
    don't show subtitles; they are drawn when the video is saved. Check subtitles on the
    saved `.mp4`.

20. **Effect settings come from FilmCraft.** Run `filmcraft-lite effects "NAME"` before
    using an effect: it lists every setting, its range and its choices. `make` refuses
    names and values outside them.

21. **No automatic reframing.** FilmCraft 0.21.0's Auto Reframe effect letterboxes the
    picture at real sizes (720x1280 and up), so there is no `fit=smart`. For wide to
    vertical, `fit=fill` (with `pan` when the subject is off-centre) or `fit=blur`.

22. **A project's footage is an input too.** A `.fcproj` keeps reading the files it was
    cut from, so `export` (and `frame`, `sheet`) refuse any of them as OUT, even with
    `--replace`: exporting a 1 s cut over its 4 s source would lose the source. An OUT
    that already exists is refused until you add `--replace` (only for your own output).

23. **Many commands write files, not only `export` and `save`.** In testing, raw steps
    `file.saveAs`, `export.queue.add start=true`, `markers.exportCsv` and
    `tts.preview path=narration` each wrote a file (the last one into the current
    folder). `make` now refuses every step that may write, change or delete a file,
    and says `leave out "ID"`: only OUT is saved. For speech use a `voice` line.
