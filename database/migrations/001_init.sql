-- Topic 10 Research Agent Relational Schema (PostgreSQL 16 & SQLite compatible)

CREATE TABLE IF NOT EXISTS research_runs (
    id TEXT PRIMARY KEY,
    question TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    mode TEXT NOT NULL DEFAULT 'corpus',
    resolution_rule TEXT NOT NULL DEFAULT 'report_both',
    enable_adversarial INTEGER NOT NULL DEFAULT 1,
    total_input_tokens INTEGER NOT NULL DEFAULT 0,
    total_output_tokens INTEGER NOT NULL DEFAULT 0,
    total_cost_usd REAL NOT NULL DEFAULT 0.0,
    wall_time_ms INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    created_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS sub_queries (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES research_runs(id) ON DELETE CASCADE,
    query_text TEXT NOT NULL,
    phase TEXT NOT NULL DEFAULT 'initial',
    independent_source_count INTEGER NOT NULL DEFAULT 0,
    is_covered INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sources (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES research_runs(id) ON DELETE CASCADE,
    url TEXT NOT NULL,
    host TEXT NOT NULL,
    root_domain TEXT NOT NULL,
    tld TEXT NOT NULL,
    title TEXT,
    published_date TEXT,
    robots_allowed INTEGER NOT NULL DEFAULT 1,
    fetch_status TEXT NOT NULL DEFAULT 'ok',
    authority_score REAL NOT NULL DEFAULT 0.0,
    recency_score REAL NOT NULL DEFAULT 0.0,
    independence_group TEXT NOT NULL,
    composite_score REAL NOT NULL DEFAULT 0.0,
    is_dropped INTEGER NOT NULL DEFAULT 0,
    drop_reason TEXT,
    fetched_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS spans (
    span_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES research_runs(id) ON DELETE CASCADE,
    source_id TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    url TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    char_start INTEGER NOT NULL,
    char_end INTEGER NOT NULL,
    text TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS claims (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES research_runs(id) ON DELETE CASCADE,
    sub_query_id TEXT REFERENCES sub_queries(id) ON DELETE SET NULL,
    span_id TEXT NOT NULL REFERENCES spans(span_id) ON DELETE CASCADE,
    claim_text TEXT NOT NULL,
    topic_key TEXT
);

CREATE TABLE IF NOT EXISTS contradictions (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES research_runs(id) ON DELETE CASCADE,
    span_a_id TEXT NOT NULL REFERENCES spans(span_id) ON DELETE CASCADE,
    span_b_id TEXT NOT NULL REFERENCES spans(span_id) ON DELETE CASCADE,
    issue TEXT NOT NULL,
    resolution_rule TEXT NOT NULL,
    resolution_summary TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS adversarial_reviews (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES research_runs(id) ON DELETE CASCADE,
    finding_index INTEGER NOT NULL,
    finding_text TEXT NOT NULL,
    counter_query TEXT NOT NULL,
    counter_span_id TEXT REFERENCES spans(span_id) ON DELETE SET NULL,
    verdict TEXT NOT NULL,
    notes TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS briefs (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL UNIQUE REFERENCES research_runs(id) ON DELETE CASCADE,
    markdown_content TEXT NOT NULL,
    verified INTEGER NOT NULL DEFAULT 0,
    citation_total INTEGER NOT NULL DEFAULT 0,
    citation_failures INTEGER NOT NULL DEFAULT 0,
    verification_report_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS traces (
    id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES research_runs(id) ON DELETE CASCADE,
    step_index INTEGER NOT NULL,
    stage TEXT NOT NULL,
    action TEXT NOT NULL,
    input_summary_json TEXT NOT NULL,
    output_summary_json TEXT NOT NULL,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    cost_usd REAL NOT NULL DEFAULT 0.0,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sub_queries_run ON sub_queries(run_id);
CREATE INDEX IF NOT EXISTS idx_sources_run ON sources(run_id);
CREATE INDEX IF NOT EXISTS idx_spans_run ON spans(run_id);
CREATE INDEX IF NOT EXISTS idx_claims_run ON claims(run_id);
CREATE INDEX IF NOT EXISTS idx_contradictions_run ON contradictions(run_id);
CREATE INDEX IF NOT EXISTS idx_traces_run ON traces(run_id);
