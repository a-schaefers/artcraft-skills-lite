<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a filmcraft/ -->
<!-- app: FilmCraft 0.21.0 (1d72183db) -->
# Recipes

Every plan below ran in FilmCraft 0.21.0 (`tests/test_fc.py` runs each kind).
Replace the CAPITAL words, save it as `plan.txt`, run `filmcraft-lite make plan.txt OUT.mp4`.
Run `filmcraft-lite info FILE` first to learn each file's length.

## Cut a part out of a video

```
clip IN.mkv from=START to=END
```

Check: `info OUT.mp4` says END minus START seconds. A one-line plan can go straight on
the command line: `filmcraft-lite make 'clip ~/Videos/IN.mkv from=20:00 to=20:05' OUT.mp4`.

## Join several videos

```
clip A.mp4 from=0 to=5
clip B.mov from=12 to=20
dissolve 0.5
```

Leave out `dissolve` for hard cuts. A video of another shape (a phone video in a wide
one) gets black bars; add `fit=fill` to its line to fill the frame (it crops instead).

## Slideshow from pictures and a song

```
size 1920x1080
clip PIC1.jpg seconds=4
clip PIC2.png seconds=4
clip PIC3.jpg seconds=4
dissolve 1
fade 1
music SONG.mp3 from=0
```

Give `size` when there is no video: otherwise it is 1920x1080 at 30 fps. The music is cut
where the pictures end and fades out over 1 s (`fade=0` on the music line for none). To
fit the whole song, make the pictures' seconds add up to the song's length from `info`.

## Put music under a video (and silence its own sound)

```
clip IN.mp4 from=0 to=30 mute=true
music SONG.mp3 from=15 volume=-6
```

Without `mute=true` both play: lower the music with `volume=-12` so voices stay clear.

## A title or caption

```
clip IN.mp4 from=0 to=10
text My Trip at=0 for=3 where=middle size=120
text Day one at=4 for=3 where=bottom color=#ffcc00
```

Text is white (or `color`) with a black outline, centred left to right.

## Speed up or slow down

```
clip IN.mp4 from=10 to=20 speed=200
```

200 is twice as fast (10 s become 5 s), 50 is slow motion (10 s become 20 s).

## Vertical video for phones

```
size 1080x1920
clip WIDE.mkv from=START to=END fit=fill
text TITLE where=top
```

`fit=fill` keeps the middle of the wide picture. Without it the video is a small strip.

## A GIF, or just the sound

Same plan as "Cut a part", saved as `OUT.gif` (480 pixels, 15 frames a second, no sound)
or `OUT.mp3`. A reaction GIF: 1 to 3 seconds, maybe slowed with `speed=60`.

## Effects, animated or on one clip

```
clip IN.mp4 from=0 to=5
clip IN.mp4 from=20 to=25
effect Gaussian Blur on=2 blurriness=0-40
effect Brightness & Contrast on=1 brightness=0--100
effect Studio Reverb on=2 room=80
```

`filmcraft-lite effects blur` finds names; `filmcraft-lite effects "Gaussian Blur"` lists a
name's settings. `0-40` animates over the clip (`0--100` goes from 0 to -100). A sound
effect (reverb, Pitch Shifter `semitones=-5`, Distortion) changes the clip's sound.

## Transitions between particular clips

```
clip A.mp4 from=0 to=4
clip A.mp4 from=10 to=13
clip B.mp4 from=0 to=5
transition flash after=1 for=0.3
transition push after=2
```

## A colour look

```
clip IN.mp4 from=0 to=10
grade warm
```

Or `grade bw on=2` for one clip. `filmcraft-lite looks` lists them all.

## Reverse, freeze and Ken Burns

```
size 1920x1080
clip IN.mp4 from=3 to=5 reverse=true
clip IN.mp4 from=10 to=12 freeze=2
clip PIC.jpg seconds=4 zoom=100-160 pan=right
clip PIC2.jpg seconds=4 zoom=150-100
```

`freeze=2` holds the clip's last frame 2 s. For a slideshow, give each picture its own
zoom or pan so it never sits still.

## Wide video to vertical without black bars

```
size 1080x1920
clip WIDE.mkv from=1200 to=1210 fit=fill
clip WIDE.mkv from=1215 to=1220 fit=fill pan=right
clip WIDE.mkv from=1300 to=1305 fit=blur
```

`fit=fill` keeps the middle; `pan=right` travels across the wide picture (the subject
off-centre). `fit=blur` shows the whole picture over a blurred, darker copy of itself.

## Blur or pixelate a face that moves

```
size 360x640
clip IN.mov from=6 to=9
effect Mosaic horizontal=12 vertical=12 area=124,101,120,150 shape=ellipse follow=true
```

`area` is left, top, width, height in pixels of the finished video: find it with `frame`
(if you can see images) or `look`. The `ok` line says how many frames it followed; check
with `sheet`. `invert=true` blurs everything except the area (use Gaussian Blur).

## Picture-in-picture, a logo, green screen

```
clip MAIN.mp4
overlay CAM.mp4 from=5 to=8 where=bottom-right size=25
overlay LOGO.png where=top-right size=15 opacity=80
overlay GREENSCREEN.mp4 from=0 to=4 at=2 where=full key=green
```

A video with a black background (sparks, light leaks): `key=black`.

## Narration with music that ducks under it

```
clip IN.mp4 from=0 to=20 mute=true
music SONG.mp3 volume=-6 duck=true
voice Welcome to the island. [pause 1s] Here is how it began. at=1
voice And that was the day it all changed. at=12 voice=basic-male
loudness -14
```

The `ok` line of each voice says where it ends: start the next one after that.

## Subtitles from an .srt file

```
clip IN.mp4 from=0 to=60
subtitles IN.srt size=40 box=true
```

They are burned into the picture. Keep `text` lines away from the subtitles' edge
(`where=top` text with bottom subtitles).

## Titles that animate

```
clip IN.mp4 from=0 to=8
text BIG NEWS at=0 for=3 where=middle in=typewriter out=fade
text the details at=3 for=4 where=bottom in=pop box=true
```

## Find the shots, then cut the best ones

```
filmcraft-lite scenes LONG.mkv 1200 1260
filmcraft-lite sheet LONG.mkv sheet.png 12
```

`scenes` lists each shot's start and end; use them as `from`/`to` in the plan.

## Any other FilmCraft command

```
clip IN.mp4 from=0 to=5
step effects.apply {"clips": ["$clip1"], "effect": "Black & White"}
step clip.audioGain clips=["$audio1"] mode=set db=-3
```

In a step, `$clip1` is the picture of the first clip line, `$audio1` its sound, `$music1`,
`$text1`, `$overlay1` and `$voice1` the first of those lines. Any command works
(`filmcraft-lite find WORD`, then `filmcraft-lite params ID`); `make` checks every step's
name and parameter names first. Saving is never a step: OUT's ending decides it, and a
step that would write or change any other file is refused.

## Hand it to the user to finish in the app

Save as `OUT.fcproj` instead of `.mp4`. Later, `filmcraft-lite export OUT.fcproj FINAL.mp4`.
For an editor who wants the best quality, save `OUT.mov` (ProRes: large files).
