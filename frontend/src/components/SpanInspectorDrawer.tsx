import React, { useEffect, useState } from "react";
import { X, ExternalLink } from "lucide-react";
import { api } from "../api/client";
import { SpanRecord } from "../types";

export const SpanInspectorDrawer: React.FC<{
  spanId: string | null;
  onClose: () => void;
}> = ({ spanId, onClose }) => {
  const [span, setSpan] = useState<SpanRecord | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!spanId) return;
    setSpan(null);
    setError(null);
    api.getSpan(spanId).then(setSpan).catch((e) => setError(String(e)));
  }, [spanId]);

  if (!spanId) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-sm">
      <div className="w-full max-w-lg bg-slate-900 border-l border-slate-800 h-full p-6 flex flex-col gap-4 overflow-y-auto">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div>
            <div className="text-xs uppercase tracking-wider text-slate-400">Fetched Evidence Span</div>
            <div className="font-mono text-sm font-semibold text-indigo-300">[{spanId}]</div>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-slate-800 text-slate-400">
            <X className="w-5 h-5" />
          </button>
        </div>

        {error && <div className="text-xs text-rose-400">{error}</div>}
        {!span && !error && <div className="text-xs text-slate-400">Loading span...</div>}

        {span && (
          <div className="space-y-4">
            <div className="space-y-1">
              <div className="text-sm font-semibold text-white">{span.title || span.root_domain}</div>
              <a
                href={span.url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-xs text-indigo-400 hover:underline break-all"
              >
                {span.url} <ExternalLink className="w-3 h-3 shrink-0" />
              </a>
            </div>

            <div className="grid grid-cols-3 gap-2 text-center">
              <div className="rounded-lg bg-slate-950 p-2.5 border border-slate-800">
                <div className="text-[10px] text-slate-400 uppercase">Authority</div>
                <div className="text-sm font-mono font-semibold">{span.authority_score?.toFixed(2) ?? "-"}</div>
              </div>
              <div className="rounded-lg bg-slate-950 p-2.5 border border-slate-800">
                <div className="text-[10px] text-slate-400 uppercase">Recency</div>
                <div className="text-sm font-mono font-semibold">{span.recency_score?.toFixed(2) ?? "-"}</div>
              </div>
              <div className="rounded-lg bg-slate-950 p-2.5 border border-slate-800">
                <div className="text-[10px] text-slate-400 uppercase">Composite</div>
                <div className="text-sm font-mono font-semibold text-indigo-300">{span.composite_score?.toFixed(3) ?? "-"}</div>
              </div>
            </div>

            <div>
              <div className="text-xs text-slate-400 mb-1.5">
                Verbatim Span Text (chars {span.char_start}–{span.char_end})
              </div>
              <blockquote className="rounded-xl bg-slate-950 border border-slate-800 p-4 text-sm leading-relaxed text-slate-200">
                {span.text}
              </blockquote>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
