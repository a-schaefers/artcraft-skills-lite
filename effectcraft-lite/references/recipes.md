<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a effectcraft/ -->
<!-- app: EffectCraft 0.26.0 (0d9180bc6) -->
# effectcraft-lite recipes (each one ran on EffectCraft 0.26.0)

Lower third from the built-in template, plus a tag (to .png: one frame, or .mp4):
```
template lower-third name="Ada Lovelace" title=Mathematician bar_color=#ff3366
text NEW where=top-right size=60 color=#ffcc00 at=1
```

Lower third over a video, 1.5 times the template's size (the template's backdrop is
removed and the video goes under it; the template lasts 6 s, so the 4 s clip loops):
```
template lower-third name=Ada Lovelace title=Mathematician bar_color=#ff3366 scale=150
video clip.mp4 loop=true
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

"LIVE" badge for a stream overlay, top-right, see-through (save as `.mov`):
```
comp 1920x1080 seconds=4
transparent
shape rounded size=220x90 color=#e01020 where=top-right name=badge
text LIVE size=56 bold=true on=badge
pulse badge amount=6 speed=1
```

End screen with a pulsing subscribe button (10 s; the text pulses with its button):
```
comp 1920x1080 seconds=10 background=#101418
text Thanks for watching size=110 where=960,300 animate=fade-up speed=2
shape rounded size=520x130 color=#ff0033 where=960,640 name=button
text SUBSCRIBE size=64 bold=true on=button
scale button 0-100 at=0.5 for=0.4
pulse button amount=8 speed=1 at=1
```

Channel intro over a short, blurred clip (the 4 s clip loops for the 6 s; blur edges stay
clean because Repeat Edge Pixels is turned on):
```
comp 1280x720 seconds=6
video clip.mp4 loop=true
effect Gaussian Blur blurriness=20
solid #000000 opacity=35
text MY CHANNEL size=120 bold=true name=title
slam title at=0.3
text new videos every week size=44 where=640,470 at=1 animate=typewriter speed=2
```

Energetic kinetic type, 1080x1080: one word at a time, each slammed in, the background
colour cut with it, the last word shaken then pulsing:
```
comp 1080x1080 seconds=3 background=#111111
text MAKE size=300 bold=true at=0 for=0.5 name=w1
slam w1 at=0 for=0.25
solid #ffd400 at=0.5 for=0.5
text IT size=420 color=#111111 bold=true at=0.5 for=0.5 name=w2
slam w2 at=0.5 for=0.25
spin w2 -20-0 at=0.5 for=0.25
solid #ff2d6f at=1
text POP! size=320 bold=true at=1 name=w3
slam w3 at=1 for=0.3 from=500
shake w3 at=1.3 for=0.35 amount=30
pulse w3 amount=6 speed=2 at=1.8
```

Checking: `effectcraft-lite sheet OUT.mp4 /tmp/s.png 8` prints the time of each frame per
row; `look OUT.mp4 0.2 2` gives colours at those times.
