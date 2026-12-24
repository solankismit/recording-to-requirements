"""Tests for the scripts that need no speech model. They build their own video, so no recording is stored here."""
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

import psutil

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "skills" / "recording-to-requirements" / "scripts"


def run(*args):
    return subprocess.run([str(a) for a in args], check=True, capture_output=True, encoding="utf-8").stdout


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
        out = run(sys.executable, SCRIPTS / "extract_audio.py", self.dir / "wav", self.colours)
        self.assertIn("duration_s=30", out)
        wav = self.dir / "wav" / "colours_mp4.wav"
        self.assertEqual(run("ffprobe", "-v", "error", "-show_entries", "stream=sample_rate,channels", "-of", "csv=p=0", wav).strip(), "16000,1")


    def test_extract_audio_takes_a_gujarati_file_name(self):
        video = self.dir / "મુલાકાત 1.mp4"
        video.write_bytes(self.colours.read_bytes())
        out = run(sys.executable, SCRIPTS / "extract_audio.py", self.dir / "wav", video)
        self.assertTrue(pathlib.Path(out.strip().split("wav=")[1]).exists())


class Background(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.log = pathlib.Path(tmp.name) / "log" / "job.log"

    def start(self, code):
        run(sys.executable, SCRIPTS / "run_bg.py", "start", self.log, sys.executable, "-c", code)

    def wait(self):
        r = subprocess.run([sys.executable, SCRIPTS / "run_bg.py", "wait", self.log], capture_output=True, encoding="utf-8", timeout=60)
        return r.returncode, r.stdout

    def test_start_returns_before_the_job_ends_and_wait_after(self):
        began = time.time()
        self.start("import time; time.sleep(6); print('DONE આવી રીતે')")
        self.assertLess(time.time() - began, 5)
        self.assertEqual(self.wait(), (0, "DONE આવી રીતે\n"))
        self.assertGreaterEqual(time.time() - began, 6)

    def test_a_failed_job_gives_its_exit_code_and_a_rerun_is_judged_alone(self):
        self.start("raise SystemExit(3)")
        self.assertEqual(self.wait()[0], 3)
        self.start("print('ALL DONE')")
        self.assertEqual(self.wait(), (0, "ALL DONE\n"))

    def test_a_killed_job_does_not_hang_the_wait(self):
        self.start("import time; time.sleep(20)")
        pid = None
        while not pid:
            time.sleep(0.2)
            pid = next((int(x.split()[-1]) for x in self.log.read_text().splitlines() if x.startswith("JOB PID")), None)
        job = psutil.Process(pid)
        for p in [job, *job.children(recursive=True)]:
            p.kill()
        code, out = self.wait()
        self.assertEqual(code, 1)
        self.assertIn("stopped without finishing", out)


class Setup(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(SCRIPTS))
        self.addCleanup(sys.path.remove, str(SCRIPTS))
        import setup_env
        self.setup = setup_env
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)

    def archive(self, *names):
        path = self.dir / "model.zip"
        with zipfile.ZipFile(path, "w") as z:
            for n in names:
                z.writestr(n, "x")
        return path

    def test_unpack_keeps_the_model_and_drops_training_state(self):
        dest = self.dir / "indicwhisper-gu"
        self.setup.unpack(self.archive("m/config.json", "m/model.bin", "m/optimizer.pt", "m/rng_state_0.pth", "m/training_args.bin"), dest)
        self.assertEqual(sorted(p.name for p in dest.rglob("*") if p.is_file()), ["config.json", "model.bin"])

    def test_unpack_leaves_nothing_behind_when_there_is_no_model(self):
        dest = self.dir / "indicwhisper-gu"
        with self.assertRaises(SystemExit):
            self.setup.unpack(self.archive("readme.txt"), dest)
        self.assertEqual([p.name for p in self.dir.iterdir()], ["model.zip"])


class Pointers(unittest.TestCase):
    def moments(self, text):
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / "a.txt").write_text(text, encoding="utf-8")
            # An unexpanded *.txt, as PowerShell passes it.
            return run(sys.executable, SCRIPTS / "pointers.py", pathlib.Path(d) / "*.txt").splitlines()[-1]

    def test_english_gujarati_and_hindi(self):
        text = ("[00:10 -> 00:12] Do it like this\n[00:30 -> 00:32] આવી રીતે કરો\n"
                "[00:50 -> 00:52] ऐसे करना है\n[01:10 -> 01:12] We open at nine\n")
        self.assertTrue(self.moments(text).endswith(": 11 31 51"))

    def test_close_moments_are_merged(self):
        self.assertTrue(self.moments("[00:10 -> 00:12] this\n[00:13 -> 00:15] that\n").endswith(": 11"))


if __name__ == "__main__":
    unittest.main()
