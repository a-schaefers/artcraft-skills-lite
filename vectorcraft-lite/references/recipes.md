<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a vectorcraft/ -->
<!-- app: VectorCraft 0.25.1 (89be1ce0f) -->
# vectorcraft-lite recipes (each one ran on VectorCraft 0.25.1)

Each ran as `vectorcraft-lite make PLAN NAME.svg NAME.png`; pictures (figure.png) are the user's own.

## wordmark
Ring mark with a bar, wordmark lined up on the ring's middle.

```
canvas 800x300 bg=#ffffff
circle 150,150 100 fill=#ff6600 name=ring
circle 150,150 55 name=hole
subtract ring hole
rect 135,40 30,220 fill=#222222 name=bar
text ACME size=120 font=Inter style=SemiBold color=#222222 at=500,150 name=word
align word vcenter to=ring
```

## badge
Round badge: text over the top and along the bottom in one ring.

```
canvas 400x400
circle 170 fill=#1e3a8a stroke=#fbbf24 weight=8 name=badge
star 70 fill=#fbbf24
text PREMIUM QUALITY arc=top radius=115 size=30 font=Inter style=SemiBold color=#ffffff
text EST 2026 arc=bottom radius=115 size=26 color=#fbbf24
effect badge shadow x=4 y=4 blur=6 opacity=50
```

## icon set
Three 64 px icons, one artboard each: saves icon-set-home.svg, -search.svg, -heart.svg (and .png).

```
canvas 64x64
artboard home
polygon 32,26 24 sides=3 fill=#333333 name=roof
rect 16,30 32,24 fill=#333333
rect 28,40 8,14 fill=#ffffff name=door
artboard search
circle 27,27 15 fill=none stroke=#333333 weight=6
line 38,38 54,54 stroke=#333333 weight=7 cap=round
artboard heart
path M 32 54 C 10 40 6 28 12 18 C 18 8 30 10 32 20 C 34 10 46 8 52 18 C 58 28 54 40 32 54 Z fill=#e53935
```

## sunburst
Twelve rays from one rect and copy ... rotate= around the centre; radial gradient sun.

```
canvas 512x512 bg=#87ceeb
rect 246,40 20,80 fill=#ffb300 name=ray
copy ray count=11 rotate=30 around=256,256
circle 120 gradient=#fff176,#ff8f00 radial=true name=sun
text SUNNY DAY size=60 font="TeX Gyre Adventor" style=Bold color=#ffffff at=256,460 shadow=true
```

## sticker
Group the art, then sticker gives it a white die-cut edge with a shadow.

```
canvas 500x500 bg=#4caf50
circle 220,200 90 fill=#e53935
star 300,260 80 fill=#fdd835 stroke=#000000 weight=3
text WOW! size=90 font="TeX Gyre Heros" style=Bold at=250,380 color=#000000
group circle1 star1 text1 name=art
sticker art border=14 shadow=true
align sticker1 center
```

## poster a4
A4 in mm (positions in mm, font sizes in pt); PNG comes out 2480x3508 (300 ppi), PDF for print.

```
canvas a4 bg=#111827
rect 0,0 210,120 gradient=#7c3aed,#db2777 angle=-45
text SUMMER size=110 font=Inter style=SemiBold color=#ffffff at=105,60 width=170 name=title
text LIVE MUSIC • FOOD • FRIENDS size=18 color=#f9fafb at=105,140 tracking=200
text Saturday 14 June, Riverside Park. Doors open at 6 pm. Bring a blanket and your friends. box=150,60 at=30,170 size=14 color=#d1d5db align=left
line 30,230 180,230 stroke=#db2777 weight=2 dash=6,4
polygon 105,255 8 sides=3 fill=#ffffff rotate=180
```

## game ui
Game UI pieces, one artboard each (button, coin, health bar); add ui@2x.png for retina.

```
canvas 128x128
artboard button 256x96
rect 8,8 240,80 radius=24 gradient=#66bb6a,#2e7d32 stroke=#1b5e20 weight=4
text PLAY size=40 font=Inter style=SemiBold color=#ffffff at=128,48 shadow=#1b5e20
artboard coin 128x128
circle 64,64 56 gradient=#ffe082,#ff8f00 stroke=#e65100 weight=4
circle 64,64 40 fill=none stroke=#fff3e0 weight=3 opacity=60
star 64,64 26 fill=#fff8e1
artboard health 256x48
rect 4,8 248,32 radius=16 fill=#263238
rect 8,12 170,24 radius=12 gradient=#ef5350,#b71c1c angle=0
```

## meme
Meme: picture full width, white letters with a black stroke, width= fits each line.

```
canvas 600x450
image figure.png width=600 at=0,0 name=photo
text WHEN THE PLAN size=56 font="TeX Gyre Heros Cn" style=Bold color=#ffffff stroke=#000000 weight=3 at=300,75 width=540
text CHECKS EVERYTHING size=56 font="TeX Gyre Heros Cn" style=Bold color=#ffffff stroke=#000000 weight=3 at=300,385 width=540
```

## trace recolor
Picture to vector shapes, then one colour swapped (look lists the colours).

```
canvas 400x300
trace figure.png preset=logo name=fig
recolor fig #50963c #8e24aa
```

## text on curve
Text along a drawn curve (the curve itself is not drawn).

```
canvas 300x300
path M 40 200 Q 150 60 260 200 name=curve
text ALONG THE CURVE on=curve size=24 color=#1e88e5
```

## Delivering a logo (commands that ran)

```
vectorcraft-lite convert logo.svg logo.pdf logo.eps logo-big.png --size 1600
vectorcraft-lite icons logo.svg icons 16,32,48,180,512     # square PNGs, a wide logo centred
vectorcraft-lite edit logo.svg "recolor #ff6600 #00897b" logo-teal.svg logo-teal.png
```
