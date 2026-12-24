import React, { useEffect, useState } from "react";
import { Play, FileText, Layers, Scale, ShieldCheck, Terminal, Clock, DollarSign } from "lucide-react";
import { api } from "./api/client";
import { FullRunDetail, ResearchRun, ResolutionRule, RunMode } from "./types";
import { PlannerCoveragePanel } from "./components/PlannerCoveragePanel";
import { SourceTriageTable } from "./components/SourceTriageTable";
import { ContradictionsBoard } from "./components/ContradictionsBoard";
import { AdversarialReviewPanel } from "./components/AdversarialReviewPanel";
import { BriefViewer } from "./components/BriefViewer";
import { SpanInspectorDrawer } from "./components/SpanInspectorDrawer";
import { TraceViewer } from "./components/TraceViewer";

const SAMPLE_QUESTIONS = [
  "What are the lifecycle emissions, grid-integration impacts, and recycling economics of utility-scale lithium-ion vs. sodium-ion batteries?",
  "How effective are congestion pricing policies in reducing urban traffic emissions and funding public transit across major cities?",
  "What are the measurable productivity, code-quality, and security trade-offs of AI coding assistants in enterprise software engineering?"
];

type TabKey = "brief" | "planner" | "sources" | "contradictions" | "adversarial" | "traces";

