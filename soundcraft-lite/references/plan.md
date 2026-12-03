<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a soundcraft/ -->
<!-- app: SoundCraft 0.21.0 (6771649f1) -->
# soundcraft-lite plan words

A plan is lines; `#` starts a comment. Settings are `key=value` at the end of a line (a
value with spaces in quotes). Times are seconds or `m:ss`. `soundcraft-lite check PLAN`
reports every mistake without running. Order: synths, then clips/tones/notes/drums as
written, then music (so `fill` knows the end), ducking, effects, track lines, steps.

## Sound files

| Line | Does |
|---|---|
| `clip FILE` | placed after the last thing on its track (default track `clips`) |
| ` from=S to=S` | the part of the file to use (checked against its length) |
| ` at=S` | a fixed time instead of "after the last" |
| ` track=NAME` | another track (e.g. `voice`); each name is one track |
| ` volume=dB` | the clip's gain (-60..24) |
| ` fade-in=S fade-out=S` | linear fades of exactly that length (also `fadein=`/`fadeout=`); together they must fit in the clip |
| ` loop=N` | the clip N times in a row; `fade-in` at its start, `fade-out` at its real end |
| ` pitch=N` | semitones up/down (-24..24), same length |
| ` reverse=true` | backwards |
| `silence S [track=NAME]` | a gap: what follows starts S later on every track (or only on NAME) |
| `music FILE` | its own track `music`, from 0 (`at=` moves it); same settings as clip, but `volume=` is the track's fader |
| ` duck=-N` | N dB quieter wherever any other track plays (0.15 s margins); `make` prints the measured drop |
| ` under=TRACK` | duck only under that track |
| ` fill=true` | loop it to the end of the longest other track (fades go on the whole looped sound, as with `loop=`) |

## Made sounds

| Line | Does |
|---|---|
| `tone HZ seconds=S [wave=sine\|square\|saw\|triangle] [level=-12] [at=S] [track=sfx] [fade-in= fade-out=]` | a pure tone (level in dBFS peak) |
| `noise seconds=S [color=white\|pink] [level=-18] ...` | noise (wind, hiss, explosions with EQ + reverb) |

Tones and noises go one after another on track `sfx` unless `at=` is given.

## Music

| Line | Does |
|---|---|
| `tempo BPM` | once (default 120) |
| `synth NAME [instrument=synth\|drums\|sampler] [volume=dB] [SETTING=VALUE...]` | an instrument track; settings from `soundcraft-lite instruments` (synth: osc1_wave=saw\|square\|sine\|triangle, cutoff, resonance, amp_attack, amp_release, glide...; drums: kick_tune, snare_snappy, hat_decay...) |
| `synth NAME instrument=sampler file=SOUND.wav` | plays a sound on the keyboard (C4 = as recorded) |
| `notes NAME TOKENS [length=1/8] [velocity=100] [repeat=N] [at=S]` | notes after the last ones on that synth |
| tokens | `C4` (middle C), `F#3`, `Bb2`, `Cb4` (= B3), `60` (MIDI 0-127), `-` rest, `C4+E4+G4` chord, `C4:1/4` own length. Capital letters, octaves 0-8. Lengths 1, 2, 1/2, 1/4 (a beat), 1/8, 1/16, 1/32, 1/64, dotted `1/4.`, triplet `1/8t` (three in a beat) |
| `synth NAME ... duck=-N [under=TRACK]` | that synth quieter wherever the others (or TRACK) play: a bed under a voice |
| `drums NAME kick=PATTERN snare=... hat=... [step=1/16] [repeat=N] [at=S]` | one character per step: `x` hit, `X` loud, `o` soft, `.` or `-` rest, `\|` ignored |
| drum names | kick, rim, snare, clap, hat, pedalhat, openhat, lowtom, tom, hightom, crash, ride |

## Mixing and saving

| Line | Does |
|---|---|
| `effect NAME on=TRACK\|all\|master [SETTING=VALUE...]` | (default track names: `clips`, `sfx`, `music`, a synth's name) a plug-in after the ones already on that track (10 at most); settings and ranges: `soundcraft-lite effects NAME`; choices by name (`type="High Pass"`) |
| effects | eq_1band, eq_7band, compressor, expander_gate, de_esser, maximizer, channel_strip, room_reverb, plate_reverb, mod_delay, chorus, flanger, phaser, auto_pan, ring_mod, freq_shifter, saturator, lofi, pitch_shifter, gain, trim, invert, dc_offset_removal, time_shift, dither |
| `track NAME [volume=dB] [pan=-1..1] [mute=true] [duck=-N] [under=TRACK]` | the track's fader, balance, mute; ducking any track (relative to its volume=) |
| `bars N` | the saved file is exactly N bars of 4 beats at the tempo (seamless loops; sound past the last bar line is cut) |
| `loudness LUFS` | the saved file's loudness (-14 streaming, -16 podcasts, -23 broadcast): a Gain on the master, or, when peaks would pass -1 dB, a maximizer (peaks held at -1.5 dB) |
| `normalize` | the loudest peak to -0.1 dB |
| `bits 16\|24\|32f`, `rate 44100\|48000\|88200\|96000` | file format (default 16-bit, 48000 Hz) |
| `step ID key=value` / `step ID {json}` | any SoundCraft command (`commands WORD`, `params ID`); positions as `{"seconds":S}` |

Without `bars`, the file ends after the last sound plus the reverb/echo tail of any
reverb or delay effect (decay + pre-delay), so tails are not cut off.

Not allowed in a plan: bounce/save steps (OUT's ending decides), and steps that write a file
the tool can't check (`file.print_score` without `path=`; `file.export_midi path=X` is fine). Track names `main` and
`master` belong to SoundCraft.
