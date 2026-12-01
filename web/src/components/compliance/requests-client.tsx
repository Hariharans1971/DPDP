"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Clock,
  Download,
  Loader2,
  Plus,
  RefreshCw,
  Search,
  UserCheck,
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
  DSR_STATUS_BADGES,
  REMINDER_BADGES,
  triggerCsvDownload,
} from "@/lib/compliance-badges";
import {
  ComplianceAuditLogRecord,
  DataSubjectRequestRecord,
  DataSubjectRequestStatus,
  DataSubjectRequestType,
  NotificationRecordItem,
} from "@/types";

interface TeamOption {
  id: string;
  name: string;
}

export function RequestsClient() {
  const [requests, setRequests] = useState<DataSubjectRequestRecord[]>([]);
  const [auditLogs, setAuditLogs] = useState<ComplianceAuditLogRecord[]>([]);
  const [notifications, setNotifications] = useState<NotificationRecordItem[]>([]);
  const [team, setTeam] = useState<TeamOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [generatingReminders, setGeneratingReminders] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);

  // Filters
  const [typeFilter, setTypeFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [overdueOnly, setOverdueOnly] = useState(false);
  const [search, setSearch] = useState("");

  // Create form
  const [requestType, setRequestType] = useState<DataSubjectRequestType>("ACCESS");
  const [requesterName, setRequesterName] = useState("");
  const [requesterEmail, setRequesterEmail] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [notes, setNotes] = useState("");

  // Inline resolution draft per request id
  const [resolutionMap, setResolutionMap] = useState<Record<string, string>>({});

  const buildFilterQuery = useCallback(() => {
    const params = new URLSearchParams();
    if (typeFilter !== "ALL") params.set("request_type", typeFilter);
    if (statusFilter !== "ALL") params.set("status", statusFilter);
    if (overdueOnly) params.set("overdue_only", "true");
    if (search.trim()) params.set("search", search.trim());
    const qs = params.toString();
    return qs ? `?${qs}` : "";
  }, [typeFilter, statusFilter, overdueOnly, search]);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = buildFilterQuery();
      const [reqRes, logRes, notifRes, teamRes] = await Promise.all([
        fetch(`/api/requests${qs}`, { cache: "no-store" }),
        fetch("/api/audit-logs?entity_type=DATA_SUBJECT_REQUEST", {
          cache: "no-store",
        }),
        fetch("/api/notifications?entity_type=DATA_SUBJECT_REQUEST", {
          cache: "no-store",
        }),
        fetch("/api/team", { cache: "no-store" }),
      ]);
      const reqJson = (await reqRes.json()) as {
        success: boolean;
        data?: DataSubjectRequestRecord[];
        error?: { message?: string };
      };
      if (!reqRes.ok || !reqJson.success || !reqJson.data) {
        throw new Error(reqJson.error?.message || "Failed to load data subject requests.");
      }
      setRequests(reqJson.data);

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
      if (teamRes.ok) {
        const teamJson = (await teamRes.json()) as {
          success: boolean;
          data?: TeamOption[];
        };
        if (teamJson.success && teamJson.data) setTeam(teamJson.data);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load requests.");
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
      const res = await fetch("/api/requests", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          request_type: requestType,
          requester_name: requesterName,
          requester_email: requesterEmail,
          due_date: dueDate ? new Date(dueDate).toISOString() : undefined,
          notes: notes || undefined,
        }),
      });
      const json = (await res.json()) as {
        success: boolean;
        error?: { message?: string };
      };
      if (!res.ok || !json.success) {
        throw new Error(json.error?.message || "Failed to create request.");
      }
      setRequesterName("");
      setRequesterEmail("");
      setDueDate("");
      setNotes("");
      setShowForm(false);
      await loadData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not record request.");
    } finally {
      setSaving(false);
    }
  };

  const handleUpdate = async (
    id: string,
    payload: {
      status?: DataSubjectRequestStatus;
      assigned_to?: string | null;
      resolution_summary?: string;
    }
  ) => {
    setError(null);
    try {
      const res = await fetch(`/api/requests/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const json = (await res.json()) as {
        success: boolean;
        error?: { message?: string };
      };
      if (!res.ok || !json.success) {
        throw new Error(json.error?.message || "Failed to update request.");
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
        `/api/requests/export${buildFilterQuery()}`,
        "data-subject-requests.csv"
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "CSV export failed.");
    }
  };

  const dueOrOverdueCount = requests.filter((r) => r.reminder_level !== "NONE").length;

  return (
    <div className="space-y-6 max-w-6xl">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
            Data Subject Requests
          </h1>
          <p className="text-sm text-muted-foreground mt-1">
            Track DPDP Sections 11–14 access, correction, erasure, grievance, and
            portability requests with due-date reminders.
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
            {showForm ? "Hide Form" : "Log Request"}
          </Button>
        </div>
      </div>

      {dueOrOverdueCount > 0 && (
        <Alert className="border-amber-300 bg-amber-50/70 text-amber-950 dark:bg-amber-950/30 dark:text-amber-200">
          <Clock className="h-4 w-4 text-amber-600" />
          <AlertTitle className="text-xs font-semibold">
            Due-Date Reminder ({dueOrOverdueCount} request{dueOrOverdueCount === 1 ? "" : "s"})
          </AlertTitle>
          <AlertDescription className="text-xs flex flex-wrap items-center justify-between gap-2 mt-1">
            <span>
              {dueOrOverdueCount} open request(s) are due within 3 days or overdue.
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
            <CardTitle className="text-base">Log Data Subject Request</CardTitle>
            <CardDescription className="text-xs">
              Requester email is masked in storage; default SLA due date is 30 days from
              receipt if omitted.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={(e) => void handleCreate(e)} className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                <div className="space-y-1.5">
                  <Label htmlFor="dsr-type">Request Type</Label>
                  <select
                    id="dsr-type"
                    value={requestType}
                    onChange={(e) =>
                      setRequestType(e.target.value as DataSubjectRequestType)
                    }
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-xs"
                  >
                    <option value="ACCESS">ACCESS</option>
                    <option value="CORRECTION">CORRECTION</option>
                    <option value="ERASURE">ERASURE</option>
                    <option value="GRIEVANCE">GRIEVANCE</option>
                    <option value="PORTABILITY">PORTABILITY</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="dsr-name">Requester Name</Label>
                  <Input
                    id="dsr-name"
                    value={requesterName}
                    onChange={(e) => setRequesterName(e.target.value)}
                    placeholder="Karthik Subramanian"
                    required
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="dsr-email">Requester Email</Label>
                  <Input
                    id="dsr-email"
                    type="email"
                    value={requesterEmail}
                    onChange={(e) => setRequesterEmail(e.target.value)}
                    placeholder="karthik@example.in"
                    required
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="dsr-due">Due Date (Optional)</Label>
                  <Input
                    id="dsr-due"
                    type="date"
                    value={dueDate}
                    onChange={(e) => setDueDate(e.target.value)}
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="dsr-notes">Internal Notes (Optional)</Label>
                <textarea
                  id="dsr-notes"
                  rows={2}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Scope of request (do not paste raw Aadhaar/PAN numbers)"
                  className="w-full rounded-md border border-input bg-background px-3 py-2 text-xs"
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
                  Create Request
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
            aria-label="Search data subject requests"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search requester, email, notes..."
            className="pl-8 h-9 text-xs"
          />
        </div>

        <select
          aria-label="Filter by request type"
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="h-9 rounded-md border border-input bg-background px-3 text-xs"
        >
          <option value="ALL">All Request Types</option>
          <option value="ACCESS">ACCESS</option>
          <option value="CORRECTION">CORRECTION</option>
          <option value="ERASURE">ERASURE</option>
          <option value="GRIEVANCE">GRIEVANCE</option>
          <option value="PORTABILITY">PORTABILITY</option>
        </select>

        <select
          aria-label="Filter by request status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="h-9 rounded-md border border-input bg-background px-3 text-xs"
        >
          <option value="ALL">All Statuses</option>
          <option value="RECEIVED">RECEIVED</option>
          <option value="IN_REVIEW">IN_REVIEW</option>
          <option value="AWAITING_INFO">AWAITING_INFO</option>
          <option value="COMPLETED">COMPLETED</option>
          <option value="REJECTED">REJECTED</option>
        </select>

        <label className="inline-flex items-center gap-1.5 text-xs cursor-pointer">
          <input
            type="checkbox"
            checked={overdueOnly}
            onChange={(e) => setOverdueOnly(e.target.checked)}
          />
          Overdue only
        </label>
      </div>

      {loading ? (
        <div className="flex items-center justify-center py-14">
          <Loader2 className="h-6 w-6 animate-spin text-emerald-600" />
          <span className="ml-2 text-sm text-muted-foreground">
            Loading data subject requests...
          </span>
        </div>
      ) : requests.length === 0 ? (
        <Card className="border-dashed">
          <CardHeader className="text-center py-10">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-50 dark:bg-emerald-950 text-emerald-600">
              <UserCheck className="h-6 w-6" />
            </div>
            <CardTitle className="text-base mt-3">No data subject requests</CardTitle>
            <CardDescription className="text-xs max-w-md mx-auto">
              Log access, correction, erasure, grievance, or portability requests to
              track fulfillment SLAs and audit status changes.
            </CardDescription>
          </CardHeader>
        </Card>
      ) : (
        <div className="space-y-3">
          {requests.map((req) => (
            <Card key={req.id}>
              <CardContent className="p-4 space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="outline" className={DSR_STATUS_BADGES[req.status]}>
                        {req.status}
                      </Badge>
                      <Badge variant="secondary" className="text-[11px]">
                        {req.request_type}
                      </Badge>
                      {req.reminder_level !== "NONE" && (
                        <Badge
                          variant="outline"
                          className={`text-[11px] ${REMINDER_BADGES[req.reminder_level]}`}
                        >
                          {req.is_overdue
                            ? `OVERDUE (${Math.abs(req.days_until_due)}d)`
                            : `Due in ${req.days_until_due}d`}
                        </Badge>
                      )}
                    </div>
                    <p className="text-sm font-bold">
                      {req.requester_name}{" "}
                      <span className="font-normal text-xs text-muted-foreground">
                        ({req.requester_email})
                      </span>
                    </p>
                    <p className="text-xs text-muted-foreground">
                      Received {new Date(req.received_at).toLocaleDateString()} • Due{" "}
                      {new Date(req.due_date).toLocaleDateString()}
                      {req.completed_at
                        ? ` • Completed ${new Date(req.completed_at).toLocaleDateString()}`
                        : ""}
                    </p>
                    {req.notes && (
                      <p className="text-xs text-foreground/80 pt-0.5">{req.notes}</p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <select
                      aria-label={`Status for ${req.requester_name}`}
                      value={req.status}
                      onChange={(e) =>
                        void handleUpdate(req.id, {
                          status: e.target.value as DataSubjectRequestStatus,
                        })
                      }
                      className="h-8 rounded-md border border-input bg-background px-2.5 text-xs"
                    >
                      <option value="RECEIVED">RECEIVED</option>
                      <option value="IN_REVIEW">IN_REVIEW</option>
                      <option value="AWAITING_INFO">AWAITING_INFO</option>
                      <option value="COMPLETED">COMPLETED</option>
                      <option value="REJECTED">REJECTED</option>
                    </select>

                    {team.length > 0 && (
                      <select
                        aria-label={`Assignee for ${req.requester_name}`}
                        value={req.assigned_to || ""}
                        onChange={(e) =>
                          void handleUpdate(req.id, {
                            assigned_to: e.target.value || null,
                          })
                        }
                        className="h-8 rounded-md border border-input bg-background px-2.5 text-xs"
                      >
                        <option value="">Unassigned</option>
                        {team.map((m) => (
                          <option key={m.id} value={m.id}>
                            {m.name}
                          </option>
                        ))}
                      </select>
                    )}
                  </div>
                </div>

                <div className="flex flex-col sm:flex-row gap-2 pt-1 border-t">
                  <Input
                    value={
                      resolutionMap[req.id] ?? req.resolution_summary ?? ""
                    }
                    onChange={(e) =>
                      setResolutionMap((prev) => ({
                        ...prev,
                        [req.id]: e.target.value,
                      }))
                    }
                    placeholder="Resolution summary..."
                    className="h-8 text-xs"
                  />
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      void handleUpdate(req.id, {
                        resolution_summary:
                          resolutionMap[req.id] ?? req.resolution_summary ?? "",
                      })
                    }
                    className="h-8 text-xs shrink-0"
                  >
                    Save Summary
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
