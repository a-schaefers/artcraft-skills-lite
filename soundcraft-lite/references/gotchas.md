# soundcraft-lite gotchas (met in testing, SoundCraft 0.21.0)

1. **SoundCraft saves only .wav, .flac and .aif.** `.mp3`/`.ogg`/`.m4a` are converted with
   ffmpeg when it is installed; otherwise save .wav or .flac.
2. **A bare number in a SoundCraft position is samples, not seconds.** The plan words always
   send seconds; in a `step`, write positions as `{"seconds":2.5}`.
3. **MIDI is 960 ticks per quarter note** (its own docs say 480; that is an eighth). Plan
   lengths (1/4, 1/8) are converted for you; in `step midi.note_add`, 960 = one beat.
4. **The track name "main" means SoundCraft's Main output**, and the master track is named
   "Master 1"; the plan refuses `main` and `master` as track names. The default track is
   `clips`.
5. **The fader stops at +12 dB** (higher is silently clamped), so `loudness` uses a Gain
   plug-in on the master, and a maximizer when the peaks would pass -1 dB.
6. **Heavy limiting raises true peaks above the sample peak** (a square bass at -14 LUFS:
   sample peak -1.0, true peak +0.2). The maximizer's ceiling is -1.5 dB for that reason;
   `make` warns when the true peak still passes 0 dB.
7. **Ducking writes absolute levels**: the music's level during speech is its volume plus
   `duck`, so give `volume=` on the music line when you also duck.
8. **Loudness needs 0.4 s or more.** Very short sounds (game blips) print "too short to
   measure loudness"; judge them by peak and the slices.
9. **Zero-crossing pitch checks fail on synth saws** (two oscillators, harmonics). Use
   `osc1_wave=sine osc2_wave=sine` when a test needs a pure note.
10. **Plain imports keep the file's position on the timeline when trimmed**; the tool trims
    and moves each clip itself, so clips stay back to back.
11. **There is no noise-reduction plug-in.** For hiss and room noise use
    `effect expander_gate` (threshold just above the noise) and an `eq_1band` high pass.
