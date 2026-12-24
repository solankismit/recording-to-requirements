"""Probe each recording and extract 16 kHz mono WAV for transcription.

  extract_audio.py <out_dir> <file> [file ...]

Prints one line per file: name, duration, video size, and the WAV path.
"""
import pathlib
import subprocess
import sys


def probe(path, *args):
    return subprocess.run(["ffprobe", "-v", "error", *args, "-of", "default=nw=1:nk=1", str(path)],
                          check=True, capture_output=True, encoding="utf-8").stdout.split()


def main():
    if len(sys.argv) < 3 or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8")  # file names may be in any script
    out = pathlib.Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[2:]:
        f = pathlib.Path(name)
        # Keep the extension in the name so visit.mov and visit.m4a do not overwrite each other's WAV.
        base = f"{f.stem}_{f.suffix[1:]}"
        duration = float(probe(f, "-show_entries", "format=duration")[0])
        # Stored size; phone videos are often stored landscape with a rotation flag (frames come out upright).
        size = "x".join(probe(f, "-select_streams", "v:0", "-show_entries", "stream=width,height")[:2])
        wav = out / f"{base}.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(f), "-vn", "-ac", "1", "-ar", "16000", str(wav)], check=True)
        print(f"{base}\tduration_s={duration:.0f}\tvideo={size or 'none'}\twav={wav.as_posix()}", flush=True)


if __name__ == "__main__":
    main()
