import { FullRunDetail, ResearchRun, ResolutionRule, RunMode, SpanRecord } from "../types";

const BASE = import.meta.env.VITE_API_BASE_URL || "";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init
  });
  if (!res.ok) {
    throw new Error(`API ${res.status}: ${await res.text()}`);
  }
  return res.json();
}

export const api = {
  listRuns: () => req<{ runs: ResearchRun[] }>("/api/runs"),
  getRun: (runId: string) => req<FullRunDetail>(`/api/runs/${runId}`),
  createRun: (payload: {
    question: string;
    sub_query_count: number;
    resolution_rule: ResolutionRule;
    enable_adversarial: boolean;
    mode: RunMode;
  }) =>
    req<{ run_id: string; status: string; run: ResearchRun }>("/api/runs", {
      method: "POST",
      body: JSON.stringify(payload)
    }),
  getSpan: (spanId: string) =>
    req<SpanRecord>(`/api/spans/${encodeURIComponent(spanId)}`),
  verifyBrief: (runId: string) =>
    req<{ total_citations: number; failure_count: number; passed: boolean }>(`/api/runs/${runId}/verify`, {
      method: "POST"
    }),
  verifyBrokenDemo: (runId: string) =>
    req<{ exit_code: number; injected_citation: string; failure_count: number; failures: Array<{ span_id: string; reason: string }> }>(
      `/api/runs/${runId}/verify-broken-demo`,
      { method: "POST" }
    ),
  subscribeEvents: (runId: string, onEvent: (ev: { event: string; data: unknown }) => void) => {
    const es = new EventSource(`${BASE}/api/runs/${runId}/events`);
    es.onmessage = (e) => {
      try {
        onEvent(JSON.parse(e.data));
      } catch {
        // ignore keepalive
      }
    };
    return () => es.close();
  }
};
