"""Compare the reviewer across backbone models.

Sources:
    runs/<topic>/<condition>/                 the first evaluation: llama3.2:3b on CPU, a reduced budget
                                              (4 queries, 6 papers, abstracts only, 2 gaps, LLM-judge grounding)
    runs/model_<tag>/<topic>/<condition>/     the designed configuration (configs/default.yaml: 10 queries,
                                              25 papers, full text, 6 gaps, NLI grounding) on an A100, per model
Writes results/models/{model_comparison.csv, per_run.csv, model_comparison.md}.

    python scripts/model_comparison.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MAIN_TOPICS = ("time-aware-graph-retrieval-augmented-generation-for-multi-ho",
               "memory-efficient-training-of-transformers-for-long-document-")


def model_sets() -> list[tuple[str, str, Path]]:
    sets = [("llama3.2:3b", "reduced budget, CPU, LLM-judge grounding", ROOT / "runs")]
    for d in sorted((ROOT / "runs").glob("model_*")):
        name = d.name[len("model_"):].replace("_", ":", 1) if "qwen" in d.name else d.name[len("model_"):]
        name = {"llama3.1:8b": "llama3.1:8b", "llama3.1_8b": "llama3.1:8b", "qwen3:14b": "qwen3:14b"}.get(name, name)
        sets.append((name, "designed budget, A100, NLI grounding", d))
    return sets


def runs_of(base: Path):
    for s in sorted(base.glob("*/*/summary.json")):
        topic, cond = s.parts[-3], s.parts[-2]
        if topic.startswith("model_") or topic == "smoke" or cond == "results":
            continue
        yield topic, cond, s


def main() -> None:
    out = ROOT / "results/models"
    out.mkdir(parents=True, exist_ok=True)
    per_run, gap_rows = [], []
    for model, setup, base in model_sets():
        for topic, cond, path in runs_of(base):
            s = json.loads(path.read_text())
            ver = s.get("verification") or {}
            b, a = ver.get("before") or {}, ver.get("after") or {}
            per_run.append({"model": model, "setup": setup, "topic": topic, "condition": cond,
                            "main_topic": topic in MAIN_TOPICS,
                            "n_papers_read": s.get("n_papers_read"), "n_gaps": s.get("n_gaps"),
                            "n_citations": b.get("n_citations", s.get("n_cited")),
                            "citation_existence": b.get("citation_existence_rate", s.get("citation_existence_rate")),
                            "claims_before": b.get("n_claims"), "claims_after": a.get("n_claims"),
                            "grounding_before": b.get("claim_grounding_rate"),
                            "grounding_after": a.get("claim_grounding_rate"),
                            "repair_rounds": ver.get("repair_rounds")})
            g = path.parent / "gaps.json"
            if g.exists() and cond == "full":
                for gap in json.loads(g.read_text()):
                    gap_rows.append({"model": model, "topic": topic, "verdict": gap.get("verdict"),
                                     "n_counter_papers_read": gap.get("n_counter_papers_read")})
    pr = pd.DataFrame(per_run)
    pr.to_csv(out / "per_run.csv", index=False)
    gaps = pd.DataFrame(gap_rows)

    rows = []
    for model, grp in pr.groupby("model", sort=False):
        full = grp[grp.condition == "full"]
        single = grp[grp.condition == "single_agent"]
        verified = lambda d: int((d.n_citations.fillna(0) * d.citation_existence.fillna(0)).round().sum())  # noqa: E731
        g = gaps[gaps.model == model] if not gaps.empty else gaps
        row = {"model": model, "setup": grp.setup.iloc[0], "n_runs": len(grp), "n_topics_full": len(full),
               "papers_read_per_full_run": round(full.n_papers_read.mean(), 1) if len(full) else None,
               "multiagent_citations": int(full.n_citations.fillna(0).sum()),
               "multiagent_citations_verified": verified(full),
               "single_agent_citations": int(single.n_citations.fillna(0).sum()),
               "single_agent_citations_verified": verified(single),
               "claims_before_total": int(full.claims_before.fillna(0).sum()),
               "claims_after_total": int(full.claims_after.fillna(0).sum()),
               "grounding_before_mean": round(full.grounding_before.mean(), 3) if full.grounding_before.notna().any() else None,
               "grounding_after_mean": round(full.grounding_after.mean(), 3) if full.grounding_after.notna().any() else None,
               "gaps_full": len(g)}
        for v in ("supported", "partially addressed", "refuted"):
            row[f"gaps_{v.replace(' ', '_')}"] = int((g.verdict == v).sum()) if len(g) else 0
        # "supported" only means no counter-evidence was found; with zero counter-papers read (e.g. every search
        # came back empty or an API was down) that is absence of evidence, so count it separately
        row["gaps_supported_with_no_counter_papers"] = int(((g.verdict == "supported") &
                                                            (g.n_counter_papers_read.fillna(0) == 0)).sum()) if len(g) else 0
        row["counter_papers_per_gap"] = round(g.n_counter_papers_read.mean(), 1) if len(g) else None
        row["multiagent_existence_rate"] = round(row["multiagent_citations_verified"] / row["multiagent_citations"], 3) \
            if row["multiagent_citations"] else None
        row["single_agent_existence_rate"] = round(row["single_agent_citations_verified"] / row["single_agent_citations"], 3) \
            if row["single_agent_citations"] else None
        row["claims_deleted_by_verifier"] = row["claims_before_total"] - row["claims_after_total"]
        rel = ROOT / ("results" if model == "llama3.2:3b" else
                      f"results/{next(b.name for m, _, b in model_sets() if m == model)}") / "schema_reliability.csv"
        if rel.exists():
            r = pd.read_csv(rel)
            r = r[r.n_structured_calls > 0]
            row["structured_calls"] = int(r.n_structured_calls.sum())
            row["retry_rate"] = round(r.n_needed_a_retry.sum() / max(1, r.n_structured_calls.sum()), 4)
            row["failure_rate"] = round(r.n_failed_after_retries.sum() / max(1, r.n_structured_calls.sum()), 4)
        rows.append(row)
    mc = pd.DataFrame(rows)
    mc.to_csv(out / "model_comparison.csv", index=False)
    md = ["# Reviewer across backbone models\n",
          "The `llama3.2:3b` row is the first evaluation with a reduced budget; the others use the designed "
          "configuration. Compare the two newer rows with each other; compare either with the first only "
          "qualitatively.\n", mc.T.reset_index().rename(columns={"index": "quantity"}).to_markdown(index=False),
          "\n## Per run\n", pr.to_markdown(index=False)]
    (out / "model_comparison.md").write_text("\n".join(md) + "\n")
    print("\n".join(md[:3]))


if __name__ == "__main__":
    main()
