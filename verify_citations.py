#!/usr/bin/env python3
"""CLI entrypoint for Task 4: Automated Citation Verifier (exit 0 pass, exit 1 fail)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from app.agent.verify_citations import main

if __name__ == "__main__":
    brief_path = sys.argv[1] if len(sys.argv) > 1 else "outputs/brief.md"
    store_path = sys.argv[2] if len(sys.argv) > 2 else "outputs/spans.json"
    sys.exit(main(brief_path, store_path))