export default function App() {
  const [runs, setRuns] = useState<ResearchRun[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [detail, setDetail] = useState<FullRunDetail | null>(null);
  const [activeTab, setActiveTab] = useState<TabKey>("brief");
  const [inspectSpanId, setInspectSpanId] = useState<string | null>(null);

  const [question, setQuestion] = useState(SAMPLE_QUESTIONS[0]);
  const [resolutionRule, setResolutionRule] = useState<ResolutionRule>("report_both");
  const [mode, setMode] = useState<RunMode>("corpus");
  const [enableAdversarial, setEnableAdversarial] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const refreshRuns = async () => {
    const res = await api.listRuns();
    setRuns(res.runs);
    if (!selectedRunId && res.runs.length > 0) {
      setSelectedRunId(res.runs[0].id);
    }
  };

  const refreshDetail = async (id: string) => {
    const res = await api.getRun(id);
    setDetail(res);
  };

  useEffect(() => {
    refreshRuns();
  }, []);

  useEffect(() => {
    if (!selectedRunId) return;
    refreshDetail(selectedRunId);
    const unsub = api.subscribeEvents(selectedRunId, (ev) => {
      refreshDetail(selectedRunId);
      if (ev.event === "completed" || ev.event === "failed") {
        refreshRuns();
      }
    });
    return unsub;
  }, [selectedRunId]);

  const handleLaunch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;
    setSubmitting(true);
    try {
      const res = await api.createRun({
        question: question.trim(),
        sub_query_count: 5,
        resolution_rule: resolutionRule,
        enable_adversarial: enableAdversarial,
        mode
      });
      await refreshRuns();
      setSelectedRunId(res.run_id);
      setActiveTab("brief");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-slate-950 text-slate-100">
      {/* Sidebar */}
      <aside className="w-full lg:w-96 border-b lg:border-b-0 lg:border-r border-slate-800 bg-slate-900/50 p-5 flex flex-col gap-6">
        <div>
          <h1 className="text-lg font-bold tracking-tight text-white">Research Agent</h1>
          <p className="text-xs text-slate-400">Topic 10 · Span-Verified Retrieval &amp; Contradiction Triage</p>
        </div>

        <form onSubmit={handleLaunch} className="space-y-3">
          <label className="block text-xs font-medium text-slate-300">Research Question</label>
          <textarea
            rows={3}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            className="w-full rounded-xl bg-slate-950 border border-slate-800 p-3 text-xs text-slate-100 focus:outline-none focus:border-indigo-500"
          />
          <div className="flex flex-wrap gap-1.5">
            {SAMPLE_QUESTIONS.map((q, idx) => (
              <button
                type="button"
                key={idx}
                onClick={() => setQuestion(q)}
                className="text-[10px] px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300"
              >
                Sample #{idx + 1}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Resolution Rule</label>
              <select
                value={resolutionRule}
                onChange={(e) => setResolutionRule(e.target.value as ResolutionRule)}
                className="w-full rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs"
              >
                <option value="report_both">Report Both</option>
                <option value="authority_wins">Authority Wins</option>
                <option value="recency_wins">Recency Wins</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Retrieval Mode</label>
              <select
                value={mode}
                onChange={(e) => setMode(e.target.value as RunMode)}
                className="w-full rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1.5 text-xs"
              >
                <option value="corpus">Offline Corpus (58 docs)</option>
                <option value="web">Live Web Search</option>
              </select>
            </div>
          </div>

          <label className="flex items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={enableAdversarial}
              onChange={(e) => setEnableAdversarial(e.target.checked)}
              className="rounded border-slate-700"
            />
            Enable Adversarial Reviewer (Stretch Task)
          </label>

          <button
            disabled={submitting}
            type="submit"
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 py-2.5 text-xs font-semibold text-white transition"
          >
            <Play className="w-3.5 h-3.5" /> {submitting ? "Starting Run..." : "Run Research Agent"}
          </button>
        </form>

        <div className="flex-1 overflow-y-auto space-y-2">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">Run History ({runs.length})</div>
          {runs.map((r) => (
            <button
              key={r.id}
              onClick={() => setSelectedRunId(r.id)}
              className={`w-full text-left rounded-xl p-3 border transition ${
                selectedRunId === r.id
                  ? "border-indigo-500 bg-indigo-500/10"
                  : "border-slate-800 bg-slate-900/50 hover:border-slate-700"
              }`}
            >
              <div className="text-xs font-medium text-slate-100 line-clamp-2">{r.question}</div>
              <div className="mt-1.5 flex items-center justify-between text-[10px] text-slate-400 font-mono">
                <span>{r.status}</span>
                <span>{r.wall_time_ms}ms</span>
              </div>
            </button>
          ))}
        </div>
      </aside>

      {/* Main Workspace */}
      <main className="flex-1 p-6 overflow-y-auto">
        {!detail ? (
          <div className="h-full flex items-center justify-center text-sm text-slate-400">
            Launch a research run from the sidebar to inspect coverage, triage, contradictions, and verified citations.
          </div>
        ) : (
          <div className="max-w-5xl mx-auto space-y-6">
            <header className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-800 pb-4">
              <div className="space-y-1">
                <div className="text-xs font-mono uppercase text-indigo-400">Status: {detail.run.status}</div>
                <h2 className="text-lg font-bold text-white">{detail.run.question}</h2>
              </div>
              <div className="flex items-center gap-3 text-xs font-mono">
                <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-900 border border-slate-800 text-slate-300">
                  <Clock className="w-3.5 h-3.5 text-indigo-400" /> {detail.run.wall_time_ms} ms
                </span>
                <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-900 border border-slate-800 text-slate-300">
                  <DollarSign className="w-3.5 h-3.5 text-emerald-400" /> ${detail.run.total_cost_usd.toFixed(5)}
                </span>
              </div>
            </header>

            <nav className="flex flex-wrap gap-2">
              {([
                ["brief", "Verified Brief", FileText],
                ["planner", "Query Planner", Layers],
                ["sources", `Sources (${detail.sources.length})`, ShieldCheck],
                ["contradictions", `Contradictions (${detail.contradictions.length})`, Scale],
                ["adversarial", `Adversarial (${detail.adversarial_reviews.length})`, ShieldCheck],
                ["traces", `Traces (${detail.traces.length})`, Terminal]
              ] as const).map(([key, label, Icon]) => (
                <button
                  key={key}
                  onClick={() => setActiveTab(key)}
                  className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-medium transition ${
                    activeTab === key
                      ? "bg-indigo-600 text-white"
                      : "bg-slate-900 border border-slate-800 text-slate-300 hover:bg-slate-800"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" /> {label}
                </button>
              ))}
            </nav>

            <div>
              {activeTab === "brief" && (
                <BriefViewer
                  runId={detail.run.id}
                  brief={detail.brief}
                  onSelectSpan={setInspectSpanId}
                  onRefreshed={() => refreshDetail(detail.run.id)}
                />
              )}
              {activeTab === "planner" && <PlannerCoveragePanel subQueries={detail.sub_queries} />}
              {activeTab === "sources" && <SourceTriageTable sources={detail.sources} />}
              {activeTab === "contradictions" && (
                <ContradictionsBoard contradictions={detail.contradictions} onSelectSpan={setInspectSpanId} />
              )}
              {activeTab === "adversarial" && (
                <AdversarialReviewPanel reviews={detail.adversarial_reviews} onSelectSpan={setInspectSpanId} />
              )}
              {activeTab === "traces" && <TraceViewer traces={detail.traces} />}
            </div>
          </div>
        )}
      </main>

      <SpanInspectorDrawer spanId={inspectSpanId} onClose={() => setInspectSpanId(null)} />
    </div>
  );
}
