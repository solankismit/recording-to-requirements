---
name: recording-to-requirements
description: Use when the user shares audio or video files (.mp4, .mov, .m4a, .wav, phone recordings, screen recordings, meeting or site-walkthrough videos) and wants them analysed, transcribed, translated, or turned into requirements or a document, including speech in Gujarati, Hindi or other non-English languages, and papers, forms or spreadsheets shown on camera.
---

# Recording to requirements

## Overview

Claude cannot hear audio or watch video directly. This skill turns a recording into two kinds of evidence, the
**speech** (transcribed and translated on this machine) and the **pictures** (frames pulled at the moments the
speech refers to), and then into a requirements document where every point cites its evidence.

**Core principle:** a point is firm only when two sources agree (two transcription passes, or speech plus a frame).
Everything else becomes an open question, never a guess.

**Two rules that are never skipped:**
1. **A pointing word means look at the video.** "this", "that", "like this", "like that", "here", "this much"
   (Gujarati આ, આમ, આવી રીતે, અહીં, ત્યાં, પેલું; Hindi ये, वो, ऐसे, यहाँ) carry no meaning in text. Pull the frames at
   that moment before writing anything about the sentence.
2. **Unknown means ask.** If neither the speech nor the frames settle what was meant (which part, which number,
   which word), write it as an open question with the video, mm:ss and what is visible. Never fill it from trade
   knowledge, the existing app, or what "usually" happens.

## Paths (set these at the top of every Bash call; shell variables do not carry over)

```bash
K="${CLAUDE_SKILL_DIR}/scripts"   # this skill's scripts; if the path was not filled in, use the folder this SKILL.md is in
SYS=python3                          # the system Python 3.10+; on Windows: python
PY="<the PY: path that setup_env.py --check prints>"             # the skill's own Python, for everything after setup
OUT="<session scratchpad>/rtr"                                  # WAVs, frames, transcripts; never the project
```

Every script is Python and runs the same on Windows, macOS and Linux: `"$PY" "$K/…"`. In PowerShell set `$K = "…"` and put
`&` first: `& $PY "$K/frames.py" …`. Use one output folder per video for frames.

## Quick reference

| Step | Command |
|---|---|
| Prerequisite | `ffmpeg` and `ffprobe` (missing: ask, then `brew install ffmpeg`, `winget install Gyan.FFmpeg` or the Linux package manager; size not measured here) |
| Installed? (read-only, never downloads) | `"$SYS" "$K/setup_env.py" --check` (prints ffmpeg, environment, `PY`, and `MODEL_DIR` per language) |
| Setup (once; ask first) | `"$SYS" "$K/setup_env.py"` · add `--indic hi` (gu, mr, bn, ta, te, kn, ml, pa, or, sa, ur) |
| Probe + audio | `"$PY" "$K/extract_audio.py" "$OUT/wav" <file…>` (WAV is `<name>_<ext>.wav`; use the `wav=` path it prints) |
| Run a long pass detached | `"$PY" "$K/run_bg.py" start "$OUT/log/<pass>.log" "$PY" "$K/transcribe.py" …` |
| Wait for it | `"$PY" "$K/run_bg.py" wait "$OUT/log/<pass>.log"` (ends when the job ends) |
| Speech, meaning (English) | `"$PY" "$K/transcribe.py" <wav…> --out-dir "$OUT/txt" --language hi --task translate` |
| Speech, exact words | `"$PY" "$K/transcribe.py" <wav…> --out-dir "$OUT/txt" --engine indicwhisper --model-dir <MODEL_DIR> --indic-language hindi [--ranges 2:10-3:40,…]` |
| What the video shows | `"$PY" "$K/frames.py" sheet <video> "$OUT/frames/<name>" --every 15` (`<name>` = file name without extension; tile times in `index.txt`) |
| Moments with pointing words | `"$PY" "$K/pointers.py" "$OUT"/txt/*.txt` (prints each line and the times in seconds) |
| Frames at transcript moments | `"$PY" "$K/frames.py" at <video> <dir> 31 105 392` · `pair <video> <dir> 49 64` |
| Distinct pages or screens | `"$PY" "$K/frames.py" scenes <video>` · `find <video> --rgb 230,220,60` (a coloured book or highlighted sheet) |

## Workflow

1. **Inspect.** Check what is installed; once step 2 is done, run `extract_audio.py` for durations and WAVs. Ask what the recording is about
   and the language, unless the user said.
2. **Set up, with consent.** Check with the read-only "Installed?" command; never run setup_env.py without
   `--check` as a check. Whisper's own weights live in
   `~/.cache/whisper` and download on the first transcription. Before any download, ask once with sizes from
   `references/models.md`: packages about 1 GB (several GB on a PC with an NVIDIA card), Whisper medium 1.5 GB, IndicWhisper about 1.4 GB per language.
   Everything stays on this machine; never send audio to a cloud service unless the user says so.
