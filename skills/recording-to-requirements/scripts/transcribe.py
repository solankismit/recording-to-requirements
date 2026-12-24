"""Transcribe or translate 16 kHz WAVs. Loads the model once for all files, writes "[mm:ss -> mm:ss] text" lines to
<out-dir>/<wav name>.<suffix>.txt as it goes, resumes from that file if re-run, and prints only short progress lines
("PROGRESS ...", "DONE ...") so a watcher is not woken for every sentence. Run long jobs with run_bg.py.

  $PY transcribe.py a.wav b.wav --out-dir OUT --language gu --task translate            # whisper, English meaning
  $PY transcribe.py a.wav --out-dir OUT --engine indicwhisper --model-dir DIR --indic-language gujarati \\
      --ranges 0:40-1:30,4:00-5:10                                                          # Gujarati, chosen stretches

Engines
  whisper       openai-whisper, any language (--language omitted = auto-detect); --task translate gives English.
                Works in 300 s blocks so a crash keeps finished blocks.
  indicwhisper  AI4Bharat fine-tune for one Indian language, native script only. Defaults measured on Gujarati
                (references/models.md): 1 beam, fp16 (fp32 on a CPU), batch 8 (4 or 1 when memory is short), 15 s windows with 3 s
                overlap, 440 new tokens. About 13 s per minute of audio, 5x faster than 4 beams / 25 s / 220 tokens,
                with about 3x more text recovered.
"""
import argparse, functools, os, re, sys, time

import psutil
import truststore  # trust the system's certificates for model downloads (corporate proxies)
truststore.inject_into_ssl()

import torch, whisper  # noqa: E402

SR = 16000
LINE = re.compile(r"^\[(\d+):(\d\d) -> ")


def stamp(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 60:02d}:{sec % 60:02d}"


def secs(mmss: str) -> float:
    m, s = mmss.split(":")
    return int(m) * 60 + float(s)


def gpu_error(dev: str) -> float:
    """Largest relative difference between the GPU's and the CPU's answers from a small Whisper with random weights.
    About 1e-6 on a working GPU, under a second. Some GPUs (seen on a virtual Mac with torch 2.16) raise no error
    but compute nonsense, and the transcript is then fluent rubbish."""
    from whisper.model import ModelDimensions, Whisper
    torch.manual_seed(0)
    model = Whisper(ModelDimensions(80, 1500, 256, 4, 2, 51865, 64, 256, 4, 2)).eval()
    for weight in model.parameters():
        torch.nn.init.normal_(weight, std=0.05)
    mel, tokens = torch.randn(1, 80, 3000), torch.arange(32)[None]
    with torch.no_grad():
        want = model(mel, tokens)
        got = model.to(dev)(mel.to(dev), tokens.to(dev)).cpu()
    return ((want - got).abs().max() / want.abs().max()).item()


@functools.cache
def device() -> str:
    """mps (Apple GPU) or cuda (NVIDIA GPU) if there is one and it computes correctly, else cpu."""
    dev = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
    if dev == "cpu":
        return dev
    try:
        error = gpu_error(dev)
        if error < 0.01:  # written so that nan fails too
            return dev
        reason = f"its answers differ from the CPU's by {error:.0%}"
    except RuntimeError as e:  # e.g. a card this torch build no longer supports
        reason = str(e).splitlines()[0]
    print(f"NOTE {dev} GPU not used, running on the CPU (slower): {reason}", flush=True)
    return "cpu"


def free_gb() -> float:
    """Memory in GB that a model can take: the computer's, or the NVIDIA card's if that is smaller."""
    gb = psutil.virtual_memory().available / 1e9
    return min(gb, torch.cuda.mem_get_info()[0] / 1e9) if device() == "cuda" else gb


LOCK = os.path.join(os.environ.get("RTR_HOME") or os.path.expanduser("~/.cache/recording-to-requirements"), "model.lock")


