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
                     'did you mean "Square"', 'did you mean "cutoff"', '"H4" is not a note', "add a line `synth bass`",
                     'did you mean "room_reverb"', "ratio must be from 1 to 100", "on=nowhere: no such track",
                     'leave out "file.bounce_mix"', 'did you mean "tracks"', '"wobble" is not a plan word',
                     "nothing was saved"):
            self.assertIn(text, r.stdout)
        self.assertFalse(out.exists())

    def test_inputs_never_overwritten_and_unknown_endings_refused(self):
        self.assertIn("never overwritten", sc("make", f"clip {TONE}", TONE).stdout)
        self.assertIn("can't save .txt", sc("make", f"clip {TONE}", self.tmp / "x.txt").stdout)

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
