<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a materialcraft/ -->
<!-- app: MaterialCraft 0.4.1 (f932c413b) -->
# materialcraft-lite recipes (each one ran on MaterialCraft 0.4.1)

Run one with `materialcraft-lite make PLAN.txt OUTFOLDER`.

red brick wall for Godot 4, with a preview on a cube:
```
material bricks rows=10 color=#a04a30 mortar=#c8c0b0 roughness=0.85
size 1024
engine godot
preview cube tiling=2
```
Saved: bricks_albedo.png bricks_normal.png bricks_orm.png bricks_height.png bricks.sbs preview.png 

glossy bathroom tiles for Unity:
```
material tiles rows=6 color=#f0f0ea grout=#707070 roughness=0.15
size 1024
engine unity
```
Saved: tiles_Albedo.png tiles_Normal.png tiles_MetallicSmoothness.png tiles_Occlusion.png tiles_Height.png tiles.sbs 

dark oak floor for Unreal:
```
material planks rows=8 columns=3 color=#6a4428 color2=#3a2414 grain=4
size 2048
engine unreal
```
Saved: planks_BaseColor.png planks_Normal.png planks_ORM.png planks_Height.png planks.sbs 

mossy castle wall for Godot (big squared stones in courses, moss in the mortar):
```
material bricks rows=6 columns=3 width=0.08 bevel=0.3 variation=0.8 color=#7d786c color2=#5e5a50 mortar=#4a463e moss=0.4
engine godot
preview cube tiling=2
```
Saved: bricks_albedo.png bricks_normal.png bricks_orm.png bricks_height.png bricks.sbs preview.png 

mossy cobblestone path for glTF (a floor: rounder stones, moss filling most gaps):
```
material cobble cells=6 color=#7d786c color2=#5e5a50 mortar=#3e3a32 moss=0.5 bump=8
engine gltf
preview plane tiling=2
```
Saved: cobble_baseColor.png cobble_normal.png cobble_occlusionRoughnessMetallic.png cobble_height.png cobble.sbs preview.png 

A wall wants larger, flatter stones laid in courses with more mortar (bricks with few rows
and columns); a floor or path wants rounder stones (cobble, `bevel` 0.25 or more). `moss`
0.2-0.4 keeps it to the gaps; 0.5 fills them and creeps onto stones; 1 covers most of it.

sci-fi floor: riveted steel plates, a bit dirty:
```
material plates rows=4 columns=4 color=#7a8088 dirt_amount=0.4
size 1024
```
Saved: plates_basecolor.png plates_normal.png plates_roughness.png plates_metallic.png plates_height.png plates_ambientocclusion.png plates.sbs 

desert sand, 16-bit height for displacement:
```
material sand ripples=14
size 1024
depth 16
```
Saved: sand_basecolor.png sand_normal.png sand_roughness.png sand_metallic.png sand_height.png sand_ambientocclusion.png sand.sbs 

hazard stripes, vertical, as TGA:
```
material stripes count=10 color=#f0c000 color2=#181818 direction=vertical
size 512
format tga
```
Saved: stripes_basecolor.tga stripes_normal.tga stripes_roughness.tga stripes_metallic.tga stripes_height.tga stripes_ambientocclusion.tga stripes.sbs 

burlap sack cloth:
```
material weave threads=24 color=#b09a70 color2=#8c7650 roughness=1
size 1024
```
Saved: weave_basecolor.png weave_normal.png weave_roughness.png weave_metallic.png weave_height.png weave_ambientocclusion.png weave.sbs 

A quick look before the full job (a 3D preview only, a few seconds):
```
materialcraft-lite make "material hex columns=9 color=#2a6a5a" /tmp/try.png
```

New colours for a package already made, without rebuilding (its inputs: `info PKG.sbs`;
always a NEW folder, or NAME.png for just a preview):
```
materialcraft-lite export ~/Textures/bricks/bricks.sbs ~/Textures/bricks-blue color=#3050a0 color2=#203870 mortar=#e0e0e0
```
