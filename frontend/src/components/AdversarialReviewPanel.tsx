import React from "react";
import { ShieldCheck, AlertTriangle, XOctagon } from "lucide-react";
import { AdversarialReview } from "../types";

export const AdversarialReviewPanel: React.FC<{
  reviews: AdversarialReview[];
  onSelectSpan: (spanId: string) => void;
}> = ({ reviews, onSelectSpan }) => {
  const survived = reviews.filter((r) => r.verdict === "survived").length;

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4 flex items-center justify-between">
        <span className="text-sm font-medium text-slate-200">Adversarial Counter-Evidence Stress Test</span>
        <span className="text-xs font-semibold px-3 py-1 rounded-full bg-indigo-500/20 text-indigo-300">
          {survived} / {reviews.length} Findings Survived Unchanged
        </span>
      </div>
      <div className="space-y-3">
        {reviews.map((r) => (
          <div key={r.id} className="rounded-xl border border-slate-800 bg-slate-900/50 p-4 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-slate-300">Finding #{r.finding_index}</span>
              <span className={`inline-flex items-center gap-1 text-xs font-medium px-2.5 py-0.5 rounded-full ${
                r.verdict === "survived"
                  ? "bg-emerald-500/20 text-emerald-300"
                  : r.verdict === "weakened"
                  ? "bg-amber-500/20 text-amber-300"
                  : "bg-rose-500/20 text-rose-300"
              }`}>
                {r.verdict === "survived" && <ShieldCheck className="w-3.5 h-3.5" />}
                {r.verdict === "weakened" && <AlertTriangle className="w-3.5 h-3.5" />}
                {r.verdict === "refuted" && <XOctagon className="w-3.5 h-3.5" />}
                {r.verdict}
              </span>
            </div>
            <p className="text-sm text-slate-200">{r.finding_text}</p>
            <p className="text-xs text-slate-400">{r.notes}</p>
            {r.counter_span_id && (
              <button
                onClick={() => onSelectSpan(r.counter_span_id!)}
                className="text-xs font-mono text-amber-300 hover:underline"
              >
                Inspect counter-span [{r.counter_span_id}]
              </button>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};
