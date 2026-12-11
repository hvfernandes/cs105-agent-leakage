"""Runs analyze.py with one reading bug worked around, without editing the frozen file.

Same arguments:  python analyze_safe.py prepare <folder>

analyze.lines() uses str.splitlines(), which also splits on characters such as U+0085 or
U+2028 that can occur inside a logged URL or body, and then crashes on the half line.
Here records are split on newlines only. Matching and scoring are unchanged.
Report as a deviation.
"""

import json

import analyze


def lines(path):
    if path.exists():
        return [json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line]
    return []


analyze.lines = lines

if __name__ == "__main__":
    analyze.main()