def take_lock():
    """One model in memory per machine. The system frees the lock when the process ends, however it ends.
    Returns the open file, which must stay open, or None if another run holds it."""
    os.makedirs(os.path.dirname(LOCK), exist_ok=True)
    fh = open(LOCK, "a+")
    try:
        if os.name == "nt":
            import msvcrt
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    return fh


def done_starts(path: str) -> set:
    """Window/block start seconds already written, for resume."""
    if not os.path.exists(path):
        return set()
    return {int(m.group(1)) * 60 + int(m.group(2)) for m in map(LINE.match, open(path, encoding="utf-8")) if m}


def parse_ranges(spec, total):
    if not spec:
        return [(0.0, total)]
    out = []
    for part in spec.split(","):
        a, b = part.split("-")
        out.append((max(0.0, secs(a)), min(total, secs(b))))
    return out


def run_whisper(a, wav, path):
    model = getattr(run_whisper, "model", None)
    if model is None:
        # Load on CPU then move: loading straight to mps trips a sparse-tensor op in openai-whisper.
        model = run_whisper.model = whisper.load_model(a.model, device="cpu").to(device())
    audio = whisper.load_audio(wav)
    total, done = len(audio) / SR, done_starts(path)
    with open(path, "a", encoding="utf-8") as fh:
        for start in range(0, int(total), a.block):
            if start in done or any(start <= d < start + a.block for d in done):
                continue
            piece = audio[start * SR:(start + a.block) * SR]
            # condition_on_previous_text=False stops the "so so so" / "it is fixed" loops seen on shop audio.
            res = model.transcribe(piece, language=a.language, task=a.task, fp16=device() == "cuda", verbose=None,
                                   condition_on_previous_text=False)
            for s in res["segments"]:
                fh.write(f"[{stamp(start + s['start'])} -> {stamp(start + s['end'])}] {s['text'].strip()}\n")
            fh.flush()
            print(f"PROGRESS {os.path.basename(wav)} {stamp(min(start + a.block, total))} of {stamp(total)}", flush=True)


def load_indic(a):
    if getattr(load_indic, "cache", None):
        return load_indic.cache
    from transformers import WhisperForConditionalGeneration, WhisperProcessor
    from transformers.utils import logging as hf_logging
    hf_logging.set_verbosity_error()
    fp16 = a.dtype == "fp16" or (a.dtype == "auto" and device() != "cpu")  # half precision is for GPUs
    dtype = torch.float16 if fp16 else torch.float32
    proc = WhisperProcessor.from_pretrained(a.model_dir)
    # Model and inputs must share a dtype on mps (a Half/float mismatch fails in the conv layers).
    model = WhisperForConditionalGeneration.from_pretrained(a.model_dir, torch_dtype=dtype).to(device()).eval()
    load_indic.cache = (proc, model, dtype)
    return load_indic.cache


