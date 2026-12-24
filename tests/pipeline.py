"""The whole pipeline once, on a real recording, with the smallest models: setup, audio, both engines, pointing words.

  python tests/pipeline.py

For the GitHub checks. It downloads about 1 GB of packages into a temporary folder (or uses RTR_HOME if that is set)
and 75 MB + 150 MB of models. The recording is the public-domain Kennedy speech in the openai-whisper repository.
"""
import os
import pathlib
import subprocess
import sys
import tempfile
import urllib.request

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "skills" / "recording-to-requirements" / "scripts"
SPEECH = "https://raw.githubusercontent.com/openai/whisper/v20250625/tests/jfk.flac"
# Only the model is replaced here: the engine cuts the real audio and writes, then resumes from, a Hindi transcript.
HINDI = """
import sys, types; sys.path.insert(0, sys.argv[1])
import torch, transcribe
class Processor:
    def __call__(self, *a, **k): return types.SimpleNamespace(input_features=torch.zeros(1))
    def batch_decode(self, *a, **k): return ["\\u0907\\u0938\\u0947 \\u0910\\u0938\\u0947 \\u0932\\u093f\\u0916\\u0928\\u093e \\u0939\\u0948"]
model = types.SimpleNamespace(generate=lambda *a, **k: None)
transcribe.load_indic.cache = (Processor(), model, torch.float32)
a = types.SimpleNamespace(window=15.0, overlap=3.0, ranges=None, batch=8, beams=1, max_tokens=440, indic_language="hindi")
for _ in range(2): transcribe.run_indicwhisper(a, sys.argv[2], sys.argv[3])
"""
sys.stdout.reconfigure(encoding="utf-8")


def run(*args, ok=True):
    r = subprocess.run([str(a) for a in args], capture_output=True, encoding="utf-8", errors="replace")
    print(f"$ {' '.join(map(str, args))}\n{r.stdout}{r.stderr}", flush=True)
    assert (r.returncode == 0) == ok, f"exit code {r.returncode}"
    return r.stdout + r.stderr


def main(tmp):
    os.environ.setdefault("RTR_HOME", str(tmp / "home with space"))
    run(sys.executable, SCRIPTS / "setup_env.py", "--check")
    out = run(sys.executable, SCRIPTS / "setup_env.py")
    py = next(line[4:] for line in out.splitlines() if line.startswith("PY: "))

    urllib.request.urlretrieve(SPEECH, tmp / "speech.flac")
    video = tmp / "visit one.mp4"
    run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=green:s=320x240:r=10", "-i", tmp / "speech.flac", "-shortest", video)
    wav = run(py, SCRIPTS / "extract_audio.py", tmp / "wav", video).strip().split("wav=")[1]

    def transcribe(name, *args, ok=True):
        log = tmp / "log" / f"{name}.log"
        run(py, SCRIPTS / "run_bg.py", "start", log, py, SCRIPTS / "transcribe.py", wav, "--out-dir", tmp / "txt", *args)
        return run(py, SCRIPTS / "run_bg.py", "wait", log, ok=ok)

    whisper = ["--model", "tiny", "--language", "en"]
    assert "ALL DONE" in transcribe("whisper", *whisper)
    text = (tmp / "txt" / "visit one_mp4.en.transcribe.txt").read_text(encoding="utf-8")
    print(text)
    assert "country" in text
    transcribe("whisper", *whisper)  # a second run resumes: it must not write the lines again
    assert (tmp / "txt" / "visit one_mp4.en.transcribe.txt").read_text(encoding="utf-8") == text
    run(py, SCRIPTS / "pointers.py", tmp / "txt" / "*.txt")

    # The Indian-language engine's code, with a small stand-in model (it answers in English, whatever it is asked for).
    model = run(py, "-c", "import huggingface_hub as h; print('MODEL', h.snapshot_download('openai/whisper-tiny', "
                          "allow_patterns=['*.json', '*.txt', '*.safetensors']))")
    model = next(line[6:] for line in model.splitlines() if line.startswith("MODEL "))
    indic = ["--engine", "indicwhisper", "--model-dir", model, "--indic-language", "hindi"]
    assert "ALL DONE" in transcribe("indic", *indic)
    text = (tmp / "txt" / "visit one_mp4.hindi.txt").read_text(encoding="utf-8")
    print(text)
    assert "country" in text
    run(py, "-c", HINDI, SCRIPTS, wav, tmp / "hindi.txt")
    assert (tmp / "hindi.txt").read_text(encoding="utf-8") == "[00:00 -> 00:11] इसे ऐसे लिखना है\n"

    # One model at a time: refused while another process holds the lock, allowed once that process is gone.
    holder = subprocess.Popen([py, "-c", "import sys, time; sys.path.insert(0, sys.argv[1]); import transcribe; "
                               "fh = transcribe.take_lock(); print('held' if fh else 'busy', flush=True); time.sleep(600)", str(SCRIPTS)],
                              stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == "held"
        assert "another transcribe" in transcribe("locked", *whisper, ok=False)
    finally:
        holder.kill()
        holder.wait()
    assert "ALL DONE" in transcribe("unlocked", *whisper)
    print("PIPELINE OK")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        main(pathlib.Path(d))
