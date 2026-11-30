"""Copy a completed run into examples/ as a worked sample, with a prominent machine-generated banner.

Usage: python scripts/export_example.py --run runs/<topic-slug>/full --name project1-news-graphrag

The brief asks for sample reviews of this collection's own Project 1 and Project 2 topics, "clearly
labeled as machine-generated and unverified by a human". Every exported file gets that banner, and the
export records which model produced it and what the verifier measured, so a reader can see how much to
trust it.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

BANNER = """> # ⚠ Machine-generated, not verified by a human
>
> This file was produced automatically by the agent pipeline in this repository. **No person has checked
> its claims, its citations, or its proposed research gaps.** It is included as a worked example of the
> system's output, not as a reliable literature review.
>
> {details}

"""

COPY = ("review.md", "gaps.md", "references.bib", "comparison_table.csv", "summary.json",
        "verification_before.json", "verification_after.json", "trace.json", "coverage_matrix.json",
        "gaps.json")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--name", required=True, help="subdirectory name under examples/")
    args = ap.parse_args()

    run = Path(args.run)
    if not (run / "summary.json").exists():
        print(f"{run} has no summary.json: not a completed run")
        return 1
    summary = json.loads((run / "summary.json").read_text())
    out = ROOT / "examples" / args.name
    out.mkdir(parents=True, exist_ok=True)

    ver = summary.get("verification") or {}
    after = ver.get("after") or ver.get("before") or {}
    model = (summary.get("trace") or {}).get("model") or summary.get("settings", {}).get("llm_model")
    bits = [f"Topic: **{summary.get('topic')}**"]
    if summary.get("n_papers_read"):
        bits.append(f"{summary['n_papers_read']} papers read")
    if after.get("citation_existence_rate") is not None:
        bits.append(f"citation existence rate {after['citation_existence_rate']:.0%}")
    if after.get("claim_grounding_rate") is not None:
        bits.append(f"claim grounding rate {after['claim_grounding_rate']:.0%}")
    if summary.get("gap_verdicts"):
        bits.append(f"gap verdicts {summary['gap_verdicts']}")
    if model:
        bits.append(f"model `{model}`")
    details = "; ".join(bits) + "."

    copied = []
    for name in COPY:
        src = run / name
        if not src.exists():
            continue
        if name.endswith(".md"):
            (out / name).write_text(BANNER.format(details=details) + src.read_text())
        else:
            shutil.copy2(src, out / name)
        copied.append(name)

    (out / "README.md").write_text(
        f"# Example output: {args.name}\n\n" + BANNER.format(details=details)
        + f"Produced by `{run}`. Files: {', '.join('`' + c + '`' for c in copied)}.\n\n"
        "`trace.json` records every agent step (inputs, outputs, model, duration, retries, schema "
        "failures), so any sentence in `review.md` can be traced back to the steps that produced it.\n")
    print(f"exported {len(copied)} files to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
