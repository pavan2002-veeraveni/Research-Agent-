import React from "react";
import { CheckCircle2, AlertCircle, RefreshCw } from "lucide-react";
import { SubQuery } from "../types";

export const PlannerCoveragePanel: React.FC<{ subQueries: SubQuery[] }> = ({ subQueries }) => {
  const initial = subQueries.filter((q) => q.phase === "initial");
  const requeries = subQueries.filter((q) => q.phase === "gap_requery");

  return (
    <div className="space-y-6">
      <div>
        <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-400 mb-3">
          Decomposed Sub-Queries ({initial.length}) — Coverage Target: &ge; 2 Independent Origins
        </h3>
        <div className="grid gap-3">
          {initial.map((sq, idx) => (
            <div key={sq.id} className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 flex items-center justify-between gap-4">
              <div className="space-y-1">
                <div className="text-xs text-slate-400">Sub-Query #{idx + 1}</div>
                <div className="text-sm font-medium text-slate-100">{sq.query_text}</div>
              </div>
              <div className="flex items-center gap-3 shrink-0">
                <div className="w-28 h-2 bg-slate-800 rounded-full overflow-hidden">
                  <div
                    className={`h-full ${sq.is_covered ? "bg-emerald-500" : "bg-amber-500"}`}
                    style={{ width: `${Math.min(100, (sq.independent_source_count / 2) * 100)}%` }}
                  />
                </div>
                <span className={`inline-flex items-center gap-1 text-xs font-medium px-2.5 py-1 rounded-full ${
                  sq.is_covered ? "bg-emerald-500/15 text-emerald-300" : "bg-amber-500/15 text-amber-300"
                }`}>
                  {sq.is_covered ? <CheckCircle2 className="w-3.5 h-3.5" /> : <AlertCircle className="w-3.5 h-3.5" />}
                  {sq.independent_source_count} origins
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {requeries.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold uppercase tracking-wider text-indigo-400 mb-3 flex items-center gap-2">
            <RefreshCw className="w-4 h-4" /> Gap Re-Query Pass ({requeries.length})
          </h3>
          <div className="grid gap-2">
            {requeries.map((rq) => (
              <div key={rq.id} className="rounded-lg border border-indigo-500/30 bg-indigo-950/30 px-4 py-2.5 text-xs text-indigo-200 flex justify-between">
                <span>{rq.query_text}</span>
                <span className="font-mono text-indigo-300">{rq.independent_source_count} origins after pass</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
