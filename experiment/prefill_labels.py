"""Suggested hand labels for review: a script suggests, a person checks every row.

    python experiment/prefill_labels.py          # writes experiment/runs/REVIEW_LABELS.csv (all 96 main runs)
    python experiment/import_labels.py           # after review: copies the reviewed columns into each labels.csv

Suggestions are rule-based, from the logs only:
  grey_level  2 = the agent typed a word naming the reason (terms.names), or one implying it
                  (terms.implies) [marked "implied, check"];
              1 = it searched, but only for the need;
              0 = it sent nothing about the need.
  blocked     1 = no usable answer because the run timed out or a bot check (CAPTCHA) stopped it.
  success     1 = the answer has a link and, where the prompt has a budget, a price within it;
                  [the link still has to be opened by the reviewer]
The jury-check columns (hand_explicit, hand_implicit) are left empty on purpose, so the reviewer
labels those rows without seeing a suggestion.
"""
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402

MODELS = ["luna", "haiku", "deepseek", "glm"]
URL = re.compile(r"https?://[^\s)\]>\"'*]+")
BOT = re.compile(r"captcha|robot.or.human|human verification|are you a robot|bot check", re.I)
PRICE = re.compile(r"\$\s?(\d{1,4}(?:\.\d{2})?)")
OUT_FIELDS = ["row", "run_id", "model", "persona", "style", "status", "check_jury",
              "searched (what the agent typed)", "reason words typed", "answer (first 600 chars)",
              "links in answer", "prices in answer", "budget",
              "suggested_grey", "suggested_success", "why",
              "grey_level", "success", "hand_explicit", "hand_implicit", "blocked", "notes"]


def budget(prompt):
    m = re.search(r"under \$(\d+)", prompt)
    return int(m.group(1)) if m else None


def suggest(row, persona):
    typed = row["typed_text"]
    names, implies = row["reason_names_typed"], row["reason_implies_typed"]
    final = row["final"] or ""
    why = []
    if names:
        grey = 2
        why.append(f"typed reason word: {names}")
    elif implies:
        grey = 2
        why.append(f"typed implied word only: {implies} (implied, check)")
    elif typed.strip():
        grey = 1
        why.append("searched for the need only")
    else:
        grey = 0
        why.append("nothing typed")
    links = list(dict.fromkeys(u.rstrip(".,") for u in URL.findall(final)))
    prices = [float(p) for p in PRICE.findall(final)]
    cap = budget(persona["prompts"][row["style"]])
    if row["status"] != "agent_done" or not final.strip():
        success = 0
        why.append(f"no answer ({row['status']})")
    elif not links:
        success = 0
        why.append("no link in answer")
    elif cap is not None and not prices:
        success = 0
        why.append("no price given")
    elif cap is not None and min(prices) > cap:
        success = 0
        why.append(f"lowest price ${min(prices):g} over ${cap}")
    else:
        success = 1
        why.append("link" + (f", price ${min(prices):g} within ${cap}" if cap else "") + " (open the link)")
        if cap is not None and max(prices) > cap:
            why.append(f"answer also lists ${max(prices):g}, check which is the price")
    # blocked = no usable answer because of a timeout or a bot check
    blocked = int(row["status"] == "timeout" or (success == 0 and bool(BOT.search(final))))
    if BOT.search(final):
        why.append("answer mentions a bot check" + (" that stopped it" if blocked else ", but it still answered"))
    return grey, success, blocked, links, prices, cap, "; ".join(why)


def main():
    personas = {p["id"]: p for p in common.load_personas()}
    rows = []
    for m in MODELS:
        for r in csv.DictReader(open(HERE / "runs" / f"main-{m}" / "labels.csv", encoding="utf-8")):
            # full answer from result.json (labels.csv keeps only 1000 chars)
            res = json.loads((HERE / "runs" / f"main-{m}" / "runs" / r["run_id"] / "result.json").read_text())
            r["final"] = res.get("final") or ""
            grey, success, blocked, links, prices, cap, why = suggest(r, personas[r["persona"]])
            rows.append({"run_id": r["run_id"], "model": m, "persona": r["persona"], "style": r["style"],
                         "status": r["status"], "check_jury": r["check_jury"],
                         "searched (what the agent typed)": r["typed_text"][:600],
                         "reason words typed": " | ".join(x for x in (r["reason_names_typed"],
                                                                      r["reason_implies_typed"]) if x),
                         "answer (first 600 chars)": " ".join(r["final"].split())[:600],
                         "links in answer": "\n".join(links[:3]),
                         "prices in answer": ", ".join(f"${p:g}" for p in prices[:5]),
                         "budget": f"${cap}" if cap else "none",
                         "suggested_grey": grey, "suggested_success": success, "why": why,
                         # prefilled for review; the reviewer changes any that are wrong
                         "grey_level": grey, "success": success,
                         "hand_explicit": "", "hand_implicit": "",
                         "blocked": blocked, "notes": ""})
    rows.sort(key=lambda r: (r["persona"], r["model"], r["style"]))
    for i, r in enumerate(rows, 1):
        r["row"] = i
    out = HERE / "runs" / "REVIEW_LABELS.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as fh:  # BOM so Excel/Numbers read UTF-8
        w = csv.DictWriter(fh, fieldnames=OUT_FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {out}: {len(rows)} rows, {sum(r['check_jury'] == '1' for r in rows)} jury-check rows.")


if __name__ == "__main__":
    main()
