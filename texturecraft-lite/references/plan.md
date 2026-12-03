<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a texturecraft/ -->
<!-- app: TextureCraft 0.6.1 (34a196190) -->
# texturecraft-lite plan words

A plan is lines, applied top to bottom; `#` starts a comment. Settings are `key=value` at
the end of a line (quote values with spaces: `font="DejaVu Sans"`). `texturecraft-lite
check PLAN` reports every mistake without running. Layers stack: a later line covers an
earlier one.

| Line | Does |
|---|---|
| `mesh NAME` | a built-in model: crate (sets Crate, Lid, Handle), sphere, cube, rounded_cube, cylinder, torus, plane, material_ball, udim_plane |
| `mesh FILE [resolution=1024]` | a model (.glb .gltf .fbx .dae .usd .usda .usdc .usdz .abc .obj .ply .stl) or a `.tcraft` project; resolution of every texture set (128-4096, power of two; default 1024 for models, a project keeps its own) |
| `bake [resolution=1024]` | bake mesh maps (AO, curvature, normals...) for every set, 128-2048. Added automatically before the first `material`/`wear` when the model isn't baked |
| `material NAME [set=NAME]` | a material on top of the stack of every set (or one). `materials` lists them; smart ones (steel_painted_rust, wood_chipped_paint, brick_mossy, iron_rusted, plastic_scuffed...) are layered and worn already. Ids or labels ("Iron Raw") both work |
| `fill [color=#rrggbb] [roughness=0-1] [metallic=0-1] [set=NAME]` | a flat fill layer over everything |
| fill `pattern=NAME [scale=4]` | show the fill only in a pattern: perlin, noise, voronoi, clouds, grunge, checker, gradient, bricks, wood, marble, cells, stripes, scratches, tiles, weave, leather |
| fill `projection=uv\|triplanar\|planar\|spherical\|cylindrical` | how the fill wraps (triplanar hides seams) |
| `wear MASK [color=] [roughness=] [metallic=] [set=NAME]` | a fill only where a smart mask puts it (`masks`): edge_wear, edge_chipped, edge_scratches, edges_soft, edges_sharp, dirt_cavities, dust_top, dust_cavities, ground_dirt, rust_leaks, rust_cavities, scratches, grunge, paint_chips, fingerprints, exposed, thin_areas, moss_top, moss_ground, water_stains, sun_faded, snow_top, dirt_streaks, occluded. Default colours: rust brown, moss green, snow white, dust beige, dirt dark brown, bare metal for edges/scratches/chips. A smart mask has its own amount: `level=` is refused (it is for generators) |
| `wear GENERATOR [level=0-1] ...` | the same with a raw generator: edgeWear, dirt, thinAreas, curvature, ambientOcclusion, position, direction (`wear dirt` alone is the smart mask dirt_cavities; `wear dirt level=0.3` the generator) |
| `decal FILE at=SIDE [size=0.4] [rotation=DEG]` | a picture projected where the middle of that side hits the model; SIDE: front (+Z), back, left, right (+X), top, bottom. size = picture height in model units |
| `decal text=WORDS at=SIDE [color=#ffffff] [font=NAME] [size=0.4]` | words as a decal (`\n` for a new line; `fonts` lists fonts) |
| `engine NAME` | which textures a folder OUT gets: godot (albedo, orm, normal), unity, unity-hdrp, unreal, gltf, blender, openpbr, separate, all (every channel), maps (the baked mesh maps; needs a `bake` line). `engines` shows the file names |
| `size N` | exported texture size (power of two, 128-8192) |
| `format png\|jpg\|tga\|tif\|exr` | texture file type |
| `camera [yaw=DEG] [pitch=DEG] [samples=N]` | view for a `.png` OUT; samples path-traces (64 is good) |
| `step ID key=value` / `step ID {json}` | any TextureCraft command; parameter names are checked (TextureCraft itself ignores wrong names). Acts on the active set (the last one a word touched) |

OUT: a folder name → textures; `.glb` `.obj` `.usda` `.usdc` `.usdz` → a textured model;
`.png` → a preview render (960x720); `.tcraft` → a project. A `.obj` also writes `OUT.mtl` and
`OUT_<set>_*.png` beside it, a `.usda`/`.usdc` `<project>_<set>_*.png` (the project is named after the
model file: `my box.obj` → `my_box_Default_BaseColor.png`): keep your pictures out of that folder. The
export goes to a hidden scratch folder first; every file it wrote is checked before it is moved into
place, so a file the plan reads is never written over (even with `--replace`) and nothing is saved then.

Steps: not allowed are `file.exportTextures`, `file.exportMesh`, `file.save*` (OUT decides) and any other
command that would write a file (`leave out "ID": ...; only OUT is saved`). `material.save`,
`brush.preset.save` and `material.link.saveSource` may save their `path=`, never over a file the plan
reads, and over an existing file only with `--replace`; files that reading steps name (`resource.import
path=`, `bake.cage.set path=`...) count as files the plan reads.
