<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a materialcraft/ -->
<!-- app: MaterialCraft 0.4.1 (f932c413b) -->
# materialcraft-lite plan words

A plan is lines; `#` starts a comment. Settings are `key=value` at the end of a line.
`materialcraft-lite check PLAN` reports every mistake without running. A plan has one
`material` line and at most one of each other word (except `step`).

| Line | Does |
|---|---|
| `material NAME [setting=value ...]` | the material (below) |
| `size N` | 128, 256, 512, 1024 (default), 2048 or 4096 pixels square |
| `format png\|tga\|jpg\|exr\|webp` | the maps' file type (png default; exr is 32-bit); others are refused |
| `depth 8\|16` | bits per channel for png/tga (8 default; 16 for smooth height maps) |
| `engine none\|godot\|unity\|unreal\|gltf` | which maps and names (below) |
| `preview SCENE [tiling=1-16] [yaw=] [pitch=] [displace=0.02]` | a 3D render: ball, cube, rounded-cube, sphere, plane, cylinder, torus. With OUT a folder it is saved as preview.png; OUT.png always renders one |
| `name WORD` | file names start with WORD (default: the material) |
| `step ID key=value` / `step ID {json}` | any MaterialCraft command, run after the material is built; parameter names are checked, and a step that writes a file (export, save, sendToTextureCraft...) is refused: OUT decides what is saved. Node ids: `materialcraft-lite info PKG.sbs` |

## Maps per engine

| engine | files (NAME_...) |
|---|---|
| none | basecolor, normal, roughness, metallic, height, ambientocclusion |
| godot | albedo, normal, orm (R = AO, G = roughness, B = metallic), height |
| unreal | BaseColor, Normal (DirectX: green flipped), ORM, Height |
| gltf | baseColor, normal, occlusionRoughnessMetallic, height |
| unity | Albedo, Normal, MetallicSmoothness (metallic in RGB, smoothness in alpha), Occlusion, Height |

Normals are OpenGL style (green up) except for unreal.

## Settings every material takes

| setting | meaning |
|---|---|
| `color`, `color2` | the main colour and a second one; `variation` (0-1) mixes color2 into each piece |
| gap colour (`mortar`, `grout`, `seam`, `pebble`, `pit`, `gap`) | the colour between pieces; `gap_color=` also works |
| `<gap>_roughness` | the gaps' roughness (e.g. `mortar_roughness=0.95`) |
| `dirt`, `dirt_amount` (0-1) | dirt and wear colour in the gaps and edges, and how much shows |
| `roughness` (0-1), `metallic` (0-1) | 0 glossy / 1 matte; 0 non-metal / 1 metal |
| `bump` (0-30) | normal map strength |
| `seed` | a different random layout and shading |

Colours are `#rrggbb`. Whole-number counts (rows, columns, cells...) keep the material
tileable.

## Materials and their own settings

### bricks: running-bond brick wall (also: brick)

- `rows=8` brick rows; `columns=4` bricks per row; `width=0.12` mortar thickness, part of a brick's height; `offset=0.5` how far odd rows shift (0.5 = half a brick); `bevel=0.15` rounded brick edges; `moss=0` green growth in the gaps and low places (0 = none, 0.5 = gaps, 1 = most of it); `moss_color=#4a6326` moss colour
- defaults: color #9c4a32, color2 #6e3020, mortar #b8b0a0, roughness 0.8, mortar_roughness 0.95

### tiles: square ceramic tiles (also: tile)

- `rows=4` tile rows; `columns=0` tiles per row (0 = same as rows); `width=0.06` grout thickness, part of a tile; `bevel=0.1` rounded tile edges
- defaults: color #e8e4dc, color2 #d0ccc4, grout #8a8680, roughness 0.25, grout_roughness 0.9, variation 0.15, bump 3, dirt_amount 0.1

### planks: wooden floor boards with grain (also: wood, floorboards, plank)

