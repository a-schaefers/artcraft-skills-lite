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
7. **tif is refused** even though MaterialCraft's help lists it: use png, tga, jpg, exr,
   webp, bmp or hdr.
8. **Outputs must be under your home folder or /tmp.** The sandbox writes elsewhere
   (/var/tmp) into a private copy you never see.
9. **Unreal wants DirectX normals** (green flipped); `engine unreal` does that, the others
   are OpenGL.
10. **`tiles` judges by numbers:** a seam is a jump across the border bigger than any edge
    inside. A pattern edge exactly on the border (checker squares) is fine.
11. **`snap` shows the 3D view**, not the whole window.
