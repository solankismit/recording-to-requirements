#!/usr/bin/env bash
# One-time setup for the recording-to-requirements skill. Downloads software and models,
# so the agent must get the user's OK (with the sizes below) before running it.
#
#   bash setup.sh                 # Python env + Whisper (any language). ~1 GB of packages; the
#                                 # Whisper "medium" model (1.5 GB) downloads on first transcribe.
#   bash setup.sh --indic gu      # also IndicWhisper for one Indian language (~1.4 GB zip)
#
# The venv and IndicWhisper models go to $RTR_HOME (default ~/.cache/recording-to-requirements);
# Whisper's own weights go to ~/.cache/whisper on first transcribe. Nothing goes into the project.
set -euo pipefail
RTR_HOME="${RTR_HOME:-$HOME/.cache/recording-to-requirements}"
VENV="$RTR_HOME/venv"
mkdir -p "$RTR_HOME/models"

command -v ffmpeg >/dev/null || { echo "ffmpeg missing: brew install ffmpeg" >&2; exit 1; }
PY="${PYTHON:-python3}"
"$PY" -c 'import sys; assert sys.version_info >= (3, 10), sys.version' || { echo "need Python 3.10+ (set PYTHON=...)" >&2; exit 1; }

if [ ! -x "$VENV/bin/python" ]; then
  "$PY" -m venv "$VENV"
  "$VENV/bin/pip" install -q --upgrade pip
fi
# truststore: Python's own downloader then trusts the macOS keychain, which fixes
# CERTIFICATE_VERIFY_FAILED behind a corporate proxy without turning verification off.
# Install only when something is missing, so re-running setup never touches the network.
"$VENV/bin/python" -c "import whisper, transformers, accelerate, truststore, numpy" 2>/dev/null \
  || "$VENV/bin/pip" install -q openai-whisper transformers accelerate truststore numpy
"$VENV/bin/python" -c "import whisper, transformers, torch; print('env ok, torch', torch.__version__, 'mps', torch.backends.mps.is_available())"

if [ "${1:-}" = "--indic" ]; then
  LANG_CODE="${2:?usage: setup.sh --indic <gu|hi|mr|bn|ta|te|kn|ml|pa|or|sa|ur>}"
  # bash 3.2 (macOS default) has no associative arrays.
  case "$LANG_CODE" in
    gu) NAME=gujarati ;; hi) NAME=hindi ;; mr) NAME=marathi ;; bn) NAME=bengali ;;
    ta) NAME=tamil ;; te) NAME=telugu ;; kn) NAME=kannada ;; ml) NAME=malayalam ;;
    pa) NAME=punjabi ;; or) NAME=odia ;; sa) NAME=sanskrit ;; ur) NAME=urdu ;;
    *) echo "unknown language code $LANG_CODE" >&2; exit 1 ;;
  esac
  DEST="$RTR_HOME/models/indicwhisper-$LANG_CODE"
  if [ -n "$(find "$DEST" -name config.json 2>/dev/null | head -1)" ]; then
    echo "IndicWhisper $NAME already at $DEST"
  else
    # AI4Bharat Vistaar release (github.com/AI4Bharat/vistaar, "Download Models"). No login needed.
    URL="https://indicwhisper.objectstore.e2enetworks.net/${NAME}_models.zip"
    TMP="$RTR_HOME/dl-$LANG_CODE"; mkdir -p "$TMP"
    curl -L --fail -o "$TMP/model.zip" "$URL"
    mkdir -p "$DEST"
    # Keep only what inference needs; skip optimizer and RNG state.
    # unzip exits 11 when an exclude pattern matches nothing; any other non-zero is a broken download.
    rc=0; unzip -q -o "$TMP/model.zip" -d "$DEST" -x '*.pth' '*optimizer*' '*scheduler*' 'training_args.bin' || rc=$?
    [ "$rc" -eq 0 ] || [ "$rc" -eq 11 ] || { echo "unzip failed ($rc); delete $DEST and retry" >&2; exit 1; }
    rm -rf "$TMP"
  fi
  MD=$(find "$DEST" -name config.json -exec dirname {} \; | head -1)
  [ -n "$MD" ] || { echo "no model found under $DEST" >&2; exit 1; }
  echo "MODEL_DIR: $MD"
fi
echo "RTR_HOME: $RTR_HOME"
