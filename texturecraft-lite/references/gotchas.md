<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a texturecraft/ -->
<!-- app: TextureCraft 0.6.1 (edc45c75a) -->
# texturecraft-lite gotchas (met in testing, TextureCraft 0.6.1)

1. **TextureCraft ignores wrong parameter names** (`colour=` makes a fill with no colour
   and reports success). The tool checks every name in `step` lines against the command
   list, so trust its message.
2. **Layers belong to one texture set.** A model like the crate has three (Crate, Lid,
   Handle); every word applies to all of them unless `set=NAME`. A `step` line touches
   only the active set.
3. **A new layer after a material lands inside the material's folder**; the tool moves
   fills and wear to the top so they cover the material.
4. **A decal lands where the middle of the side hits the model.** On a ring (torus) `at=top`
   hits the hole: "nothing under that point". Pick another side.
5. **Rendering a .glb/.obj shows it untextured**: TextureCraft opens a model file as a
   new, blank project. Preview with a `.png` OUT from the plan, or render the `.tcraft`.
6. **Big bakes are huge**: 2048 with every map took 11 s and 283 MB; 4096 took 37 s and
   700 MB. The tool refuses bakes above 2048; export bigger textures with `size` instead.
7. **Wear needs cavities and edges.** dirt_cavities or dirt on a smooth sphere or torus
   shows almost nothing.
8. **Text decal size is its height**; long words get wide (DANGER at size 0.4 is 1.9 wide).

9. **edge_wear on a smooth model covers everything.** On the built-in sphere a magenta
    `wear edge_wear` turned the whole ball magenta; `grunge` gave patches and `scratches`
    lines. Corner and cavity masks are for models with edges (crate, cube, real models).
10. **A .usda beside a UDIM model's pictures**: a textures folder names each tile
    (`udim_plane_Plane_BaseColor.1001.png`), but a `.usda`/`.usdc` OUT writes untiled
    `udim_plane_Plane_BaseColor.png` (and Metallic, Normal, Roughness) next to it, over any file of
    that name. A model turns UDIM by itself when its UVs leave tile 1001.
