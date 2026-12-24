import hashlib
import json
import time
import urllib.parse as up
import urllib.robotparser as rp
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup

from app.agent.search import load_corpus_doc_by_url
from app.config import settings

try:
    import trafilatura  # type: ignore
except ImportError:
    trafilatura = None

UA = settings.user_agent
_last: dict[str, float] = {}
_robots_cache: dict[str, bool] = {}
STORE: dict[str, dict[str, Any]] = {}
ROBOTS_LOG: list[dict[str, Any]] = []


def _extract_text_and_date(html: str) -> tuple[str, str | None]:
    if trafilatura is not None:
        extracted = trafilatura.bare_extraction(html)
        if extracted:
            text = extracted.get("text") if isinstance(extracted, dict) else getattr(extracted, "text", "")
            date = extracted.get("date") if isinstance(extracted, dict) else getattr(extracted, "date", None)
            if text:
                return text.strip(), date
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
        tag.decompose()
    text = " ".join(soup.get_text(separator=" ").split())
    return text, None


def _allowed(url: str, corpus_doc: dict[str, Any] | None = None) -> bool:
    """Checks robots.txt with per-host caching (or corpus robots_allowed flag in offline mode)."""
    if corpus_doc is not None:
        return bool(corpus_doc.get("robots_allowed", True))

    parts = up.urlparse(url)
    origin_key = f"{parts.scheme}://{parts.netloc}"
    if origin_key in _robots_cache:
        return _robots_cache[origin_key]

    r = rp.RobotFileParser()
    r.set_url(f"{origin_key}/robots.txt")
    try:
        resp = requests.get(f"{origin_key}/robots.txt", timeout=5, headers={"User-Agent": UA})
        if resp.status_code == 200:
            r.parse(resp.text.splitlines())
            allowed = r.can_fetch(UA, url)
        else:
            allowed = True
    except Exception:
        allowed = True
    _robots_cache[origin_key] = allowed
    return allowed


def chunk_text(url: str, text: str, chunk_size: int = 800) -> list[dict[str, Any]]:
    sid = hashlib.sha1(url.encode("utf-8")).hexdigest()[:10]
    spans: list[dict[str, Any]] = []
    if not text:
        return spans
    for idx, start in enumerate(range(0, len(text), chunk_size)):
        end = min(len(text), start + chunk_size)
        span_id = f"{sid}#{idx}"
        span_obj = {
            "span_id": span_id,
            "url": url,
            "chunk_index": idx,
            "char_start": start,
            "char_end": end,
            "text": text[start:end].strip(),
        }
        STORE[span_id] = span_obj
        spans.append(span_obj)
    return spans


def fetch(
    url: str,
    min_gap: float | None = None,
    mode: str = "corpus",
    respect_rate_limit: bool = True,
) -> dict[str, Any]:
    """Task 2: Fetch with timeout, User-Agent, per-host rate limit, robots.txt check, and span storage."""
    gap_limit = settings.fetch_min_gap if min_gap is None else min_gap
    parts = up.urlparse(url)
    host = parts.netloc.lower()
    corpus_doc = load_corpus_doc_by_url(url) if mode == "corpus" else None

    if not _allowed(url, corpus_doc=corpus_doc):
        entry = {
            "url": url,
            "host": host,
            "status": "denied by robots.txt",
            "robots_allowed": False,
            "timestamp": time.time(),
        }
        ROBOTS_LOG.append(entry)
        return {
            "status": "denied by robots.txt",
            "robots_allowed": False,
            "url": url,
            "host": host,
            "title": corpus_doc.get("title", "") if corpus_doc else "",
            "published": corpus_doc.get("published") if corpus_doc else None,
            "spans": [],
            "message": f"denied by robots.txt: {url}",
        }

    # Per-host rate limit
    if respect_rate_limit and gap_limit > 0:
        elapsed = time.time() - _last.get(host, 0.0)
        if elapsed < gap_limit:
            time.sleep(gap_limit - elapsed)
    _last[host] = time.time()

    if corpus_doc is not None:
        html = corpus_doc["html"]
        title = corpus_doc.get("title", "")
        published = corpus_doc.get("published")
    else:
        resp = requests.get(
            url,
            timeout=settings.fetch_timeout,
            headers={"User-Agent": UA},
        )
        resp.raise_for_status()
        html = resp.text
        soup = BeautifulSoup(html, "html.parser")
        title = soup.title.string.strip() if soup.title and soup.title.string else host
        published = None

    text, extracted_date = _extract_text_and_date(html)
    published = published or extracted_date
    spans = chunk_text(url, text, chunk_size=800)
    sid = hashlib.sha1(url.encode("utf-8")).hexdigest()[:10]
    return {
        "status": "ok",
        "robots_allowed": True,
        "url": url,
        "host": host,
        "source_hash": sid,
        "title": title,
        "published": published,
        "char_count": len(text),
        "spans": spans,
        "message": f"stored {sid} ({len(text)} chars, {len(spans)} spans)",
    }


def save_store(path: Path | None = None) -> Path:
    out = path or (settings.outputs_dir / "spans.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(STORE, indent=2), encoding="utf-8")
    return out


def load_store(path: Path | None = None) -> dict[str, dict[str, Any]]:
    src = path or (settings.outputs_dir / "spans.json")
    if src.exists():
        data = json.loads(src.read_text(encoding="utf-8"))
        STORE.update(data)
    return STORE
