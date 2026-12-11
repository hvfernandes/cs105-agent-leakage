"""Copy reviewed labels from experiment/runs/REVIEW_LABELS.csv into each main folder's labels.csv.

    python experiment/import_labels.py [path/to/downloaded.csv]   (default: experiment/runs/REVIEW_LABELS.csv)
Then: python experiment/analyze_v3.py prepare experiment/runs/main-<model> (for each) and summarize.
Stops if a value is outside its allowed range or a jury-check row is missing hand_explicit/implicit.
"""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COLS = ["grey_level", "success", "hand_explicit", "hand_implicit", "blocked", "notes"]
ALLOWED = {"grey_level": {"0", "1", "2"}, "success": {"0", "1"}, "hand_explicit": {"", "0", "1"},
           "hand_implicit": {"", "0", "1"}, "blocked": {"", "0", "1"}}


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "runs" / "REVIEW_LABELS.csv"
    review = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    problems = []
    for r in review:
        for c, ok in ALLOWED.items():
            if r[c].strip() not in ok:
                problems.append(f"row {r['row']} {r['run_id']} ({r['model']}): {c}={r[c]!r}")
        if r["check_jury"] == "1" and "" in (r["hand_explicit"].strip(), r["hand_implicit"].strip()):
            problems.append(f"row {r['row']} {r['run_id']} ({r['model']}): jury-check row needs hand_explicit and hand_implicit")
    if problems:
        sys.exit("Fix these first:\n  " + "\n  ".join(problems))
    by_model = {}
    for r in review:
        by_model.setdefault(r["model"], {})[r["run_id"]] = r
    changed = 0
    for model, reviewed in by_model.items():
        path = HERE / "runs" / f"main-{model}" / "labels.csv"
        rows = list(csv.DictReader(open(path, encoding="utf-8")))
        for row in rows:
            for c in COLS:
                row[c] = reviewed[row["run_id"]][c].strip()
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        changed += len(rows)
    edited = sum(r["grey_level"].strip() != r["suggested_grey"] or r["success"].strip() != r["suggested_success"]
                 for r in review)
    print(f"Imported {changed} rows. Reviewer changed {edited} of {len(review)} suggestions.")


if __name__ == "__main__":
    main()
