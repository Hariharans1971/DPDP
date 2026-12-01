"use client";

import { AlertTriangle, Sparkles } from "lucide-react";
import { TokenUsageSummary } from "@/types";

interface AiDisclaimerBannerProps {
  disclaimer: string;
  modelName?: string;
  tokenUsage?: TokenUsageSummary;
  latencyMs?: number;
}

export function AiDisclaimerBanner({
  disclaimer,
  modelName,
  tokenUsage,
  latencyMs,
}: AiDisclaimerBannerProps) {
  return (
    <div className="space-y-2 pt-2 border-t border-indigo-200/70 dark:border-indigo-900">
      <div className="flex items-start gap-2 rounded-md border border-amber-300 bg-amber-50/80 dark:bg-amber-950/30 dark:border-amber-800 px-3 py-2 text-[11px] text-amber-950 dark:text-amber-200">
        <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5 text-amber-600" />
        <span>
          <strong>Advisory Notice:</strong> {disclaimer}
        </span>
      </div>
      {(modelName || tokenUsage) && (
        <div className="flex flex-wrap items-center gap-3 text-[10px] text-muted-foreground">
          <span className="inline-flex items-center gap-1">
            <Sparkles className="h-3 w-3 text-indigo-500" />
            Model: {modelName}
          </span>
          {tokenUsage && (
            <span>Tokens: {tokenUsage.total_tokens}</span>
          )}
          {typeof latencyMs === "number" && <span>Latency: {latencyMs} ms</span>}
        </div>
      )}
    </div>
  );
}
