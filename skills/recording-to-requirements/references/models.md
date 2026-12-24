# Transcription models and pitfalls

## Which engine

| Speech | Pass 1 (meaning) | Pass 2 (exact words, names, numbers) |
|---|---|---|
| English or any common language | Whisper `medium`, `--task transcribe` | Whisper `large-v3` if medium is unclear |
| Gujarati, Hindi or another Indian language, often mixed with English trade words | Whisper `medium`, `--language <code> --task translate` (gives English) | IndicWhisper for that language, native script; translate it yourself with the domain in mind |

Measured on Apple Silicon (M-series, 16 GB), Python 3.14.4, torch 2.15, Gujarati speech from two short videos:
- Whisper medium on CPU: about 2 minutes of processing per minute of audio (7.5 min took ~15 min). On the GPU
  (`mps`): about 20 seconds per minute of audio.
- Whisper medium in Gujarati script: unusable (Hindi letters, half words, drifts into other languages).
  Its English translate pass carried the meaning but garbled names and numbers (a four-digit part code came out as a different number).
- IndicWhisper Gujarati, old settings (4 beams, one 25 s window at a time, float32, 220 tokens): 68 s per minute
  of audio, and 12 of 18 lines cut off mid-character because 25 s of fast speech needs more than 220 tokens.

### IndicWhisper settings benchmark (28 November 2026, 6-minute Gujarati stretch, Apple GPU, 16 GB Mac)

| Beams | Batch | dtype | Window | Tokens | s per audio minute | Text recovered | Check words |
|---|---|---|---|---|---|---|---|
| 4 | 1 | fp32 | 25 s | 220 | 68 | 4,216 chars | 4/5 |
| 1 | 4 | fp16 | 25 s | 220 | 7 | 4,206 | 4/5 |
| 1 | 4 | fp16 | 25 s | 440 | 10 | 8,182 | 5/5 |
| **1** | **8** | **fp16** | **15 s** | **440** | **13** | **12,298** | **5/5** (defaults) |
| 4 | 8 | fp32 | 25 s | 220 | stalled | — | memory full, swapping |

On the 104 s clip: 2 beams with 15 s windows took 102 s per audio minute and still misheard one spoken
four-digit part code, as greedy did; 25 s windows heard it. So no setting is trusted for
numbers on its own: confirm them with a frame. Measured with a Next.js dev server (5 GB) and a VM (5 GB) also running.

## Downloads (ask the user first, with these sizes)

| Item | Size | Source |
|---|---|---|
| Python packages (torch, openai-whisper, transformers) | about 1 GB (several GB with NVIDIA support, not measured) | PyPI; on Windows with an NVIDIA card, torch comes from `download.pytorch.org` |
| Whisper medium | 1.5 GB | downloads on first use to `~/.cache/whisper` |
| Whisper large-v3 | about 3 GB | same |
| IndicWhisper, one language | about 1.4 GB zip (measured for Gujarati; other languages similar, not measured) | `indicwhisper.objectstore.e2enetworks.net/<language>_models.zip` (AI4Bharat Vistaar; no login) |

Not used: AI4Bharat IndicConformer. It needs NVIDIA NeMo on Python 3.10, does not use the Apple GPU, and the
Hugging Face copies are gated. Cloud speech APIs (e.g. Sarvam) are more accurate for Indian languages but send the
audio off the machine: only with the user's explicit OK.

## Pitfalls (each one cost time)

| Symptom | Cause | Fix (already in the scripts) |
|---|---|---|
| `CERTIFICATE_VERIFY_FAILED ... self-signed certificate in certificate chain` on model download, while `pip install` worked | Corporate proxy; pip uses the macOS keychain, Python's urllib does not | `truststore.inject_into_ssl()` before downloading. Never turn verification off. |
| Transcription takes about 2 minutes per minute of audio, ~200% CPU | Running on CPU | Load on CPU, then move to the GPU (`mps` on a Mac, `cuda` for NVIDIA); `transcribe.py --device` prints which is used |
| `RuntimeError: Input type (float) and bias type (c10::Half)` | IndicWhisper weights are fp16 | Model and input get the same type: fp16 on a GPU, fp32 on a CPU (`--dtype auto`) |
| IndicWhisper output starts right then breaks into single letters and digits | `no_repeat_ngram_size` / `repetition_penalty`: Indic letters are several byte-tokens, so normal words repeat n-grams | Plain beam search only |
| A short answer is missing between two chunks | Fixed chunks cut it at the edge | 3 s overlap on 15 s windows (`--overlap`); read both chunks around the cut |
| Lines end in `�`, text missing | Token limit: 25 s of fast Gujarati needs more than 220 tokens | 15 s windows, 440 tokens (defaults) |
| Job makes no progress, ~3% CPU, swap near full | Batch too big for free memory (4 beams × 8 windows) | `transcribe.py` lowers the batch from free memory; close dev servers or VMs |
| Job killed after 30 minutes, or when the session ended | It ran as a Monitor's command | `run_bg.py start` (detached); re-run the same command to resume |
| No output for minutes, then a burst | Output buffering, or GPU work flushing late | `PYTHONUNBUFFERED=1`; the scripts flush every line |
| Live progress silent although the run is going | A pipe through `tail` or `grep` without `--line-buffered` hides it | Run the script directly under the Monitor tool, filter with `grep --line-buffered` |
| `torch.cuda.is_available()` is False on Windows with an NVIDIA card | PyPI's Windows torch has no GPU support | `setup_env.py` picks PyTorch's own index from the driver version; override with `--torch-index` |
| `UnicodeEncodeError` or garbled Gujarati on Windows | Files and consoles default to an old code page | Every file is opened as UTF-8 and output is switched to UTF-8 |
| Transcript is random words in several languages | The GPU computes wrong answers without an error (seen on a virtual Mac with torch 2.16) | `transcribe.py` compares GPU and CPU on a tiny model first and falls back to the CPU, with a `NOTE` |
| `drawtext` filter not found | Homebrew ffmpeg built without freetype | Put timestamps in file names and an index file instead |
