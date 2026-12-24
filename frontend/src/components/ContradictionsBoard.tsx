import React from "react";
import { Scale } from "lucide-react";
import { Contradiction } from "../types";

export const ContradictionsBoard: React.FC<{
  contradictions: Contradiction[];
  onSelectSpan: (spanId: string) => void;
}> = ({ contradictions, onSelectSpan }) => {
  if (contradictions.length === 0) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-6 text-sm text-slate-400">
        No direct factual contradictions were detected across retained independent sources.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {contradictions.map((c) => (
        <div key={c.id} className="rounded-xl border border-amber-500/30 bg-slate-900/70 p-5 space-y-3">
          <div className="flex items-start justify-between gap-4">
            <div className="flex items-center gap-2 text-amber-300 font-semibold text-sm">
              <Scale className="w-4 h-4 shrink-0" />
              <span>{c.issue}</span>
            </div>
            <span className="text-[11px] font-mono uppercase px-2 py-0.5 rounded bg-slate-800 text-slate-300 shrink-0">
              {c.resolution_rule}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <button
              onClick={() => onSelectSpan(c.span_a_id)}
              className="px-2.5 py-1 rounded-md bg-indigo-500/20 hover:bg-indigo-500/30 text-indigo-300 font-mono transition"
            >
              Inspect Source A [{c.span_a_id}]
            </button>
            <span className="text-slate-500">vs.</span>
            <button
              onClick={() => onSelectSpan(c.span_b_id)}
              className="px-2.5 py-1 rounded-md bg-rose-500/20 hover:bg-rose-500/30 text-rose-300 font-mono transition"
            >
              Inspect Source B [{c.span_b_id}]
            </button>
          </div>
          <p className="text-xs text-slate-300 leading-relaxed">{c.resolution_summary}</p>
        </div>
      ))}
    </div>
  );
};
