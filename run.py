"""Single entry point for the agentic literature reviewer.

Smoke test (mocked LLM and mocked APIs, no network, seconds):
    python run.py --smoke
One review of one topic:
    python run.py --topic "time-aware graph retrieval for news question answering"
The ablations for a topic (full / no verifier / no falsifier / single agent):
    python run.py --topic "..." --ablations
Evaluation over the configured topic set, then the tables:
    python run.py --stage evaluate
    python run.py --stage report
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from alr.apis import Sources  # noqa: E402
from alr.llm import LLM  # noqa: E402
from alr.pipeline import Settings, run_pipeline  # noqa: E402
from alr.trace import Trace  # noqa: E402

CONDITIONS = {
    "full": {},
    "no_verifier": {"use_verifier": False},
    "no_falsifier": {"use_falsifier": False},
    "single_agent": {"single_agent": True, "use_verifier": False, "use_falsifier": False},
}


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def _gpu_has_room(min_free_mib: int) -> bool:
    try:
        import torch
        if not torch.cuda.is_available():
            return False
        free, _ = torch.cuda.mem_get_info(0)
        return free / 2 ** 20 >= min_free_mib
    except Exception:
        return False


def slug(text: str) -> str:
    import re
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def make_components(cfg: dict, trace: Trace, smoke: bool):
    cache = ROOT / cfg["cache_dir"]
    if smoke:
        from tests.fakes import FakeEmbedder, FakeSources, fake_llm_client
        llm = LLM("fake-model", cache / "llm_smoke.jsonl", client=fake_llm_client(), trace=trace)
        return llm, FakeEmbedder(), FakeSources()
    llm = LLM(cfg["llm"]["model"], cache / f"llm_{cfg['llm']['model'].replace(':', '_')}.jsonl",
              backend=cfg["llm"]["backend"], temperature=cfg["llm"]["temperature"],
              num_ctx=cfg["llm"]["num_ctx"], num_predict=cfg["llm"]["num_predict"],
              seed=cfg["llm"]["seed"], max_retries=cfg["llm"]["max_retries"], trace=trace)
    from sentence_transformers import SentenceTransformer
    # The embedder is small (110M) and only encodes a few dozen papers, so CPU is a fine fallback.
    # "auto" uses the GPU when there is room and silently falls back rather than aborting the run: this
    # GPU is shared, and a busy card must not be a hard failure.
    device = cfg.get("embedder_device", "auto")
    if device == "auto":
        device = "cuda" if _gpu_has_room(cfg.get("embedder_min_free_mib", 1200)) else "cpu"
    try:
        embedder = SentenceTransformer(cfg["embedder"], device=device)
    except Exception as e:
        log(f"embedder failed on {device} ({type(e).__name__}); falling back to CPU")
        embedder = SentenceTransformer(cfg["embedder"], device="cpu")
    sources = Sources(cache / "api", trace=trace, enable=tuple(cfg["sources"]))
    return llm, embedder, sources


def settings_for(cfg: dict, topic: str, out_dir: Path, condition: str) -> Settings:
    base = dict(cfg["pipeline"])
    base.update(CONDITIONS[condition])
    return Settings(topic=topic, out_dir=out_dir, **base)


def stage_run(cfg: dict, topics: list[str], conditions: list[str], runs_dir: Path, smoke: bool) -> None:
    for topic in topics:
        for condition in conditions:
            out = runs_dir / slug(topic) / condition
            if (out / "summary.json").exists():
                log(f"{slug(topic)}/{condition}: done already, skipping")
                continue
            if out.exists() and any(out.iterdir()):
                # A directory with no summary.json is a failed or interrupted attempt. Its partial
                # artifacts must go: otherwise the retry appends to the previous trace.jsonl and the audit
                # trail mixes two runs, and stale tables from the old attempt survive alongside new ones.
                stale = sorted(p.name for p in out.iterdir())
                shutil.rmtree(out)
                log(f"{slug(topic)}/{condition}: cleared {len(stale)} file(s) from an unfinished attempt")
            trace = Trace(out / "trace.jsonl")
            llm, embedder, sources = make_components(cfg, trace, smoke)
            log(f"{slug(topic)}/{condition}: starting")
            try:
                s = run_pipeline(settings_for(cfg, topic, out, condition), llm, embedder, sources, trace)
                log(f"{slug(topic)}/{condition}: {json.dumps({k: v for k, v in s.items() if k in ('n_papers_read', 'n_gaps', 'gap_verdicts', 'verification', 'citation_existence_rate')}, default=str)}")
            except Exception as e:
                log(f"{slug(topic)}/{condition}: FAILED {type(e).__name__}: {e}")
                (out).mkdir(parents=True, exist_ok=True)
                (out / "error.txt").write_text(f"{type(e).__name__}: {e}")
                trace.write_json(out / "trace.json")


def stage_report(cfg: dict, runs_dir: Path, out_dir: Path) -> None:
    """Collect whatever runs exist into the evaluation tables."""
    import pandas as pd
    rows, gap_rows = [], []
    for summary_path in sorted(runs_dir.glob("*/*/summary.json")):
        s = json.loads(summary_path.read_text())
        topic, condition = summary_path.parts[-3], summary_path.parts[-2]
        ver = s.get("verification") or {}
        before, after = ver.get("before") or {}, ver.get("after") or {}
        rows.append({
            "topic": topic, "condition": condition, "mode": s.get("mode"),
            "n_papers_read": s.get("n_papers_read"), "n_gaps": s.get("n_gaps"),
            "n_citations": before.get("n_citations", s.get("n_cited")),
            "citation_existence_before": before.get("citation_existence_rate",
                                                    s.get("citation_existence_rate")),
            "citation_existence_after": after.get("citation_existence_rate"),
            "n_claims": before.get("n_claims"),
            "claim_grounding_before": before.get("claim_grounding_rate"),
            "claim_grounding_after": after.get("claim_grounding_rate"),
            "repair_rounds": ver.get("repair_rounds"),
        })
        gaps_path = summary_path.parent / "gaps.json"
        if gaps_path.exists():
            for g in json.loads(gaps_path.read_text()):
                gap_rows.append({"topic": topic, "condition": condition, "statement": g["statement"],
                                 "kind": g["kind"], "verdict": g.get("verdict"),
                                 "n_counter_papers_read": g.get("n_counter_papers_read"),
                                 "n_counter_queries": len(g.get("counter_queries") or []),
                                 "verdict_reason": g.get("verdict_reason")})
    if not rows:
        log("no completed runs found")
        return

    # How reliably did the model produce schema-valid JSON? This is the practical question about using
    # local open models for structured extraction, and the trace already holds the answer.
    rel_rows = []
    for trace_path in sorted(runs_dir.glob("*/*/trace.json")):
        t = json.loads(trace_path.read_text())
        steps = t.get("steps", [])
        final = [st for st in steps if ":attempt" not in st["action"] and st["action"] != "complete"]
        structured = [st for st in final if st["attempts"] >= 1 and st["agent"] in
                      ("planner", "reader", "synthesizer", "gap", "falsifier", "verifier")
                      and st["action"] not in ("extract_all", "synthesize", "propose", "falsify_all",
                                               "verify", "load_nli", "retrieve", "no_text", "run",
                                               "verify_citations", "verify_and_repair", "measure_only")]
        retried = [st for st in structured if st["attempts"] > 1]
        failed = [st for st in structured if st.get("error")]
        rel_rows.append({
            "topic": trace_path.parts[-3], "condition": trace_path.parts[-2],
            "model": next((st["model"] for st in steps if st.get("model")), None),
            "n_structured_calls": len(structured),
            "n_needed_a_retry": len(retried),
            "retry_rate": round(len(retried) / len(structured), 4) if structured else None,
            "n_failed_after_retries": len(failed),
            "failure_rate": round(len(failed) / len(structured), 4) if structured else None,
            "n_papers_with_no_text": sum(1 for st in steps if st["action"] == "no_text"),
            "n_api_failures": sum(1 for st in steps if st["agent"].startswith("api:") and st.get("error")),
        })
    if rel_rows:
        pd.DataFrame(rel_rows).to_csv(out_dir / "schema_reliability.csv", index=False)
    out_dir.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(out_dir / "runs_summary.csv", index=False)
    md = ["# Results\n", "## Per run\n", df.to_markdown(index=False)]

    if gap_rows:
        g = pd.DataFrame(gap_rows)
        g.to_csv(out_dir / "gaps_all.csv", index=False)
        verdicts = (g[g.condition == "full"].groupby("verdict").size().rename("n_gaps").reset_index())
        if not verdicts.empty:
            verdicts.to_csv(out_dir / "gap_verdicts.csv", index=False)
            md += ["\n## Falsifier verdicts (condition `full`)\n", verdicts.to_markdown(index=False)]
        # the human-labelling template: one row per gap, with empty columns for the labeller
        template = g[["topic", "condition", "statement", "kind", "verdict"]].copy()
        for col in ("human_is_real_gap_0_1", "human_is_specific_0_1", "human_already_addressed_0_1",
                    "human_notes"):
            template[col] = ""
        template.to_csv(out_dir / "gap_quality_labelling_template.csv", index=False)
        md += ["\n`results/gap_quality_labelling_template.csv` holds one row per proposed gap with empty "
               "columns for a human labeller. It is deliberately **not** filled in: gap quality is not "
               "scored here by an LLM.\n"]

    if rel_rows:
        md += ["\n## Schema reliability of the local model, and API failures\n",
               "From `results/schema_reliability.csv`. A retry means the model's JSON failed validation and "
               "was re-asked with the error; a failure means it still failed after the retry limit, in "
               "which case the step is recorded in the trace and the run continues.\n",
               pd.DataFrame(rel_rows).to_markdown(index=False)]

    # Totals the prose quotes. Writing them to a file keeps every number in the README traceable, which
    # scripts/check_readme_claims.py enforces.
    full = df[df.condition == "full"]
    single = df[df.condition == "single_agent"]
    derived = {
        "multiagent_citations_total": int(full.n_citations.fillna(0).sum()),
        "multiagent_citations_verified_total": int(
            (full.n_citations.fillna(0) * full.citation_existence_before.fillna(0)).round().sum()),
        "single_agent_citations_total": int(single.n_citations.fillna(0).sum()),
        "single_agent_citations_verified_total": int(
            (single.n_citations.fillna(0) * single.citation_existence_before.fillna(0)).round().sum()),
    }
    if rel_rows:
        rl = pd.DataFrame(rel_rows)
        derived["structured_calls_total"] = int(rl.n_structured_calls.sum())
        derived["retries_total"] = int(rl.n_needed_a_retry.sum())
        derived["unrecoverable_failures_total"] = int(rl.n_failed_after_retries.sum())
        derived["api_failures_min"] = int(rl.n_api_failures.min())
        derived["api_failures_max"] = int(rl.n_api_failures.max())
    if gap_rows:
        gg = pd.DataFrame(gap_rows)
        derived["gaps_in_full_condition"] = int((gg.condition == "full").sum())
        derived["gaps_refuted_in_full"] = int(((gg.condition == "full") & (gg.verdict == "refuted")).sum())
    pd.DataFrame([derived]).to_csv(out_dir / "derived_values.csv", index=False)
    md += ["\n## Totals the prose quotes\n", "From `results/derived_values.csv`.\n",
           pd.DataFrame([derived]).to_markdown(index=False)]

    # ablation view: verifier on/off and falsifier on/off side by side
    piv = df.pivot_table(index="topic", columns="condition",
                         values=["citation_existence_before", "citation_existence_after",
                                 "claim_grounding_before", "claim_grounding_after", "n_gaps"],
                         aggfunc="first")
    piv.to_csv(out_dir / "ablations.csv")
    md += ["\n## Ablations\n", piv.to_markdown()]
    (out_dir / "results.md").write_text("\n".join(md) + "\n")
    log(f"wrote {out_dir / 'results.md'}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "configs/default.yaml"))
    ap.add_argument("--stage", choices=["run", "evaluate", "report"], default="run")
    ap.add_argument("--topic", action="append", help="topic to review (repeatable)")
    ap.add_argument("--condition", action="append", choices=sorted(CONDITIONS))
    ap.add_argument("--ablations", action="store_true", help="run every condition for each topic")
    ap.add_argument("--smoke", action="store_true", help="mocked LLM and APIs, no network")
    ap.add_argument("--model", default=None, help="override llm.model, e.g. qwen3:14b")
    ap.add_argument("--tag", default=None,
                    help="write to runs/<tag>/ and results/<tag>/ (used for the model comparison runs)")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config))
    smoke = args.smoke
    if args.model:
        cfg["llm"]["model"] = args.model
    runs_dir = ROOT / ("runs/smoke" if smoke else f"runs/{args.tag}" if args.tag else "runs")
    out_dir = ROOT / ("runs/smoke/results" if smoke else f"results/{args.tag}" if args.tag else "results")
    out_dir.mkdir(parents=True, exist_ok=True)
    if smoke:
        cfg["pipeline"].update(cfg["smoke"]["pipeline"])

    topics = args.topic or (cfg["smoke"]["topics"] if smoke else cfg["topics"])
    conditions = args.condition or (sorted(CONDITIONS) if (args.ablations or args.stage == "evaluate")
                                    else ["full"])

    t0 = time.time()
    if args.stage in ("run", "evaluate"):
        stage_run(cfg, topics, conditions, runs_dir, smoke)
        # the coverage topics get `full` only: they exist for the retrieval-recall metric, which does not
        # need the ablations, and four conditions on every topic does not fit one shared GPU
        if args.stage == "evaluate" and not args.topic and not smoke:
            extra = cfg.get("coverage_topics") or []
            if extra:
                log(f"coverage topics ({len(extra)}), condition `full` only")
                stage_run(cfg, extra, ["full"], runs_dir, smoke)
    stage_report(cfg, runs_dir, out_dir)
    log(f"done in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
