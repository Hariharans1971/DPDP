"use client";

import { useCallback, useEffect, useState } from "react";
import {
  AlertOctagon,
  BellPlus,
  Clock,
  Download,
  Loader2,
  Plus,
  RefreshCw,
  Search,
} from "lucide-react";

import { AuditNotificationsPanel } from "@/components/compliance/audit-notifications-panel";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  BREACH_SEVERITY_BADGES,
  BREACH_STATUS_BADGES,
  REMINDER_BADGES,
  triggerCsvDownload,
} from "@/lib/compliance-badges";
import {
  BreachIncidentRecord,
  BreachSeverity,
  BreachStatus,
  ComplianceAuditLogRecord,
  NotificationRecordItem,
} from "@/types";

export function BreachesClient() {
  const [breaches, setBreaches] = useState<BreachIncidentRecord[]>([]);
  const [auditLogs, setAuditLogs] = useState<ComplianceAuditLogRecord[]>([]);
  const [notifications, setNotifications] = useState<NotificationRecordItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [generatingReminders, setGeneratingReminders] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);

  // Filters
  const [severityFilter, setSeverityFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [search, setSearch] = useState("");

  // Create form
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [severity, setSeverity] = useState<BreachSeverity>("HIGH");
  const [categoriesRaw, setCategoriesRaw] = useState("EMAIL, PHONE");
  const [subjectCount, setSubjectCount] = useState("0");
  const [actionsTaken, setActionsTaken] = useState("");

  const [actionsDraft, setActionsDraft] = useState<Record<string, string>>({});

  const buildFilterQuery = useCallback(() => {
    const params = new URLSearchParams();
    if (severityFilter !== "ALL") params.set("severity", severityFilter);
    if (statusFilter !== "ALL") params.set("status", statusFilter);
    if (search.trim()) params.set("search", search.trim());
    const qs = params.toString();
    return qs ? `?${qs}` : "";
  }, [severityFilter, statusFilter, search]);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = buildFilterQuery();
      const [breachRes, logRes, notifRes] = await Promise.all([
        fetch(`/api/breaches${qs}`, { cache: "no-store" }),
        fetch("/api/audit-logs?entity_type=BREACH_INCIDENT", { cache: "no-store" }),
        fetch("/api/notifications?entity_type=BREACH_INCIDENT", {
          cache: "no-store",
        }),
      ]);
      const breachJson = (await breachRes.json()) as {
        success: boolean;
        data?: BreachIncidentRecord[];
        error?: { message?: string };
      };
      if (!breachRes.ok || !breachJson.success || !breachJson.data) {
        throw new Error(breachJson.error?.message || "Failed to load breach incidents.");
      }
      setBreaches(breachJson.data);

      if (logRes.ok) {
        const logJson = (await logRes.json()) as {
          success: boolean;
          data?: ComplianceAuditLogRecord[];
        };
        if (logJson.success && logJson.data) setAuditLogs(logJson.data);
      }
      if (notifRes.ok) {
        const notifJson = (await notifRes.json()) as {
          success: boolean;
          data?: NotificationRecordItem[];
        };
        if (notifJson.success && notifJson.data) setNotifications(notifJson.data);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load breaches.");
    } finally {
      setLoading(false);
    }
  }, [buildFilterQuery]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const categories = categoriesRaw
        .split(",")
        .map((c) => c.trim())
        .filter(Boolean);
      const res = await fetch("/api/breaches", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title,
          description,
          severity,
          affected_data_categories: categories,
          affected_data_subject_count: Number(subjectCount) || 0,
          actions_taken: actionsTaken || undefined,
        }),
      });
      const json = (await res.json()) as {
        success: boolean;
        error?: { message?: string };
      };
      if (!res.ok || !json.success) {
        throw new Error(json.error?.message || "Failed to log breach incident.");
      }
      setTitle("");
      setDescription("");
      setActionsTaken("");
      setSubjectCount("0");
      setShowForm(false);
      await loadData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not log breach.");
    } finally {
      setSaving(false);
    }
  };

  const handleUpdate = async (
    id: string,
    payload: {
      status?: BreachStatus;
      actions_taken?: string;
      record_notification?: boolean;
      notification_recipient_role?: string;
    }
  ) => {
    setError(null);
    try {
      const res = await fetch(`/api/breaches/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const json = (await res.json()) as {
        success: boolean;
        error?: { message?: string };
      };
      if (!res.ok || !json.success) {
        throw new Error(json.error?.message || "Failed to update breach.");
      }
      await loadData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Update failed.");
    }
  };

  const handleGenerateReminders = async () => {
    setGeneratingReminders(true);
    try {
      await fetch("/api/notifications", { method: "POST" });
      await loadData();
    } finally {
      setGeneratingReminders(false);
    }
  };

  const handleAcknowledge = async (notifId: string) => {
    await fetch(`/api/notifications/${notifId}`, { method: "PATCH" });
    await loadData();
  };

  const handleExportCsv = async () => {
    try {
      await triggerCsvDownload(
        `/api/breaches/export${buildFilterQuery()}`,
        "breach-incidents.csv"
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "CSV export failed.");
    }
  };

  const deadlineAlerts = breaches.filter((b) => b.reminder_level !== "NONE").length;

  return (
    <div className="space-y-6 max-w-6xl">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
            Breach Incidents
          </h1>
          <p className="text-sm text-muted-foreground mt-1">
            Log personal data breaches, track containment actions, record DB notification
            ledgers (DPDP Section 8(6)), and audit every status change.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => void handleExportCsv()}
            className="gap-1.5 text-xs"
          >
            <Download className="h-3.5 w-3.5" />
            Export CSV
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void loadData()}
            disabled={loading}
            className="gap-1.5 text-xs"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
          <Button
            size="sm"
            onClick={() => setShowForm((v) => !v)}
            className="bg-emerald-600 hover:bg-emerald-700 text-white gap-1.5 text-xs"
          >
            <Plus className="h-4 w-4" />
            {showForm ? "Hide Form" : "Log Incident"}
          </Button>
        </div>
      </div>

      {deadlineAlerts > 0 && (
        <Alert className="border-red-300 bg-red-50/70 text-red-950 dark:bg-red-950/30 dark:text-red-200">
          <Clock className="h-4 w-4 text-red-600" />
          <AlertTitle className="text-xs font-semibold">
            72-Hour Reporting Window Reminder ({deadlineAlerts})
          </AlertTitle>
          <AlertDescription className="text-xs flex flex-wrap items-center justify-between gap-2 mt-1">
            <span>
              {deadlineAlerts} active incident(s) require regulatory/affected notification
              review.
            </span>
            <Button
              size="sm"
              variant="outline"
              disabled={generatingReminders}
              onClick={() => void handleGenerateReminders()}
              className="h-7 text-xs"
            >
              {generatingReminders ? "Saving..." : "Record DB Reminders"}
            </Button>
          </AlertDescription>
        </Alert>
      )}

      {error && (
        <Alert variant="destructive">
          <AlertTitle>Error</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {showForm && (
        <Card className="border-emerald-200 dark:border-emerald-900">
          <CardHeader>
            <CardTitle className="text-base">Log Personal Data Breach Incident</CardTitle>
            <CardDescription className="text-xs">
              Creates an audit log and internal database notification record without
              dispatching external emails.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={(e) => void handleCreate(e)} className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="space-y-1.5 md:col-span-2">
                  <Label htmlFor="breach-title">Incident Title</Label>
                  <Input
                    id="breach-title"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="Unauthorized export attempt on staging API"
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="breach-severity">Severity</Label>
                  <select
                    id="breach-severity"
                    value={severity}
                    onChange={(e) => setSeverity(e.target.value as BreachSeverity)}
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-xs"
                  >
                    <option value="LOW">LOW</option>
                    <option value="MEDIUM">MEDIUM</option>
                    <option value="HIGH">HIGH</option>
                    <option value="CRITICAL">CRITICAL</option>
                  </select>
                </div>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="breach-desc">Description</Label>
                <textarea
                  id="breach-desc"
                  rows={3}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Describe incident scope and affected systems (sensitive IDs are automatically redacted)."
                  className="w-full rounded-md border border-input bg-background px-3 py-2 text-xs"
                  required
                />
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <Label htmlFor="breach-cats">
                    Affected Data Categories (comma-separated)
                  </Label>
                  <Input
                    id="breach-cats"
                    value={categoriesRaw}
                    onChange={(e) => setCategoriesRaw(e.target.value)}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="breach-count">Affected Data Subject Count</Label>
                  <Input
                    id="breach-count"
                    type="number"
                    min={0}
                    value={subjectCount}
                    onChange={(e) => setSubjectCount(e.target.value)}
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="breach-actions">Initial Containment Actions</Label>
                <Input
                  id="breach-actions"
                  value={actionsTaken}
                  onChange={(e) => setActionsTaken(e.target.value)}
                  placeholder="Rotated API keys and blocked source IP"
                />
              </div>

              <div className="flex justify-end gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setShowForm(false)}
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  size="sm"
                  disabled={saving}
                  className="bg-emerald-600 hover:bg-emerald-700 text-white gap-1.5"
                >
                  {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  Log Breach Incident
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Filters & Search */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px] max-w-xs">
          <Search className="h-3.5 w-3.5 absolute left-3 top-3 text-muted-foreground" />
          <Input
            aria-label="Search breach incidents"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search title, categories..."
            className="pl-8 h-9 text-xs"
          />
        </div>

        <select
          aria-label="Filter by breach severity"
          value={severityFilter}
          onChange={(e) => setSeverityFilter(e.target.value)}
          className="h-9 rounded-md border border-input bg-background px-3 text-xs"
        >
          <option value="ALL">All Severities</option>
          <option value="CRITICAL">CRITICAL</option>
          <option value="HIGH">HIGH</option>
          <option value="MEDIUM">MEDIUM</option>
          <option value="LOW">LOW</option>
        </select>

        <select
          aria-label="Filter by breach status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="h-9 rounded-md border border-input bg-background px-3 text-xs"
        >
          <option value="ALL">All Statuses</option>
          <option value="OPEN">OPEN</option>
          <option value="INVESTIGATING">INVESTIGATING</option>
          <option value="CONTAINED">CONTAINED</option>
          <option value="RESOLVED">RESOLVED</option>
        </select>
      </div>

      {loading ? (
        <div className="flex items-center justify-center py-14">
          <Loader2 className="h-6 w-6 animate-spin text-emerald-600" />
          <span className="ml-2 text-sm text-muted-foreground">
            Loading breach register...
          </span>
        </div>
      ) : breaches.length === 0 ? (
        <Card className="border-dashed">
          <CardHeader className="text-center py-10">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-50 dark:bg-emerald-950 text-emerald-600">
              <AlertOctagon className="h-6 w-6" />
            </div>
            <CardTitle className="text-base mt-3">No breach incidents logged</CardTitle>
            <CardDescription className="text-xs max-w-md mx-auto">
              Use this register to log security incidents, document containment steps,
              and track DPBI and Data Principal notification records.
            </CardDescription>
          </CardHeader>
        </Card>
      ) : (
        <div className="space-y-3">
          {breaches.map((b) => (
            <Card key={b.id}>
              <CardContent className="p-4 space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="outline" className={BREACH_STATUS_BADGES[b.status]}>
                        {b.status}
                      </Badge>
                      <Badge
                        variant="outline"
                        className={BREACH_SEVERITY_BADGES[b.severity]}
                      >
                        {b.severity}
                      </Badge>
                      {b.reminder_level !== "NONE" && (
                        <Badge
                          variant="outline"
                          className={`text-[11px] ${REMINDER_BADGES[b.reminder_level]}`}
                        >
                          72h Alert: {b.reminder_level}
                        </Badge>
                      )}
                      <span className="text-xs text-muted-foreground">
                        Notifications logged: {b.notifications_sent}
                      </span>
                    </div>
                    <h2 className="text-base font-bold">{b.title}</h2>
                    <p className="text-xs text-foreground/85">{b.description}</p>
                    <p className="text-xs text-muted-foreground">
                      Detected {new Date(b.detected_at).toLocaleString()} • Affected
                      subjects: {b.affected_data_subject_count} • Categories:{" "}
                      {b.affected_data_categories.join(", ") || "None"}
                      {b.reported_at
                        ? ` • Reported ${new Date(b.reported_at).toLocaleString()}`
                        : ""}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <select
                      aria-label={`Status for ${b.title}`}
                      value={b.status}
                      onChange={(e) =>
                        void handleUpdate(b.id, {
                          status: e.target.value as BreachStatus,
                        })
                      }
                      className="h-8 rounded-md border border-input bg-background px-2.5 text-xs"
                    >
                      <option value="OPEN">OPEN</option>
                      <option value="INVESTIGATING">INVESTIGATING</option>
                      <option value="CONTAINED">CONTAINED</option>
                      <option value="RESOLVED">RESOLVED</option>
                    </select>

                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() =>
                        void handleUpdate(b.id, {
                          record_notification: true,
                          notification_recipient_role:
                            "DPBI & Affected Data Principals",
                        })
                      }
                      className="h-8 text-xs gap-1"
                    >
                      <BellPlus className="h-3.5 w-3.5" />
                      Record Notification (DB)
                    </Button>
                  </div>
                </div>

                <div className="flex flex-col sm:flex-row gap-2 pt-1 border-t">
                  <Input
                    value={actionsDraft[b.id] ?? b.actions_taken ?? ""}
                    onChange={(e) =>
                      setActionsDraft((prev) => ({
                        ...prev,
                        [b.id]: e.target.value,
                      }))
                    }
                    placeholder="Containment and remediation actions taken..."
                    className="h-8 text-xs"
                  />
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      void handleUpdate(b.id, {
                        actions_taken: actionsDraft[b.id] ?? b.actions_taken ?? "",
                      })
                    }
                    className="h-8 text-xs shrink-0"
                  >
                    Save Actions
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <AuditNotificationsPanel
        auditLogs={auditLogs}
        notifications={notifications}
        onAcknowledgeNotification={handleAcknowledge}
        onGenerateReminders={handleGenerateReminders}
        generatingReminders={generatingReminders}
      />
    </div>
  );
}
