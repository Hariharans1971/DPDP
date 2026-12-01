"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Loader2,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

import { AiDisclaimerBanner } from "@/components/ai/ai-disclaimer";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  ExplainFindingResponse,
  FindingRecord,
  FindingSeverity,
  FindingStatus,
} from "@/types";

const SEVERITY_BADGE: Record<FindingSeverity, string> = {
  CRITICAL: "bg-red-100 text-red-900 border-red-300 dark:bg-red-950 dark:text-red-300",
  HIGH: "bg-orange-100 text-orange-900 border-orange-300 dark:bg-orange-950 dark:text-orange-300",
  MEDIUM: "bg-yellow-100 text-yellow-900 border-yellow-300 dark:bg-yellow-950 dark:text-yellow-300",
  LOW: "bg-slate-100 text-slate-700 border-slate-300 dark:bg-slate-800 dark:text-slate-300",
};

const STATUS_BADGE: Record<FindingStatus, string> = {
  OPEN: "bg-red-50 text-red-700 border-red-200",
  IN_PROGRESS: "bg-blue-50 text-blue-700 border-blue-200",
  RESOLVED: "bg-emerald-100 text-emerald-800 border-emerald-300",
  ACCEPTED_RISK: "bg-slate-100 text-slate-700 border-slate-300",
};