3. **Transcribe, detached and quiet.** Start every pass with `run_bg.py start` (never as a Monitor's own command: a
   watch expires after 30 minutes and kills it). Pass all videos in one call so the model loads once. Wait with a
   background command or Monitor running `run_bg.py wait`, which exits when the job does (if the watch expires, run it again),
   so you are woken once per pass, not per sentence; tell the user the progress only if they ask. If a job dies,
   run the same command again: it resumes from the transcript file. `transcribe.py` allows one model per machine
   (a lock file) and lowers the batch when memory is short; a dev server or VM using 5 GB can still slow it down.
   - **Pass 1, meaning:** Whisper `--language <code> --task translate`, all videos. Read it while pass 2 runs.
   - **Pass 2, exact words (Indian language):** IndicWhisper, only on the stretches that carry numbers, codes,
     sizes, names, or that pass 1 left unclear, plus about 10 s either side (`--ranges`). Run it on everything only
     when the user wants a full native transcript. Translate it yourself; English words inside come out spelled in
     the native script.
   - Time to quote, per minute of audio on the Apple GPU (measured, `references/models.md`): Whisper about 10–20 s;
     IndicWhisper about 15 s. An hour of audio: about 15 minutes for pass 1, and 15 minutes for pass 2 on everything
     or about 4 minutes on a quarter of it. Add the first-time download. With no Apple or NVIDIA GPU it runs on
     the processor: about 2 minutes per minute of audio for Whisper medium on the one Mac measured, so say so first.
4. **Read the frames at the transcript's moments.** Start with `sheet`, then pull full-resolution frames (`at`,
   `pair`) wherever the speaker points at something; use `scenes` to find page turns in a paper register. Read each
   document field by field: header, columns, one typical row, footer, handwritten marks. Check and show any
   arithmetic on the page.
   - **Resolve every pointing moment.** Run `pointers.py` on each transcript (both passes), then `frames.py at`
     on the times it prints, plus a `pair` a few seconds either side when the hand is moving. The list is
     deliberately wide ("that" is often just grammar): skip a hit only after reading its line. Take the times from
     the Whisper English pass (short segments); IndicWhisper lines span a whole window, so their times are coarse.
   - Note for each one what the hand or cursor is on, or **"not visible"**.
   - **Audio-only files** have no picture. Compare start times and durations (file names, `ffprobe` creation
     time) to see whether a video covers the same moment. If none does, the reference stays unresolved; a similar
     object in a video recorded at another time is a hint, not proof.
5. **Decide what is firm.** Firm needs two agreeing sources: a full-resolution frame and the speech, or both
   passes. When the passes disagree, the native-script reading is the better guess for names and numbers, but the
   point stays **unclear** and goes to the open questions, unless a frame confirms it. Anything unresolved (an
   unseen "this", a garbled term, a number heard once) is a question, not a requirement.
6. **Write the document** to `references/requirements-doc.md`'s structure and rules. Location: the folder the
   project's CLAUDE.md names for plans or product docs; if it names none, ask the user.
7. **Report** what is firm, what is open, and what was not done (passes skipped, pages not visible, inaudible answers).

## Common mistakes

| Mistake | Instead |
|---|---|
| Trusting one machine transcript for names, numbers or units | Second pass with the other engine, or confirm in a frame |
| Whisper `--task transcribe` in an Indian language, used as text | Whisper only for the English meaning pass; IndicWhisper for native script |
| Forgetting `--indic-language` or using another language's model | The script refuses without it; the model folder must match the language |
| Expecting `--window`/`--overlap`/`--ranges` to change Whisper | IndicWhisper only; Whisper works in 300 s blocks (`--block`) |
| Raising IndicWhisper beams or window size for accuracy | Measured: 2 beams is 6× slower and did not fix the miss; confirm numbers with a frame instead |
| Writing up "do it like this" from the transcript alone | `pointers.py`, then look at the frames at those times |
| Filling a gap with a plausible meaning | An open question with video, mm:ss and what is visible |
| Reading 15-second contact sheets as if they were the document | Full-resolution frames for anything you transcribe |
| Loading figures read from frames as real data | State coverage (rows read ÷ total); keep them as a test fixture until the full source arrives |
| Names, plates, phone numbers or money amounts in tracked docs | Quantities and measurements yes; prices and totals no; people and firms by role |
| Installing or downloading without asking | Ask once with sizes, then run setup |

Raw material (WAVs, frames, transcripts) stays in the scratchpad. Data the user wants to keep (e.g. rows read from
a register) goes to a git-ignored project folder only with the user's OK. See `references/models.md` for engine
choice, measured speeds and the error messages each fix addresses.
