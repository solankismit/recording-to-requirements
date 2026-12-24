# Recording to requirements

Turns a recording (a client call, a site walkthrough, a screen recording) into a requirements document where every
point cites its evidence: the speech, transcribed and translated on your own machine, and the video frames at the
moments the speaker points at something. What neither settles becomes an open question, not a guess.

It is a Claude Code plugin with one skill. The scripts inside also run on their own, without Claude.

## Requirements

- macOS on Apple Silicon is what it has been used on. The scripts fall back to the CPU elsewhere, but that is not
  tested, and NVIDIA GPUs are not used.
- `ffmpeg` and Python 3.10 or later.
- Disk: about 1 GB of Python packages, 1.5 GB for Whisper medium, and about 1.4 GB per Indian language model.

Last run with Python 3.14.4, torch 2.15.0, openai-whisper 20250625 and transformers 5.24.1. `setup.sh` does not pin
versions, so a new install may get later ones.

## Use it in Claude Code

From a local copy, replacing the path with yours:

```bash
claude plugin marketplace add /path/to/recording-to-requirements
```

```bash
claude plugin install recording-to-requirements@recording-to-requirements
```

If the repository is on GitHub, `<owner>/recording-to-requirements` works in place of the path.

Then share a recording and ask for requirements. Claude asks before it downloads anything. If you already have a
personal copy in `~/.claude/skills/recording-to-requirements`, remove it so that only one is active.

## Use the scripts without Claude

```bash
S=skills/recording-to-requirements/scripts
PY=~/.cache/recording-to-requirements/venv/bin/python

bash $S/setup.sh                                  # once; add --indic gu for Gujarati, hi for Hindi, ...
bash $S/extract_audio.sh out/wav visit.mp4        # prints the WAV path
$PY $S/transcribe.py out/wav/visit_mp4.wav --out-dir out/txt --language gu --task translate
$PY $S/pointers.py out/txt/*.txt                  # moments where the speaker says "this", "like that", ...
$PY $S/frames.py sheet visit.mp4 out/frames/visit # contact sheets, with the time of each tile in index.txt
$PY $S/frames.py at visit.mp4 out/frames/visit 31 105
```

| Script | What it does |
|---|---|
| `setup.sh` | Creates the Python environment; downloads an Indian language model if asked |
| `extract_audio.sh` | Reads durations and extracts 16 kHz audio |
| `transcribe.py` | Whisper (any language, or translated to English) or IndicWhisper (exact words in one Indian language) |
| `pointers.py` | Lists the moments worth looking at in the video |
| `frames.py` | Contact sheets, full-size frames, side-by-side pairs, scene changes, colour search |
| `run_bg.sh` | Runs a long transcription in the background; running it again resumes |

Set `RTR_HOME` to keep the environment and Indian language models somewhere other than
`~/.cache/recording-to-requirements`. Whisper's own weights always go to `~/.cache/whisper`.

## Adapt it

- **Document structure and rules:** `skills/recording-to-requirements/references/requirements-doc.md`
- **Engine choice, speeds and known errors:** `skills/recording-to-requirements/references/models.md`
- **Workflow Claude follows:** `skills/recording-to-requirements/SKILL.md`

## Privacy

Audio is processed locally; the scripts send no recording anywhere. When Claude writes the document, it reads the
transcripts and frames, so those do reach Claude. Do not commit recordings, transcripts, frames or real client
figures here: `.gitignore` covers the usual file types, but not text pasted into a document or example.

## Tests

They need `ffmpeg` and the Python environment from `setup.sh`. They make their own test video and load no speech model.

```bash
~/.cache/recording-to-requirements/venv/bin/python -m unittest discover -s tests -v
```
