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
import signal
import subprocess
import sys
import tempfile
import time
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

    def test_a_looped_clip_fades_once_in_at_the_start_and_out_at_the_end(self):
        out = self.make(f"clip {TONE} to=2 loop=3 fade-in=1 fade-out=1")
        lv = lite.wav_levels(out, 12)
        self.assertAlmostEqual(lv["seconds"], 6, delta=0.05)
        s = lv["slices_db"]  # 0.5 s each
        self.assertLess(s[0], s[1] - 3)  # 0-0.5 s quieter than 0.5-1 s: fading in
        self.assertLess(max(s[2:10]) - min(s[2:10]), 1, s)  # 1-5 s level: no dip where a repeat starts (2 s, 4 s)
        self.assertLess(s[11], s[9] - 6, s)  # the one fade-out, at the end

    def test_filled_music_fades_out_at_the_real_end_only(self):
        """fill=true under a 7 s voice: the 2 s music repeats 3.5 times; its fade-out (longer than the
        cut-short last repeat) is at 5.5-7 s, and nowhere before."""
        out = self.make(f"clip {TONE} to=7 track=voice\nmusic {TONE} to=2 fill=true fade-in=0.5 fade-out=1.5\n"
                        "track voice mute=true")
        lv = lite.wav_levels(out, 14)
        self.assertAlmostEqual(lv["seconds"], 7, delta=0.05)
        s = lv["slices_db"]  # 0.5 s each
        self.assertLess(s[0], s[1] - 3, s)  # fading in
        self.assertLess(max(s[1:11]) - min(s[1:11]), 1, s)  # 0.5-5.5 s level
        self.assertTrue(s[10] > s[11] > s[12] > s[13], s)  # fading out to the end
        self.assertLess(s[13], s[10] - 10, s)

    def test_a_failed_save_leaves_no_part_file_behind(self):
        out = self.tmp / "quiet.wav"
        r = sc("make", "tone 440 seconds=1 level=-96\nloudness -14", out)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("the mix is silent", r.stdout)
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), [])

    def test_a_stopped_save_leaves_nothing_in_the_user_s_folder(self):
        """Ctrl-C (SIGINT) or a time limit's SIGTERM in the middle of a 600 s bounce: the app is stopped, and
        neither OUT, its hidden name nor the app's own temp file is left, then or a few seconds later (the app
        used to finish the bounce after the tool's clean-up and write .long.wav.part.wav)."""
        folder, state = self.tmp / "out", self.tmp / "state"
        folder.mkdir()
        plan = "tone 440 seconds=600\neffect room_reverb on=sfx\nloudness -14"
        for sig in (signal.SIGINT, signal.SIGTERM):
            p = subprocess.Popen([sys.executable, str(SC), "make", plan, str(folder / "long.wav")], text=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 env={**os.environ, "SOUNDCRAFT_LITE_STATE": str(state)})
            self.addCleanup(lambda p=p: p.poll() is None and (p.kill(), p.wait()))
            t = time.time()
            while time.time() - t < 120 and p.poll() is None and not any(
                    f.is_file() for d in (folder, state / "tmp") if d.exists() for f in d.rglob("*")):
                time.sleep(0.02)  # until the bounce is being written
            time.sleep(0.3)
            p.send_signal(sig)
            out, err = p.communicate(timeout=60)
            time.sleep(4)
            self.assertEqual(sorted(f.name for f in folder.iterdir()), [], sig)
            self.assertEqual(sorted(str(f) for f in (state / "tmp").rglob("*")), [], sig)
            self.assertEqual(p.returncode, 1, out + err)
            self.assertIn("stopped before make finished: nothing was saved", out)
            self.assertEqual(err, "")

    def test_silence_leaves_a_gap_on_every_track(self):
        out = self.make(f"clip {TONE} to=1 track=voice\nsilence 2\nclip {TONE} to=1 track=voice")
        lv = lite.wav_levels(out, 4)
        self.assertAlmostEqual(lv["seconds"], 4, delta=0.05)
        s = lv["slices_db"]
        self.assertGreater(s[0], -40, s)
        self.assertLess(max(s[1:3]), -80, s)  # 1-3 s: the gap
        self.assertGreater(s[3], -40, s)
        # silence track=NAME moves only that track: the second tone still follows the first at once (2 s in
        # all), and the voice clip waits 1 s (0-1 s is the first tone alone)
        out = self.make(f"tone 440 seconds=1\nsilence 1 track=voice\ntone 880 seconds=1\nclip {TONE} to=1 track=voice",
                        "t.wav")
        self.assertAlmostEqual(lite.wav_levels(out)["seconds"], 2, delta=0.05)
        self.assertAlmostEqual(frequency(out, 0.1, 0.9), 440, delta=15)
        r = sc("check", f"clip {TONE} to=1\nsilence 1 track=voise")
        self.assertIn('silence: no track "voise"', r.stdout)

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

    def test_steps_that_write_where_the_tool_cant_check_are_refused(self):
        """file.print_score without path= wrote /tmp/Untitled.svg (over any file of that name); a command with
        no table entry is judged by lite.step_files; a normal raw step and a guarded export still run."""
        r = sc("check", "synth s\nnotes s C4\nstep file.print_score\nstep file.send_to_sibelius tracks=[1]\n"
                        "step setup.disk_allocation path=~/sc-lite-rec-x\nstep file.export_session_text")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("FAILED: 3 problem(s)", r.stdout)
        self.assertIn('line 3: leave out "file.print_score" or give it path=FILE: without one SoundCraft writes '
                      "an .svg in /tmp named after the session", r.stdout)
        self.assertIn('line 4: leave out "file.send_to_sibelius" or give it path=FILE: without one SoundCraft '
                      "writes a .musicxml in /tmp named after the session", r.stdout)
        self.assertIn('line 5: leave out "setup.disk_allocation": path=~/sc-lite-rec-x names a file that doesn\'t '
                      "exist yet, so the step would write it; only OUT and the path= of a known writing step "
                      "(soundcraft-lite gotchas: file.export_midi path=...) are written", r.stdout)
        out = self.make('tone 440 seconds=3 level=-6\nstep automation.write_range track=1 param=volume '
                        'start={"seconds":1} end={"seconds":2} value=-40')
        s = slices(out, 6)
        self.assertLess(s[2], s[0] - 30, s)  # 1-1.5 s turned down by the step
        mid = self.tmp / "t.mid"
        self.make(f"synth s\nnotes s C4\nstep file.export_midi path={mid}", "m.wav")
        self.assertTrue(mid.exists())

    def test_a_writing_step_without_its_path_is_refused_whatever_its_docs_say(self):
        """file.export_sibelius's docs say {path, tracks?}, but without path= SoundCraft 0.21.0 wrote
        /tmp/Untitled.musicxml (over any file of that name). Every known writing step needs its path or folder
        (export_midi and the rest failed at run time); only export_session_text, which then returns its text
        and writes nothing (measured), may leave it out."""
        r = sc("check", "synth s\nnotes s C4\nstep file.export_sibelius\nstep file.export_midi tracks=[1]\n"
                        "step file.export_clips\nstep file.export_session_text")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("FAILED: 3 problem(s)", r.stdout)
        self.assertIn('line 3: leave out "file.export_sibelius" or give it path=FILE: without one SoundCraft '
                      "writes a .musicxml in /tmp named after the session, a file the tool can't check", r.stdout)
        self.assertIn('line 4: leave out "file.export_midi" or give it path=FILE (such as path=~/Music/out.mid): '
                      "it writes a file", r.stdout)
        self.assertIn('line 5: leave out "file.export_clips" or give it dir=FOLDER (such as dir=~/Music/out): '
                      "it writes files", r.stdout)
        self.assertNotIn("line 6", r.stdout)
        out = self.tmp / "o.wav"
        r = sc("make", "synth s\nnotes s C4\nstep file.export_sibelius", out)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("nothing was saved", r.stdout)
        self.assertFalse(out.exists())
        xml = self.tmp / "s.musicxml"
        self.make(f"synth s\nnotes s C4\nstep file.export_sibelius path={xml}", "x.wav")
        self.assertIn("<score-partwise", xml.read_text())

    def test_a_writing_step_s_path_must_be_a_file_name(self):
        """path=5 or path=[x.svg] is no path to SoundCraft: file.print_score then wrote /tmp/Untitled.svg (over
        any file of that name) while the guard checked x.svg. Only a non-blank string passes."""
        svg = self.tmp / "x.svg"
        r = sc("check", f'synth s\nnotes s C4\nstep file.print_score path=5\nstep file.print_score path=["{svg}"]\n'
                        'step file.send_to_sibelius path={"path":5}\nstep file.export_midi path=7\n'
                        'step file.print_score path="  "\nstep file.export_session_text path=[1,2]')
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("FAILED: 6 problem(s)", r.stdout)
        tail = ": with anything else SoundCraft writes an .svg in /tmp named after the session, a file the tool can't check"
        self.assertIn(f"line 3: path= must be one file name, such as path=~/Music/out.svg, not 5{tail}", r.stdout)
        self.assertIn(f'line 4: path= must be one file name, such as path=~/Music/out.svg, not ["{svg}"]{tail}',
                      r.stdout)
        self.assertIn('line 5: path= must be one file name, such as path=~/Music/out.musicxml, not {"path": 5}: '
                      "with anything else SoundCraft writes a .musicxml in /tmp", r.stdout)
        self.assertIn("line 6: path= must be one file name, such as path=~/Music/out.mid, not 7\n", r.stdout)
        self.assertIn(f'line 7: path= must be one file name, such as path=~/Music/out.svg, not "  "{tail}', r.stdout)
        self.assertIn("line 8: path= must be one file name, such as path=~/Music/out.txt, not [1, 2]", r.stdout)
        # a file name still runs, and is written where the guard looked
        self.make(f"synth s\nnotes s C4\nstep file.print_score path={svg}", "p.wav")
        self.assertTrue(svg.read_text().lstrip().startswith("<"))

    def test_a_reading_step_s_existing_files_count_as_inputs(self):
        sys.path.insert(0, str(SC.parent))
        import sc as scmod
        steps = [{"id": "file.import_aaf", "params": {"plan": "{}", "media_dir": str(self.tmp), "selected": [0]}}]
        reads, writes = scmod.step_files(steps)
        self.assertEqual((reads, writes), ([self.tmp.resolve()], []))

    def test_live_do_never_saves_over_the_open_session(self):
        """No window: `do session.save` (no path) would write the open session's own file; it is refused before
        any command reaches the app."""
        state, sess = self.tmp / "state", self.tmp / "song.scraft"
        state.mkdir()
        sys.path.insert(0, str(SC.parent))
        import sc as scmod
        calls = []

        class OpenApp:
            def run(self, ident, params, where=""):
                calls.append(ident)
                return {"path": str(sess), "sources": [], "sample_rate": 48000, "tracks": []}

            def close(self):
                pass

        old = scmod.STATE, scmod.live_engine
        self.addCleanup(lambda: (setattr(scmod, "STATE", old[0]), setattr(scmod, "live_engine", old[1])))
        scmod.STATE, scmod.live_engine = state, OpenApp
        scmod.write_state(1, 0, [sess])
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), self.assertRaises(SystemExit):
            scmod.cmd_do("session.save", [])
        self.assertIn('leave out "session.save" or give it path=FILE: without one SoundCraft writes the open '
                      "session's own file", buf.getvalue())
        for value in ("5", '["x.scraft"]', "{}", "false"):  # not a file name: SoundCraft saves over the session
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), self.assertRaises(SystemExit):
                scmod.cmd_do("session.save", [f"path={value}"])
            self.assertIn("path= must be one file name, such as path=~/Music/out.scraft, not ", buf.getvalue())
            self.assertIn("with anything else SoundCraft writes the open session's own file", buf.getvalue())
        self.assertEqual(calls, [])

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

    def test_the_duck_check_reads_a_long_mix_in_blocks(self):
        """span_db (make's duck report) on a 60 s mix: exact levels, without holding the file in memory
        (it read all of it at once: 130 MB and 8 s for a 10-minute mix)."""
        import array
        import tracemalloc
        sys.path.insert(0, str(SC.parent))
        import sc as scmod
        wav_path = self.tmp / "long.wav"
        with wave.open(str(wav_path), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(48000)
            loud = array.array("h", [8192, -8192] * 48000).tobytes()  # RMS 0.25 of full scale: -12.04 dB
            for i in range(60):
                w.writeframes(loud if i < 30 else bytes(len(loud)))
        tracemalloc.start()
        try:
            got = [scmod.span_db(wav_path, sp) for sp in ([(1, 29)], [(31, 59)], [(0, 30), (30, 60)], [(70, 80)])]
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        self.assertAlmostEqual(got[0], 20 * math.log10(0.25), places=6)
        self.assertEqual(got[1], -120.0)
        self.assertAlmostEqual(got[2], 20 * math.log10(math.sqrt(0.0625 / 2)), places=6)
        self.assertIsNone(got[3])  # past the end: no samples
        self.assertLess(peak, 4 << 20)  # the file is 11.5 MB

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
