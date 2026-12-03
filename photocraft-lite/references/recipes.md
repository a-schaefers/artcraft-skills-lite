<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a photocraft/ -->
<!-- app: PhotoCraft 0.23.1 (45066c482) -->
# Recipes

Every recipe below ran in PhotoCraft 0.23.1 (`tests/test_pc.py` runs most of them).
Replace the CAPITAL words. Coordinates are pixels of the original picture.
Put the steps of several recipes into one steps file (one step per line), in this order:

  Cut out, New background, Drop shadow, Glow, Painterly, Recolor, Colour grade, Caption, Resize

## Quick jobs (words)

Each of these ran (with real numbers for the CAPITAL words) (`tests/test_pc.py`, class `Words`). A word is sized from the
picture as it is at its line, so a `caption` after `fit` fits the new size.

Instagram post, black and white, caption:
```
fit 1080x1080
look bw
caption "NEW IN STORE"
```

Banner from a wide photo, warm, logo in the corner, frame:
```
fit 1500x500
look warm strength=0.7
vignette strength=0.4
place ~/Pictures/logo.png where=bottomRight width=180 opacity=0.85
border size=10 color=#ffffff
```

Whole picture without cropping, on a coloured background (a story, 9:16):
```
fit 1080x1920 mode=contain color=#101820
```

Hide a face, a plate or a name (find the area with `probe`, or ask the user). `redact` merges
the layers first, so nothing under it keeps the original, and a `.pcraft` drops the photo's
EXIF/XMP (a camera's thumbnail of the whole photo is in it):
```
redact X Y W H
redact X2 Y2 W2 H2 style=blur
caption "FACES HIDDEN"
```
Captions and logos go after the redacts. Undo, history and paste steps after a redact are
refused (they can bring the original back): put them before it.

Make a dull photo pop: `enhance` (auto tone and sharpening; `denoise=true` for a noisy one),
then `look vivid strength=0.6`.

Same edit on many pictures: write the steps once, then
`photocraft-lite batch steps.txt ~/Pictures/out ~/Pictures/trip/*.jpg --as jpg`.
Each picture is sized on its own; outputs that exist are skipped.

## Cut out a subject from a flat background

First run `photocraft-lite seeds IN`. It prints one point per background patch.
Use the first point with `mode=replace`, every other point with `mode=add`.

```
layer.selectTop
select.magicWand x=X1 y=Y1 tolerance=18 mode=replace
select.magicWand x=X2 y=Y2 tolerance=18 mode=add
select.modify.expand radius=1
select.inverse
layer.layerMask.revealSelection
layer.renameLayer name=Subject
```

Check: `stats OUT` shows the background cells as `-` (transparent) when nothing is behind.
If `seeds` finds no background, the picture has no flat background: tell the user.

## New background (sunset sky with clouds)

Needs the cut-out first. Change the two gradient colours for another sky
(`from` is the bottom, `to` is the top).

```
layer.new.layer name=Clouds mode="Soft Light" opacity=0.7
filter.render.clouds seed=7 foreground=#1a1030 background=#ffd3a0
layer.arrange.sendToBack
layer.newFillLayer.gradient from=#ff7a2f to=#1c1147 angle=90 style=linear
layer.renameLayer name=Sky
layer.arrange.sendToBack
```

Plain colour instead: `layer.newFillLayer.solidColor color=#RRGGBB`, then
`layer.arrange.sendToBack`.

## Drop shadow on the subject

```
layer.select name=Subject
layer.layerStyle.dropShadow color=#000000 opacity=55 angle=120 distance=8 size=16
```

## Glow on one object (picked by its colour)

`probe` a point on the object first. `range` keeps the pick near that point (percent of the
picture's longer side): make it just big enough to cover the object.

```
layer.select name=Subject
select.colorRange select=sampledColors points=[[X,Y]] fuzziness=45 localized=true range=25 sampleAllLayers=false
layer.new.layerViaCopy
layer.renameLayer name=Glow
layer.layerStyle.outerGlow color=#ffd75a opacity=85 blend=screen technique=softer spread=12 size=20
```

If the glow also lights up nearby things of a similar colour, outline the object first and
keep only its colour inside the outline: put these two steps in place of the colorRange step.

```
select.lasso points=[[X1,Y1],[X2,Y2],[X3,Y3],[X4,Y4]] polygonal=true
select.colorRange select=blues sampleAllLayers=false mode=intersect
```

(`select` can be `reds`, `yellows`, `greens`, `cyans`, `blues`, `magentas`.)
A glow layer copied from a cut-out subject can carry bits of the old background. If so, add
`layer.layerMask.moveTo layer=SUBJECT_ID to=Glow copy=true` after the
rename (`layers` in live mode, or `layer.list`, shows the ids).

## Painterly or comic look

Merges what is visible into a new top layer, filters it, and lets the original show through.

```
layer.selectTop
layer.stampVisible
layer.renameLayer name=Painterly
filter.gallery.posterEdges edgeThickness=2 edgeIntensity=1 posterization=4
layer.setProps opacity=0.55
```

Other looks: `find gallery` lists the Filter Gallery (`filter.gallery.cutout`,
`filter.gallery.dryBrush`, ...). Run `params` on one before using it.

## Recolor one area (picked by its colour)

After Painterly (see gotchas). `saturation=-85` turns it grey/steel. To make it another
colour use `colorize=true hue=0..360 saturation=0..100` instead.

```
select.colorRange select=sampledColors points=[[X,Y]] fuzziness=40 sampleAllLayers=true
layer.newAdjustmentLayer.hueSaturation saturation=-85 lightness=-6 name=Recolor
```

## Colour grade the whole picture

Cooler shadows, warmer highlights. Each value is [cyan-red, magenta-green, yellow-blue], -100..100.

```
layer.selectTop
layer.newAdjustmentLayer.colorBalance shadows=[-8,0,12] midtones=[0,0,0] highlights=[10,0,-10] name=Grade
```

## Caption (meme text)

`x` is the centre of the text, `y` is its baseline (the bottom of the letters). A good
bottom caption: `x` = width / 2, `y` = height - 20. `size` is in points; check the
`bounds` the result prints ([left, top, right, bottom]) and adjust. `run` warns when the
text runs off the picture and names a `size` that fits: use it and run again.

```
layer.selectTop
type.create x=X y=Y text="YOUR TEXT" align=center font=Inter size=40 color=#ffffff name=Caption
type.setStyle weight=900
layer.layerStyle.stroke size=4 position=outside color=#000000 opacity=100
layer.layerStyle.dropShadow color=#000000 opacity=60 angle=120 distance=4 size=8
```

Fonts: `type.fonts` in a `run` prints the list. Inter, DejaVu Sans, Liberation Sans
and Noto Sans come with the Flatpak; installed another way it sees your system's fonts (check the list).

## Resize (always last)

Keep the shape: new height = old height × new width / old width.

```
image.imageSize width=W height=H resample=bicubicSmoother
```

Smaller pictures: `resample=bicubicSharper`. Doubling is the most that still looks good.

## Convert a file only

No steps needed: `photocraft-lite export IN.png OUT.jpg` (the extension picks the format:
png, jpg, webp, tif, psd, ...). To make the file smaller, `run` the Resize recipe first.
