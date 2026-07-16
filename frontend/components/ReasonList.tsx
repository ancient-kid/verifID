"use client";

import { ReasonResponse } from "@/lib/types";

interface ReasonListProps {
  reasons: ReasonResponse[];
}

export default function ReasonList({ reasons }: ReasonListProps) {
  const suspicious = reasons.filter((r) => r.direction === "suspicious");
  const genuine = reasons.filter((r) => r.direction === "genuine");

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 w-full animate-fade-in [animation-delay:150ms]">
      {/* Suspicious signals */}
      <div className="apple-card p-6 md:p-8 space-y-6">
        <div className="flex items-center gap-2.5 pb-3 border-b border-[var(--card-border)]">
          <div className="w-2 h-2 rounded-full bg-[var(--suspicious-color)]" />
          <h3 className="text-lg font-semibold">Suspicious Signals ({suspicious.length})</h3>
        </div>

        {suspicious.length === 0 ? (
          <p className="text-sm text-[var(--secondary-foreground)] py-2">
            No significant suspicious behaviors detected.
          </p>
        ) : (
          <div className="space-y-4">
            {suspicious.map((r, i) => (
              <div key={i} className="flex gap-4 p-4 rounded-xl bg-[var(--background)] border border-[var(--card-border)]">
                {/* Warning icon */}
                <div className="flex-shrink-0 mt-0.5 w-6 h-6 rounded-full flex items-center justify-center bg-red-500/10 text-red-500 text-xs font-bold">
                  !
                </div>
                <div className="flex-grow space-y-1.5">
                  <div className="flex justify-between items-start gap-4">
                    <h4 className="font-semibold text-sm leading-tight text-[var(--foreground)]">{r.title}</h4>
                    <span className="text-[10px] font-semibold tracking-wider uppercase text-[var(--suspicious-color)] bg-[var(--suspicious-bg)] px-2 py-0.5 rounded">
                      Sev {Math.round(r.severity * 100)}%
                    </span>
                  </div>
                  <p className="text-xs text-[var(--secondary-foreground)] leading-relaxed">
                    {r.detail}
                  </p>
                  {r.feature && (
                    <div className="text-[10px] text-gray-400 dark:text-gray-500 font-mono mt-1">
                      Feature: {r.feature} ({r.value !== undefined && r.value !== null ? r.value.toFixed(3) : "N/A"})
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Genuine signals */}
      <div className="apple-card p-6 md:p-8 space-y-6">
        <div className="flex items-center gap-2.5 pb-3 border-b border-[var(--card-border)]">
          <div className="w-2 h-2 rounded-full bg-[var(--genuine-color)]" />
          <h3 className="text-lg font-semibold">Genuine Signals ({genuine.length})</h3>
        </div>

        {genuine.length === 0 ? (
          <p className="text-sm text-[var(--secondary-foreground)] py-2">
            No strong genuine validation signals captured.
          </p>
        ) : (
          <div className="space-y-4">
            {genuine.map((r, i) => (
              <div key={i} className="flex gap-4 p-4 rounded-xl bg-[var(--background)] border border-[var(--card-border)]">
                {/* Checkmark icon */}
                <div className="flex-shrink-0 mt-0.5 w-6 h-6 rounded-full flex items-center justify-center bg-green-500/10 text-green-500 text-xs font-bold">
                  ✓
                </div>
                <div className="flex-grow space-y-1.5">
                  <div className="flex justify-between items-start gap-4">
                    <h4 className="font-semibold text-sm leading-tight text-[var(--foreground)]">{r.title}</h4>
                    <span className="text-[10px] font-semibold tracking-wider uppercase text-[var(--genuine-color)] bg-[var(--genuine-bg)] px-2 py-0.5 rounded">
                      Weight {Math.round(r.severity * 100)}%
                    </span>
                  </div>
                  <p className="text-xs text-[var(--secondary-foreground)] leading-relaxed">
                    {r.detail}
                  </p>
                  {r.feature && (
                    <div className="text-[10px] text-gray-400 dark:text-gray-500 font-mono mt-1">
                      Feature: {r.feature} ({r.value !== undefined && r.value !== null ? r.value.toFixed(3) : "N/A"})
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
