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

## Black and white, blur and other effects

```
clip IN.mp4 from=0 to=5
step effects.apply {"clips": ["$clip1"], "effect": "Black & White"}
step clip.audioGain clips=["$audio1"] mode=set db=-3
```

Find names with `filmcraft-lite effects WORD` (e.g. `blur`, `white`). In a step, `$clip1`
is the picture of the first clip line, `$audio1` its sound, `$music1` and `$text1` the
first music and text lines. Any command works (`filmcraft-lite find WORD`, then
`filmcraft-lite params ID`); `make` checks every step's name and parameter names first.
Saving is never a step: OUT's ending decides it.

## Hand it to the user to finish in the app

Save as `OUT.fcproj` instead of `.mp4`. Later, `filmcraft-lite export OUT.fcproj FINAL.mp4`.
