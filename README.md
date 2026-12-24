# Research Agent — Full-Stack Application (Topic 10 Assessment)

A decoupled full-stack **Research Agent** (React + TypeScript frontend, FastAPI + Python backend, PostgreSQL 16 / SQLite database) implementing query decomposition with independent-origin coverage tracking, `robots.txt`-aware rate-limited fetching, authority/recency/independence source triage, explicit contradiction surfacing, adversarial counter-evidence review, and automated span-level citation verification.

## Architecture

- **Frontend (`/frontend`)**: React 18, TypeScript, Vite, Tailwind CSS. Communicates with the backend via REST + Server-Sent Events (SSE). Includes clickable `[sha1#idx]` span citations that open a verbatim evidence drawer, a live Verification Bar, and a one-click "Test Broken Citation" demo.
- **Backend (`/backend`)**: FastAPI + Python 3.11+ housing both the REST/SSE API (`app/api/routes.py`) and the core agent pipeline (`app/agent/{runtime,planner,fetcher,triage,synthesizer,reviewer,verify_citations,orchestrator}.py`).
- **Database (`/database`)**: Normalized 9-table relational schema (`database/migrations/001_init.sql`) supporting **PostgreSQL 16** in Docker Compose and **SQLite** locally for zero-config CLI/dev execution.
- **Offline Corpus (`/corpus`)**: 58 curated HTML/JSON documents across 3 domains (grid batteries, urban congestion pricing, enterprise AI coding assistants), including dated/low-quality sources, `robots.txt` disallowed entries, and deliberate cross-domain factual contradictions.

## Quick Start

### Option 1: Docker Compose (Recommended — Separate Frontend, Backend, PostgreSQL)

```bash
cp .env.example .env
# Optional: add OPENAI_API_KEY and SEARCH_API_KEY for live web/LLM mode
# Leave blank to run immediately in deterministic 58-document offline corpus mode
docker compose up --build
```

- **Frontend UI**: http://localhost:5173
- **Backend API & Swagger Docs**: http://localhost:8000/docs
- **PostgreSQL 16**: `localhost:5432` (`research` / `research_pass` / `research_agent`)

### Option 2: Run Locally Without Docker (SQLite + FastAPI + Vite)

```bash
# 1. Start Backend (from repo root)
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
cp .env.example .env
PYTHONPATH=backend uvicorn app.main:app --reload --port 8000

# 2. Start Frontend (in a second terminal)
cd frontend
npm install
npm run dev
```

### Option 3: Run Standalone Assessment CLI Tasks (Tasks 1–4)

```bash
# Task 1: Query Planner + Coverage Tracking (3 questions, before/after gap re-query)
python3 planner.py

# Task 2: Robots-Aware, Rate-Limited Fetcher + Span Store (15+ spans, robots.txt refusal log)
python3 fetcher.py

# Task 3: Source Triage + Contradiction Detection
python3 triage.py

# Task 4a: Verify passing brief (expected exit code 0)
python3 verify_citations.py brief.md outputs/spans.json

# Task 4b: Verify deliberately broken brief (expected exit code 1)
python3 verify_citations.py outputs/broken_brief_test.md outputs/spans.json

# Run Automated Test Suite
python3 -m unittest discover -s backend/tests -v
```

## Measured Performance & Cost (Full Research Runs)

| Run | Research Question | Spans | Citations Verified | Failures | Contradictions | Wall Time | Est. LLM Cost (USD) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Utility-scale LFP vs. sodium-ion batteries | 11 | 11 | 0 | 2 | 360 ms | \$0.002369 |
| 2 | Urban congestion pricing policies | 9 | 9 | 0 | 1 | 303 ms | \$0.002124 |
| 3 | AI coding assistants in enterprise engineering | 8 | 9 | 0 | 1 | 265 ms | \$0.001968 |

## Contradiction Resolution Rule

This system supports three configurable rules (`report_both`, `authority_wins`, `recency_wins`) and defaults to **`report_both`**: when independent sources disagree on a measurable fact (for example, MIT lab cycling tests reporting 4,200 cycles vs. Stanford field telemetry reporting 2,100 cycles, or NREL hydrometallurgical deficit vs. EPA direct-recycling margin), both claims are surfaced side-by-side with their exact `[sha1#idx]` span citations and methodological context rather than silently averaged.

## Engineering Reflection (~300 Words)

Building a citation-verified research agent exposed how easily subtle architectural shortcuts can break grounding guarantees. The most instructive failure mode occurred during our first end-to-end integration test: even when every factual finding came verbatim from fetched spans, placing two citation tags back-to-back on a single summary line—or referencing a span ID inside a meta-commentary sentence explaining the conflict resolution rule—caused the independent verifier to reject those citations as unsupported. Fixing this forced a cleaner separation between factual claims (which always carry a single trailing `[sha1#idx]` tied directly to that span's text) and methodological metadata (which references span IDs in backticks without pretending to cite a factual assertion).

Separating the writer prompt in `synthesizer.py` from the entailment auditor in `verify_citations.py` proved essential. When the same model context writes a claim and judges its own citation, it routinely rationalizes extrapolations. Enforcing a zero-temperature, source-only audit against persisted 800-character spans catches both hallucinated IDs (`[deadbeef00#9]`) and subtle numeric drift immediately, failing the build with exit code 1.

Tracking source independence by root domain rather than raw URL also prevented false coverage confidence: two pages under the same government or university host no longer satisfy the two-source coverage threshold, triggering the single gap re-query pass to broaden origin diversity. Similarly, persisting spans, triage scores, `robots.txt` refusals, and step-by-step traces in a normalized relational schema turned an ephemeral CLI script into an inspectable full-stack system. In the React UI, making every `[sha1#idx]` badge open the exact fetched span drawer shifts human review from trusting a fluent summary to auditing primary evidence in one click.

## GitHub Actions CI/CD Pipeline

The repository includes production-ready GitHub Actions workflows under `.github/workflows/`:

- **CI (`.github/workflows/ci.yml`)** — Runs on every push (`main`, `develop`) and pull request:
  1. `secret-and-hygiene-scan`: Fails if `.env` or hardcoded API keys/tokens are committed.
  2. `backend-tests-and-postgres`: Spins up a live `postgres:16-alpine` service, applies `database/migrations/001_init.sql`, runs `pytest -v backend/tests/`, and executes a full end-to-end PostgreSQL persistence smoke test.
  3. `citation-integrity-gate`: Runs Tasks 1–3 (`planner.py`, `fetcher.py`, `triage.py`), verifies `brief.md` exits `0`, asserts `broken_brief_test.md` exits `1`, and uploads `outputs/` and `traces/` as build artifacts.
  4. `frontend-typecheck-and-build`: Runs `npx tsc --noEmit` and `npm run build` on Node 20.
  5. `docker-build-check`: Validates `docker-compose.yml` and builds both backend and frontend Docker images.
- **CD (`.github/workflows/cd.yml`)** — Runs on push to `main`, semver tags (`v*.*.*`), or manual `workflow_dispatch`:
  1. Re-runs the unit test and citation integrity release gate.
  2. Builds and pushes multi-arch (`linux/amd64`, `linux/arm64`) images for `research-agent-backend` and `research-agent-frontend` to GitHub Container Registry (`ghcr.io`) using `GITHUB_TOKEN`.
  3. Triggers an optional `staging`/`production` deployment webhook when `DEPLOY_WEBHOOK_URL` and `DEPLOY_TOKEN` secrets are configured.
- **Dependabot (`.github/dependabot.yml`)**: Weekly automated dependency updates for pip, npm, Docker, and GitHub Actions.
