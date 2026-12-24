import json
import re
from pathlib import Path
from typing import Any

import httpx

from app.config import settings

STOPWORDS = {
    "what", "are", "the", "of", "and", "in", "to", "for", "how", "do", "does",
    "is", "on", "with", "vs", "between", "across", "from", "by", "a", "an", "or",
}


def _tokens(text: str) -> set[str]:
    return {
        w for w in re.findall(r"[a-z0-9]{2,}", text.lower())
        if w not in STOPWORDS
    }


def load_corpus_index(corpus_dir: Path | None = None) -> list[dict[str, Any]]:
    cdir = corpus_dir or settings.corpus_dir
    idx_path = cdir / "index.json"
    if not idx_path.exists():
        return []
    return json.loads(idx_path.read_text(encoding="utf-8"))


def load_corpus_doc_by_url(url: str, corpus_dir: Path | None = None) -> dict[str, Any] | None:
    cdir = corpus_dir or settings.corpus_dir
    for entry in load_corpus_index(cdir):
        if entry["url"] == url:
            doc_path = cdir / f"{entry['id']}.json"
            if doc_path.exists():
                return json.loads(doc_path.read_text(encoding="utf-8"))
    return None


def search_corpus(query: str, top_k: int = 5, corpus_dir: Path | None = None) -> list[dict[str, Any]]:
    """Deterministic lexical + tag search over the 50+ document local corpus."""
    cdir = corpus_dir or settings.corpus_dir
    q_toks = _tokens(query)
    scored: list[tuple[float, dict[str, Any]]] = []
    for entry in load_corpus_index(cdir):
        doc_path = cdir / f"{entry['id']}.json"
        if not doc_path.exists():
            continue
        doc = json.loads(doc_path.read_text(encoding="utf-8"))
        haystack = " ".join([
            doc.get("title", ""),
            doc.get("topic", ""),
            " ".join(doc.get("tags", [])),
            re.sub(r"<[^>]+>", " ", doc.get("html", "")),
        ])
        d_toks = _tokens(haystack)
        overlap = len(q_toks & d_toks)
        tag_boost = sum(2.0 for t in doc.get("tags", []) if t.replace("-", " ") in query.lower() or t in q_toks)
        score = overlap + tag_boost
        if score > 0:
            scored.append((score, doc))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    return [doc for _, doc in scored[:top_k]]


def search_web(query: str, top_k: int = 5) -> list[dict[str, Any]]:
    """Searches Tavily if configured; otherwise falls back cleanly to local corpus."""
    if settings.search_provider == "tavily" and settings.search_api_key:
        resp = httpx.post(
            "https://api.tavily.com/search",
            json={"api_key": settings.search_api_key, "query": query, "max_results": top_k},
            timeout=15.0,
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
        return [
            {
                "url": r["url"],
                "title": r.get("title", ""),
                "published": r.get("published_date"),
                "robots_allowed": True,
            }
            for r in results
        ]
    return search_corpus(query, top_k=top_k)
