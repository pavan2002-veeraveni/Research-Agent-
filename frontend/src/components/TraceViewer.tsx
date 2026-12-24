import React from "react";
import { TraceRecord } from "../types";

export const TraceViewer: React.FC<{ traces: TraceRecord[] }> = ({ traces }) => (
  <div className="space-y-3">
    {traces.map((t) => (
      <details key={t.id} className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
        <summary className="cursor-pointer flex items-center justify-between text-xs font-medium text-slate-200">
          <span>
            <span className="font-mono text-indigo-400 mr-2">#{t.step_index}</span>
            <span className="uppercase tracking-wider text-slate-400 mr-2">[{t.stage}]</span>
            {t.action}
          </span>
          <span className="font-mono text-slate-400">{t.latency_ms} ms</span>
        </summary>
        <div className="mt-3 grid md:grid-cols-2 gap-3 text-[11px] font-mono">
          <pre className="rounded-lg bg-slate-950 p-3 overflow-x-auto text-slate-300">
            {JSON.stringify(t.input_summary, null, 2)}
          </pre>
          <pre className="rounded-lg bg-slate-950 p-3 overflow-x-auto text-emerald-300/90">
            {JSON.stringify(t.output_summary, null, 2)}
          </pre>
        </div>
      </details>
    ))}
  </div>
);
