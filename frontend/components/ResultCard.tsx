"use client";

import { AnalysisResponse } from "@/lib/types";
import Gauge from "./Gauge";

interface ResultCardProps {
  result: AnalysisResponse;
}

export default function ResultCard({ result }: ResultCardProps) {
  const {
    verdict,
    fake_probability,
    confidence,
    risk_tier,
    summary,
    is_demo,
    source,
    analyzed_at
  } = result;

  // Set color styles for the risk badge
  let badgeStyle = "bg-[var(--genuine-bg)] text-[var(--genuine-color)]";
  if (risk_tier === "High Risk" || risk_tier === "Confirmed Flag") {
    badgeStyle = "bg-[var(--suspicious-bg)] text-[var(--suspicious-color)]";
  } else if (risk_tier === "Monitor") {
    badgeStyle = "bg-[var(--monitor-bg)] text-[var(--monitor-color)]";
  } else if (risk_tier === "Insufficient Data") {
    badgeStyle = "bg-gray-100 dark:bg-gray-800 text-gray-500 dark:text-gray-400";
  }

  const confidencePct = Math.round(confidence * 100);

  return (
    <div className="apple-card p-6 md:p-8 flex flex-col md:flex-row items-center gap-6 md:gap-10 w-full animate-fade-in">
      {/* Radial gauge */}
      <div className="flex-shrink-0">
        <Gauge probability={fake_probability} riskTier={risk_tier} />
      </div>

      {/* Analysis text details */}
      <div className="flex-grow space-y-4 text-center md:text-left w-full">
        <div className="flex flex-wrap items-center justify-center md:justify-start gap-2">
          <span className={`px-3.5 py-1 text-xs font-semibold rounded-full tracking-wide ${badgeStyle}`}>
            {risk_tier}
          </span>
          {is_demo && (
            <span className="px-3.5 py-1 text-[11px] font-semibold bg-blue-50 dark:bg-blue-950/40 text-blue-500 rounded-full border border-blue-100 dark:border-blue-900/30">
              Demo Mode
            </span>
          )}
          <span className="text-xs text-[var(--secondary-foreground)]">
            via {source} ({result.platform === "instagram" ? "Instagram" : "X"})
          </span>
        </div>

        <h2 className="text-2xl font-bold tracking-tight">
          {verdict === "bot" && "Detected Automation Patterns"}
          {verdict === "human" && "Authentic Human Operator"}
          {verdict === "unknown" && "Unable to Score Profile"}
        </h2>

        <p className="text-base leading-relaxed text-[var(--secondary-foreground)] max-w-xl">
          {summary}
        </p>

        <div className="border-t border-dashed border-[var(--card-border)] pt-4 flex flex-wrap gap-x-6 gap-y-2 text-xs text-[var(--secondary-foreground)] justify-center md:justify-start">
          <div>
            Decision Confidence: <span className="font-semibold text-[var(--foreground)]">{confidencePct}%</span>
          </div>
          <div>
            Analyzed: <span className="font-semibold text-[var(--foreground)]">{new Date(analyzed_at).toLocaleTimeString()}</span>
          </div>
        </div>
      </div>
    </div>
  );
}
