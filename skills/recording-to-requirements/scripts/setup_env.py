"""One-time setup, on Windows, macOS or Linux. Run it with the system Python (3.10+), not the venv's.

  python3 setup_env.py --check       What is installed. Read-only: never downloads.
  python3 setup_env.py               Python packages (about 1 GB; several GB with an NVIDIA GPU). The Whisper "medium"
                                     model (1.5 GB) downloads on the first transcription.
  python3 setup_env.py --indic gu    Also IndicWhisper for one Indian language (about 1.4 GB).

On Windows use `py -3` or `python` where this says python3. It downloads software and models, so an agent must get
the user's OK, with the sizes, before running it without --check.

The venv and IndicWhisper models go to RTR_HOME (default ~/.cache/recording-to-requirements); Whisper's own weights go
to ~/.cache/whisper on the first transcription. Nothing goes into the project.
"""
import argparse
import os
import pathlib
import re
import shutil
import subprocess
import sys
import zipfile

HOME = pathlib.Path(os.environ.get("RTR_HOME") or pathlib.Path.home() / ".cache" / "recording-to-requirements")
VENV = HOME / "venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
IMPORTS = "import whisper, transformers, accelerate, truststore, numpy, psutil"
PACKAGES = ["openai-whisper", "transformers", "accelerate", "truststore", "numpy", "psutil"]
LANGUAGES = {"gu": "gujarati", "hi": "hindi", "mr": "marathi", "bn": "bengali", "ta": "tamil", "te": "telugu",
             "kn": "kannada", "ml": "malayalam", "pa": "punjabi", "or": "odia", "sa": "sanskrit", "ur": "urdu"}
# AI4Bharat Vistaar release (github.com/AI4Bharat/vistaar, "Download Models"). No login needed.
MODEL_URL = "https://indicwhisper.objectstore.e2enetworks.net/{}_models.zip"
# Training state that inference does not need.
SKIP = re.compile(r"\.pth$|optimizer|scheduler|training_args\.bin$")
FFMPEG_HELP = {"darwin": "brew install ffmpeg", "win32": "winget install Gyan.FFmpeg, then open a new terminal"}


def missing_tools():
    return [t for t in ("ffmpeg", "ffprobe") if not shutil.which(t)]


def env_ok():
    return PY.exists() and subprocess.run([str(PY), "-c", IMPORTS], capture_output=True).returncode == 0


def model_dir(code):
    """The folder that holds config.json, or None."""
    found = sorted((HOME / "models" / f"indicwhisper-{code}").rglob("config.json"))
    return found[0].parent if found else None


def cuda_index():
    """Windows only: PyPI's torch there has no GPU support, so take it from PyTorch's own index. None = use PyPI."""
    if os.name != "nt" or not shutil.which("nvidia-smi"):
        return None
    out = subprocess.run(["nvidia-smi"], capture_output=True, text=True, errors="replace").stdout
    m = re.search(r"CUDA[^:|]*Version:\s*(\d+)", out)
    if not m:
        return None
    # CUDA 13 builds need a recent driver; CUDA 12.6 builds run on older drivers and cards.
    return "https://download.pytorch.org/whl/" + ("cu130" if int(m.group(1)) >= 13 else "cu126")


def install(torch_index):
    if not PY.exists():
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
    pip = [str(PY), "-m", "pip", "install", "-q", "--disable-pip-version-check"]
    if env_ok():  # nothing missing: stay off the network
        return
    if torch_index:
        print(f"NVIDIA GPU: installing torch from {torch_index}", flush=True)
        subprocess.run([*pip, "torch", "--index-url", torch_index], check=True)
    subprocess.run([*pip, *PACKAGES], check=True)


def unpack(archive, dest):
    """Unpack only what inference needs. Uses a side folder, so a broken download never looks installed."""
    part = dest.with_name(dest.name + ".part")
    shutil.rmtree(part, ignore_errors=True)
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            if not SKIP.search(member.filename):
                z.extract(member, part)
    if not list(part.rglob("config.json")):
        shutil.rmtree(part)
        sys.exit(f"no model found in {archive}")
    if dest.exists():
        shutil.rmtree(dest)  # only reached when dest holds no config.json, i.e. an earlier broken install
    part.rename(dest)


def install_model(code):
    if model_dir(code):
        return
    models = HOME / "models"
    models.mkdir(parents=True, exist_ok=True)
    archive = models / f"{code}.zip.part"
    print(f"downloading the {LANGUAGES[code]} model (about 1.4 GB)", flush=True)
    # In the venv, for truststore: Python then trusts the system's certificates, which fixes
    # CERTIFICATE_VERIFY_FAILED behind a corporate proxy without turning verification off.
    fetch = ("import sys, shutil, urllib.request, truststore; truststore.inject_into_ssl()\n"
             "with urllib.request.urlopen(sys.argv[1]) as r, open(sys.argv[2], 'wb') as f: shutil.copyfileobj(r, f, 1 << 20)")
    try:
        subprocess.run([str(PY), "-c", fetch, MODEL_URL.format(LANGUAGES[code]), str(archive)], check=True)
        unpack(archive, models / f"indicwhisper-{code}")
    finally:
        archive.unlink(missing_ok=True)


def report():
    tools = missing_tools()
    print(f"ffmpeg: {'missing ' + ', '.join(tools) if tools else 'ok'}")
    print(f"environment: {'ok' if env_ok() else 'not installed'}")
    print(f"PY: {PY.as_posix()}")
    for code in LANGUAGES:
        if model_dir(code):
            print(f"MODEL_DIR {code} ({LANGUAGES[code]}): {model_dir(code).as_posix()}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--check", action="store_true", help="only report what is installed")
    p.add_argument("--indic", choices=LANGUAGES, help="also install IndicWhisper for this language")
    p.add_argument("--torch-index", help="PyTorch package index, to override the automatic choice for an NVIDIA GPU")
    a = p.parse_args()
    if a.check:
        return report()
    if sys.version_info < (3, 10):
        sys.exit(f"need Python 3.10 or later, this is {sys.version.split()[0]}")
    if missing_tools():
        sys.exit("ffmpeg is missing: " + FFMPEG_HELP.get(sys.platform, "install it with your package manager"))
    HOME.mkdir(parents=True, exist_ok=True)
    install(a.torch_index or cuda_index())
    if a.indic:
        install_model(a.indic)
    report()
    subprocess.run([str(PY), str(pathlib.Path(__file__).with_name("transcribe.py")), "--device"], check=True)


if __name__ == "__main__":
    main()
