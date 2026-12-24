import asyncio
import json
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

from app.agent.fetcher import ROBOTS_LOG, STORE, fetch, save_store
from app.agent.planner import Coverage, requery_gaps, sub_queries
from app.agent.reviewer import adversarial_review
from app.agent.runtime import runtime
from app.agent.search import search_web
from app.agent.synthesizer import generate_brief, select_five_findings
from app.agent.triage import extract_claims_from_spans, find_conflicts, parse_domain_parts, score_source
from app.agent.verify_citations import verify_markdown
from app.config import settings
from app.db.repository import ResearchRepository, repo as default_repo

# In-memory SSE subscriber queues per run_id
SSE_SUBSCRIBERS: dict[str, list[asyncio.Queue[dict[str, Any]]]] = defaultdict(list)


def publish_event(run_id: str, event_type: str, data: dict[str, Any]) -> None:
    payload = {"event": event_type, "data": data, "ts": time.time()}
    for q in list(SSE_SUBSCRIBERS.get(run_id, [])):
        try:
            q.put_nowait(payload)
        except Exception:
            pass


def execute_research_run(
    run_id: str,
    question: str,
    sub_query_count: int = 5,
    resolution_rule: str = "report_both",
    enable_adversarial: bool = True,
    mode: str = "corpus",
    respect_rate_limit: bool = True,
    repository: ResearchRepository = default_repo,
) -> dict[str, Any]:
    """Executes the full Reason -> Act -> Observe research agent pipeline."""
    t_start = time.perf_counter()
    telemetry = runtime.reset_telemetry()
    step_idx = 0
    trace_records: list[dict[str, Any]] = []

    def log_step(stage: str, action: str, inp: dict[str, Any], out: dict[str, Any], dt_ms: int) -> None:
        nonlocal step_idx
        step_idx += 1
        repository.add_trace(run_id, step_idx, stage, action, inp, out, latency_ms=dt_ms, cost_usd=telemetry.cost_usd)
        trace_records.append({
            "step": step_idx,
            "stage": stage,
            "action": action,
            "input": inp,
            "output": out,
            "latency_ms": dt_ms,
        })
        publish_event(run_id, stage, {"action": action, "output": out})

    try:
        # 1. PLANNING
        repository.update_run_status(run_id, "planning")
        t0 = time.perf_counter()
        queries = sub_queries(question, n=sub_query_count)
        coverage = Coverage(queries, need=2)
        log_step(
            "planning",
            "decompose_question",
            {"question": question, "n": sub_query_count},
            {"queries": queries},
            int((time.perf_counter() - t0) * 1000),
        )

        # 2. SOURCE ACQUISITION (Initial pass + 1 Gap Re-Query pass)
        repository.update_run_status(run_id, "fetching")
        fetched_by_url: dict[str, dict[str, Any]] = {}
        source_records_by_url: dict[str, dict[str, Any]] = {}
        all_spans: list[dict[str, Any]] = []
        sub_query_rows: list[dict[str, Any]] = []

        def process_query(q: str, search_q: str, top_k: int) -> None:
            hits = search_web(search_q, top_k=top_k) if mode == "web" else search_web(search_q, top_k=top_k)
            for hit in hits:
                url = hit["url"]
                if url not in fetched_by_url:
                    res = fetch(url, min_gap=0.0 if not respect_rate_limit else settings.fetch_min_gap, mode=mode, respect_rate_limit=respect_rate_limit)
                    fetched_by_url[url] = res
                    scored = score_source(url, res.get("published"))
                    scored["title"] = res.get("title") or hit.get("title", "")
                    scored["robots_allowed"] = res["robots_allowed"]
                    scored["fetch_status"] = res["status"]
                    if not res["robots_allowed"]:
                        scored["is_dropped"] = True
                        scored["drop_reason"] = "denied by robots.txt"
                    sid = repository.save_source(run_id, scored)
                    scored["id"] = sid
                    source_records_by_url[url] = scored
                    if res["spans"]:
                        repository.save_spans(run_id, sid, res["spans"])
                        all_spans.extend(res["spans"])
                src_rec = source_records_by_url[url]
                if src_rec["robots_allowed"] and not src_rec["is_dropped"]:
                    coverage.add(q, url, origin=src_rec["root_domain"])

        t0 = time.perf_counter()
        # Fetch top 2 candidates per sub-query initially to expose natural coverage gaps
        for q in queries:
            process_query(q, q, top_k=2)
        coverage_before = coverage.summary_dict()
        gaps_before = coverage.gaps()
        log_step(
            "fetching",
            "initial_retrieval",
            {"queries": len(queries)},
            {"fetched_urls": len(fetched_by_url), "gaps_before": gaps_before, "coverage_before": coverage_before},
            int((time.perf_counter() - t0) * 1000),
        )

        # Gap re-query pass (once)
        refinements = requery_gaps(question, gaps_before)
        t0 = time.perf_counter()
        for orig_q, refined_q in refinements.items():
            process_query(orig_q, refined_q, top_k=5)
        coverage_after = coverage.summary_dict()
        gaps_after = coverage.gaps()

        for q in queries:
            info = coverage_after[q]
            sub_query_rows.append({
                "query_text": q,
                "phase": "initial",
                "independent_source_count": info["independent_sources"],
                "is_covered": info["covered"],
            })
        for orig_q, refined_q in refinements.items():
            info = coverage_after[orig_q]
            sub_query_rows.append({
                "query_text": refined_q,
                "phase": "gap_requery",
                "independent_source_count": info["independent_sources"],
                "is_covered": info["covered"],
            })
        repository.save_sub_queries(run_id, sub_query_rows)
        save_store()
        log_step(
            "fetching",
            "gap_requery",
            {"gaps_before": gaps_before, "refinements": refinements},
            {"gaps_after": gaps_after, "coverage_after": coverage_after, "total_spans": len(all_spans)},
            int((time.perf_counter() - t0) * 1000),
        )

        # 3. TRIAGE & CONTRADICTIONS
        repository.update_run_status(run_id, "triaging")
        t0 = time.perf_counter()
        retained_urls = {
            u for u, s in source_records_by_url.items()
            if s["robots_allowed"] and not s["is_dropped"]
        }
        retained_spans = [sp for sp in all_spans if sp["url"] in retained_urls]
        claims = extract_claims_from_spans(retained_spans)
        repository.save_claims(run_id, claims)
        conflicts = find_conflicts(claims, source_scores=source_records_by_url, resolution_rule=resolution_rule)
        repository.save_contradictions(run_id, conflicts)
        log_step(
            "triaging",
            "score_and_detect_conflicts",
            {"total_sources": len(source_records_by_url), "claims": len(claims)},
            {
                "retained_sources": len(retained_urls),
                "dropped_sources": len(source_records_by_url) - len(retained_urls),
                "contradictions_found": len(conflicts),
            },
            int((time.perf_counter() - t0) * 1000),
        )

        # 4. SYNTHESIS + ADVERSARIAL REVIEW
        repository.update_run_status(run_id, "synthesizing")
        t0 = time.perf_counter()
        findings = select_five_findings(claims, source_records_by_url, conflicts)
        reviews: list[dict[str, Any]] = []
        if enable_adversarial:
            repository.update_run_status(run_id, "reviewing")
            reviews = adversarial_review(findings, retained_spans, conflicts)
            repository.save_adversarial_reviews(run_id, reviews)
            log_step(
                "reviewing",
                "adversarial_review",
                {"findings_checked": len(findings)},
                {"survived": sum(1 for r in reviews if r["verdict"] == "survived"), "total": len(reviews)},
                int((time.perf_counter() - t0) * 1000),
            )

        t0 = time.perf_counter()
        sorted_sources = sorted(
            source_records_by_url.values(),
            key=lambda x: (-x["composite_score"], x["url"]),
        )
        brief_md = generate_brief(
            question=question,
            findings=findings,
            contradictions=conflicts,
            sources=sorted_sources,
            resolution_rule=resolution_rule,
            adversarial_reviews=reviews,
        )
        log_step(
            "synthesizing",
            "generate_brief",
            {"findings": len(findings), "contradictions": len(conflicts)},
            {"brief_chars": len(brief_md)},
            int((time.perf_counter() - t0) * 1000),
        )

        # 5. CITATION VERIFICATION
        repository.update_run_status(run_id, "verifying")
        t0 = time.perf_counter()
        span_map = {sp["span_id"]: sp for sp in all_spans}
        ver_report = verify_markdown(brief_md, span_store=span_map)
        repository.save_brief(
            run_id=run_id,
            markdown_content=brief_md,
            verified=ver_report["passed"],
            citation_total=ver_report["total_citations"],
            citation_failures=ver_report["failure_count"],
            verification_report=ver_report["results"],
        )
        log_step(
            "verifying",
            "verify_citations",
            {"citations_checked": ver_report["total_citations"]},
            {"passed": ver_report["passed"], "failures": ver_report["failure_count"]},
            int((time.perf_counter() - t0) * 1000),
        )

        wall_ms = int((time.perf_counter() - t_start) * 1000)
        repository.update_run_status(
            run_id,
            status="completed",
            total_input_tokens=telemetry.input_tokens,
            total_output_tokens=telemetry.output_tokens,
            total_cost_usd=telemetry.cost_usd,
            wall_time_ms=wall_ms,
            completed=True,
        )
        publish_event(run_id, "completed", {"run_id": run_id, "wall_time_ms": wall_ms, "verified": ver_report["passed"]})

        # Export structured JSON trace file
        trace_file = settings.traces_dir / f"trace_{run_id[:8]}.json"
        trace_payload = {
            "run_id": run_id,
            "question": question,
            "mode": mode,
            "resolution_rule": resolution_rule,
            "metrics": {
                "wall_time_ms": wall_ms,
                "input_tokens": telemetry.input_tokens,
                "output_tokens": telemetry.output_tokens,
                "total_cost_usd": round(telemetry.cost_usd, 6),
            },
            "coverage_before": coverage_before,
            "coverage_after": coverage_after,
            "verification": {
                "passed": ver_report["passed"],
                "total_citations": ver_report["total_citations"],
                "failure_count": ver_report["failure_count"],
            },
            "steps": trace_records,
        }
        trace_file.write_text(json.dumps(trace_payload, indent=2), encoding="utf-8")

        return {
            "run_id": run_id,
            "brief_md": brief_md,
            "coverage_before": coverage_before,
            "coverage_after": coverage_after,
            "sources": sorted_sources,
            "spans": all_spans,
            "contradictions": conflicts,
            "adversarial_reviews": reviews,
            "verification": ver_report,
            "trace_file": str(trace_file),
            "wall_time_ms": wall_ms,
            "total_cost_usd": round(telemetry.cost_usd, 6),
        }
    except Exception as exc:
        wall_ms = int((time.perf_counter() - t_start) * 1000)
        repository.update_run_status(run_id, status="failed", error_message=str(exc), wall_time_ms=wall_ms, completed=True)
        publish_event(run_id, "failed", {"error": str(exc)})
        raise
