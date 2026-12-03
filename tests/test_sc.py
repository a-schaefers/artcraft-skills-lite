"""Tests for soundcraft-lite's sc.py, against the real SoundCraft Flatpak.

    python3 -m unittest tests.test_sc                    headless tests (no window)
    SC_LIVE=1 python3 -m unittest tests.test_sc          also the live-app test (opens a window, no sound)

Skipped entirely when the Flatpak ai.storyteller.soundcraft isn't installed.
Fixtures: tone.mp3 is 8 s of 660 Hz; colors.mp4 is 4 s with a 440 Hz tone.
Levels are read from the saved WAV by lite.wav_levels (peak/RMS in dBFS, per time slice).
"""
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SC = ROOT / "soundcraft-lite" / "scripts" / "sc.py"
FIX = ROOT / "tests" / "fixtures"
TONE, COLORS = FIX / "tone.mp3", FIX / "colors.mp4"
sys.path.insert(0, str(ROOT / "shared"))
import lite  # noqa: E402


def have_app() -> bool:
    return shutil.which("flatpak") is not None and subprocess.run(
        ["flatpak", "info", "ai.storyteller.soundcraft"], capture_output=True).returncode == 0


def sc(*args, env=None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SC), *map(str, args)], capture_output=True, text=True,
                          timeout=600, env={**os.environ, **(env or {})})


def slices(path: Path, n: int) -> list[float]:
    return lite.wav_levels(path, n)["slices_db"]


def frequency(path: Path, start: float, end: float) -> float:
    """Dominant frequency of the left channel between start and end (zero crossings)."""
    with wave.open(str(path), "rb") as f:
        rate, ch, width = f.getframerate(), f.getnchannels(), f.getsampwidth()
        f.setpos(int(start * rate))
        raw = f.readframes(int((end - start) * rate))
    vals = [int.from_bytes(raw[i:i + width], "little", signed=True) for i in range(0, len(raw), width * ch)]
    crossings = sum(1 for a, b in zip(vals, vals[1:]) if a < 0 <= b)
    return crossings / (end - start)


