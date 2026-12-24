#!/usr/bin/env python3
"""List the moments where a speaker points at something ("this", "like that", "આવી રીતે").

Usage: pointers.py <transcript.txt> [...] [--gap 6]
Reads the "[mm:ss -> mm:ss] text" lines written by transcribe.py (English, Gujarati or Hindi),
prints every hit, then per file the clustered times in seconds, ready for `frames.py at`.
It reads text only: the frames still have to be looked at.
"""
import argparse
import glob
import re
import sys

LINE = re.compile(r"^\[(?P<a>[\d:.]+)\s*->\s*(?P<b>[\d:.]+)\]\s*(?P<text>.*)$")

ENGLISH = re.compile(
    r"\b(like this|like that|like these|like those|this way|that way|this much|that much|"
    r"this one|that one|this|that|these|those|here|there)\b",
    re.IGNORECASE,
)
# Whole tokens, then stems that carry case endings (આમાં, આવી, અહિયાં, इसमें ...).
INDIC_WORDS = {
    "આ", "એ", "તે", "ઓ", "પેલું", "પેલો", "પેલી",
    "ये", "यह", "वो", "वह", "इस", "उस", "इन", "उन",
}
INDIC_STEMS = (
    "આમ", "આવી", "આવું", "આવો", "આવા", "આની", "આનું", "આનો", "આને", "આટલ", "એમ", "એવ", "એટલ",
    "અહી", "અહિ", "ત્યાં", "પેલ",
    "ऐस", "वैस", "यहा", "वहा", "इतन", "उतन", "इसम", "उसम",
)
TOKEN = re.compile(r"[઀-૿ऀ-ॿ]+")


def seconds(stamp):
    total = 0.0
    for part in stamp.split(":"):
        total = total * 60 + float(part)
    return int(total)


def hits(text):
    found = [m.group(0).lower() for m in ENGLISH.finditer(text)]
    for tok in TOKEN.findall(text):
        if tok in INDIC_WORDS or tok.startswith(INDIC_STEMS):
            found.append(tok)
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("transcripts", nargs="+")
    ap.add_argument("--gap", type=int, default=6, help="merge hits closer than this many seconds")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    # PowerShell and cmd pass *.txt through as it is.
    paths = [p for t in args.transcripts for p in (sorted(glob.glob(t)) if "*" in t else [t])]
    if not paths:
        sys.exit("no transcripts match")
    for path in paths:
        print(f"== {path}")
        times, lines = [], 0
        with open(path, encoding="utf-8") as handle:
            for raw in handle:
                m = LINE.match(raw.strip())
                if not m:
                    continue
                lines += 1
                found = hits(m["text"])
                if not found:
                    continue
                start = seconds(m["a"])
                mid = (start + seconds(m["b"])) // 2
                print(f"{m['a']}  [{', '.join(found)}]  {m['text']}")
                if not times or mid - times[-1] >= args.gap:
                    times.append(mid)
        if not lines:
            sys.exit(f"no timestamped lines in {path}: check the transcript format")
        print(f"-- {len(times)} moments (seconds): {' '.join(map(str, times))}")


if __name__ == "__main__":
    main()
