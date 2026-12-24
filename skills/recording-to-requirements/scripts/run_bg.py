"""Run a long command detached, so a watcher's time limit or a closed session cannot kill it.

  run_bg.py start <log_file> <command...>    Starts it and returns at once.
  run_bg.py wait <log_file>                  Returns when that job ends, with its exit code; prints the DONE and error
                                             lines. Safe to stop and start again: the job is not affected.

Run with the skill's venv python (needs psutil). Re-running transcribe.py with the same --out-dir resumes.
"""
import os
import pathlib
import subprocess
import sys
import time

import psutil

START, PID, EXIT = "JOB START", "JOB PID ", "JOB EXIT "


def start(log, command):
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(START + "\n")
    env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONUTF8": "1"}
    child = [sys.executable, os.path.abspath(__file__), "_run", str(log), *command]
    quiet = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
    if os.name == "nt":
        flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
        try:  # leave the terminal's job object, which can end its processes when it closes
            subprocess.Popen(child, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **quiet)
        except PermissionError:
            subprocess.Popen(child, creationflags=flags, **quiet)
    else:
        subprocess.Popen(child, start_new_session=True, **quiet)
    print(f"STARTED LOG {log.as_posix()}")


def supervise(log, command):
    with open(log, "a", encoding="utf-8") as fh:
        def note(text):
            fh.write(text + "\n")
            fh.flush()
        note(PID + str(os.getpid()))
        code = 1
        try:
            code = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=fh, stderr=subprocess.STDOUT).returncode
        except OSError as e:
            note(f"Error: could not start {command[0]}: {e}")
        finally:
            note(EXIT + str(code))


def last_job(log):
    """Lines of the newest job in the log."""
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    starts = [i for i, line in enumerate(lines) if line == START]
    if not starts:
        sys.exit(f"no job in {log}")
    return lines[starts[-1] + 1:]


def value(lines, key):
    return next((int(line[len(key):]) for line in lines if line.startswith(key)), None)


def wait(log):
    began = time.time()
    while True:
        lines = last_job(log)
        code, pid = value(lines, EXIT), value(lines, PID)
        if code is None:
            gone = not psutil.pid_exists(pid) if pid else time.time() - began > 60
            if not gone:
                time.sleep(2)
                continue
            lines = last_job(log)  # it may have finished between the two checks
            code = value(lines, EXIT)
        for line in lines:
            if any(word in line for word in ("DONE", "NOTE", "Error", "Traceback", "GB free", "another transcribe")):
                print(line)
        if code is None:
            print("Error: the job stopped without finishing; run the same command again to resume")
        elif code:
            print(f"Error: exit code {code}; see {log}")
        return 1 if code is None else code


def main():
    args = sys.argv[1:]
    sys.stdout.reconfigure(encoding="utf-8")
    if len(args) >= 3 and args[0] in ("start", "_run"):
        {"start": start, "_run": supervise}[args[0]](pathlib.Path(args[1]).absolute(), args[2:])
    elif len(args) == 2 and args[0] == "wait":
        sys.exit(wait(pathlib.Path(args[1])))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
