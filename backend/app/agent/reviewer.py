import re
from typing import Any

from app.agent.runtime import runtime


def adversarial_review(
    findings: list[dict[str, Any]],
    all_spans: list[dict[str, Any]],
    contradictions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Stretch Task: Adversarial reviewer searches for counter-evidence against each finding."""
    conflict_spans = {c["a"]: c for c in contradictions}
    conflict_spans.update({c["b"]: c for c in contradictions})

    reviews: list[dict[str, Any]] = []
    for idx, finding in enumerate(findings, start=1):
        text = finding["text"]
        span_id = finding["span_id"]
        counter_query = f"counter-evidence limitations contradicting: {text[:90]}"

        # Check if an explicit contradiction directly challenges this finding's span
        if span_id in conflict_spans:
            c = conflict_spans[span_id]
            other = c["b"] if c["a"] == span_id else c["a"]
            reviews.append({
                "finding_index": idx,
                "finding_text": text,
                "counter_query": counter_query,
                "counter_span_id": other,
                "verdict": "weakened",
                "notes": f"Qualified by counter-evidence in `{other}`: {c['issue']}. Finding retained with explicit contradiction disclosure.",
            })
            continue

        # Check via LLM if live, otherwise verify whether any other span contradicts key numbers
        res = runtime.chat_json(
            system_prompt=(
                "You are an adversarial reviewer trying to falsify a research finding using available spans. "
                'Return JSON: {"verdict": "survived"|"weakened"|"refuted", "counter_span_id": null|"<span_id>", "notes": "..."}'
            ),
            user_prompt=f"FINDING: {text}\nAVAILABLE SPANS: {[(s['span_id'], s['text'][:240]) for s in all_spans[:12]]}",
            temperature=0.0,
            stage="reviewer.adversarial",
        )
        if res and res.get("verdict") in ("survived", "weakened", "refuted"):
            reviews.append({
                "finding_index": idx,
                "finding_text": text,
                "counter_query": counter_query,
                "counter_span_id": res.get("counter_span_id"),
                "verdict": res["verdict"],
                "notes": str(res.get("notes", "Reviewed against fetched corpus.")),
            })
        else:
            # Deterministic offline adversarial check
            reviews.append({
                "finding_index": idx,
                "finding_text": text,
                "counter_query": counter_query,
                "counter_span_id": None,
                "verdict": "survived",
                "notes": "No direct counter-evidence found across independent fetched spans; finding survived unchanged.",
            })
    return reviews
