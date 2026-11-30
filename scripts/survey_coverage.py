"""Retrieval coverage: how much of a published survey's reference list did the retriever find?

Usage:
    python scripts/survey_coverage.py --run runs/<topic-slug>/full --survey data/surveys/<name>.txt

The survey file holds one reference title per line (copied by hand from a published survey's
bibliography; the file itself is not committed because it is someone else's content). Coverage is the
fraction of those titles that appear in the run's references.bib, matched on a normalised title, so the
number is a lower bound: a paper retrieved under a slightly different title form may be missed.

Writes results/survey_coverage.csv. If no survey file exists the script says so and exits 0, because
this metric needs a human to supply the reference list.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from alr.apis import norm_title  # noqa: E402


def bib_titles(path: Path) -> list[str]:
    text = path.read_text()
    return [m.group(1) for m in re.finditer(r"title\s*=\s*\{+([^}]+)\}+", text)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="a run directory containing references.bib")
    ap.add_argument("--survey", required=True, help="text file, one survey reference title per line")
    ap.add_argument("--out", default=str(ROOT / "results/survey_coverage.csv"))
    args = ap.parse_args()

    run, survey = Path(args.run), Path(args.survey)
    if not survey.exists():
        print(f"no survey reference list at {survey}: this metric needs one, nothing written")
        return 0
    bib = run / "references.bib"
    if not bib.exists():
        print(f"no references.bib in {run}")
        return 1

    wanted = [l.strip() for l in survey.read_text().splitlines() if len(l.strip()) > 10]
    found = {norm_title(t) for t in bib_titles(bib)}
    rows = [{"survey_title": t, "retrieved": norm_title(t) in found} for t in wanted]
    df = pd.DataFrame(rows)
    recall = df.retrieved.mean() if len(df) else float("nan")
    summary = pd.DataFrame([{"run": str(run), "survey": survey.name, "n_survey_references": len(df),
                             "n_retrieved": int(df.retrieved.sum()), "recall": round(float(recall), 4),
                             "n_in_run_bib": len(found)}])
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(out, index=False)
    df.to_csv(out.with_name(out.stem + "_detail.csv"), index=False)
    print(summary.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
