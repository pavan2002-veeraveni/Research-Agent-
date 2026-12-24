import json
import urllib.parse as up
from typing import Any

from app.agent.runtime import runtime


def _extract_root_domain(url_or_id: str) -> str:
    if "://" in url_or_id:
        host = up.urlparse(url_or_id).netloc.lower()
        parts = host.split(".")
        if len(parts) >= 2:
            return ".".join(parts[-2:])
        return host
    return url_or_id


def _offline_sub_queries(question: str, n: int = 5) -> list[str]:
    q_low = question.lower()
    if "sodium" in q_low or "lithium" in q_low or "battery" in q_low or "batteries" in q_low:
        base = [
            "lifecycle cradle-to-gate carbon emissions utility-scale LFP vs sodium-ion batteries",
            "cycle life degradation and thermal performance utility sodium-ion vs LFP batteries",
            "grid-integration impacts round-trip efficiency and substation footprint LFP vs sodium-ion",
            "hydrometallurgical and direct recycling economics recovery rates stationary LFP sodium-ion",
            "installed capital costs supply chain critical minerals sodium-ion vs LFP grid storage",
            "interconnection queue bottlenecks and safety thermal runaway LFP sodium-ion BESS",
        ]
    elif "congestion" in q_low or "traffic" in q_low or "transit" in q_low:
        base = [
            "congestion pricing traffic volume and tailpipe emissions reductions London Stockholm Singapore NYC",
            "public transit revenue funding bus speed and municipal bond leverage from congestion tolls",
            "distributional equity and small business retail freight impacts of urban cordon pricing",
            "emissions spillover on peripheral ring roads and air quality asthma health co-benefits",
            "dynamic satellite road pricing ERP performance and public approval trends over time",
        ]
    elif "ai coding" in q_low or "coding assistant" in q_low or "software engineering" in q_low:
        base = [
            "enterprise developer productivity pull request velocity randomized studies AI coding assistants",
            "code quality churn duplication and automated DevSecOps guardrail impacts with AI coding tools",
            "security vulnerabilities CWE rates SAST gates and slopsquatting package hallucinations",
            "code review bottlenecks PR size inflation and onboarding velocity with coding agents",
            "enterprise governance licensing compliance and CISA secure AI software development guidance",
        ]
    else:
        base = [
            f"{question} quantitative empirical studies and primary data",
            f"{question} economic cost-benefit trade-offs and benchmarks",
            f"{question} operational and technical implementation constraints",
            f"{question} conflicting evidence criticisms and failure modes",
            f"{question} policy standards governance and recent 2025 2026 updates",
        ]
    return base[: max(4, min(6, n))]


def sub_queries(question: str, n: int = 5) -> list[str]:
    """Task 1: Decompose one research question into 4-6 distinct, searchable sub-questions."""
    clamped_n = max(4, min(6, n))
    res = runtime.chat_json(
        system_prompt=(
            f'Decompose the research question into {clamped_n} distinct, non-overlapping, '
            f'searchable sub-questions. Return strict JSON: {{"queries": ["..."]}}'
        ),
        user_prompt=question,
        temperature=0.2,
        stage="planner.sub_queries",
    )
    if res and isinstance(res.get("queries"), list) and len(res["queries"]) >= 4:
        return [str(q).strip() for q in res["queries"][:clamped_n]]
    return _offline_sub_queries(question, clamped_n)


class Coverage:
    """Tracks independent source coverage per sub-query (requires >= need independent origins)."""

    def __init__(self, queries: list[str], need: int = 2):
        self.state: dict[str, list[str]] = {q: [] for q in queries}
        self.origins: dict[str, set[str]] = {q: set() for q in queries}
        self.need = need

    def add(self, query: str, source_id: str, origin: str | None = None) -> bool:
        if query not in self.state:
            self.state[query] = []
            self.origins[query] = set()
        root = origin or _extract_root_domain(source_id)
        if root in self.origins[query]:
            return False
        self.origins[query].add(root)
        self.state[query].append(source_id)
        return True

    def gaps(self) -> list[str]:
        return [q for q, origins in self.origins.items() if len(origins) < self.need]

    def summary_dict(self) -> dict[str, dict[str, Any]]:
        return {
            q: {
                "independent_sources": len(self.origins[q]),
                "origins": sorted(self.origins[q]),
                "covered": len(self.origins[q]) >= self.need,
            }
            for q in self.state
        }

    def report(self) -> str:
        return json.dumps(self.summary_dict(), indent=2)


def requery_gaps(question: str, gaps: list[str]) -> dict[str, str]:
    """Generates one targeted refinement query for each uncovered sub-query."""
    if not gaps:
        return {}
    res = runtime.chat_json(
        system_prompt=(
            "For each uncovered sub-query, produce one broadened or alternative search query "
            "to find independent authoritative sources. Return strict JSON: "
            '{"refinements": {"<original_query>": "<refined_query>"}}'
        ),
        user_prompt=json.dumps({"question": question, "gaps": gaps}),
        temperature=0.2,
        stage="planner.requery_gaps",
    )
    if res and isinstance(res.get("refinements"), dict):
        return {g: str(res["refinements"].get(g, f"{g} report data")) for g in gaps}
    return {
        g: f"{g} empirical data government university report"
        for g in gaps
    }
