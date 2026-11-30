"""Assert that the human-labelling templates exist and have no labels filled in.

Gap quality and claim correctness are meant to be scored by a person. If a `human_*` column in one of
these templates ever contains a value, either someone has done the labelling (in which case the results
should cite it explicitly as human-labelled) or the numbers were invented. This check fails on both, so
the failure is always worth reading.

Exits 0 if every template present has human columns and all of them are empty; 1 otherwise.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ("results/gap_quality_labelling_template.csv", "results/claims_for_manual_labelling.csv")


def main() -> int:
    found_any = False
    problems: list[str] = []
    for rel in TEMPLATES:
        path = ROOT / rel
        if not path.exists():
            continue
        found_any = True
        with path.open() as f:
            rows = list(csv.DictReader(f))
        if not rows:
            problems.append(f"{rel}: no rows")
            continue
        human_cols = [c for c in rows[0] if c.startswith("human_")]
        if not human_cols:
            problems.append(f"{rel}: no human_* columns")
            continue
        filled = sum(1 for r in rows if any((r.get(c) or "").strip() for c in human_cols))
        if filled:
            problems.append(f"{rel}: {filled}/{len(rows)} rows already have human labels — if these are "
                            f"genuine, say so in the README and cite them as human-labelled")
        else:
            print(f"  {rel}: {len(rows)} rows, {len(human_cols)} human columns, all empty")
    if not found_any:
        print("no labelling templates yet (they are written by `run.py --stage report`)")
        return 1
    for p in problems:
        print("  PROBLEM: " + p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
