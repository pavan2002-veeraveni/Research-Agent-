import React from "react";
import { BriefRecord } from "../types";
import { VerificationBar } from "./VerificationBar";

const CITE_REGEX = /(\[[0-9a-f]{10}#\d+\])/g;

export const BriefViewer: React.FC<{
  runId: string;
  brief: BriefRecord | null;
  onSelectSpan: (spanId: string) => void;
  onRefreshed: () => void;
}> = ({ runId, brief, onSelectSpan, onRefreshed }) => {
  if (!brief) {
    return <div className="text-sm text-slate-400">Brief is not generated yet.</div>;
  }

  const renderLineWithCitations = (text: string) => {
    const parts = text.split(CITE_REGEX);
    return parts.map((part, idx) => {
      const m = part.match(/^\[([0-9a-f]{10}#\d+)\]$/);
      if (m) {
        const spanId = m[1];
        return (
          <button
            key={idx}
            onClick={() => onSelectSpan(spanId)}
            className="mx-0.5 inline-flex items-center px-1.5 py-0.5 rounded bg-indigo-500/25 hover:bg-indigo-500/40 text-indigo-200 font-mono text-[11px] transition"
            title={`Inspect fetched span ${spanId}`}
          >
            [{spanId}]
          </button>
        );
      }
      return <span key={idx}>{part}</span>;
    });
  };

  return (
    <div>
      <VerificationBar runId={runId} brief={brief} onRefreshed={onRefreshed} />
      <article className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 space-y-3 text-sm leading-relaxed text-slate-200">
        {brief.markdown_content.split("\n").map((line, i) => {
          if (line.startsWith("# ")) {
            return <h1 key={i} className="text-xl font-bold text-white pb-2 border-b border-slate-800">{line.slice(2)}</h1>;
          }
          if (line.startsWith("## ")) {
            return <h2 key={i} className="text-base font-semibold text-indigo-300 pt-3">{line.slice(3)}</h2>;
          }
          if (line.startsWith("|")) {
            return <div key={i} className="font-mono text-[11px] text-slate-400 overflow-x-auto whitespace-pre">{line}</div>;
          }
          if (!line.trim()) return <div key={i} className="h-1" />;
          return <p key={i}>{renderLineWithCitations(line)}</p>;
        })}
      </article>
    </div>
  );
};
