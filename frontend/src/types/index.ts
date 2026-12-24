export type ResolutionRule = "report_both" | "authority_wins" | "recency_wins";
export type RunMode = "corpus" | "web";

export interface ResearchRun {
  id: string;
  question: string;
  status: string;
  mode: RunMode;
  resolution_rule: ResolutionRule;
  enable_adversarial: number | boolean;
  total_input_tokens: number;
  total_output_tokens: number;
  total_cost_usd: number;
  wall_time_ms: number;
  error_message?: string | null;
  created_at: string;
  completed_at?: string | null;
  verified?: number | boolean | null;
  citation_total?: number | null;
  citation_failures?: number | null;
}

export interface SubQuery {
  id: string;
  run_id: string;
  query_text: string;
  phase: "initial" | "gap_requery";
  independent_source_count: number;
  is_covered: boolean;
}

export interface SourceRecord {
  id: string;
  url: string;
  host: string;
  root_domain: string;
  tld: string;
  title: string;
  published_date: string | null;
  robots_allowed: boolean;
  fetch_status: string;
  authority_score: number;
  recency_score: number;
  independence_group: string;
  composite_score: number;
  is_dropped: boolean;
  drop_reason: string | null;
}

export interface SpanRecord {
  span_id: string;
  source_id: string;
  url: string;
  chunk_index: number;
  char_start: number;
  char_end: number;
  text: string;
  title?: string;
  published_date?: string | null;
  authority_score?: number;
  recency_score?: number;
  composite_score?: number;
  root_domain?: string;
}

export interface Contradiction {
  id: string;
  span_a_id: string;
  span_b_id: string;
  issue: string;
  resolution_rule: string;
  resolution_summary: string;
}

export interface AdversarialReview {
  id: string;
  finding_index: number;
  finding_text: string;
  counter_query: string;
  counter_span_id: string | null;
  verdict: "survived" | "weakened" | "refuted";
  notes: string;
}

export interface VerificationItem {
  line: number;
  span_id: string;
  passed: boolean;
  reason: string;
  claim: string;
}

export interface BriefRecord {
  id: string;
  run_id: string;
  markdown_content: string;
  verified: boolean;
  citation_total: number;
  citation_failures: number;
  verification_report: VerificationItem[];
  created_at: string;
}

export interface TraceRecord {
  id: string;
  step_index: number;
  stage: string;
  action: string;
  input_summary: Record<string, unknown>;
  output_summary: Record<string, unknown>;
  latency_ms: number;
  cost_usd: number;
  created_at: string;
}

export interface FullRunDetail {
  run: ResearchRun;
  sub_queries: SubQuery[];
  sources: SourceRecord[];
  spans: SpanRecord[];
  contradictions: Contradiction[];
  adversarial_reviews: AdversarialReview[];
  brief: BriefRecord | null;
  traces: TraceRecord[];
}
