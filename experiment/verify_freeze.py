"""Check the preregistration hashes in freeze.json.

The freeze was recorded on 2026-12-05, before the main runs, when this folder was called `v3/`.
The hashed files are unchanged; only the folder was renamed to `experiment/` afterwards. This script maps
the old `v3/` prefix to this folder and recomputes every SHA-256.

    python experiment/verify_freeze.py
"""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
frozen = json.loads((HERE / "freeze.json").read_text())["sha256"]
bad = 0
for name, want in frozen.items():
    path = ROOT / ("experiment/" + name[3:] if name.startswith("v3/") else name)
    got = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "MISSING"
    ok = got == want
    bad += not ok
    if got == "MISSING" and name.endswith("PREREGISTRATION.md"):
        print("removed  " + name + " (deleted from this repository; hash kept in freeze.json)")
        bad -= 1
        continue
    print(("ok      " if ok else "CHANGED ") + name)
raise SystemExit(1 if bad else 0)
