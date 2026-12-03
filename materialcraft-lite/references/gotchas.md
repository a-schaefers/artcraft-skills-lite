<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a materialcraft/ -->
<!-- app: MaterialCraft 0.4.1 (65f7bfd3e) -->
# materialcraft-lite gotchas (met in testing, MaterialCraft 0.4.1)

1. **MaterialCraft ships no materials.** Its library categories (Bricks, Wood, Stone...)
   are empty and there are no noise or pattern nodes. Every material here is built by the
   tool from MaterialCraft's pixel-processor functions; `materials` lists them.
2. **Sizes are powers of two.** MaterialCraft rounds other sizes down (1000 becomes 512),
   so `size` accepts only 128-4096 powers of two.
3. **A wrong preview scene is silently accepted by MaterialCraft** (it renders something
   else). The tool checks the scene name.
4. **Big sizes take time.** 1024 px takes about 10-35 s, 2048 four times as long. Try
   colours with `make PLAN /tmp/try.png` (a preview cooks at 512) before the full job.
5. **Function graphs are evaluated as trees.** A value used twice is computed twice, and
   a pattern with shared parts hit "function exceeded its execution budget". The tool stores
   shared values in variables; keep that in mind when writing `step` lines that edit the
   pattern by hand.
6. **`input_color` defaults do nothing.** Colours are uniform nodes exposed as inputs
   (`color`, `mortar`...), which `export PKG OUT name=value` and the app can change.
7. **tif is refused** even though MaterialCraft's help lists it. The tool takes png, tga,
   jpg, exr and webp, and refuses the rest (bmp and hdr have no use as game maps here).
8. **The Flatpak's outputs must be under your home folder or /tmp.** Its sandbox writes
   elsewhere (/var/tmp) into a private copy you never see, so the tool refuses such an OUT.
   A native MaterialCraft (AppImage, package, tarball) writes wherever you can.
9. **Unreal wants DirectX normals** (green flipped); `engine unreal` does that, the others
   are OpenGL.
10. **`tiles` judges by numbers:** a seam is a jump across the border bigger than any edge
    inside. A pattern edge exactly on the border (checker squares) is fine.
11. **`snap` shows the 3D view**, not the whole window.
12. **The 3D preview can't unpack ORM.** It picks maps by their usage, so a Godot, Unreal
    or glTF material (roughness packed in ORM) rendered glossy and washed out, almost
    white. The tool now adds hidden `preview_*` outputs (roughness, metallic, AO) that
    the render reads and exports leave out. The preview's key light still brightens the
    lit faces; on average the render is a little darker than the colour map.
13. **MaterialCraft won't export over a file** ("duplicate export filename"). With
    `--replace` the tool exports into a fresh folder and moves the maps in.
14. **Moss needs the height map:** it fills low places first, so on materials without
    gaps (ground without pebbles) it shows only as patches until `moss` is about 0.6.
15. **`--replace` used to leave the old maps.** Remaking bricks into an old checker folder
    printed "saved 7 files" while every `checker_*.png` stayed beside them. The tool now keeps
    a list of what it saved (`.materialcraft-lite.json` in the folder) and, after a good
    run, removes its own earlier files that weren't replaced; your other files stay.
16. **`file.sendToTextureCraft` writes outside OUT** (into Documents/TextureCraft/library),
    and its name doesn't say "export" or "save"; `step` and `do` refuse it.
