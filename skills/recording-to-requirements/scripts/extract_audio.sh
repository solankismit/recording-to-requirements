#!/usr/bin/env bash
# Probe each recording and extract 16 kHz mono WAV for transcription.
#   bash extract_audio.sh <out_dir> <file> [file ...]
# Prints one line per file: name, duration, video size, and the WAV path.
set -euo pipefail
OUT="${1:?usage: extract_audio.sh <out_dir> <file> [file ...]}"; shift
mkdir -p "$OUT"
for f in "$@"; do
  # Keep the extension in the name so visit.mov and visit.m4a do not overwrite each other's WAV.
  name=$(basename "$f"); base="${name%.*}_${name##*.}"
  dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$f")
  # Stored size; phone videos are often stored landscape with a rotation flag (frames come out upright).
  size=$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of default=nw=1:nk=1 "$f" 2>/dev/null | paste -sd x - || true)
  ffmpeg -v error -y -i "$f" -vn -ac 1 -ar 16000 "$OUT/$base.wav"
  printf '%s\tduration_s=%.0f\tvideo=%s\twav=%s\n' "$base" "$dur" "${size:-none}" "$OUT/$base.wav"
done
