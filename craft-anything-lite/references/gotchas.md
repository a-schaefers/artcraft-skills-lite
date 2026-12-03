<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a craft-anything/ -->
<!-- app: Craft Anything 0.6.1 (c57d3bb70) -->
# craft-anything-lite gotchas (met in testing, Craft Anything 0.6.1)

1. **Clean room reads nothing inside a file.** Triage, archives, programs, databases, text:
   all refused with "This looks inside the original (its code, files or page source), which
   Clean room never does." Clean room's 108 tools (of 323) are for live websites, reports and
   the app's projects. The plan line `deep` turns on Deep mode for that one run; the tool
   always passes `--clean-room` otherwise, whatever the app's Settings say.
2. **Triage doesn't know game media.** A PNG, WAV, GLB, Godot .pck, .pyc, pcap or
   .safetensors file gets "isn't a format we recognise yet". The tool adds what the bytes say
   ("By its bytes it is a Godot pack (engine 4.2.0)", picture size, sound length), and `list`
   and `inspect` still use the right reader.
3. **A normal zip is not a "packed file".** `core_packed_files_list` on a zip says "This file
   doesn't carry files in any way we recognise." (it reads Godot packs and PyInstaller/.NET/
   Bun programs); zips and folders go through `core_archive_show`. `list` picks for you; on
   a plain program it prints "no files are packed inside this program".
4. **Program words on other files fail** with "Couldn't read this as a program: the file is
   malformed (Unknown file magic)". The tool checks the kind first and says which word fits.
5. **`core_archive_extract` picks its own folder** (`/tmp/craft-anything-extract-...`); the
   tool moves the files into OUT and deletes it (a raw `step core_archive_extract` would leave
   the copy there, so it is refused). `core_packed_files_unpack` needs an output
   folder that doesn't exist yet and adds a `manifest.json` (dropped by `extract`, kept by a
   `step`). Archives keep their folders, so `into=textures` on an archive whose files sit in
   textures/ first gave `OUT/textures/textures/red.png`; the tool now drops the repeat.
6. **`web_pixels_compare` takes evidence ids of screenshots, not files**: "Unknown evidence id
   /tmp/.../red.png". `diff A.png B.png` compares the pixels in the tool instead.
7. **No browser in the Flatpak** (`capabilities`: chromium found false), so live websites
   can't be studied there (other installs untested); `site FOLDER` reads a site's built files.
   The tool never installs engines.
8. **Running a program needs consent**: without `--allow-run` Craft Anything says "Run and
   watch a program runs code or changes a device, so it needs your OK first." That is the
   `allow-run` line, for the user's own program only.
9. **The Flatpak's sandbox has its own /usr**: `/usr/bin/ls` inside it is the Flatpak
   runtime's ls, not the computer's, and it sees only home and /tmp, so with the Flatpak the
   tool takes files from there only (copy others into your home folder). Any other install
   (AppImage, package, tarball) sees the computer's own /usr and every folder you can read.
10. **A wrong table name**: Craft Anything says 'no table named "player" in this database'; the
    tool adds the names it has ('did you mean "players"?').
11. **`function NAME` needs a name the engine knows**: "No function named or at nosuch".
    Find names first with `functions find=TEXT` (stripped programs have generated names).
12. **Every result is evidence**: with no `finding` lines, the report's "What we found" has
    one entry per plan line; write `finding` lines to put your own conclusions there instead.
