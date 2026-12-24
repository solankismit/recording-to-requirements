# Recording to requirements

**Give Claude a recording of a client call or site visit. Get back a requirements document where every point says
where it came from.**

People explain what they need by talking and pointing: "make this column like that one". A transcript loses the
pointing. This plugin transcribes the speech on your own machine, then looks at the video at the moments the speaker
points at something. What neither settles becomes a question for the client, not a guess.

- **Evidence for every requirement:** a video and time, or the document that was shown on camera.
- **Firm or unclear, always marked:** firm means two sources agree.
- **Gujarati, Hindi and ten other Indian languages**, including speech mixed with English, plus the languages Whisper
  supports. Gujarati is the only Indian language model measured so far.
- **Local transcription:** no speech service and no API key for one.

## What you get

An invented example, to show the form:

| # | Requirement | Firm or unclear | Where |
|---|---|---|---|
| 1 | Every page of the order book shows the date | Firm (speech and frame) | visit.mp4 02:14 |
| 2 | Orders are listed by delivery day | Unclear (passes disagree) | visit.mp4 03:40, question 1 |

| # | Open question | Why it is open |
|---|---|---|
| 1 | Is the list sorted by delivery day or by order day? | The two transcription passes disagree at 03:40 |

The full structure also covers how the work is done today, what is out of scope, and assumptions.

## Requirements

- Windows, macOS or Linux. It has been used on real recordings only on a Mac with Apple Silicon; on all three systems
  an automatic check runs the setup and a short transcription.
- A GPU is strongly advised: Apple Silicon, or an NVIDIA card (supported, but not yet tested on a real one). Without
  one, Whisper medium took about 2 minutes per minute of audio on the one Mac measured.
- `ffmpeg` and Python 3.10 or later.
- Disk: about 1 GB of Python packages (several GB with NVIDIA support), 1.5 GB for Whisper medium, and about 1.4 GB per Indian language model.

Last run with Python 3.14.4, torch 2.15.0, openai-whisper 20250625 and transformers 5.24.1. `setup_env.py` does not pin
versions, so a new install may get later ones.

## Use it in Claude Code

```bash
claude plugin marketplace add solankismit/recording-to-requirements
```

```bash
claude plugin install recording-to-requirements@recording-to-requirements
```

A path to a local copy works in place of `solankismit/recording-to-requirements`.

Then share a recording and ask for requirements. Claude asks before it downloads anything. If you already have a
personal copy in `~/.claude/skills/recording-to-requirements`, remove it so that only one is active.

## Use the scripts without Claude

```bash
S=skills/recording-to-requirements/scripts
PY=~/.cache/recording-to-requirements/venv/bin/python

python3 $S/setup_env.py                           # once; add --indic gu for Gujarati, hi for Hindi, ...
$PY $S/extract_audio.py out/wav visit.mp4         # prints the WAV path
$PY $S/transcribe.py out/wav/visit_mp4.wav --out-dir out/txt --language gu --task translate
$PY $S/pointers.py out/txt/*.txt                  # moments where the speaker says "this", "like that", ...
$PY $S/frames.py sheet visit.mp4 out/frames/visit # contact sheets, with the time of each tile in index.txt
$PY $S/frames.py at visit.mp4 out/frames/visit 31 105
```

On Windows, in PowerShell, the start is different and the rest is the same with `& $PY` in place of `$PY`:

```powershell
$S = "skills/recording-to-requirements/scripts"
$PY = "$HOME/.cache/recording-to-requirements/venv/Scripts/python.exe"

winget install Gyan.FFmpeg                        # then open a new terminal
python $S/setup_env.py
& $PY $S/extract_audio.py out/wav visit.mp4
```

`setup_env.py --check` shows what is installed, and downloads nothing.

| Script | What it does |
|---|---|
| `setup_env.py` | Creates the Python environment; downloads an Indian language model if asked |
| `extract_audio.py` | Reads durations and extracts 16 kHz audio |
| `transcribe.py` | Whisper (any language, or translated to English) or IndicWhisper (exact words in one Indian language) |
| `pointers.py` | Lists the moments worth looking at in the video |
| `frames.py` | Contact sheets, full-size frames, side-by-side pairs, scene changes, colour search |
| `run_bg.py` | Runs a long transcription in the background; running it again resumes |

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

They need `ffmpeg` and the Python environment from `setup_env.py`. They make their own test video and load no speech model.

```bash
~/.cache/recording-to-requirements/venv/bin/python -m unittest discover -s tests -v
```

GitHub runs these on Windows, macOS and Linux for every pull request, and `tests/pipeline.py`, which does the real setup
and a short transcription with the smallest models.

## Limits

- Speech models mishear names and numbers. Check the important ones with the client.
- An audio-only recording has no picture, so "this" and "that" often stay open questions.
- The script that finds pointing words knows English, Gujarati and Hindi. For other languages, run it on the English
  translation.
- There are no accuracy figures yet across different speakers and recordings.

## Contributing

Issues and pull requests are welcome, most of all results on Windows and Linux PCs, with
NVIDIA cards, and in languages other than Gujarati. `main` only changes through a pull request whose checks pass.
Please do not attach real client recordings, transcripts or frames: use a staged one.

## Licence and credits

[MIT](LICENSE). The speech models are downloaded separately and are not part of this repository:
[Whisper](https://github.com/openai/whisper) by OpenAI (MIT) and IndicWhisper from
[Vistaar](https://github.com/AI4Bharat/vistaar) by AI4Bharat (MIT, stated to cover the fine-tuned models).
