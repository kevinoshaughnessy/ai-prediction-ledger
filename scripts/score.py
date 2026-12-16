"""Score each person in data/ledger.csv and write data/summary.csv.

Rules (same as the companion spreadsheet):
- A claim is scored if its verdict is Correct, Partial or Wrong.
  Pending and Not scorable claims are left out.
- Marks: 1 for Correct, 0.5 for Partial, 0 for Wrong.
- Claims that share a repeat_group (for one person) count once in total:
  each gets weight 1 / (number of scored claims in that group).
- Aggregate rows carry counts from reviews that published totals only
  (agg_correct, agg_partial, agg_wrong); each counted claim has weight 1.
- Accuracy = weighted marks / weighted claims.
- Plausible range: 95% Wilson interval on that accuracy (an approximation,
  since partial marks are not true successes or failures).
- Only people with at least MIN_CLAIMS weighted claims are ranked.

Usage: python scripts/score.py [--min-claims 10] [--markdown]
Standard library only.
"""

import argparse
import csv
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCORED = {"Correct": 1.0, "Partial": 0.5, "Wrong": 0.0}
Z = 1.96


def wilson(p, n, z=Z):
    if n <= 0:
        return (float("nan"), float("nan"))
    centre = p + z * z / (2 * n)
    spread = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    denom = 1 + z * z / n
    return ((centre - spread) / denom, (centre + spread) / denom)


def num(s):
    return float(s) if s.strip() else 0.0


def score(rows, min_claims):
    group_sizes = defaultdict(int)
    for r in rows:
        if r["verdict"] in SCORED and r["repeat_group"]:
            group_sizes[(r["person"], r["repeat_group"])] += 1

    people = defaultdict(lambda: defaultdict(float))
    for r in rows:
        p = people[r["person"]]
        v = r["verdict"]
        if v in SCORED:
            w = 1.0
            if r["repeat_group"]:
                w = 1.0 / group_sizes[(r["person"], r["repeat_group"])]
            p["merged_claims"] += w
            p["merged_marks"] += w * SCORED[v]
            p["claims"] += 1
            p["correct"] += v == "Correct"
            p["partial"] += v == "Partial"
            p["wrong"] += v == "Wrong"
        elif v == "Aggregate":
            c, pa, w = num(r["agg_correct"]), num(r["agg_partial"]), num(r["agg_wrong"])
            p["merged_claims"] += c + pa + w
            p["merged_marks"] += c + 0.5 * pa
            p["claims"] += c + pa + w
            p["correct"] += c
            p["partial"] += pa
            p["wrong"] += w
        elif v == "Pending":
            p["pending"] += 1

    out = []
    for name, p in people.items():
        n = round(p["merged_claims"], 9)
        acc = p["merged_marks"] / n if n else float("nan")
        lo, hi = wilson(acc, n) if n else (float("nan"), float("nan"))
        out.append({
            "person": name,
            "accuracy": acc,
            "range_low": lo,
            "range_high": hi,
            "claims_merged": n,
            "eligible": n >= min_claims,
            "accuracy_all_claims_half_marks": (p["correct"] + 0.5 * p["partial"]) / p["claims"] if p["claims"] else float("nan"),
            "accuracy_full_marks_only": p["correct"] / p["claims"] if p["claims"] else float("nan"),
            "marks": p["correct"],
            "claims_all": p["claims"],
            "partial": p["partial"],
            "wrong": p["wrong"],
            "pending": p["pending"],
        })

    ranked = sorted([o for o in out if o["eligible"]], key=lambda o: -o["accuracy"])
    for o in out:
        o["rank"] = (1 + sum(x["accuracy"] > o["accuracy"] for x in ranked)) if o["eligible"] else "Not ranked"
    key = lambda o: (not o["eligible"], -o["accuracy"] if o["accuracy"] == o["accuracy"] else 0)
    return sorted(out, key=key)


def pct(x):
    return "" if x != x else f"{math.floor(x * 100 + 0.5)}%"


def rng(o):
    lo, hi = pct(o["range_low"]), pct(o["range_high"])
    return f"{lo} to {hi}" if lo else "No claims scored yet"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-claims", type=float, default=10)
    ap.add_argument("--markdown", action="store_true", help="print a Markdown table")
    args = ap.parse_args()

    with open(ROOT / "data" / "ledger.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    result = score(rows, args.min_claims)

    # Each person's own stated p(doom), if data/pdoom.csv exists. Text, not scored.
    pdoom = {}
    pdoom_file = ROOT / "data" / "pdoom.csv"
    if pdoom_file.exists():
        with open(pdoom_file, newline="", encoding="utf-8") as f:
            pdoom = {r["person"]: r["p_doom"] for r in csv.DictReader(f)}
    for o in result:
        o["p_doom"] = pdoom.get(o["person"], "")
    # Wikipedia pages for the Markdown table, if data/wikipedia.csv exists.
    wiki = {}
    wiki_file = ROOT / "data" / "wikipedia.csv"
    if wiki_file.exists():
        with open(wiki_file, newline="", encoding="utf-8") as f:
            wiki = {r["person"]: r["wikipedia"] for r in csv.DictReader(f)}

    cols = ["rank", "person", "accuracy", "range_low", "range_high", "claims_merged",
            "accuracy_all_claims_half_marks", "accuracy_full_marks_only",
            "marks", "claims_all", "partial", "wrong", "pending", "p_doom"]
    with open(ROOT / "data" / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for o in result:
            w.writerow([round(o[c], 4) if isinstance(o[c], float) else o[c] for c in cols])

    if args.markdown:
        print("| Rank | Person | Accuracy | Plausible range (95%) | Claims (repeats merged) | p(doom), as stated |")
        print("|---|---|---|---|---|---|")
        for o in result:
            name = f"[{o['person']}]({wiki[o['person']]})" if o['person'] in wiki else o['person']
            print(f"| {o['rank']} | {name} | {pct(o['accuracy'])} | "
                  f"{rng(o)} | {o['claims_merged']:g} | {o['p_doom']} |")
    else:
        for o in result:
            print(f"{str(o['rank']):>10}  {o['person']:<22} {pct(o['accuracy']):>5}  "
                  f"({pct(o['range_low'])} to {pct(o['range_high'])}), n={o['claims_merged']:g}")


if __name__ == "__main__":
    main()
