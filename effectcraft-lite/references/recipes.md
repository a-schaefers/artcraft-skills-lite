# effectcraft-lite recipes (each one ran on EffectCraft 0.26.0)

Lower third from the built-in template, plus a tag (to .png: one frame, or .mp4):
```
template lower-third name="Ada Lovelace" title=Mathematician bar_color=#ff3366
text NEW where=top-right size=60 color=#ffcc00 at=1
```

Lower third over a video, 1.5 times the template's size (the template's backdrop is
removed and the video goes under it; the template lasts 6 s, so a 4 s clip ends early):
```
template lower-third name=Ada Lovelace title=Mathematician bar_color=#ff3366 scale=150
video clip.mp4
```
The same lower third for an editor, see-through: replace the `video` line with
`transparent` and save as `.mov` (`look OUT.mov 3` says "87% see-through").

Sale title card (1920x1080, 5 s):
```
comp 1920x1080 seconds=5 background=#0b1020
text SUMMER SALE size=180 where=middle animate=fade-up glow=true
shape rect size=900x14 color=#ff3366 where=bottom name=bar
move bar from=off-left to=960,900 at=0.4 for=0.8
text 50% OFF EVERYTHING size=70 color=#ffcc00 where=bottom at=1.5 animate=typewriter
fade text1 out for=0.6
```

Logo reveal: slam in with a glow, then the name (5 s, 1080p, dark blue):
```
comp 1920x1080 seconds=5 background=#0a1a3a
image logo.png size=30 where=920,430 name=logo glow=true
slam logo at=0 for=0.6 from=250
fade logo in for=0.3
text NOVA size=160 where=960,860 at=1.2 animate=fade-up speed=2 glow=#66ccff
```

Ad bumper, 9:16: slam in, shake on impact, then a typewriter line:
```
comp 1080x1920 seconds=4 background=#d01020
text SALE 50% OFF size=120 at=0.2 name=sale
slam sale at=0.2 for=0.35
shake sale at=0.55 for=0.4 amount=40
text Today only size=90 where=540,1250 at=1.2 animate=typewriter speed=2 color=#ffe14d
```

Transparent chapter title (save as `.mov`, `.webm`, `.png` or a folder):
```
comp 1920x1080 seconds=4
transparent
text Chapter 2 size=180 animate=fade-up speed=1.5 glow=true
fade text1 out for=0.5
```

Logo reveal with your own logo:
```
comp 1920x1080 seconds=4 background=#ffffff
image logo.png size=30 name=logo
scale logo 0-100 at=0 for=0.8
spin logo -90-0 at=0 for=0.8
effect Gaussian Blur on=logo blurriness=40-0 at=0 for=0.8
text ACME STUDIOS size=90 color=#111111 where=bottom at=1 animate=tracking
```

Vertical ad over a video (9:16):
```
comp 1080x1920 seconds=4
video clip.mp4 size=fill
solid #000000 opacity=45
text NEW DROP size=180 animate=bounce at=0.3
text SWIPE UP size=60 where=bottom color=#ffcc00 at=1.5
wiggle text2 speed=2 amount=8 at=1.5
```

Kinetic type, one word a second (good as .gif):
```
comp 1920x1080 seconds=3 background=#111111
text MAKE size=220 at=0 for=1
text IT size=220 at=1 for=1 color=#ff3366
text MOVE size=220 at=2 for=1 color=#ffcc00
scale text3 140-100 at=2 for=0.4
```

Transparent lower third for a video editor (save as `.mov`: ProRes 4444 with alpha):
```
comp 1920x1080 seconds=5
transparent
shape rect size=700x110 color=#ff3366 where=bottom-left name=bar
move bar from=off-left to=bottom-left at=0 for=0.6
text Ada Lovelace size=60 where=bottom-left at=0.4 animate=fade-up
```

Spinning sprite for a game, as transparent PNG frames (OUT with no ending, e.g. `star`):
```
comp 256x256 seconds=1 fps=12
transparent
shape star size=180 color=#ffcc00 outline=#aa6600 width=6 name=star
spin star 0-360 at=0 for=1 ease=linear
```

Glow: `glow=true` is a soft white halo behind the layer (Glow effect, Alpha Channel,
Behind, radius = height/12, intensity 1.5); `glow=#66ccff` tints it. The Glow effect
on top (its default) washes a picture out to white.

Checking: `effectcraft-lite sheet OUT.mp4 /tmp/s.png 8` prints the time of each frame per
row; `look OUT.mp4 0.2 2` gives colours at those times.
