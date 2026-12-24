import re
from typing import Any

from app.agent.runtime import runtime


def select_five_findings(
    claims: list[dict[str, Any]],
    source_scores: dict[str, dict[str, Any]],
    contradictions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Selects 5 distinct, high-authority, span-grounded findings from independent sources."""
    ranked = sorted(
        claims,
        key=lambda c: (
            -source_scores.get(c["url"], {}).get("composite_score", 0.0),
            c["span_id"],
        ),
    )
    selected: list[dict[str, Any]] = []
    seen_domains: set[str] = set()

    # Ensure at least one side of a detected contradiction is represented among findings
    for conf in contradictions[:1]:
        for c in ranked:
            if c["span_id"] == conf["a"]:
                selected.append(c)
                seen_domains.add(source_scores.get(c["url"], {}).get("root_domain", c["url"]))
                break

    for c in ranked:
        if len(selected) >= 5:
            break
        dom = source_scores.get(c["url"], {}).get("root_domain", c["url"])
        if dom in seen_domains:
            continue
        selected.append(c)
        seen_domains.add(dom)

    # Backfill if fewer than 5 unique domains exist
    for c in ranked:
        if len(selected) >= 5:
            break
        if c not in selected:
            selected.append(c)
    return selected[:5]


def generate_brief(
    question: str,
    findings: list[dict[str, Any]],
    contradictions: list[dict[str, Any]],
    sources: list[dict[str, Any]],
    resolution_rule: str,
    adversarial_reviews: list[dict[str, Any]] | None = None,
) -> str:
    """Task 4a: Generate structured brief.md where every factual claim carries a verifiable [sha1#idx] citation."""
    res = runtime.chat_json(
        system_prompt=(
            "Write a concise, zero-padding research brief in Markdown with exact sections: "
            "'## Executive Summary', '## Key Findings' (5 numbered findings), "
            "'## Contradictions & Resolution', and '## Source Table'. "
            "CRITICAL: Every factual claim MUST carry a verbatim span citation [sha1#idx] "
            "from the provided findings/contradictions. Never invent citations or facts. "
            'Return JSON: {"markdown": "..."}'
        ),
        user_prompt=str({
            "question": question,
            "findings": findings,
            "contradictions": contradictions,
            "resolution_rule": resolution_rule,
        }),
        temperature=0.1,
        stage="synthesizer.generate_brief",
    )
    if res and isinstance(res.get("markdown"), str) and "[ " not in res["markdown"] and re.search(r"\[[0-9a-f]{10}#\d+\]", res["markdown"]):
        return res["markdown"]

    # Deterministic, 100% span-grounded brief synthesis
    lines: list[str] = [
        f"# Research Brief: {question}",
        "",
        "## Executive Summary",
        "",
    ]
    if findings:
        f0 = findings[0]
        f1 = findings[1] if len(findings) > 1 else findings[0]
        lines.append(
            f"{f0['text']} [{f0['span_id']}] Additionally, {f1['text'][0].lower() + f1['text'][1:]} [{f1['span_id']}]"
        )
    else:
        lines.append("No qualifying sources met the triage threshold for this query.")

    lines.extend(["", "## Key Findings", ""])
    for idx, f in enumerate(findings, start=1):
        lines.append(f"{idx}. {f['text']} [{f['span_id']}]")

    lines.extend([
        "",
        "## Contradictions & Resolution",
        "",
        f"**Resolution Rule (`{resolution_rule}`):** When independent sources disagree on a measurable fact, "
        f"this agent surfaces both claims with their span citations rather than averaging them.",
        "",
    ])
    if contradictions:
        for c in contradictions:
            lines.append(f"- **Conflict:** {c['issue']}")
            if c.get("claim_a_text"):
                lines.append(f"  - Source A: {c['claim_a_text']} [{c['a']}]")
            if c.get("claim_b_text"):
                lines.append(f"  - Source B: {c['claim_b_text']} [{c['b']}]")
            lines.append(f"  - {c['resolution_summary']}")
    else:
        lines.append("- No direct factual contradictions were detected among retained independent spans.")

    if adversarial_reviews:
        survived = sum(1 for r in adversarial_reviews if r["verdict"] == "survived")
        lines.extend([
            "",
            "## Adversarial Review Summary",
            "",
            f"{survived} of {len(adversarial_reviews)} findings survived counter-evidence stress-testing unchanged.",
            "",
        ])
        for r in adversarial_reviews:
            extra = f" (counter-span `{r['counter_span_id']}`)" if r.get("counter_span_id") else ""
            lines.append(f"- **Finding {r['finding_index']} ({r['verdict']}):** {r['notes']}{extra}")

    lines.extend([
        "",
        "## Source Table",
        "",
        "| Domain | URL | Published | Authority | Recency | Composite | Status |",
        "| :--- | :--- | :--- | ---: | ---: | ---: | :--- |",
    ])
    for s in sources:
        if not s.get("robots_allowed", True):
            status = "Denied (robots.txt)"
        elif s.get("is_dropped", False):
            status = "Dropped (low score)"
        else:
            status = "Retained"
        lines.append(
            f"| {s['root_domain']} | {s['url']} | {s.get('published_date') or 'Unknown'} "
            f"| {s['authority_score']:.2f} | {s['recency_score']:.2f} | {s['composite_score']:.3f} | {status} |"
        )
    lines.append("")
    return "\n".join(lines)
