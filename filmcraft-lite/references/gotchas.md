# Gotchas

Each one below happened while testing FilmCraft 0.21.0. FilmCraft is early alpha: `ok`
only means the command ran, not that the video looks right. Check every result.

1. **Videos are written as `.mp4` only.** FilmCraft adds `.mp4` to any other name, so
   `make` refuses `.mov` and `.mkv`. Tell the user the file is an `.mp4`.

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

10. **The app is sandboxed (Flatpak).** It can read and write your home folder and `/tmp`
    only. Copy files from elsewhere (a USB stick under `/media`) into home first.

11. **Live mode keeps going on errors.** `show` checks the plan first like `make`, but if
    FilmCraft itself fails halfway, the clips before it stay in the app. Fix the plan and
    run `show` again: it starts a new project.

12. **A plan that won't run is rewritten, not repaired by code.** `make` lists every
    problem with its line number. Fix those lines with your editor and run `make` again.
    Writing Python to find a plan's mistakes wastes the time `make` already saves.
