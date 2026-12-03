<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a lightcraft/ -->
<!-- app: LightCraft 0.22.0 (85807710f) -->
# lightcraft-lite gotchas (met in testing, LightCraft 0.22.0)

1. **LightCraft clamps out-of-range sliders silently** (`exposure 9` becomes 5 with no
   error). The tool checks every value against `controls` first, so read its message.
2. **Named crop shapes follow the picture in LightCraft** (its own "4x5" on a landscape
   photo is 5x4). The tool always passes the shape as written: `crop 4x5` is portrait.
3. **No enlarging by default in LightCraft**; `size` lines always allow it, so a small
   picture saved at `size 2048` is enlarged (softer). The tool warns when it enlarges
   more than twice.
9. **LightCraft rounds crops to the pixel**, so a crop shape plus an exact size came out
   1078x1350. `size WxH` therefore works out the crop itself in whole pixels (and replaces
   any `crop WxH` line); it comes out exact.
4. **Exposure is in stops** (1 = twice as bright); every other slider is -100..100.
5. **`temp` is kelvin**: higher is warmer (12000 is very warm, 3500 very cool), 6500 neutral.
6. **AI masks (sky, subject, object) need a 3.4 GB model** this install doesn't have.
   `area` uses plain gradients and circles instead, which need nothing.
7. **LightCraft itself replaces existing outputs** (inputs never); the tool refuses an
   existing OUT unless `--replace`. `batch` skips outputs that already exist.
8. **`look` (the command) describes, `look` (the plan word) changes.** In a plan, `look
   NAME` applies a preset; on the command line, `look FILE` prints colours.
