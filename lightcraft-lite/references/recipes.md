<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a lightcraft/ -->
<!-- app: LightCraft 0.22.0 (85807710f) -->
# lightcraft-lite recipes (each one ran on LightCraft 0.22.0)

Instagram portrait post, moody:
```
look moody
crop 4x5
size 1080x1350
quality 85
```

Story / reel cover (9:16), warm and bright:
```
look golden-hour strength=70
exposure 0.3
size 1080x1920
```

Fix a dull photo, then darken a bright sky:
```
auto
vibrance 25
area top exposure=-0.8 size=0.4
```

Spotlight the subject (aim X,Y at it; measured: middle brighter, corners darker):
```
area 0.5,0.45,0.3 exposure=0.7
vignette -40
```

Black and white with punch:
```
bw
contrast 40
clarity 25
vignette -30
```

Teal-and-orange by hand:
```
grade shadows 200 35
grade highlights 35 30
saturation -10
```

Website banner with watermark:
```
crop 3x1
size 1500x500
watermark (c) Ann Example where=bottom-right opacity=0.6
metadata none
```

A whole folder, same look, web size (skips pictures already done):
```
lightcraft-lite batch ~/Pictures/trip ~/Pictures/trip-web "look warm-film
size 2048
quality 85" --as jpg
```

Choosing a look by eye: `lightcraft-lite looks IN.jpg /tmp/looks.png` (all 41), or name a
few: `lightcraft-lite looks IN.jpg /tmp/l.png moody cinematic neon-night`.
