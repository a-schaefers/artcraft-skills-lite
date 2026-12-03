<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a texturecraft/ -->
<!-- app: TextureCraft 0.6.1 (edc45c75a) -->
# texturecraft-lite recipes (each one ran on TextureCraft 0.6.1)

A worn game crate for Godot (three texture sets, one plan):
```
mesh crate
material steel_painted_rust
material wood_weathered set=Lid
wear edge_wear
fill color=#2050c0 roughness=0.4 pattern=bricks set=Handle
decal text=DANGER at=front color=#ff0000
engine godot
size 1024
```
`texturecraft-lite make crate.txt ~/game/textures/crate` writes 9 files
(`crate_Crate_albedo.png`, `crate_Crate_orm.png`, `crate_Crate_normal.png`, then Lid, Handle).

The same plan with `camera yaw=30 pitch=20` and OUT `/tmp/crate.png` is the preview.

Your own model with a logo, as a textured .glb:
```
mesh ~/models/box.obj resolution=512
material copper_patina
decal ~/Pictures/logo.png at=front size=1
```
`make box.txt ~/models/box-textured.glb`. (Rendering the .glb shows it untextured: see
gotchas; preview with a .png OUT instead.)

Toy-like stripes, Blender maps as JPEG:
```
mesh torus resolution=512
material plastic_glossy
fill color=#ffd000 pattern=stripes scale=8 projection=triplanar
step layer.blend opacity=0.5
decal text=GAME\nOVER at=front color=#ffffff font="DejaVu Sans"
engine blender
format jpg
size 512
```

Keep working later: save a project (`OUT.tcraft`), then start the next plan with
`mesh that.tcraft` (it keeps its bake and layers).
