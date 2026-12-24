import React from "react";
import { ShieldAlert, CheckCircle, XCircle } from "lucide-react";
import { SourceRecord } from "../types";

export const SourceTriageTable: React.FC<{ sources: SourceRecord[] }> = ({ sources }) => {
  const denied = sources.filter((s) => !s.robots_allowed);

  return (
    <div className="space-y-5">
      {denied.length > 0 && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4">
          <div className="flex items-center gap-2 text-amber-300 font-semibold text-sm mb-2">
            <ShieldAlert className="w-4 h-4" /> robots.txt Refusal Log ({denied.length})
          </div>
          <ul className="space-y-1 text-xs text-amber-200/90 font-mono">
            {denied.map((d) => (
              <li key={d.id}>DENIED by robots.txt — {d.url}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="overflow-x-auto rounded-xl border border-slate-800">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-900 text-slate-400 uppercase tracking-wider border-b border-slate-800">
            <tr>
              <th className="py-3 px-4">Domain / Title</th>
              <th className="py-3 px-3">Published</th>
              <th className="py-3 px-3 text-right">Authority</th>
              <th className="py-3 px-3 text-right">Recency</th>
              <th className="py-3 px-3 text-right">Composite</th>
              <th className="py-3 px-4">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/80 bg-slate-950/60">
            {sources.map((s) => (
              <tr key={s.id} className={s.is_dropped ? "opacity-60" : ""}>
                <td className="py-3 px-4">
                  <div className="font-medium text-slate-100">{s.title || s.root_domain}</div>
                  <div className="text-slate-400 font-mono text-[11px] truncate max-w-md">{s.url}</div>
                </td>
                <td className="py-3 px-3 text-slate-300">{s.published_date || "Undated"}</td>
                <td className="py-3 px-3 text-right font-mono">{s.authority_score.toFixed(2)}</td>
                <td className="py-3 px-3 text-right font-mono">{s.recency_score.toFixed(2)}</td>
                <td className="py-3 px-3 text-right font-mono font-semibold text-indigo-300">{s.composite_score.toFixed(3)}</td>
                <td className="py-3 px-4">
                  {!s.robots_allowed ? (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-amber-500/20 text-amber-300">
                      <ShieldAlert className="w-3 h-3" /> robots.txt
                    </span>
                  ) : s.is_dropped ? (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-rose-500/20 text-rose-300" title={s.drop_reason || ""}>
                      <XCircle className="w-3 h-3" /> Dropped
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300">
                      <CheckCircle className="w-3 h-3" /> Retained
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
