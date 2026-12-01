"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  CheckSquare,
  Clock,
  Loader2,
  RefreshCw,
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
  ComplianceTaskRecord,
  SuggestRemediationResponse,
  TaskPriority,
  TaskStatus,
} from "@/types";

const PRIORITY_BADGE: Record<TaskPriority, string> = {
  CRITICAL: "bg-red-100 text-red-900 border-red-300",
  HIGH: "bg-orange-100 text-orange-900 border-orange-300",
  MEDIUM: "bg-yellow-100 text-yellow-900 border-yellow-300",
  LOW: "bg-slate-100 text-slate-700 border-slate-300",
};

const STATUS_BADGE: Record<TaskStatus, string> = {
  TODO: "bg-slate-100 text-slate-800 border-slate-300",
  IN_PROGRESS: "bg-blue-100 text-blue-800 border-blue-300",
  DONE: "bg-emerald-100 text-emerald-800 border-emerald-300",
  BLOCKED: "bg-red-100 text-red-800 border-red-300",
};

export function TasksClient() {
  const [tasks, setTasks] = useState<ComplianceTaskRecord[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("ALL");
  const [loading, setLoading] = useState<boolean>(true);
  const [updatingId, setUpdatingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [aiEnabled, setAiEnabled] = useState<boolean>(true);
  const [suggestingId, setSuggestingId] = useState<string | null>(null);
  const [suggestions, setSuggestions] = useState<
    Record<string, SuggestRemediationResponse>
  >({});
  const [aiErrors, setAiErrors] = useState<Record<string, string>>({});

  const loadTasks = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [res, compRes] = await Promise.all([
        fetch("/api/tasks", { cache: "no-store" }),
        fetch("/api/company", { cache: "no-store" }).catch(() => null),
      ]);
      const json = (await res.json()) as {
        success: boolean;
        data?: ComplianceTaskRecord[];
        error?: { message?: string };
      };
      if (!res.ok || !json.success || !json.data) {
        throw new Error(json.error?.message || "Failed to load compliance tasks.");
      }
      setTasks(json.data);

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
        err instanceof Error ? err.message : "Unable to load compliance tasks."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTasks();
  }, [loadTasks]);

  const updateTaskStatus = async (taskId: string, status: TaskStatus) => {
    setUpdatingId(taskId);
    setError(null);
    try {
      const res = await fetch(`/api/tasks/${taskId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status }),
      });
      const json = (await res.json()) as {
        success: boolean;
        data?: ComplianceTaskRecord;
        error?: { message?: string };
      };
      if (!res.ok || !json.success || !json.data) {
        throw new Error(json.error?.message || "Failed to update task status.");
      }
      setTasks((prev) =>
        prev.map((item) => (item.id === taskId ? json.data! : item))
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not update task.");
    } finally {
      setUpdatingId(null);
    }
  };

  const handleSuggestRemediation = async (taskId: string) => {
    setSuggestingId(taskId);
    setAiErrors((prev) => {
      const next = { ...prev };
      delete next[taskId];
      return next;
    });
    try {
      const res = await fetch("/api/ai/suggest-remediation", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ task_id: taskId }),
      });
      const json = (await res.json()) as {
        success: boolean;
        data?: SuggestRemediationResponse;
        error?: { message?: string };
      };
      if (!res.ok || !json.success || !json.data) {
        throw new Error(
          json.error?.message || "Unable to suggest remediation steps for this task."
        );
      }
      setSuggestions((prev) => ({ ...prev, [taskId]: json.data! }));
    } catch (err: unknown) {
      setAiErrors((prev) => ({
        ...prev,
        [taskId]:
          err instanceof Error ? err.message : "Failed to suggest remediation.",
      }));
    } finally {
      setSuggestingId(null);
    }
  };

  const todoCount = tasks.filter((t) => t.status === "TODO").length;
  const inProgressCount = tasks.filter((t) => t.status === "IN_PROGRESS").length;
  const doneCount = tasks.filter((t) => t.status === "DONE").length;

  const filtered = tasks.filter((t) =>
    statusFilter === "ALL" ? true : t.status === statusFilter
  );

  return (
    <div className="space-y-6 max-w-5xl">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
            Compliance Tasks
          </h1>
          <p className="text-sm text-muted-foreground mt-1">
            Step-by-step action items to fix findings and improve your DPDP readiness score.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => void loadTasks()}
            disabled={loading}
            className="gap-1.5 text-xs"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
          <Link
            href="/dashboard/overview"
            className={buttonVariants({ variant: "outline", size: "sm", className: "text-xs" })}
          >
            View Readiness Score
            <ArrowRight className="h-3.5 w-3.5 ml-1" />
          </Link>
        </div>
      </div>

      {/* Summary Counters */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card>
          <CardContent className="p-4 flex items-center justify-between">
            <div>
              <p className="text-xs text-muted-foreground font-medium">To Do</p>
              <p className="text-2xl font-bold mt-0.5">{todoCount}</p>
            </div>
            <CheckSquare className="h-5 w-5 text-slate-500" />
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4 flex items-center justify-between">
            <div>
              <p className="text-xs text-muted-foreground font-medium">In Progress</p>
              <p className="text-2xl font-bold mt-0.5 text-blue-600">{inProgressCount}</p>
            </div>
            <Clock className="h-5 w-5 text-blue-600" />
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4 flex items-center justify-between">
            <div>
              <p className="text-xs text-muted-foreground font-medium">Completed</p>
              <p className="text-2xl font-bold mt-0.5 text-emerald-600">{doneCount}</p>
            </div>
            <CheckCircle2 className="h-5 w-5 text-emerald-600" />
          </CardContent>
        </Card>
      </div>

      {/* Filter Buttons */}
      <div className="flex flex-wrap items-center gap-2">
        {(["ALL", "TODO", "IN_PROGRESS", "DONE", "BLOCKED"] as const).map((st) => (
          <Button
            key={st}
            size="sm"
            variant={statusFilter === st ? "default" : "outline"}
            onClick={() => setStatusFilter(st)}
            className="text-xs h-8"
          >
            {st === "ALL" ? "All Tasks" : st.replace("_", " ")}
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

      {/* Loading / Empty / List */}
      {loading ? (
        <div className="flex flex-col items-center justify-center py-16 space-y-3">
          <Loader2 className="h-8 w-8 animate-spin text-emerald-600" />
          <p className="text-sm text-muted-foreground">Loading compliance tasks...</p>
        </div>
      ) : filtered.length === 0 ? (
        <Card className="border-dashed">
          <CardHeader className="text-center py-12">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
              <CheckCircle2 className="h-6 w-6" />
            </div>
            <CardTitle className="text-lg mt-4">
              {tasks.length === 0 ? "No action tasks yet" : "No tasks match this filter"}
            </CardTitle>
            <CardDescription className="max-w-md mx-auto text-xs mt-1">
              {tasks.length === 0
                ? "Tasks are created automatically whenever a data scan identifies a DPDP compliance gap."
                : "Switch status filters above to see your remaining tasks."}
            </CardDescription>
          </CardHeader>
        </Card>
      ) : (
        <div className="space-y-3">
          {filtered.map((task) => {
            const isUpdating = updatingId === task.id;
            return (
              <Card
                key={task.id}
                className="border shadow-xs hover:border-emerald-600/40 transition-colors"
              >
                <CardContent className="p-4 sm:p-5 space-y-3">
                  <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-2 flex-wrap">
                      <Badge
                        variant="outline"
                        className={`text-[10px] font-bold ${PRIORITY_BADGE[task.priority]}`}
                      >
                        {task.priority}
                      </Badge>
                      <Badge
                        variant="outline"
                        className={`text-[10px] font-semibold ${STATUS_BADGE[task.status]}`}
                      >
                        {task.status.replace("_", " ")}
                      </Badge>
                    </div>
                    <h2 className="font-semibold text-sm text-foreground">
                      {task.title}
                    </h2>
                    {task.description && (
                      <p className="text-xs text-muted-foreground max-w-2xl">
                        {task.description}
                      </p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={!aiEnabled || suggestingId === task.id}
                      title={
                        aiEnabled
                          ? "Get step-by-step AI remediation guidance"
                          : "AI assistant is disabled in Workspace Settings"
                      }
                      onClick={() => void handleSuggestRemediation(task.id)}
                      className="text-xs gap-1.5 border-indigo-200 text-indigo-700 hover:bg-indigo-50 dark:border-indigo-800 dark:text-indigo-300"
                    >
                      {suggestingId === task.id ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Sparkles className="h-3.5 w-3.5" />
                      )}
                      {suggestingId === task.id
                        ? "Suggesting..."
                        : "Suggest remediation"}
                    </Button>
                    {task.status !== "IN_PROGRESS" && task.status !== "DONE" && (
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={isUpdating}
                        onClick={() => void updateTaskStatus(task.id, "IN_PROGRESS")}
                        className="text-xs"
                      >
                        Start
                      </Button>
                    )}
                    {task.status !== "DONE" ? (
                      <Button
                        size="sm"
                        disabled={isUpdating}
                        onClick={() => void updateTaskStatus(task.id, "DONE")}
                        className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs"
                      >
                        {isUpdating ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin mr-1" />
                        ) : (
                          <CheckCircle2 className="h-3.5 w-3.5 mr-1" />
                        )}
                        Mark Complete
                      </Button>
                    ) : (
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={isUpdating}
                        onClick={() => void updateTaskStatus(task.id, "TODO")}
                        className="text-xs"
                      >
                        Reopen
                      </Button>
                    )}
                  </div>
                  </div>

                  {aiErrors[task.id] && (
                    <Alert variant="destructive" className="text-xs">
                      <AlertTriangle className="h-3.5 w-3.5" />
                      <AlertDescription>{aiErrors[task.id]}</AlertDescription>
                    </Alert>
                  )}

                  {suggestions[task.id] && (
                    <div className="rounded-lg border border-indigo-200 bg-indigo-50/50 dark:border-indigo-900 dark:bg-indigo-950/20 p-4 space-y-2.5 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-indigo-900 dark:text-indigo-200 flex items-center gap-1.5">
                          <Sparkles className="h-3.5 w-3.5 text-indigo-600" />
                          Suggested Remediation Plan (Est. {suggestions[task.id].estimated_effort})
                        </span>
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          className="h-6 px-2 text-[11px]"
                          onClick={() =>
                            setSuggestions((prev) => {
                              const next = { ...prev };
                              delete next[task.id];
                              return next;
                            })
                          }
                        >
                          Dismiss
                        </Button>
                      </div>
                      <p className="text-foreground leading-relaxed">
                        {suggestions[task.id].summary}
                      </p>
                      {suggestions[task.id].implementation_steps.length > 0 && (
                        <div className="space-y-1">
                          <p className="font-semibold text-foreground">Implementation Steps:</p>
                          <ol className="list-decimal pl-5 space-y-0.5 text-muted-foreground">
                            {suggestions[task.id].implementation_steps.map((step, idx) => (
                              <li key={idx}>{step}</li>
                            ))}
                          </ol>
                        </div>
                      )}
                      {suggestions[task.id].verification_checklist.length > 0 && (
                        <div className="space-y-1">
                          <p className="font-semibold text-foreground">Verification Checklist:</p>
                          <ul className="list-disc pl-5 space-y-0.5 text-muted-foreground">
                            {suggestions[task.id].verification_checklist.map((item, idx) => (
                              <li key={idx}>{item}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      <AiDisclaimerBanner
                        disclaimer={suggestions[task.id].disclaimer}
                        modelName={suggestions[task.id].model_name}
                        tokenUsage={suggestions[task.id].token_usage}
                        latencyMs={suggestions[task.id].latency_ms}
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
