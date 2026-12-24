#!/usr/bin/env python3
"""CLI entrypoint for Task 1: Query Planner with Coverage Tracking."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app.agent.planner import Coverage, requery_gaps, sub_queries
from app.agent.search import search_corpus
from app.agent.triage import parse_domain_parts

DEFAULT_QUESTIONS = [
    "What are the lifecycle emissions, grid-integration impacts, and recycling economics of utility-scale lithium-ion vs. sodium-ion batteries?",
    "How effective are congestion pricing policies in reducing urban traffic emissions and funding public transit across major cities?",
    "What are the measurable productivity, code-quality, and security trade-offs of AI coding assistants in enterprise software engineering?",
]


def run_planner_demo(questions: list[str] | None = None) -> dict:
    qs = questions or DEFAULT_QUESTIONS
    reports = {}
    for question in qs:
        sqs = sub_queries(question, n=5)
        cov = Coverage(sqs, need=2)
        for q in sqs:
            for doc in search_corpus(q, top_k=2):
                if doc.get("robots_allowed", True):
                    _, root, _ = parse_domain_parts(doc["url"])
                    cov.add(q, doc["url"], origin=root)
        before = cov.summary_dict()
        gaps = cov.gaps()
        refinements = requery_gaps(question, gaps)
        for orig_q, ref_q in refinements.items():
            for doc in search_corpus(ref_q, top_k=5):
                if doc.get("robots_allowed", True):
                    _, root, _ = parse_domain_parts(doc["url"])
                    cov.add(orig_q, doc["url"], origin=root)
        after = cov.summary_dict()
        reports[question] = {
            "sub_queries": sqs,
            "gaps_before": gaps,
            "refinements": refinements,
            "coverage_before": before,
            "coverage_after": after,
            "gaps_after": cov.gaps(),
        }
    return reports


if __name__ == "__main__":
    out = run_planner_demo()
    out_path = Path("outputs/coverage_reports.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Saved coverage reports for {len(out)} questions to {out_path}")
