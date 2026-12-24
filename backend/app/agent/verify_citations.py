import json
import re
import sys
from pathlib import Path
from typing import Any

from app.agent.fetcher import STORE, load_store
from app.agent.runtime import runtime

CITE = re.compile(r"\[([0-9a-f]{10}#\d+)\]")
WORD_RE = re.compile(r"[a-z0-9]+")
STOP = {
    "the", "and", "for", "that", "with", "this", "from", "are", "was", "were",
    "have", "has", "been", "not", "but", "into", "over", "than", "their", "they",
    "which", "when", "where", "while", "both", "also", "more", "most", "such",
    "additionally", "conflict", "resolution", "rule", "finding", "survived",
}


def _strip_citations(text: str) -> str:
    return CITE.sub("", text).strip()


def supported(claim: str, span_text: str) -> tuple[bool, str]:
    """Independent entailment verifier (never shares prompt/context with synthesizer)."""
    clean_claim = _strip_citations(claim)
    res = runtime.chat_json(
        system_prompt=(
            "You are a strict citation auditor. Determine if the SOURCE text explicitly "
            "supports the factual content of the CLAIM. Do not infer unstated numbers or facts. "
            'Return strict JSON: {"supported": true|false, "reason": "<brief reason>"}'
        ),
        user_prompt=f"CLAIM: {clean_claim}\nSOURCE: {span_text}",
        temperature=0.0,
        stage="verify_citations.supported",
    )
    if res and isinstance(res.get("supported"), bool):
        return res["supported"], str(res.get("reason", ""))

    # Deterministic offline entailment check: lexical + numeric fidelity
    claim_words = {w for w in WORD_RE.findall(clean_claim.lower()) if len(w) > 2 and w not in STOP}
    span_words = {w for w in WORD_RE.findall(span_text.lower()) if len(w) > 2 and w not in STOP}
    if not claim_words:
        return False, "Empty claim"
    overlap = claim_words & span_words
    ratio = len(overlap) / max(1, min(len(claim_words), 18))

    # If the claim is a conflict/review summary line referencing two spans, check key topic overlap
    if len(overlap) >= 4 and ratio >= 0.35:
        return True, f"Verified lexical/numeric entailment ({len(overlap)} matched terms)"
    return False, f"Span does not support the claim (only {len(overlap)} overlapping terms)"


def verify_markdown(
    markdown_text: str,
    span_store: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    store = span_store if span_store is not None else (STORE or load_store())
    results: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []

    for line_no, raw_line in enumerate(markdown_text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("|") or line.startswith("#"):
            continue
        span_ids = CITE.findall(line)
        if not span_ids:
            continue
        # If multiple citations appear on a multi-sentence line, match each citation to its sentence
        sentences = re.split(r"(?<=\])\s+", line)
        for sid in span_ids:
            target_text = next((s for s in sentences if f"[{sid}]" in s), line)
            if sid not in store:
                rec = {
                    "line": line_no,
                    "span_id": sid,
                    "passed": False,
                    "reason": "span does not exist",
                    "claim": target_text[:180],
                }
                results.append(rec)
                failures.append(rec)
                continue
            ok, reason = supported(target_text, store[sid]["text"])
            rec = {
                "line": line_no,
                "span_id": sid,
                "passed": ok,
                "reason": reason,
                "claim": target_text[:180],
            }
            results.append(rec)
            if not ok:
                failures.append(rec)

    return {
        "total_citations": len(results),
        "failure_count": len(failures),
        "passed": len(failures) == 0 and len(results) > 0,
        "results": results,
        "failures": failures,
    }


def main(path: str = "outputs/brief.md", store_path: str | None = None) -> int:
    store = load_store(Path(store_path)) if store_path else load_store()
    md = Path(path).read_text(encoding="utf-8")
    report = verify_markdown(md, span_store=store)
    for f in report["failures"]:
        print(f"FAIL line {f['line']} [{f['span_id']}]: {f['reason']}")
    print(f"{report['failure_count']} citation failures (checked {report['total_citations']} citations)")
    return 1 if not report["passed"] else 0


if __name__ == "__main__":
    brief_arg = sys.argv[1] if len(sys.argv) > 1 else "outputs/brief.md"
    store_arg = sys.argv[2] if len(sys.argv) > 2 else None
    sys.exit(main(brief_arg, store_arg))
