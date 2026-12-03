<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a filmcraft/ -->
<!-- app: FilmCraft 0.21.0 (47fe40129) -->
# Editing in the open app, with the user

Use this when the user wants to watch, or to edit the same timeline with you. Every
command below ran in FilmCraft 0.21.0 on a real edit.

```
filmcraft-lite start                 open FilmCraft (once)
filmcraft-lite show plan.txt         build a plan in it: this STARTS A NEW PROJECT
filmcraft-lite save ~/Videos/x.fcproj
```

After the first `show`, never `show` again on work the user has touched: it replaces it.
Make every later change with `clips` and `do`, and `save` after each round.

## Read before you change anything

```
filmcraft-lite clips
```

prints every clip and transition with its id:

```
sequence 'Main': 17.5 s, 720x1280, 30 fps
  V1 clip 10: holiday.mov  0-6 s  (effects: lumetri)
  V1 clip 12: holiday.mov  6-9.5 s  (speed 40%)
  V2 clip 23: WHEN IT HAPPENS  0-5.5 s
  A1 clip 11: holiday.mov  0-6 s
  V1 transition 16: cross_dissolve 10 -> 12
```

The user may have changed things since your last look: run `clips` before every round.
Ids change after edits that split or replace clips.

## Commands that work on ids

Times in `do` are in ticks (254016000000 per second) unless the command takes `seconds`.

```
# effects: apply, then set settings (by the effect id from "effects NAME", or its index)
filmcraft-lite do effects.apply '{"clips":[12],"effect":"Camera Shake"}'
filmcraft-lite do effects.setParam '{"clip":12,"effect":"camera_shake","param":"amount","value":10}'
# animate: a keyframe at each time (timeline ticks), "keyframe": true
filmcraft-lite do effects.setParam '{"clip":12,"effect":"motion","param":"scale","value":100,"time":1524096000000,"keyframe":true}'
filmcraft-lite do effects.setParam '{"clip":12,"effect":"motion","param":"scale","value":150,"time":2387750400000,"keyframe":true}'
filmcraft-lite do lumetri.applyPreset '{"name":"Golden Dusk","clips":[10,12,14]}'

# transitions: on a clip's edge; remove by transition id
filmcraft-lite do sequence.applyVideoTransition '{"clip":10,"effect":"Flash","frames":8,"edge":"out","align":"center"}'
filmcraft-lite do sequence.removeTransition '{"transitions":[16]}'

# timing
filmcraft-lite do clip.speedDuration '{"clips":[36],"speed":200,"reverse":true,"ripple":true}'
filmcraft-lite do clip.frameHold '{"clips":[47]}'
filmcraft-lite do timeline.razor '{"time":3225003200000,"track":"V1"}'
filmcraft-lite do timeline.delete '{"clips":[53]}'
filmcraft-lite do timeline.place '{"item":1,"track":"V1","seconds":6,"sourceIn":{"seconds":1.4},"duration":{"seconds":1.4},"insert":true}'

# text
filmcraft-lite do graphics.newText '{"text":"REWIND","size":56,"seconds":0.7,"time":1524096000000}'
filmcraft-lite do graphics.set '{"clip":41,"layer":0,"props":{"align":"center","position":[360,640],"fill_color":"#ffffff","font_style":"Bold","stroke":true,"stroke_width":4,"stroke_color":"#000000"}}'

# sound
filmcraft-lite do clip.audioGain '{"clips":[11],"mode":"set","db":-6}'
filmcraft-lite do effects.apply '{"clips":[34],"effect":"Pitch Shifter"}'

# show the user
filmcraft-lite do playhead.set '{"seconds":0}'
filmcraft-lite do ui.playback '{"action":"play"}'
filmcraft-lite do ui.screenshot '{"panel":"Program","path":"/tmp/program.png"}'
```

`filmcraft-lite find WORD` and `filmcraft-lite params ID` look up any other command;
`filmcraft-lite effects "NAME"` lists an effect's settings.

## Traps met

- `timeline.delete` with `"ripple": true` fails when other tracks are sync-locked and
  have clips in the way: delete without ripple.
- `timeline.place` puts the clip's sound on A1 too: add `"video": false` for sound only,
  `"audio": false` for picture only. A missing track (`V5`) is an error, not created.
- `clip.frameHold` left a one-frame sliver after the clip: `clips` shows it; delete it.
  (In a plan, `freeze=S` does a clean hold.)
- Check each change with a Program-panel screenshot before the next one. Don't export
  unless the user asks: `save`, and let them say when to make the video.
- Ctrl+Z in the app undoes your steps one by one: tell the user so.
