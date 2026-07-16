"use client";

import { useEffect, useState } from "react";

interface GaugeProps {
  probability: number; // 0 to 1
  riskTier: string;
}

export default function Gauge({ probability, riskTier }: GaugeProps) {
  const [offset, setOffset] = useState(314.16);
  const percent = Math.round(probability * 100);
  
  const radius = 50;
  const strokeWidth = 10;
  const circumference = 2 * Math.PI * radius; // 314.159...

  useEffect(() => {
    // Animate fill
    const progressOffset = circumference - (probability * circumference);
    const timer = setTimeout(() => {
      setOffset(progressOffset);
    }, 100);
    return () => clearTimeout(timer);
  }, [probability, circumference]);

  // Determine indicator color based on risk tier
  let colorClass = "stroke-[var(--genuine-color)]";
  if (riskTier === "High Risk" || riskTier === "Confirmed Flag") {
    colorClass = "stroke-[var(--suspicious-color)]";
  } else if (riskTier === "Monitor") {
    colorClass = "stroke-[var(--monitor-color)]";
  }

  return (
    <div className="relative flex flex-col items-center justify-center w-40 h-40">
      <svg className="w-full h-full gauge-svg" viewBox="0 0 120 120">
        {/* Track circle */}
        <circle
          className="gauge-circle-bg"
          cx="60"
          cy="60"
          r={radius}
          strokeWidth={strokeWidth}
        />
        {/* Value circle */}
        <circle
          className={`gauge-circle-val ${colorClass}`}
          cx="60"
          cy="60"
          r={radius}
          strokeWidth={strokeWidth}
          strokeDasharray={circumference}
          strokeDashoffset={offset}
        />
      </svg>
      {/* Centered text */}
      <div className="absolute flex flex-col items-center justify-center">
        <span className="text-3xl font-bold tracking-tight">{percent}%</span>
        <span className="text-[10px] uppercase font-semibold text-[var(--secondary-foreground)] tracking-wider">
          Fake Score
        </span>
      </div>
    </div>
  );
}
