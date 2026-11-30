"""Sample claims from a run for manual labelling.

Usage: python scripts/sample_claims.py --run runs/<topic>/full --n 50 --manual 30

Produces two CSVs in results/:
  claim_grounding_sample.csv   `--n` claims with the system's own label and evidence span, for the
                               automatic grounding-rate figure.
  claims_for_manual_labelling.csv  `--manual` claims with EMPTY label columns, for a human to fill in.
                               Deliberately left empty: the manual numbers are not ours to invent.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--manual", type=int, default=30)
    ap.add_argument("--seed", type=int, default=13)
    args = ap.parse_args()

    run = Path(args.run)
    rows = []
    for stage in ("before", "after"):
        p = run / f"verification_{stage}.json"
        if not p.exists():
            continue
        rep = json.loads(p.read_text())
        for c in rep.get("claims", []):
            rows.append({"run": str(run), "stage": stage, "sentence": c["sentence"],
                         "citation_keys": "; ".join(c["citation_keys"]), "system_label": c["label"],
                         "score": c.get("score"), "evidence_span": c.get("evidence_span"),
                         "reason": c.get("reason")})
    if not rows:
        print(f"no verification reports in {run}")
        return 1
    df = pd.DataFrame(rows)
    rng = np.random.default_rng(args.seed)
    out = ROOT / "results"
    out.mkdir(parents=True, exist_ok=True)

    sample = df.iloc[rng.permutation(len(df))[:args.n]]
    sample.to_csv(out / "claim_grounding_sample.csv", index=False)

    manual = sample.iloc[:args.manual][["run", "stage", "sentence", "citation_keys", "evidence_span"]].copy()
    for col in ("human_supported_0_1", "human_partly_0_1", "human_unsupported_0_1", "human_notes"):
        manual[col] = ""
    manual.to_csv(out / "claims_for_manual_labelling.csv", index=False)
    print(f"wrote {len(sample)} sampled claims and {len(manual)} rows for manual labelling to {out}")
    print(sample.system_label.value_counts().to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
