#!/usr/bin/env python3
"""CLI entrypoint for Task 2: Fetch, Clean, Chunk with robots.txt and rate limits."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app.agent.fetcher import ROBOTS_LOG, STORE, fetch, save_store
from app.agent.search import load_corpus_index

if __name__ == "__main__":
    docs = load_corpus_index()
    # Fetch 16 documents including robots.txt disallowed entries
    selected = [d for d in docs if d["topic"] == "batteries"][:16]
    logs = []
    for doc in selected:
        res = fetch(doc["url"], min_gap=0.05, mode="corpus", respect_rate_limit=True)
        logs.append({"url": doc["url"], "status": res["status"], "message": res["message"]})
        print(res["message"])
    save_store(Path("outputs/spans.json"))
    Path("outputs/robots_refusal.log").write_text(json.dumps(ROBOTS_LOG, indent=2), encoding="utf-8")
    print(f"Total spans stored: {len(STORE)} | robots.txt refusals logged: {len(ROBOTS_LOG)}")
