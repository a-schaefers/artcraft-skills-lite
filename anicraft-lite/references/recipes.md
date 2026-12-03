<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a anicraft/ -->
<!-- app: AniCraft 0.3.0 (86bf7d6bd) -->
# anicraft-lite recipes (each one ran on AniCraft 0.3.0)

Bouncing ball with a title (GIF):
```
stage 320x240 fps=12 frames=24 background=#fffbe6
rect 320x40 at=160,220 color=#55aa33
circle 20 at=40,60 color=#ff3300 name=ball
move to=280,180 frames=1-12 ease=QuadIn
move to=280,60 frames=13-24 ease=QuadOut
spin turns=2
text Bounce! size=36 at=160,30 color=#223366 bold=true
fade from=0 to=100 frames=1-6
star 25 at=260,40 color=#ffcc00
effect glow color=#ff8800 blur=12
scale from=50 to=150 ease=ElasticOut
rect 40x40 at=60,150 color=#8844ff
morph circle 30 at=120,150 color=#00ccaa frames=1-20
```

Spinning coin sprite sheet for a game (`coin.png` + `coin.json`, see-through):
```
stage 64x64 fps=12 frames=12 background=none
circle 26 at=32,32 color=#f5c518 stroke=#b8860b thick=3 name=coin
scale to=5,100 frames=1-6 ease=SineIn
scale to=100,100 frames=7-12 ease=SineOut
output columns=6
```
`anicraft-lite make coin.txt coin.png` gives a 384x128 sheet, 6 x 2 frames of 64x64; the
JSON lists each frame's x, y, w, h and duration (ms).

Frame by frame, as PNG frames for an engine (`OUT` = `frames/`):
```
stage 64x64 fps=8 background=none
frame 1
circle 10 at=16,32 color=#ff0000
frame 2
circle 10 at=32,32 color=#00ff00
frame 3
circle 10 at=48,32 color=#0000ff
```

A sprite from separate pictures:
```
stage 40x40 fps=4
frame 1
image walk1.png at=20,20
frame 2
image walk2.png at=20,20
```

Meme sticker (text pops in, second line fades in and shakes, glowing star turns):
```
stage 400x400 fps=15 frames=30 background=#000000
text WHEN THE CODE size=38 color=#ffffff bold=true at=200,60 name=top
scale from=0 to=100 frames=1-8 ease=BackOut
text WORKS FIRST TRY size=35 color=#ffee00 bold=true at=200,340 name=bottom
fade from=0 to=100 frames=8-14
shake amount=8 frames=15-30
star 60 points=8 at=200,200 color=#ff3366
spin turns=1 ease=Linear
effect glow color=#ffffff blur=16
```

A picture sliding in, then shaking:
```
stage 200x150 fps=10 frames=14
image photo.png width=100 at=50,75
move to=150,75 frames=1-10 ease=SineInOut
shake amount=4 frames=10-14
```

A walking figure that loops (legs and arm swing from the hip and shoulder):
```
stage 160x160 fps=12 frames=12 background=#ffffff loop=true
rect 10x44 at=74,112 color=#334488 name=back-leg pivot=top
wiggle degrees=25 times=1
rect 10x44 at=86,112 color=#334488 name=front-leg pivot=top
wiggle degrees=-25 times=1
rect 24x46 at=80,68 color=#ee5522 name=body
circle 14 at=80,32 color=#ffcc99 name=head
rect 8x40 at=80,64 color=#aa3311 name=arm pivot=top
wiggle degrees=-30 times=1
```
Check one leg: `anicraft-lite look walk.gif 1 4 7 --only front-leg` (its centre moves out
at frame 4 and back at frame 7). To walk across, add `move to=...` lines to each part.

A swinging pendulum, a see-through looping sprite sheet:
```
stage 120x120 fps=12 frames=16 background=none loop=true
line 60,10 60,80 color=#555555 thick=3 name=rod pivot=start
wiggle degrees=30 times=1
circle 12 at=60,90 color=#dd3333 name=bob pivot=60,10
wiggle degrees=30 times=1
output columns=8
```
`make pend.txt pend.png` writes a 960x240 sheet and `pend.json`; `look pend.png` says it
is 95% transparent.
