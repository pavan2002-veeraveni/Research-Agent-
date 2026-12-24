import React, { useState } from "react";
import { CheckCircle2, XCircle, Bug, RefreshCw } from "lucide-react";
import { api } from "../api/client";
import { BriefRecord } from "../types";

export const VerificationBar: React.FC<{
  runId: string;
  brief: BriefRecord;
  onRefreshed: () => void;
}> = ({ runId, brief, onRefreshed }) => {
  const [busy, setBusy] = useState(false);
  const [brokenDemo, setBrokenDemo] = useState<string | null>(null);

  const handleVerify = async () => {
    setBusy(true);
    try {
      await api.verifyBrief(runId);
      setBrokenDemo(null);
      onRefreshed();
    } finally {
      setBusy(false);
    }
  };

  const handleBrokenDemo = async () => {
    setBusy(true);
    try {
      const res = await api.verifyBrokenDemo(runId);
      setBrokenDemo(
        `Verifier caught injected citation ${res.injected_citation}: exit_code=${res.exit_code}, failures=${res.failure_count} (${res.failures[0]?.reason || "missing span"})`
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-3 mb-4">
      <div className={`rounded-xl border p-4 flex flex-wrap items-center justify-between gap-3 ${
        brief.verified
          ? "border-emerald-500/40 bg-emerald-500/10"
          : "border-rose-500/40 bg-rose-500/10"
      }`}>
        <div className="flex items-center gap-2.5">
          {brief.verified ? (
            <CheckCircle2 className="w-5 h-5 text-emerald-400" />
          ) : (
            <XCircle className="w-5 h-5 text-rose-400" />
          )}
          <div>
            <div className="text-sm font-semibold text-slate-100">
              {brief.verified ? "Citation Integrity PASSED (Exit 0)" : "Citation Integrity FAILED (Exit 1)"}
            </div>
            <div className="text-xs text-slate-300">
              {brief.citation_total} span citations verified &middot; {brief.citation_failures} failures
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            disabled={busy}
            onClick={handleVerify}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium text-slate-100 transition"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Re-Verify
          </button>
          <button
            disabled={busy}
            onClick={handleBrokenDemo}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 border border-rose-500/30 text-xs font-medium text-rose-200 transition"
          >
            <Bug className="w-3.5 h-3.5" /> Test Broken Citation
          </button>
        </div>
      </div>

      {brokenDemo && (
        <div className="rounded-lg border border-rose-500/40 bg-rose-950/60 px-4 py-2.5 text-xs font-mono text-rose-200">
          {brokenDemo}
        </div>
      )}
    </div>
  );
};
