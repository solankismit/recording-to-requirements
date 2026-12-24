"""Pull frames out of a recording so they can be read next to the transcript.

Run with the skill's venv python (needs numpy) and ffmpeg on PATH.

  frames.py sheet <video> <out_dir> [--every 15] [--cols 4]
      One frame every N seconds, tiled into contact sheets. index.txt says which time each tile is.
      Use first, to see what the video shows and when.
  frames.py at <video> <out_dir> <sec> [<sec> ...] [--crop W:H:X:Y] [--width 1080]
      Full-resolution frames at given seconds (from transcript timestamps), for reading documents.
  frames.py pair <video> <out_dir> <secA> <secB> [--width 900]
      Two frames side by side in one image: half the reads when comparing nearby moments.
  frames.py find <video> --rgb 230,220,60 [--tol 60] [--min-frac 0.01]
      Seconds where a colour covers at least min-frac of the frame (e.g. a highlighted spreadsheet
      column, a coloured form). Prints time ranges.
  frames.py scenes <video> [--threshold 0.2]
      Seconds where the picture changes a lot (scrolls, cuts, a new page): candidates for distinct views.

Frames are autorotated, so phone videos come out upright (portrait 1080x1920).
Use one out_dir per video: file names (f_0001, t0064, pair_...) do not include the video name.
"""
import argparse, os, subprocess, sys

import numpy as np


def ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def every(n):
    """One frame every n seconds, taken AT 0, n, 2n... ffmpeg's default rounding picks the frame half a step later
    (a 15 s contact sheet was about 7 s off its index), so round up."""
    return f"fps=1/{n}:round=up"


def mmss(s):
    s = int(s)
    return f"{s // 60}:{s % 60:02d}"


def cmd_sheet(a):
    os.makedirs(a.out, exist_ok=True)
    for old in os.listdir(a.out):  # a re-run must not count or tile frames from an earlier run
        if old.startswith(("f_", "sheet_")):
            os.remove(os.path.join(a.out, old))
    ff("-i", a.video, "-vf", f"{every(a.every)},scale=480:-1", "-q:v", "4", f"{a.out}/f_%04d.jpg")
    n = len([f for f in os.listdir(a.out) if f.startswith("f_")])
    per = a.cols * a.cols
    ff("-i", f"{a.out}/f_%04d.jpg", "-vf", f"tile={a.cols}x{a.cols}", "-q:v", "4", f"{a.out}/sheet_%02d.jpg")
    with open(f"{a.out}/index.txt", "w", encoding="utf-8") as fh:
        for i in range(n):
            fh.write(f"sheet_{i // per + 1:02d} tile {i % per + 1:2d} (row {i % per // a.cols + 1}, col {i % a.cols + 1}) = {mmss(i * a.every)}\n")
    print(f"{n} frames, {(n + per - 1) // per} sheets in {a.out}; tile times in {a.out}/index.txt")


def cmd_at(a):
    os.makedirs(a.out, exist_ok=True)
    vf = [f"crop={a.crop}"] if a.crop else []
    vf.append(f"scale={a.width}:-1")
    for s in a.secs:
        path = f"{a.out}/t{int(s):04d}.jpg"
        ff("-ss", str(s), "-i", a.video, "-frames:v", "1", "-vf", ",".join(vf), "-q:v", "2", path)
        print(path)


def cmd_pair(a):
    os.makedirs(a.out, exist_ok=True)
    tmp = [f"{a.out}/_a.png", f"{a.out}/_b.png"]
    for s, t in zip((a.a, a.b), tmp):
        ff("-ss", str(s), "-i", a.video, "-frames:v", "1", "-vf", f"scale={a.width}:-1", t)
    path = f"{a.out}/pair_{int(a.a):04d}_{int(a.b):04d}.jpg"
    ff("-i", tmp[0], "-i", tmp[1], "-filter_complex", "hstack", "-q:v", "2", path)
    for t in tmp:
        os.remove(t)
    print(path)


def low_res_frames(video, w=108, h=192):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vf", f"{every(1)},scale={w}:{h}",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.uint8).reshape(-1, h, w, 3).astype(int)


def ranges(secs):
    out, start, prev = [], None, None
    for s in secs:
        if start is None:
            start = prev = s
        elif s == prev + 1:
            prev = s
        else:
            out.append((start, prev)); start = prev = s
    if start is not None:
        out.append((start, prev))
    return out


def cmd_find(a):
    target = np.array([int(x) for x in a.rgb.split(",")])
    frames = low_res_frames(a.video)
    frac = (np.abs(frames - target).max(axis=3) <= a.tol).mean(axis=(1, 2))
    hits = [i for i, f in enumerate(frac) if f >= a.min_frac]
    for s, e in ranges(hits):
        print(f"{mmss(s)}-{mmss(e)}")
    print(f"# {len(hits)} of {len(frac)} seconds match", file=sys.stderr)


def cmd_scenes(a):
    # Compare one frame per second: neighbouring frames of a handheld 30 fps video differ too little
    # for any scene score, so per-frame detection finds nothing.
    p = subprocess.run(["ffmpeg", "-v", "info", "-i", a.video, "-vf",
                        f"{every(1)},select='gt(scene,{a.threshold})',showinfo", "-f", "null", "-"],
                       capture_output=True, encoding="utf-8", errors="replace")
    for line in p.stderr.splitlines():
        if "pts_time:" in line:
            t = float(line.split("pts_time:")[1].split()[0])
            print(f"{t:.1f}s ({mmss(t)})")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sheet"); s.add_argument("video"); s.add_argument("out")
    s.add_argument("--every", type=int, default=15); s.add_argument("--cols", type=int, default=4)
    s = sub.add_parser("at"); s.add_argument("video"); s.add_argument("out"); s.add_argument("secs", type=float, nargs="+")
    s.add_argument("--crop"); s.add_argument("--width", type=int, default=1080)
    s = sub.add_parser("pair"); s.add_argument("video"); s.add_argument("out")
    s.add_argument("a", type=float); s.add_argument("b", type=float); s.add_argument("--width", type=int, default=900)
    s = sub.add_parser("find"); s.add_argument("video"); s.add_argument("--rgb", required=True)
    s.add_argument("--tol", type=int, default=60); s.add_argument("--min-frac", type=float, default=0.01)
    s = sub.add_parser("scenes"); s.add_argument("video"); s.add_argument("--threshold", type=float, default=0.2)
    a = p.parse_args()
    {"sheet": cmd_sheet, "at": cmd_at, "pair": cmd_pair, "find": cmd_find, "scenes": cmd_scenes}[a.cmd](a)


if __name__ == "__main__":
    main()