- `rows=6` boards; `columns=2` board pieces per row; `width=0.04` gap between boards, part of a board's width; `grain=4` dark grain lines across a board (more = finer); `bevel=0.08` rounded board edges
- defaults: color #a87444, color2 #6a4024, seam #2a1a10, roughness 0.6, seam_roughness 0.9, bump 3, variation 0.6

### cobble: rounded cobblestones / stone paving (also: stone, stones, cobblestone, paving, flagstones)

- `cells=6` stones across; `width=0.08` gap between stones; `bevel=0.25` roundness (small = flat flagstones); `moss=0` green growth in the gaps and low places (0 = none, 0.5 = gaps, 1 = most of it); `moss_color=#4a6326` moss colour
- defaults: color #8a8478, color2 #5e5a52, mortar #3a342c, roughness 0.85, mortar_roughness 1, bump 6, variation 0.6

### hex: hexagon tiles (also: hexagon, hexagons)

- `columns=7` hexagons across; `width=0.08` grout thickness; `bevel=0.1` rounded edges
- defaults: color #3c6e8c, color2 #2a5068, grout #d8d4cc, roughness 0.3, grout_roughness 0.9, variation 0.3, bump 3

### plates: riveted metal plates (floors, hulls) (also: metal)

- `rows=2` plate rows; `columns=2` plates per row; `width=0.02` seam between plates; `bevel=0.06` rounded plate edges; `rivets=true` rivets along the plate edges
- defaults: color #8c9096, color2 #6c7076, seam #202224, roughness 0.35, seam_roughness 0.8, metallic 1, variation 0.2, bump 5, dirt_amount 0.3

### brushed: brushed metal (steel, aluminium) (also: steel)

- no settings of its own
- defaults: color #b4b8bc, color2 #8c9094, gap #000000, roughness 0.3, gap_roughness 0.3, metallic 1, variation 0.3, bump 0.6, dirt_amount 0.1

### weave: woven fabric (canvas, burlap, cloth) (also: fabric, cloth, canvas)

- `threads=16` threads across; `width=0.15` space between threads
- defaults: color #c8b48c, color2 #a8946c, gap #2a241c, roughness 0.9, gap_roughness 1, variation 0.5, bump 3, dirt_amount 0.1

### ground: dirt ground, optionally with pebbles (also: dirt, soil, mud)

- `scale=4` size of the lumps (bigger = smaller lumps); `pebbles=12` pebbles across (0 = none); `moss=0` green growth in the gaps and low places (0 = none, 0.5 = gaps, 1 = most of it); `moss_color=#4a6326` moss colour
- defaults: color #6c5038, color2 #4a3624, pebble #857460, roughness 0.95, pebble_roughness 0.7, bump 5, variation 0.6, dirt_amount 0.35

### concrete: concrete or plaster with small pits (also: plaster, cement)

- `scale=4` size of the stains; `pits=1` how many pits show
- defaults: color #a4a29c, color2 #8c8a84, pit #4a4844, roughness 0.9, pit_roughness 1, bump 2, variation 0.4

### checker: checkerboard (floors, test texture) (also: checkerboard)

- `rows=8` squares across
- defaults: color #f0f0f0, color2 #202020, gap #000000, roughness 0.4, gap_roughness 0.4, variation 0.05, bump 1, dirt_amount 0.1

### stripes: stripes (awnings, warning paint, cloth) (also: stripe)

- `count=8` stripes across; `ratio=0.5` part of each stripe in color; `direction=horizontal` horizontal or vertical
- defaults: color #e8c020, color2 #202020, gap #000000, roughness 0.6, gap_roughness 0.6, variation 0.05, bump 1, dirt_amount 0.15

### sand: rippled sand (beach, desert) (also: beach, desert)

- `ripples=10` ripples across
- defaults: color #d8c090, color2 #b89c68, gap #000000, roughness 0.95, gap_roughness 0.95, bump 3, variation 0.4, dirt_amount 0.15
