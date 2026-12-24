import json
import uuid
from datetime import datetime, timezone
from typing import Any

from app.db.database import Database, db as default_db


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ResearchRepository:
    def __init__(self, database: Database = default_db):
        self.db = database

    def create_run(
        self,
        question: str,
        mode: str = "corpus",
        resolution_rule: str = "report_both",
        enable_adversarial: bool = True,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        rid = run_id or str(uuid.uuid4())
        now = utc_now()
        self.db.execute(
            """INSERT INTO research_runs
               (id, question, status, mode, resolution_rule, enable_adversarial, created_at)
               VALUES (?, ?, 'queued', ?, ?, ?, ?)""",
            (rid, question, mode, resolution_rule, int(enable_adversarial), now),
        )
        return self.get_run(rid)  # type: ignore[return-value]

    def update_run_status(
        self,
        run_id: str,
        status: str,
        error_message: str | None = None,
        total_input_tokens: int | None = None,
        total_output_tokens: int | None = None,
        total_cost_usd: float | None = None,
        wall_time_ms: int | None = None,
        completed: bool = False,
    ) -> None:
        fields = ["status = ?"]
        values: list[Any] = [status]
        if error_message is not None:
            fields.append("error_message = ?")
            values.append(error_message)
        if total_input_tokens is not None:
            fields.append("total_input_tokens = ?")
            values.append(total_input_tokens)
        if total_output_tokens is not None:
            fields.append("total_output_tokens = ?")
            values.append(total_output_tokens)
        if total_cost_usd is not None:
            fields.append("total_cost_usd = ?")
            values.append(round(total_cost_usd, 6))
        if wall_time_ms is not None:
            fields.append("wall_time_ms = ?")
            values.append(wall_time_ms)
        if completed:
            fields.append("completed_at = ?")
            values.append(utc_now())
        values.append(run_id)
        self.db.execute(
            f"UPDATE research_runs SET {', '.join(fields)} WHERE id = ?",
            tuple(values),
        )

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        return self.db.fetchone("SELECT * FROM research_runs WHERE id = ?", (run_id,))

    def list_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.db.fetchall(
            """SELECT r.*, b.verified, b.citation_total, b.citation_failures
               FROM research_runs r
               LEFT JOIN briefs b ON b.run_id = r.id
               ORDER BY r.created_at DESC LIMIT ?""",
            (limit,),
        )

    def save_sub_queries(self, run_id: str, items: list[dict[str, Any]]) -> None:
        self.db.execute("DELETE FROM sub_queries WHERE run_id = ?", (run_id,))
        now = utc_now()
        for item in items:
            self.db.execute(
                """INSERT INTO sub_queries
                   (id, run_id, query_text, phase, independent_source_count, is_covered, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    item.get("id") or str(uuid.uuid4()),
                    run_id,
                    item["query_text"],
                    item.get("phase", "initial"),
                    int(item.get("independent_source_count", 0)),
                    int(bool(item.get("is_covered", False))),
                    now,
                ),
            )

    def save_source(self, run_id: str, src: dict[str, Any]) -> str:
        sid = src.get("id") or str(uuid.uuid4())
        self.db.execute(
            """INSERT INTO sources
               (id, run_id, url, host, root_domain, tld, title, published_date,
                robots_allowed, fetch_status, authority_score, recency_score,
                independence_group, composite_score, is_dropped, drop_reason, fetched_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                sid,
                run_id,
                src["url"],
                src["host"],
                src["root_domain"],
                src["tld"],
                src.get("title", ""),
                src.get("published_date"),
                int(bool(src.get("robots_allowed", True))),
                src.get("fetch_status", "ok"),
                float(src.get("authority_score", 0.0)),
                float(src.get("recency_score", 0.0)),
                src.get("independence_group", src["root_domain"]),
                float(src.get("composite_score", 0.0)),
                int(bool(src.get("is_dropped", False))),
                src.get("drop_reason"),
                src.get("fetched_at") or utc_now(),
            ),
        )
        return sid

    def save_spans(self, run_id: str, source_id: str, spans: list[dict[str, Any]]) -> None:
        for sp in spans:
            self.db.execute(
                """INSERT OR REPLACE INTO spans
                   (span_id, run_id, source_id, url, chunk_index, char_start, char_end, text)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)"""
                if not self.db.is_postgres
                else """INSERT INTO spans
                   (span_id, run_id, source_id, url, chunk_index, char_start, char_end, text)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT (span_id) DO UPDATE SET text = EXCLUDED.text, run_id = EXCLUDED.run_id""",
                (
                    sp["span_id"],
                    run_id,
                    source_id,
                    sp["url"],
                    int(sp["chunk_index"]),
                    int(sp["char_start"]),
                    int(sp["char_end"]),
                    sp["text"],
                ),
            )

    def save_claims(self, run_id: str, claims: list[dict[str, Any]]) -> None:
        self.db.execute("DELETE FROM claims WHERE run_id = ?", (run_id,))
        for c in claims:
            self.db.execute(
                """INSERT INTO claims (id, run_id, sub_query_id, span_id, claim_text, topic_key)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    str(uuid.uuid4()),
                    run_id,
                    c.get("sub_query_id"),
                    c["span_id"],
                    c["text"],
                    c.get("topic_key"),
                ),
            )

    def save_contradictions(self, run_id: str, conflicts: list[dict[str, Any]]) -> None:
        self.db.execute("DELETE FROM contradictions WHERE run_id = ?", (run_id,))
        for c in conflicts:
            self.db.execute(
                """INSERT INTO contradictions
                   (id, run_id, span_a_id, span_b_id, issue, resolution_rule, resolution_summary)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    str(uuid.uuid4()),
                    run_id,
                    c["a"],
                    c["b"],
                    c["issue"],
                    c["resolution_rule"],
                    c["resolution_summary"],
                ),
            )

    def save_adversarial_reviews(self, run_id: str, reviews: list[dict[str, Any]]) -> None:
        self.db.execute("DELETE FROM adversarial_reviews WHERE run_id = ?", (run_id,))
        for r in reviews:
            self.db.execute(
                """INSERT INTO adversarial_reviews
                   (id, run_id, finding_index, finding_text, counter_query, counter_span_id, verdict, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    str(uuid.uuid4()),
                    run_id,
                    int(r["finding_index"]),
                    r["finding_text"],
                    r["counter_query"],
                    r.get("counter_span_id"),
                    r["verdict"],
                    r["notes"],
                ),
            )

    def save_brief(
        self,
        run_id: str,
        markdown_content: str,
        verified: bool,
        citation_total: int,
        citation_failures: int,
        verification_report: list[dict[str, Any]],
    ) -> None:
        self.db.execute("DELETE FROM briefs WHERE run_id = ?", (run_id,))
        self.db.execute(
            """INSERT INTO briefs
               (id, run_id, markdown_content, verified, citation_total, citation_failures, verification_report_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(uuid.uuid4()),
                run_id,
                markdown_content,
                int(verified),
                citation_total,
                citation_failures,
                json.dumps(verification_report),
                utc_now(),
            ),
        )

    def add_trace(
        self,
        run_id: str,
        step_index: int,
        stage: str,
        action: str,
        input_summary: dict[str, Any],
        output_summary: dict[str, Any],
        latency_ms: int = 0,
        cost_usd: float = 0.0,
    ) -> None:
        self.db.execute(
            """INSERT INTO traces
               (id, run_id, step_index, stage, action, input_summary_json, output_summary_json, latency_ms, cost_usd, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(uuid.uuid4()),
                run_id,
                step_index,
                stage,
                action,
                json.dumps(input_summary),
                json.dumps(output_summary),
                int(latency_ms),
                float(cost_usd),
                utc_now(),
            ),
        )

    def get_span(self, span_id: str) -> dict[str, Any] | None:
        return self.db.fetchone(
            """SELECT sp.*, src.title, src.published_date, src.authority_score,
                      src.recency_score, src.composite_score, src.root_domain
               FROM spans sp
               JOIN sources src ON src.id = sp.source_id
               WHERE sp.span_id = ?""",
            (span_id,),
        )

    def get_full_run(self, run_id: str) -> dict[str, Any] | None:
        run = self.get_run(run_id)
        if not run:
            return None
        brief = self.db.fetchone("SELECT * FROM briefs WHERE run_id = ?", (run_id,))
        if brief:
            brief["verification_report"] = json.loads(brief.pop("verification_report_json", "[]"))
            brief["verified"] = bool(brief["verified"])
        traces = self.db.fetchall(
            "SELECT * FROM traces WHERE run_id = ? ORDER BY step_index ASC", (run_id,)
        )
        for t in traces:
            t["input_summary"] = json.loads(t.pop("input_summary_json", "{}"))
            t["output_summary"] = json.loads(t.pop("output_summary_json", "{}"))
        sources = self.db.fetchall(
            "SELECT * FROM sources WHERE run_id = ? ORDER BY composite_score DESC", (run_id,)
        )
        for s in sources:
            s["robots_allowed"] = bool(s["robots_allowed"])
            s["is_dropped"] = bool(s["is_dropped"])
        sub_queries = self.db.fetchall(
            "SELECT * FROM sub_queries WHERE run_id = ? ORDER BY phase ASC, created_at ASC",
            (run_id,),
        )
        for sq in sub_queries:
            sq["is_covered"] = bool(sq["is_covered"])
        spans = self.db.fetchall(
            "SELECT * FROM spans WHERE run_id = ? ORDER BY span_id ASC", (run_id,)
        )
        contradictions = self.db.fetchall(
            "SELECT * FROM contradictions WHERE run_id = ?", (run_id,)
        )
        reviews = self.db.fetchall(
            "SELECT * FROM adversarial_reviews WHERE run_id = ? ORDER BY finding_index ASC",
            (run_id,),
        )
        return {
            "run": run,
            "sub_queries": sub_queries,
            "sources": sources,
            "spans": spans,
            "contradictions": contradictions,
            "adversarial_reviews": reviews,
            "brief": brief,
            "traces": traces,
        }


repo = ResearchRepository()
