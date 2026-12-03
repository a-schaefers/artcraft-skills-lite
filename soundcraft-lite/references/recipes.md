<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a soundcraft/ -->
<!-- app: SoundCraft 0.21.0 (6771649f1) -->
# soundcraft-lite recipes (each one ran on SoundCraft 0.21.0)

Podcast / voice-over: music intro, voice from 3 s, music ducked under it, mastered:
```
music song.mp3 to=8 volume=-8 duck=-14 under=voice fade-out=2 fill=true
clip voice.mp4 at=3 track=voice
effect compressor on=voice threshold=-24 ratio=3 makeup=4
effect eq_1band on=voice type="High Pass" freq=90
loudness -16
```

Clean up a voice recording (gate the room noise, cut rumble, tame S sounds, even it out):
```
clip voice.mp4 to=4
effect expander_gate on=clips threshold=-45
effect eq_1band on=clips type="High Pass" freq=80
effect de_esser on=clips
effect compressor on=clips threshold=-20 ratio=3 makeup=3
loudness -16
```

Trim and join, with a gap and fades:
```
clip a.mp3 from=1 to=4 fade-in=0.5 fade-out=1
silence 1
clip b.wav volume=-6
```

An 8-bar beat with bass and chords, mastered loud (a maximizer holds the peaks):
```
tempo 96
synth kit instrument=drums
drums kit kick=x...x...x...x... snare=....x.......x... hat=x.x.x.x.x.x.x.x. repeat=8
synth bass osc1_wave=square cutoff=600
notes bass C2:1/4 C2:1/4 G1:1/4 A#1:1/4 repeat=8
synth keys osc1_wave=triangle amp_attack=40 amp_release=800
notes keys C4+D#4+G4:1/2 G3+A#3+D4:1/2 repeat=8
effect plate_reverb on=keys mix=30
track keys volume=-8
track bass volume=-4
loudness -14
```

Game sounds (save each to its own .wav):
```
# coin
tone 988 seconds=0.08 wave=square level=-10
tone 1319 seconds=0.25 wave=square level=-10 fade-out=0.2
```
```
# laser: falling saw blips with an echo
tone 1760 seconds=0.05 wave=saw level=-10
tone 1320 seconds=0.05 wave=saw level=-10
tone 880 seconds=0.05 wave=saw level=-10
tone 440 seconds=0.15 wave=saw level=-10 fade-out=0.15
effect mod_delay on=sfx
```
```
# explosion / thud: loud, low, with its reverb tail kept
noise seconds=1.2 color=pink level=-3 fade-out=1.1
effect eq_1band on=sfx type="Low Pass" freq=500
effect room_reverb on=sfx mix=35 decay=1.5
normalize
```
(2.7 s: the sound plus the reverb tail, peak -0.1 dB.)

A synth bed under a voice (the chords drop 12 dB while the voice talks):
```
tempo 90
synth bed osc1_wave=triangle amp_attack=300 amp_release=1500 volume=-6 duck=-12 under=voice
notes bed C3+G3+E4:1 A2+E3+C4:1 F2+C3+A3:1 G2+D3+B3:1
clip voice.mp4 at=2 track=voice
loudness -16
```
`make` prints `bed ducked at 1.85-6.15 s: bed alone is -21.5 dB outside, -33.1 dB inside`.

A seamless 4-bar game loop (exactly 4 x 4 x 60 / 100 = 9.6 s):
```
tempo 100
synth kit instrument=drums
drums kit kick=x...x...x...x... snare=....x.......x... hat=x.x.x.x.x.x.x.x. repeat=4
synth bass osc1_wave=square cutoff=700
notes bass C2:1/4 C2:1/4 Eb2:1/4 G1:1/4 repeat=4
bars 4
loudness -14
```

A lo-fi loop, saved as .ogg (needs ffmpeg):
```
clip song.mp3 to=4 loop=4
effect lofi on=clips
normalize
```

Higher and backwards, kept as a session to open in SoundCraft (`OUT.scraft`):
```
clip tone.mp3 to=2 pitch=12 reverse=true
```
