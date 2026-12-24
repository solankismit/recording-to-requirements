#!/usr/bin/env bash
# Run a long command detached, so a watcher's time limit or a closed session cannot kill it.
#   bash run_bg.sh <log_file> <command...>
# Prints the PID and the log path. Re-running transcribe.py with the same --out-dir resumes where it stopped.
# Wait for it with a Monitor whose command exits when the job ends, e.g.:
#   until grep -q "ALL DONE" LOG || ! kill -0 PID 2>/dev/null; do sleep 15; done; grep -E "DONE|Error|Traceback" LOG
set -euo pipefail
LOG="${1:?usage: run_bg.sh <log_file> <command...>}"; shift
mkdir -p "$(dirname "$LOG")"
nohup env PYTHONUNBUFFERED=1 "$@" >>"$LOG" 2>&1 &
echo "PID $! LOG $LOG"
