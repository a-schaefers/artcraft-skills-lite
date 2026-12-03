<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a soundcraft/ -->
<!-- app: SoundCraft 0.21.0 (6771649f1) -->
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
12. **Fades are linear and exact.** An earlier version halved long fades (a 1.1 s fade on
    1.2 s showed only at the end); now fades longer than the sound are refused and a linear
    fade runs its whole length (the level in dB falls slowly first, then faster).
13. **Bouncing to the last sound cut off reverb tails**: without `bars`, the file now runs on
    by the reverb's decay (or the echo's length); with `bars N` it stops at the bar line.
14. **Ducking any track**: the automation level is that track's own volume (its `volume=`,
    or a `track NAME volume=` line) plus `duck`. `make` solos the ducked track afterwards
    and prints its level inside and outside the duck regions.
15. **Notes**: capital letters only (`c4` is refused: `b` is also the flat sign), octaves
    0-8; `Cb4` is B3 and `B#3` is C4. Lengths must be 1/1 to 1/64 (dotted `.`, triplet `t`):
    `1/3` is refused, use `1/8t`.
16. **Writing commands don't ask.** `step file.export_midi path=X` replaced an existing X, and
    ffmpeg writes an .mp3/.ogg/.m4a OUT in place (a hard link to a clip changed the clip):
    OUT and every path a step writes are checked against every file the plan reads, and an
    existing one needs `--replace`. `session.save_as` refuses an existing file unless given
    `replace: true`, which the tool now passes with `--replace`. A `.scraft` save copies its
    audio into `Audio Files/` beside it and never replaces a file there (`voice_01.wav`).
    SoundCraft doesn't expand `~` in a step's path (`FAILED ... ~/dir/t.mid`); the tool now
    passes the full path.
17. **A looped clip is copies, and each copy keeps the fades it had.** Fading before
    `clip.loop` made every repeat fade (music `fill=true fade-out=1` under a 7 s voice dipped
    to -24 dB every 2 s). The tool now loops first, then fades the first copy in and the last
    copy out; a cut-short last copy (`fill=true`) shorter than the fade-out is first joined to
    the copy before it (`edit.consolidate`, which a `.scraft` save keeps as
    `Audio Files/<track>_consolidated.wav`).
18. **Some writing commands pick their own file.** `file.print_score`,
    `file.send_to_sibelius` and `file.export_sibelius` (whose docs say `path` is required)
    without `path=` wrote `/tmp/Untitled.svg` and `/tmp/Untitled.musicxml` (over any file of
    that name), and `session.save` without one writes the open session's own file. So every
    writing step needs its `path=` (or `dir=`); only `file.export_session_text` may leave it
    out (it then returns the text and writes nothing). The tool also refuses any other step
    that would write a file it can't check. A `path=` that is not one file name
    (`path=5`, `path=["x.svg"]`) counts as none: SoundCraft wrote `/tmp/Untitled.svg` while
    the tool checked `x.svg`, so a writing step's `path=` must be plain text.
19. **`silence` once moved only the `clips` track**, so `clip a track=voice`, `silence 2`,
    `clip b track=voice` had no gap. Now everything after a `silence` starts that much later
    on every track (`silence 2 track=voice`: only that track).
20. **A stopped headless bounce still finishes.** After Ctrl-C (or a time limit's kill) the
    app, given its usual few seconds to quit, completed the bounce and wrote the half-made
    file beside OUT after the tool had cleaned up. The tool now bounces into its own cache
    folder, stops the app at once when a job fails or is stopped, and only then cleans up.
