<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a cadcraft/ -->
<!-- app: CADCraft 0.21.0 (197081f40) -->
# cadcraft-lite recipes (each one ran on CADCraft 0.21.0)

Save a plan to a file and run `cadcraft-lite make OUT PLAN`; the output line is what it printed.

## A laser-cut plate (DXF, mm)

`make plate.dxf plate.txt` -> `saved plate.dxf (DXF 2018, 16 objects (10 Circle, 3 Dimension, 2 Polyline, 1 Text), layers 0, Cut, Notes, ...)`
and `expect ... ok` for each check. The cut geometry is alone on layer Cut; notes and dimensions are on Notes
(turn Notes off or delete it in the laser software, or `edit plate.dxf cut.dxf "erase layer:Notes"`).

```
units mm
layer Cut color=red
rect 0,0 size=120x80 round=6 name=plate
hole 15,15 d=6 name=h1
hole 105,15 d=6
hole 105,65 d=6
hole 15,65 d=6
holes 60,40 count=6 pcd=40 d=5 name=bolts
slot 40,70 80,70 w=6 name=slot
layer Notes color=yellow
text 60,-12 PLATE 3mm ALU, kerf 0.15 h=4 align=center
dims plate
dimdiameter h1
measure plate
expect plate width=120
expect plate height=80
expect h1 radius=3
expect bolts count=6
```

## A two-room floor plan (PDF at 1:100 on A3, with a title block)

`make house.pdf house.txt` -> `saved house.pdf (A3 landscape, 1:100, page 420 x 297 mm)`. Walls are 250 thick
outside the 8000 x 6000 room outline; doors and windows cut their openings (`wall=`).

```
units mm
sheet A3 scale=1:100
layer Walls weight=0.5
walls 0,0 8000,0 8000,6000 0,6000 close t=250 name=outer
walls 4000,0 4000,6000 t=100 name=inner
layer Doors color=green
door 4000,1000 w=800 angle=90 swing=right wall=inner
door 8000,2000 w=900 angle=90 swing=left wall=outer
layer Windows color=cyan
window 8000,5000 8000,3500 wall=outer
window 0,2000 0,4000 wall=outer
window 1000,6000 3000,6000 wall=outer
layer Text color=yellow
text 2000,3000 LIVING align=middle
text 6000,3000 BEDROOM align=middle
dim 0,0 8000,0 offset=-1000
dim 8000,0 8000,6000 offset=1000
titleblock title="Two-room house" by=Ann number=A-100
```

## A mechanical part in inches (title block, centre lines, angle dimension)

`make bracket.pdf bracket.txt` -> `saved bracket.pdf (Letter landscape, 1:1, page 279 x 216 mm)`: the tool picked 1:1
to fit the part in the title block frame.

```
units in
sheet Letter
layer Part color=white weight=0.5
pline 0,0 @4,0 @0,1 @-3,0 @0,2 @-1,0 close round=0.125 name=body
hole 0.5,2.5 d=0.25 name=h1
hole 3.5,0.5 d=0.25
layer Center color=red linetype=center
line 0.5,2.1 0.5,2.9
line 0.1,2.5 0.9,2.5
layer Dims color=cyan
dims body
dimdiameter h1
dim 0,1 1,1 offset=0.4
dimangle 1,1 4,1 1,3
titleblock title="Angle bracket" by=Ann material="6061 aluminium, 1/8 in"
expect body width=4
```

## A site plan from bearings (m, 1:500)

`make site.dxf site.txt` -> `lot (line 14): 1 object(s), size 45.21 x 36.14, area 1292.86, perimeter 144.97`.
`@40<0` is 40 m at 0 degrees from the last point. Hatching `lot,house,drive` leaves the house and drive unhatched.

```
units m
sheet A3 scale=1:500
layer Boundary color=red linetype=phantom
pline 0,0 @40<0 @30<80 @38<170 close name=lot
layer Building color=white weight=0.5
rect 10,8 size=14x10 name=house
layer Paving color=8
rect 22,0 size=4x8 name=drive
layer Landscape color=green
hatch lot,house,drive pattern=grass
layer Notes color=yellow
text 17,13 HOUSE align=middle
north 52,30
measure lot
expect house area=140
titleblock title="Site plan, lot 12" by=Ann
```

## A top-down game level (m, 2 m tiles)

`make level.png level.txt` -> `saved level.png (PNG 2000x1200, white background)`; as `.dxf`: 13 hatches, 14 polylines
(wall runs merged), 3 labels (S, E, K).

```
units m
layer Walls color=8
tiles 0,0 size=2 rows=##########|#S.......#|#..###...#|#..#E#...#|#.......K#|##########
layer Grid color=cyan linetype=dotted
grid 0,0 cols=10 rows=6 size=2
```

## Copies, arrays, mirror, offset and a raw step

```
circle 10,10 r=2 name=c
array c rows=3 cols=4 dx=20 dy=15 name=grid
expect grid count=11
circle 100,0 r=2 name=p
array p count=6 center=80,0 name=ring
line 0,0 30,10 name=l
mirror l 0,0 0,10 name=lm
rotate l angle=90 about=0,0 copy=true name=lr
rect 200,0 size=50x30 name=r
offset r distance=5 side=out name=rbig
expect rbig width=60
offset r distance=5 side=in name=rsmall
expect rsmall area=800
fillet r r=4
step dimlinear object=$r at=[225,-20]
block knob from=c base=10,10
insert knob at=300,300 scale=2 name=k2
```

## Convert and edit

```
cadcraft-lite convert plate.dxf plate.dwg        # saved plate.dwg (DWG 2018, 16 objects ...)
cadcraft-lite convert plate.dwg back.dxf         # the same 16 objects
cadcraft-lite convert plate.dxf plate.pdf        # A4 landscape, fitted to the page
cadcraft-lite edit plate.dwg v2.dxf "layer Engrave color=blue
text 60,40 V2 h=6 align=middle
erase layer:Notes"
cadcraft-lite info v2.dxf                        # layers, objects with coordinates and areas
```
