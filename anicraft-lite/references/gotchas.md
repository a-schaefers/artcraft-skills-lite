<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a anicraft/ -->
<!-- app: AniCraft 0.3.0 (e2e8a68d6) -->
# anicraft-lite gotchas (met in testing, AniCraft 0.3.0)

1. **AniCraft adds a 2 px dark stroke to every shape by default.** The tool draws with no
   stroke unless you give `stroke=`.
2. **A change before its first key used to start from the drawn value.** The tool pins a
   property's starting value at frame 1, so `fade from=0 to=100 frames=8-14` stays
   invisible until frame 8.
3. **One ease per property per object.** A motion tween keeps one ease curve per property:
   two `move` lines with different eases get the last one.
4. **Text wider than the stage is cut off silently.** `make` prints a warning with a
   `size=` that fits; split long text into two `text` lines.
5. **Scaling a picture before it is a symbol scales it about the stage corner** (it flew
   off the stage). The tool turns every object into a symbol first, then places and scales
   it about its centre.
6. **See-through PNGs read as black in `look`** (it says how much is transparent).
7. **`name.png` sprite sheets write `name.json` beside them,** and AniCraft's exporter
   replaced an existing `name.json` without a word. The tool now refuses a sheet whose
   `name.json` already exists (add `--replace` if it is your own earlier map). A Lottie
   `name.json` saved later is refused the same way while that map is there.
8. **With no document, the app opens its demo** (48 frames of tweens). `start` opens an
   empty 640x480 document instead.
9. **The open app only writes inside one folder per connection** ("outside the folder
   automation may write to"); `save` asks for OUT's own folder.
10. **Things turn about their centre by default.** A leg spun without `pivot=top` swings
    from mid-thigh. AniCraft keeps a transformation point per object; `pivot=` sets it.
11. **A loop doubles its first frame** when the last frame equals frame 1 (a 360° spin,
    a move that returns). `stage ... loop=true` builds the extra frame and leaves it out.
12. **`look`'s x/y/centre covers every object together**, so a still background hides a
    moving object. `look OUT FRAMES --only NAME` shows one object alone.
13. **`shake` is random jitter;** for a smooth back-and-forth turn use `wiggle`.
