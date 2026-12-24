"""Tests for the scripts that need no speech model. They build their own video, so no recording is stored here."""
import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "skills" / "recording-to-requirements" / "scripts"


def run(*args):
    return subprocess.run([str(a) for a in args], check=True, capture_output=True, text=True).stdout


def brightness(image):
    """Average grey of an image, 0-255."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(image), "-vf", "scale=1:1,format=gray", "-f", "rawvideo", "-"],
                         check=True, capture_output=True).stdout
    return raw[0]


class Frames(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = pathlib.Path(cls.tmp.name)
        # The picture is its own clock: it gets brighter every second.
        cls.clock = cls.dir / "clock.mp4"
        run("ffmpeg", "-v", "error", "-f", "lavfi", "-i",
            "color=c=black:s=320x240:r=10:d=100,format=gray,geq=lum='16+2*floor(T)'",
            "-crf", "5", "-pix_fmt", "yuv420p", cls.clock)
        # Blue, then yellow from 0:10 to 0:20, then blue, with a tone as sound.
        cls.colours = cls.dir / "colours.mp4"
        run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=320x240:r=10:d=30",
            "-f", "lavfi", "-i", "sine=d=30", "-vf", "drawbox=c=yellow:t=fill:enable='gte(t,10)*lt(t,20)'",
            "-pix_fmt", "yuv420p", cls.colours)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def frames(self, *args):
        return run(sys.executable, SCRIPTS / "frames.py", *args)

    def test_sheet_tiles_show_the_time_the_index_gives(self):
        self.frames("sheet", self.clock, self.dir / "sheet", "--every", "15")
        self.frames("at", self.clock, self.dir / "at", *range(0, 100, 15))
        for i, sec in enumerate(range(0, 100, 15), start=1):
            tile = brightness(self.dir / "sheet" / f"f_{i:04d}.jpg")
            exact = brightness(self.dir / "at" / f"t{sec:04d}.jpg")
            self.assertAlmostEqual(tile, exact, delta=3, msg=f"tile {i} should show {sec} s")

    def test_find_gives_the_yellow_stretch(self):
        self.assertEqual(self.frames("find", self.colours, "--rgb", "255,255,0").split(), ["0:10-0:19"])

    def test_scenes_gives_both_changes(self):
        out = self.frames("scenes", self.colours, "--threshold", "0.1")
        self.assertEqual([line.split("s ")[0] for line in out.splitlines()], ["10.0", "20.0"])

    def test_pair_puts_two_frames_side_by_side(self):
        path = self.frames("pair", self.colours, self.dir / "pair", 5, 15, "--width", "320").strip()
        self.assertEqual(run("ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", path).strip(), "640,240")

    def test_extract_audio_is_16k_mono_and_keeps_the_extension_in_the_name(self):
        out = run("bash", SCRIPTS / "extract_audio.sh", self.dir / "wav", self.colours)
        self.assertIn("duration_s=30", out)
        wav = self.dir / "wav" / "colours_mp4.wav"
        self.assertEqual(run("ffprobe", "-v", "error", "-show_entries", "stream=sample_rate,channels", "-of", "csv=p=0", wav).strip(), "16000,1")


class Pointers(unittest.TestCase):
    def moments(self, text):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            return run(sys.executable, SCRIPTS / "pointers.py", fh.name).splitlines()[-1]

    def test_english_gujarati_and_hindi(self):
        text = ("[00:10 -> 00:12] Do it like this\n[00:30 -> 00:32] આવી રીતે કરો\n"
                "[00:50 -> 00:52] ऐसे करना है\n[01:10 -> 01:12] We open at nine\n")
        self.assertTrue(self.moments(text).endswith(": 11 31 51"))

    def test_close_moments_are_merged(self):
        self.assertTrue(self.moments("[00:10 -> 00:12] this\n[00:13 -> 00:15] that\n").endswith(": 11"))


if __name__ == "__main__":
    unittest.main()