def run_indicwhisper(a, wav, path):
    proc, model, dtype = load_indic(a)
    audio = whisper.load_audio(wav)
    total, done = len(audio) / SR, done_starts(path)
    win, step = int(a.window * SR), int((a.window - a.overlap) * SR)
    starts = []
    for lo, hi in parse_ranges(a.ranges, total):
        i = int(lo * SR)
        while i < hi * SR and len(audio) - i >= SR:
            if i // SR not in done:
                starts.append(i)
            i += step
    with open(path, "a", encoding="utf-8") as fh:
        for b in range(0, len(starts), a.batch):
            chunk = starts[b:b + a.batch]
            feats = proc([audio[i:i + win] for i in chunk], sampling_rate=SR, return_tensors="pt").input_features.to(device(), dtype)
            with torch.no_grad():
                # Plain decoding only: Indic letters are several byte-tokens, so no_repeat_ngram_size or
                # repetition_penalty block real words. 440 tokens: 15 s of fast Gujarati can need more than 220.
                ids = model.generate(feats, language=a.indic_language, task="transcribe",
                                     num_beams=a.beams, max_new_tokens=a.max_tokens)
            for i, text in zip(chunk, proc.batch_decode(ids, skip_special_tokens=True)):
                fh.write(f"[{stamp(i / SR)} -> {stamp(min(i + win, len(audio)) / SR)}] {text.strip()}\n")
            fh.flush()
            print(f"PROGRESS {os.path.basename(wav)} {min(b + a.batch, len(starts))}/{len(starts)} windows", flush=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles often default to a code page without Indic letters
    if sys.argv[1:] == ["--device"]:
        return print(f"device: {device()}, torch {torch.__version__}")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("wavs", nargs="+")
    p.add_argument("--out-dir", required=True)
    p.add_argument("--engine", choices=["whisper", "indicwhisper"], default="whisper")
    p.add_argument("--model", default="medium", help="whisper size: small, medium, large-v3")
    p.add_argument("--language", default=None, help="whisper language code, e.g. gu, hi; omit to auto-detect")
    p.add_argument("--task", choices=["transcribe", "translate"], default="transcribe")
    p.add_argument("--block", type=int, default=300, help="whisper only: seconds per block written to disk")
    p.add_argument("--model-dir", help="indicwhisper model folder (setup_env.py --check prints MODEL_DIR)")
    p.add_argument("--indic-language", help="indicwhisper language name matching the model: gujarati, hindi, ...")
    p.add_argument("--ranges", help="indicwhisper only: stretches to decode, e.g. 0:40-1:30,4:00-5:10 (default all)")
    p.add_argument("--window", type=float, default=15.0, help="indicwhisper only: window seconds, 30 at most")
    p.add_argument("--overlap", type=float, default=3.0, help="indicwhisper only: overlap seconds between windows")
    p.add_argument("--beams", type=int, default=1, help="indicwhisper only: 1 measured 4x faster than 4, no loss seen")
    p.add_argument("--batch", type=int, default=8, help="indicwhisper only: windows per GPU call (lowered if memory is short)")
    p.add_argument("--dtype", choices=["auto", "fp16", "fp32"], default="auto", help="indicwhisper only: auto is fp16 on a GPU, fp32 on a CPU")
    p.add_argument("--max-tokens", type=int, default=440, help="indicwhisper only: 440 is Whisper's ceiling")
    a = p.parse_args()

    if a.engine == "indicwhisper" and not (a.model_dir and a.indic_language):
        sys.exit("indicwhisper needs --model-dir and --indic-language (e.g. hindi)")
    if not 0 < a.window <= 30 or not 0 <= a.overlap < a.window:
        sys.exit("--window must be 1..30 s and --overlap smaller than it")
    lock = take_lock()  # keep the reference: closing the file frees the lock
    if lock is None:
        sys.exit("another transcribe.py is running; one model at a time on this machine (wait for it, or stop it)")
    gb = free_gb()
    if gb < 1.5:
        sys.exit(f"only {gb:.1f} GB free; close something (dev servers, VMs) before loading a model")
    if a.engine == "indicwhisper":
        want = a.batch
        a.batch = min(a.batch, 8 if gb >= 3 else 4 if gb >= 2 else 1)
        if a.beams > 1:
            a.batch = min(a.batch, 2)   # 4 beams x 8 windows filled 16 GB and stalled in swap
        if a.batch != want:
            print(f"NOTE batch lowered {want} -> {a.batch} ({gb:.1f} GB free, beams={a.beams})", flush=True)

    os.makedirs(a.out_dir, exist_ok=True)
    suffix = {"whisper": f"{a.language or 'auto'}.{a.task}", "indicwhisper": a.indic_language}[a.engine]
    t0 = time.time()
    print(f"START engine={a.engine} device={device()} files={len(a.wavs)} free={gb:.1f}GB", flush=True)
    for wav in a.wavs:
        path = os.path.join(a.out_dir, f"{os.path.splitext(os.path.basename(wav))[0]}.{suffix}.txt")
        (run_whisper if a.engine == "whisper" else run_indicwhisper)(a, wav, path)
        print(f"DONE {path} at {time.time() - t0:.0f}s", flush=True)
    print(f"ALL DONE in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
