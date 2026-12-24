"""Install ffmpeg on a GitHub test machine if it is not there."""
import shutil
import subprocess
import sys

COMMANDS = {
    "linux": ["sudo apt-get update -q", "sudo apt-get install -y -q ffmpeg"],
    "darwin": ["brew install -q ffmpeg"],
    "win32": ["choco install ffmpeg -y --no-progress"],
}
if not shutil.which("ffmpeg"):
    for command in COMMANDS[sys.platform]:
        subprocess.run(command, shell=True, check=True)
subprocess.run("ffmpeg -version", shell=True, check=True)