export function FindingsClient() {
  const [findings, setFindings] = useState<FindingRecord[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [severityFilter, setSeverityFilter] = useState<string>("ALL");
  const [loading, setLoading] = useState<boolean>(true);
  const [updatingId, setUpdatingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [aiEnabled, setAiEnabled] = useState<boolean>(true);
  const [explainingId, setExplainingId] = useState<string | null>(null);
  const [aiExplanations, setAiExplanations] = useState<
    Record<string, ExplainFindingResponse>
  >({});
  const [aiErrors, setAiErrors] = useState<Record<string, string>>({});

  const loadFindings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [res, compRes] = await Promise.all([
        fetch("/api/findings", { cache: "no-store" }),
        fetch("/api/company", { cache: "no-store" }).catch(() => null),
      ]);
      const json = (await res.json()) as {
        success: boolean;
        data?: FindingRecord[];
        error?: { message?: string };
      };
      if (!res.ok || !json.success || !json.data) {
        throw new Error(json.error?.message || "Failed to load compliance findings.");
      }
      setFindings(json.data);

      if (compRes && compRes.ok) {
        try {
          const compJson = (await compRes.json()) as {
            success?: boolean;
            data?: { ai_enabled?: boolean };
          };
          if (compJson.success && typeof compJson.data?.ai_enabled === "boolean") {
            setAiEnabled(compJson.data.ai_enabled);
          }
        } catch {
          // ignore optional company metadata parse errors
        }
      }
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Unable to load compliance findings."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadFindings();
  }, [loadFindings]);

  const handleStatusChange = async (
    findingId: string,
    newStatus: FindingStatus
  ) => {
    setUpdatingId(findingId);
    setError(null);
    try {
      const res = await fetch(`/api/findings/${findingId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: newStatus }),
      });
      const json = (await res.json()) as {
        success: boolean;
        data?: FindingRecord;
        error?: { message?: string };
      };
      if (!res.ok || !json.success || !json.data) {
        throw new Error(json.error?.message || "Could not update finding status.");
      }
      setFindings((prev) =>
        prev.map((item) => (item.id === findingId ? json.data! : item))
      );
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to update finding."
      );
    } finally {
      setUpdatingId(null);
    }
  };

  const handleExplainFinding = async (findingId: string) => {
    setExplainingId(findingId);
    setAiErrors((prev) => {
      const next = { ...prev };
      delete next[findingId];
      return next;
    });
    try {
      const res = await fetch("/api/ai/explain-finding", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ finding_id: findingId }),
      });
      const json = (await res.json()) as {
        success: boolean;
        data?: ExplainFindingResponse;
        error?: { message?: string };
      };
      if (!res.ok || !json.success || !json.data) {
        throw new Error(
          json.error?.message || "Unable to generate AI explanation for this finding."
        );
      }
      setAiExplanations((prev) => ({ ...prev, [findingId]: json.data! }));
    } catch (err: unknown) {
      setAiErrors((prev) => ({
        ...prev,
        [findingId]:
          err instanceof Error ? err.message : "Failed to explain finding.",
      }));
    } finally {
      setExplainingId(null);
    }
  };

  const filtered = findings.filter((f) => {
    if (statusFilter !== "ALL" && f.status !== statusFilter) return false;
    if (severityFilter !== "ALL" && f.severity !== severityFilter) return false;
    return true;
  });

  const openCount = findings.filter(
    (f) => f.status === "OPEN" || f.status === "IN_PROGRESS"
  ).length;
  const criticalCount = findings.filter(
    (f) => f.severity === "CRITICAL" && f.status !== "RESOLVED" && f.status !== "ACCEPTED_RISK"
  ).length;

  return (
    <div className="space-y-6 max-w-5xl">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
            Compliance Findings
          </h1>
          <p className="text-sm text-muted-foreground mt-1">
            Plain-English gaps found in your customer data and clear steps to fix them.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge
            variant="outline"
            className={
              criticalCount > 0
                ? "bg-red-100 text-red-900 border-red-300 font-bold"
                : "bg-emerald-100 text-emerald-800 border-emerald-300 font-bold"
            }
          >
            {criticalCount > 0
              ? `${criticalCount} Critical Issue(s)`
              : `${openCount} Open Issue(s)`}
          </Badge>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void loadFindings()}
            disabled={loading}
            className="text-xs gap-1.5"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-2">
        {(["ALL", "OPEN", "IN_PROGRESS", "RESOLVED"] as const).map((s) => (
          <Button
            key={s}
            size="sm"
            variant={statusFilter === s ? "default" : "outline"}
            onClick={() => setStatusFilter(s)}
            className="text-xs h-8"
          >
            {s === "ALL" ? "All Statuses" : s.replace("_", " ")}
          </Button>
        ))}
        <span className="text-muted-foreground mx-1 hidden sm:inline">|</span>
        {(["ALL", "CRITICAL", "HIGH", "MEDIUM"] as const).map((sev) => (
          <Button
            key={sev}
            size="sm"
            variant={severityFilter === sev ? "secondary" : "ghost"}
            onClick={() => setSeverityFilter(sev)}
            className="text-xs h-8"
          >
            {sev === "ALL" ? "All Severities" : sev}
          </Button>
        ))}
      </div>

      {/* Error State */}
      {error && (
        <Alert variant="destructive">
          <AlertTriangle className="h-4 w-4" />
          <AlertTitle>Error</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {/* Loading State */}
      {loading ? (
        <div className="flex flex-col items-center justify-center py-16 space-y-3">
          <Loader2 className="h-8 w-8 animate-spin text-emerald-600" />
          <p className="text-sm text-muted-foreground">Loading compliance findings...</p>
        </div>
      ) : filtered.length === 0 ? (
        /* Empty State */
        <Card className="border-dashed">
          <CardHeader className="text-center py-12">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
              <ShieldCheck className="h-6 w-6" />
            </div>
            <CardTitle className="text-lg mt-4">
              {findings.length === 0
                ? "No compliance findings yet"
                : "No findings match these filters"}
            </CardTitle>
            <CardDescription className="max-w-md mx-auto text-xs mt-1">
              {findings.length === 0
                ? "Scan a customer spreadsheet, database schema, or form to detect personal data and identify compliance gaps."
                : "Try clearing a filter above to see your other compliance findings."}
            </CardDescription>
            {findings.length === 0 && (
              <div className="pt-4">
                <Link
                  href="/dashboard/data-sources/new"
                  className={buttonVariants({
                    size: "sm",
                    className: "bg-emerald-600 hover:bg-emerald-700 text-white",
                  })}
                >
                  Add Data Source
                  <ArrowRight className="h-3.5 w-3.5 ml-1.5" />
                </Link>
              </div>
            )}
          </CardHeader>
        </Card>
      ) : (
        <div className="space-y-4">
          {filtered.map((finding) => {
            const isUpdating = updatingId === finding.id;
            const isResolved =
              finding.status === "RESOLVED" || finding.status === "ACCEPTED_RISK";

            return (
              <Card key={finding.id} className="border shadow-xs">
                <CardContent className="p-5 space-y-4">
                  {/* Top Row */}
                  <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                    <div className="space-y-1.5">
                      <div className="flex items-center gap-2 flex-wrap">
                        <Badge
                          variant="outline"
                          className={`font-bold text-[11px] ${SEVERITY_BADGE[finding.severity]}`}
                        >
                          {finding.severity}
                        </Badge>
                        <Badge
                          variant="outline"
                          className={`text-[11px] ${STATUS_BADGE[finding.status]}`}
                        >
                          {finding.status.replace("_", " ")}
                        </Badge>
                        <span className="text-xs font-medium text-muted-foreground">
                          {finding.dpdp_control_category}
                        </span>
                      </div>
                      <h2 className="text-base font-bold text-foreground flex items-center gap-2">
                        {isResolved ? (
                          <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                        ) : (
                          <ShieldAlert className="h-4 w-4 text-red-600 shrink-0" />
                        )}
                        {finding.title}
                      </h2>
                      <p className="text-sm text-muted-foreground">
                        {finding.description}
                      </p>
                    </div>

                    {/* Actions */}
                    <div className="flex flex-wrap items-center gap-2 shrink-0">
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={!aiEnabled || explainingId === finding.id}
                        title={
                          aiEnabled
                            ? "Get plain-English AI guidance grounded in your inventory"
                            : "AI assistant is disabled in Workspace Settings"
                        }
                        onClick={() => void handleExplainFinding(finding.id)}
                        className="text-xs gap-1.5 border-indigo-200 text-indigo-700 hover:bg-indigo-50 dark:border-indigo-800 dark:text-indigo-300"
                      >
                        {explainingId === finding.id ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Sparkles className="h-3.5 w-3.5" />
                        )}
                        {explainingId === finding.id
                          ? "Explaining..."
                          : "Explain this finding"}
                      </Button>
                      {!isResolved ? (
                        <>
                          {finding.status !== "IN_PROGRESS" && (
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={isUpdating}
                              onClick={() =>
                                void handleStatusChange(finding.id, "IN_PROGRESS")
                              }
                              className="text-xs"
                            >
                              In Progress
                            </Button>
                          )}
                          <Button
                            size="sm"
                            disabled={isUpdating}
                            onClick={() =>
                              void handleStatusChange(finding.id, "RESOLVED")
                            }
                            className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs"
                          >
                            {isUpdating ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin mr-1" />
                            ) : (
                              <CheckCircle2 className="h-3.5 w-3.5 mr-1" />
                            )}
                            Mark Resolved
                          </Button>
                        </>
                      ) : (
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={isUpdating}
                          onClick={() => void handleStatusChange(finding.id, "OPEN")}
                          className="text-xs"
                        >
                          Reopen
                        </Button>
                      )}
                    </div>
                  </div>

                  {/* Plain-English Impact & Recommendation */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                    <div className="rounded-lg bg-muted/50 p-3 space-y-1">
                      <p className="font-semibold text-foreground">
                        Why this matters to your business
                      </p>
                      <p className="text-muted-foreground leading-relaxed">
                        {finding.business_impact}
                      </p>
                    </div>
                    <div className="rounded-lg bg-emerald-50/60 dark:bg-emerald-950/20 border border-emerald-200/60 p-3 space-y-1">
                      <p className="font-semibold text-emerald-900 dark:text-emerald-300">
                        Recommended step
                      </p>
                      <p className="text-muted-foreground leading-relaxed">
                        {finding.recommendation}
                      </p>
                    </div>
                  </div>

                  {/* Related Data Fields & Suggested Task */}
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-1 border-t text-xs">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span className="font-medium text-muted-foreground">
                        Related fields:
                      </span>
                      {finding.related_data_fields.length === 0 ? (
                        <span className="text-muted-foreground">
                          Company-wide control
                        </span>
                      ) : (
                        finding.related_data_fields.map((rf, idx) => (
                          <Badge
                            key={`${rf.field_name}-${idx}`}
                            variant="secondary"
                            className="text-[11px] font-mono"
                          >
                            {rf.field_name} ({rf.detected_data_type})
                          </Badge>
                        ))
                      )}
                    </div>

                    {finding.suggested_task && (
                      <Link
                        href="/dashboard/tasks"
                        className="text-emerald-600 hover:underline font-medium inline-flex items-center shrink-0"
                      >
                        Task: {finding.suggested_task.title}
                        <ArrowRight className="h-3 w-3 ml-1" />
                      </Link>
                    )}
                  </div>

                  {aiErrors[finding.id] && (
                    <Alert variant="destructive" className="text-xs">
                      <AlertTriangle className="h-3.5 w-3.5" />
                      <AlertDescription>{aiErrors[finding.id]}</AlertDescription>
                    </Alert>
                  )}

                  {aiExplanations[finding.id] && (
                    <div className="rounded-lg border border-indigo-200 bg-indigo-50/50 dark:border-indigo-900 dark:bg-indigo-950/20 p-4 space-y-2.5 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-indigo-900 dark:text-indigo-200 flex items-center gap-1.5">
                          <Sparkles className="h-3.5 w-3.5 text-indigo-600" />
                          Plain-English Finding Explanation
                        </span>
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          className="h-6 px-2 text-[11px]"
                          onClick={() =>
                            setAiExplanations((prev) => {
                              const next = { ...prev };
                              delete next[finding.id];
                              return next;
                            })
                          }
                        >
                          Dismiss
                        </Button>
                      </div>
                      <p className="text-foreground leading-relaxed">
                        {aiExplanations[finding.id].explanation}
                      </p>
                      {aiExplanations[finding.id].practical_next_steps.length > 0 && (
                        <div className="space-y-1">
                          <p className="font-semibold text-foreground">
                            Practical Next Steps:
                          </p>
                          <ul className="list-disc pl-5 space-y-0.5 text-muted-foreground">
                            {aiExplanations[finding.id].practical_next_steps.map(
                              (step, idx) => (
                                <li key={idx}>{step}</li>
                              )
                            )}
                          </ul>
                        </div>
                      )}
                      <AiDisclaimerBanner
                        disclaimer={aiExplanations[finding.id].disclaimer}
                        modelName={aiExplanations[finding.id].model_name}
                        tokenUsage={aiExplanations[finding.id].token_usage}
                        latencyMs={aiExplanations[finding.id].latency_ms}
                      />
                    </div>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