@unittest.skipUnless(have_app(), "SoundCraft Flatpak not installed")
class Headless(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="sc-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def make(self, plan: str, name: str = "o.wav") -> Path:
        out = self.tmp / name
        r = self.last = sc("make", plan, out)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn(f"saved {out}", r.stdout)
        self.assertTrue(out.exists())
        return out

    def test_help_lists_every_command(self):
        out = sc().stdout
        for cmd in ("make", "check", "info", "levels", "effects", "instruments", "commands", "params", "start",
                    "show", "do", "save", "quit"):
            self.assertIn(f"  {cmd}", out)

    def test_clips_trim_join_back_to_back_with_a_gap(self):
        out = self.make(f"clip {TONE} from=1 to=4\nsilence 1\nclip {COLORS} to=2")
        lv = lite.wav_levels(out, 6)
        self.assertAlmostEqual(lv["seconds"], 6, delta=0.05)
        s = lv["slices_db"]
        self.assertLess(s[3], -80)  # 3-4 s: the silence
        self.assertGreater(s[1], -40)
        self.assertAlmostEqual(frequency(out, 0.5, 2.5), 660, delta=15)
        self.assertAlmostEqual(frequency(out, 4.2, 5.8), 440, delta=15)

    def test_fades_ramp_and_loop_repeats(self):
        out = self.make(f"clip {TONE} to=2 loop=3 fade-in=1 fade-out=1")
        lv = lite.wav_levels(out, 12)
        self.assertAlmostEqual(lv["seconds"], 6, delta=0.05)
        s = lv["slices_db"]
        self.assertLess(s[0], s[1] - 3)  # 0-0.5 s quieter than 0.5-1 s: fading in
        self.assertLess(s[3] - 0.5, s[2] + 10)

    def test_music_ducks_under_the_voice(self):
        out = self.make(f"clip {COLORS} at=2 to=2 track=voice\nmusic {TONE} volume=-6 duck=-20 under=voice")
        with_voice = frequency(out, 2.4, 3.6)
        self.assertAlmostEqual(with_voice, 440, delta=30)  # the voice dominates while the music is down
        s = slices(out, 8)
        self.assertGreater(s[6], -40)  # and after it, back up
        # the music by itself during the voice is about 20 dB down: measure with the voice muted
        muted = self.make(f"clip {COLORS} at=2 to=2 track=voice\nmusic {TONE} volume=-6 duck=-20 under=voice\n"
                          "track voice mute=true", "m.wav")
        m = slices(muted, 8)
        self.assertLess(m[2], m[0] - 15)
        self.assertLess(m[3], m[6] - 15)

    def test_a_synth_bed_ducks_and_make_reports_by_how_much(self):
        self.make(f"tempo 120\nsynth bed osc1_wave=sine osc2_wave=sine volume=-6 duck=-18 under=voice\n"
                  f"notes bed C4:1 C4:1 C4:1 C4:1\nclip {COLORS} at=2 to=2 track=voice")
        line = [ln for ln in self.last.stdout.splitlines() if "bed ducked at 1.85-4.15 s" in ln]
        self.assertTrue(line, self.last.stdout)
        down = float(line[0].split("(")[1].split(" dB down")[0])
        self.assertAlmostEqual(down, 18, delta=1.5)

    def test_a_track_line_ducks_too(self):
        self.make(f"clip {COLORS} at=2 to=2 track=voice\nclip {TONE} track=bed\ntrack bed volume=-3 duck=-12")
        self.assertIn("bed ducked at 1.85-4.15 s", self.last.stdout)
        self.assertIn("(12.0 dB down)", self.last.stdout.replace("(11.9", "(12.0").replace("(12.1", "(12.0"))

    def test_a_long_fade_is_linear_over_its_whole_length(self):
        out = self.make("tone 440 seconds=1.2 level=-6 fade-out=1.1")
        s = slices(out, 12)  # 0.1 s each
        self.assertLess(s[1], s[0] - 0.2)  # already falling at 0.1-0.2 s
        self.assertTrue(all(b < a for a, b in zip(s[1:], s[2:])), s)  # falling all the way
        self.assertLess(s[11], s[0] - 20)

    def test_bars_make_an_exact_loop_and_reverb_tails_are_kept(self):
        out = self.make("tempo 100\nsynth kit instrument=drums\ndrums kit kick=x...x...x...x... repeat=2\n"
                        "effect room_reverb on=kit decay=2\nbars 2")
        self.assertEqual(lite.wav_levels(out)["seconds"], 4.8)
        tail = self.make("noise seconds=1.2 color=pink level=-3 fade-out=1.1\neffect room_reverb on=sfx decay=1.5", "t.wav")
        lv = lite.wav_levels(tail, 9)
        self.assertGreater(lv["seconds"], 2.5)  # 1.2 s of sound + the 1.5 s reverb tail
        self.assertLess(lv["slices_db"][-1], -60)  # and the tail dies away inside the file

    def test_synth_notes_drums_and_tones_land_where_written(self):
        out = self.make("tempo 120\nsynth lead osc1_wave=sine osc2_wave=sine\nnotes lead A4 - - - - - - - A5 length=1/8\n"
                        "synth kit instrument=drums\ndrums kit kick=x... at=2\n"
                        "tone 1000 seconds=0.5 wave=sine at=3")
        s = slices(out, 14)  # 3.5 s in 0.25 s slices
        self.assertGreater(s[0], -50)   # A4 at 0 s
        self.assertLess(s[2], -60)      # rest at 0.5 s
        self.assertGreater(s[8], -50)   # kick at 2 s
        self.assertGreater(s[12], -30)  # tone at 3 s
        self.assertAlmostEqual(frequency(out, 3.05, 3.45), 1000, delta=20)
        self.assertAlmostEqual(frequency(out, 0.02, 0.2), 440, delta=40)

    def test_effects_pitch_and_loudness(self):
        out = self.make(f"clip {TONE} to=2 pitch=12\neffect room_reverb on=clips mix=50 decay=3\nloudness -16")
        r = sc("levels", out, 4)
        self.assertIn("loudness -16.0 LUFS", r.stdout)
        self.assertAlmostEqual(frequency(out, 0.2, 1.8), 1320, delta=40)

    def test_a_loud_target_holds_peaks_with_a_maximizer(self):
        out = self.make("synth b osc1_wave=square\nnotes b C2:1/4 C2:1/4 G1:1/4 G1:1/4 repeat=3\nloudness -7")
        self.assertIn("peaks held at -1.5 dB", self.last.stdout)
        lv = lite.wav_levels(out)
        self.assertLess(lv["peak_db"], -1.3)
        self.assertIn("loudness -7", self.last.stdout)

    def test_normalize_and_other_formats(self):
        out = self.make(f"clip {TONE} to=1\nnormalize", "n.flac")
        self.assertIn("peak -0.1 dB", sc("levels", out).stdout)
        sess = self.make(f"clip {TONE} to=1", "s.scraft")
        self.assertIn("# OF AUDIO TRACKS:\t1", sc("info", sess).stdout)

    def test_every_mistake_is_reported_before_running(self):
        out = self.tmp / "x.wav"
        r = sc("make", f"tempo fast\nclip {TONE} from=5 to=3 volum=3\nsynth lead osc1_wave=sqare cutof=100\n"
                       "notes lead C4 H4\nnotes bass C2\neffect revrb on=lead\neffect compressor on=nowhere ratio=500\n"
                       "step file.bounce_mix path=/tmp/x.wav\nstep mix.volume trakcs=1\nwobble 3", out)
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED: 13 problem(s)", r.stdout)
        for text in ("tempo must be a number", 'did you mean "volume"', "to= must be after from=",
                     'did you mean "Square"', 'did you mean "cutoff"', 'H4: not a note', "add a line `synth bass`",
                     'did you mean "room_reverb"', "ratio must be from 1 to 100", "on=nowhere: no such track",
                     'leave out "file.bounce_mix"', 'did you mean "tracks"', '"wobble" is not a plan word',
                     "nothing was saved"):
            self.assertIn(text, r.stdout)
        self.assertFalse(out.exists())

    def test_notes_lengths_and_fades_are_checked(self):
        r = sc("check", f"synth lead\nnotes lead E9 c4 Cb4 B#3 G4:1/8t 128 C4:1/3\nnotes lead C4 volume=3\n"
                        f"clip {TONE} to=2 fade-in=1.5 fade-out=1\ntone 440 seconds=0.5 fade-out=0.6\n"
                        "effect compressor on=lead ratio=300 threshold=-90 makeup=99")
        self.assertEqual(r.returncode, 1)
        out = r.stdout
        for text in ("E9: octaves go 0 to 8", "c4: write the note letter as a capital (C4)", "128: MIDI numbers go 0-127",
                     'note length "1/3"?', "fades (1.5 s in + 1 s out) are longer than the sound (2 s)",
                     "longer than the sound (0.5 s)", "ratio must be from 1 to 100", "threshold must be from -60",
                     "makeup must be from 0 to 40"):
            self.assertIn(text, out)
        self.assertNotIn("Cb4", out)  # Cb4 (= B3), B#3 (= C4) and triplets are fine
        self.assertEqual(out.count('unknown setting "volume"'), 1)
        self.assertIn("FAILED: 8 problem(s)", out)

    def test_inputs_never_overwritten_and_unknown_endings_refused(self):
        self.assertIn("never overwritten", sc("make", f"clip {TONE}", TONE).stdout)
        self.assertIn("can't save .txt", sc("make", f"clip {TONE}", self.tmp / "x.txt").stdout)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
    def test_an_out_that_is_a_hard_link_to_a_clip_is_refused(self):
        clip = self.tmp / "clip.mp3"
        shutil.copy(TONE, clip)
        link = self.tmp / "out.mp3"
        os.link(clip, link)  # another name for the clip: ffmpeg writes OUT in place, so it would change the clip
        r = sc("make", f"clip {clip} to=1", link, "--replace")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("is one of the input files", r.stdout)
        self.assertEqual(clip.read_bytes(), TONE.read_bytes())

    def test_replace_works_for_a_session_too(self):
        sess = self.make(f"clip {TONE} to=1", "s.scraft")
        r = sc("make", f"clip {TONE} to=2", sess)
        self.assertIn("already exists: pick a new name (or add --replace", r.stdout)
        r = sc("make", f"clip {TONE} to=2", sess, "--replace")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn(f"saved {sess}", r.stdout)

    def test_files_step_lines_read_and_write_are_guarded(self):
        clip = self.tmp / "clip.wav"
        self.make(f"clip {TONE} to=1", "clip.wav")
        mine = self.tmp / "mine.mid"
        mine.write_text("mine")
        out = self.tmp / "o.wav"
        r = sc("make", f"synth s\nnotes s C4\nstep file.export_midi path={mine}", out)
        self.assertIn(f"{mine} already exists: pick a new name (or add --replace", r.stdout)
        r = sc("make", f"clip {clip} to=1\nstep file.export_midi path={clip}", out, "--replace")
        self.assertIn(f"{clip} is one of the input files", r.stdout)
        r = sc("make", f"tone 440 seconds=1\nstep file.import_audio path={clip}", clip, "--replace")
        self.assertIn(f"{clip} is one of the input files", r.stdout)
        self.assertEqual(mine.read_text(), "mine")
        self.assertFalse(out.exists())

    def test_live_save_never_overwrites_what_the_open_session_reads(self):
        """No window: a state folder that says start opened FILE; save refuses FILE before any app is asked,
        and the open session's own file and sources count as inputs too."""
        state = self.tmp / "state"
        state.mkdir()
        sess = self.tmp / "song.scraft"
        sess.write_text("mine")
        sys.path.insert(0, str(SC.parent))
        import sc as scmod
        scmod.STATE = state
        scmod.write_state(1, 0, [sess])  # port 1: nothing listens there
        r = sc("save", sess, "--replace", env={"SOUNDCRAFT_LITE_STATE": str(state)})
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("is one of the input files", r.stdout)
        self.assertEqual(sess.read_text(), "mine")
        scmod.remember([self.tmp / "voice.wav"])
        self.assertEqual(scmod.opened(), [sess, self.tmp / "voice.wav"])
        got = scmod.session_inputs({"path": str(sess), "sources": [{"path": "Audio Files/voice.wav"},
                                                                    {"path": "/tmp/x/drum.wav"}]})
        self.assertEqual(got, [sess, self.tmp / "Audio Files" / "voice.wav", Path("/tmp/x/drum.wav")])

    def test_live_show_never_writes_over_a_sound_the_open_session_plays(self):
        """No window: a stand-in for the open app reports a session playing Audio Files/clip.wav; a show step
        that writes that file is refused, even with --replace, before any command reaches the app."""
        state = self.tmp / "state"
        state.mkdir()
        sess = self.tmp / "song.scraft"
        sess.write_text("mine")
        (self.tmp / "Audio Files").mkdir()
        clip = self.tmp / "Audio Files" / "clip.wav"
        clip.write_text("a sound")
        sys.path.insert(0, str(SC.parent))
        import sc as scmod
        calls = []

        class OpenApp:
            def run(self, ident, params, where=""):
                calls.append(ident)
                return {"path": str(sess), "sources": [{"path": "Audio Files/clip.wav"}], "sample_rate": 48000,
                        "tracks": []}

            def close(self):
                pass

        old = scmod.STATE, scmod.live_engine, lite.REPLACE
        self.addCleanup(lambda: (setattr(scmod, "STATE", old[0]), setattr(scmod, "live_engine", old[1]),
                                 setattr(lite, "REPLACE", old[2])))
        scmod.STATE, scmod.live_engine, lite.REPLACE = state, OpenApp, True
        scmod.write_state(1, 0, [sess])
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), self.assertRaises(SystemExit):
            scmod.cmd_show(f"synth s\nnotes s C4\nstep file.export_midi path={clip}")
        self.assertIn(f"{clip} is one of the input files", buf.getvalue())
        self.assertEqual(calls, ["session.inspect"])
        self.assertEqual(clip.read_text(), "a sound")

    def test_step_paths_become_the_absolute_files_the_guard_checked(self):
        """The app doesn't expand ~ (it failed on ~/dir/t.mid): the tool passes the file it guarded."""
        sys.path.insert(0, str(SC.parent))
        import sc as scmod
        steps = [{"id": "file.export_midi", "params": {"path": "~/sc-x/t.mid"}},
                 {"id": "file.import_audio", "params": {"paths": ["rel.wav"]}}]
        reads, writes = scmod.step_files(steps)
        self.assertEqual(writes, [Path.home() / "sc-x" / "t.mid"])
        self.assertEqual(steps[0]["params"]["path"], str(Path.home() / "sc-x" / "t.mid"))
        self.assertEqual(steps[1]["params"]["paths"], [str(Path.cwd() / "rel.wav")])

    def test_lookups(self):
        self.assertIn("decay: 0.1 to 20", sc("effects", "room_reverb").stdout)
        self.assertIn("Dynamics: compressor", sc("effects").stdout)
        r = sc("instruments").stdout
        self.assertIn("instrument=drums", r)
        self.assertIn("kick", r)
        self.assertIn("tone.mp3: 8 s, 44100 Hz, 2 channel(s)", sc("info", TONE).stdout)
        self.assertIn("midi.note_add", sc("params", "midi.note_add").stdout)


@unittest.skipUnless(have_app() and os.environ.get("SC_LIVE"), "set SC_LIVE=1 to open SoundCraft")
class Live(unittest.TestCase):
    def test_start_show_save_quit(self):
        tmp = Path(tempfile.mkdtemp(prefix="sc-live-"))
        env = {"SOUNDCRAFT_LITE_STATE": str(tmp / "state")}  # its own app, never the user's
        try:
            r = sc("start", "--port", "7812", "--no-audio", env=env)
            self.assertEqual(r.returncode, 0, r.stdout)
            r = sc("show", f"clip {TONE} to=3 fade-out=1\ntone 440 seconds=1 at=3", env=env)
            self.assertIn("2 track(s), 4 s", r.stdout)
            r = sc("show", f"clip {COLORS} to=1", env=env)  # adds after what the open "clips" track holds
            self.assertIn("2 track(s), 4 s", r.stdout)
            r = sc("save", tmp / "live.wav", env=env)
            self.assertIn("saved", r.stdout)
            self.assertAlmostEqual(lite.wav_levels(tmp / "live.wav")["seconds"], 4, delta=0.05)
        finally:
            sc("quit", env=env)
            shutil.rmtree(tmp, True)


if __name__ == "__main__":
    unittest.main()
