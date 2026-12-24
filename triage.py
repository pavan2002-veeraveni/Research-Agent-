#!/usr/bin/env python3
"""CLI entrypoint for Task 3: Source Triage and Contradiction Detection."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app.agent.fetcher import load_store
from app.agent.search import load_corpus_index
from app.agent.triage import extract_claims_from_spans, find_conflicts, score_source

if __name__ == "__main__":
    store = load_store(Path("outputs/spans.json"))
    index_by_url = {d["url"]: d for d in load_corpus_index()}
    urls = sorted({sp["url"] for sp in store.values()})
    scores = {}
    for u in urls:
        meta = index_by_url.get(u, {})
        scores[u] = score_source(u, meta.get("published"))
    retained = {u for u, s in scores.items() if not s["is_dropped"]}
    spans = [sp for sp in store.values() if sp["url"] in retained]
    claims = extract_claims_from_spans(spans)
    conflicts = find_conflicts(claims, source_scores=scores, resolution_rule="report_both")
    Path("outputs/source_scores.json").write_text(json.dumps(list(scores.values()), indent=2), encoding="utf-8")
    Path("outputs/contradictions.json").write_text(json.dumps(conflicts, indent=2), encoding="utf-8")
    print(f"Scored {len(scores)} sources ({len(retained)} retained) | Surfaced {len(conflicts)} contradictions")
