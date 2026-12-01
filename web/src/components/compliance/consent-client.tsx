"use client";

import { useCallback, useEffect, useState } from "react";
import {
  CheckCircle2,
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
import { CONSENT_STATUS_BADGES, triggerCsvDownload } from "@/lib/compliance-badges";
import {
  ComplianceAuditLogRecord,
  ConsentRecord,
  ConsentSource,
  ConsentStatus,
  ConsentType,
  NotificationRecordItem,
} from "@/types";

export function ConsentClient() {
  const [records, setRecords] = useState<ConsentRecord[]>([]);
  const [auditLogs, setAuditLogs] = useState<ComplianceAuditLogRecord[]>([]);
  const [notifications, setNotifications] = useState<NotificationRecordItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);

  // Filters & search
  const [typeFilter, setTypeFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [sourceFilter, setSourceFilter] = useState("ALL");
  const [search, setSearch] = useState("");

  // Form state
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [consentType, setConsentType] = useState<ConsentType>("MARKETING");
  const [consentStatus, setConsentStatus] = useState<ConsentStatus>("GRANTED");
  const [version, setVersion] = useState("v1.0");
  const [source, setSource] = useState<ConsentSource>("WEB_FORM");
  const [evidenceUrl, setEvidenceUrl] = useState("");

  const buildFilterQuery = useCallback(() => {
    const params = new URLSearchParams();
    if (typeFilter !== "ALL") params.set("consent_type", typeFilter);
    if (statusFilter !== "ALL") params.set("consent_status", statusFilter);
    if (sourceFilter !== "ALL") params.set("source", sourceFilter);
    if (search.trim()) params.set("search", search.trim());
    const qs = params.toString();
    return qs ? `?${qs}` : "";
  }, [typeFilter, statusFilter, sourceFilter, search]);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = buildFilterQuery();
      const [recRes, logRes, notifRes] = await Promise.all([
        fetch(`/api/consent${qs}`, { cache: "no-store" }),
        fetch("/api/audit-logs?entity_type=CONSENT_RECORD", { cache: "no-store" }),
        fetch("/api/notifications?entity_type=CONSENT_RECORD", { cache: "no-store" }),
      ]);
      const recJson = (await recRes.json()) as {
        success: boolean;
        data?: ConsentRecord[];
        error?: { message?: string };
      };
      if (!recRes.ok || !recJson.success || !recJson.data) {
        throw new Error(recJson.error?.message || "Failed to load consent records.");
      }
      setRecords(recJson.data);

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
      setError(err instanceof Error ? err.message : "Failed to load consent records.");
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
      const res = await fetch("/api/consent", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          data_subject_name: name,
          data_subject_email: email || undefined,
          data_subject_phone: phone || undefined,
          consent_type: consentType,
          consent_status: consentStatus,
          consent_text_version: version,
          source,
          evidence_url: evidenceUrl || undefined,
        }),
      });
      const json = (await res.json()) as {
        success: boolean;
        error?: { message?: string };
      };
      if (!res.ok || !json.success) {
        throw new Error(json.error?.message || "Could not record consent.");
      }
      setName("");
      setEmail("");
      setPhone("");
      setEvidenceUrl("");
      setShowForm(false);
      await loadData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to save consent.");
    } finally {
      setSaving(false);
    }
  };

  const handleStatusChange = async (id: string, nextStatus: ConsentStatus) => {
    setError(null);
    try {
      const res = await fetch(`/api/consent/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          consent_status: nextStatus,
          reason: `Updated status to ${nextStatus}`,
        }),
      });
      const json = (await res.json()) as {
        success: boolean;
        error?: { message?: string };
      };
      if (!res.ok || !json.success) {
        throw new Error(json.error?.message || "Failed to update consent status.");
      }
      await loadData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Update failed.");
    }
  };

  const handleAcknowledge = async (notifId: string) => {
    await fetch(`/api/notifications/${notifId}`, { method: "PATCH" });
    await loadData();
  };

  const handleExportCsv = async () => {
    try {
      await triggerCsvDownload(
        `/api/consent/export${buildFilterQuery()}`,
        "consent-records.csv"
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "CSV export failed.");
    }
  };

  return (
    <div className="space-y-6 max-w-6xl">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
            Consent Management
          </h1>
          <p className="text-sm text-muted-foreground mt-1">
            Track verifiable DPDP Section 6 consent records with masked identifiers and
            immutable status audit logs.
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
            {showForm ? "Hide Form" : "Record Consent"}
          </Button>
        </div>
      </div>

      {error && (
        <Alert variant="destructive">
          <AlertTitle>Error</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {showForm && (
        <Card className="border-emerald-200 dark:border-emerald-900">
          <CardHeader>
            <CardTitle className="text-base">Record New Consent</CardTitle>
            <CardDescription className="text-xs">
              Email and phone values are masked on storage while preserving SHA-256 search
              lookup per DPDP data minimization.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={(e) => void handleCreate(e)} className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="space-y-1.5">
                  <Label htmlFor="consent-name">Data Subject Name</Label>
                  <Input
                    id="consent-name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Priya Nair"
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="consent-email">Email</Label>
                  <Input
                    id="consent-email"
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="priya@example.in"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="consent-phone">Phone</Label>
                  <Input
                    id="consent-phone"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="+919876543210"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                <div className="space-y-1.5">
                  <Label htmlFor="consent-type">Consent Type</Label>
                  <select
                    id="consent-type"
                    value={consentType}
                    onChange={(e) => setConsentType(e.target.value as ConsentType)}
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-xs"
                  >
                    <option value="MARKETING">MARKETING</option>
                    <option value="ANALYTICS">ANALYTICS</option>
                    <option value="COOKIES">COOKIES</option>
                    <option value="DATA_PROCESSING">DATA_PROCESSING</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="consent-status">Status</Label>
                  <select
                    id="consent-status"
                    value={consentStatus}
                    onChange={(e) => setConsentStatus(e.target.value as ConsentStatus)}
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-xs"
                  >
                    <option value="GRANTED">GRANTED</option>
                    <option value="WITHDRAWN">WITHDRAWN</option>
                    <option value="EXPIRED">EXPIRED</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="consent-source">Source</Label>
                  <select
                    id="consent-source"
                    value={source}
                    onChange={(e) => setSource(e.target.value as ConsentSource)}
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 text-xs"
                  >
                    <option value="WEB_FORM">WEB_FORM</option>
                    <option value="APP">APP</option>
                    <option value="WHATSAPP">WHATSAPP</option>
                    <option value="OFFLINE">OFFLINE</option>
                  </select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="consent-version">Notice Text Version</Label>
                  <Input
                    id="consent-version"
                    value={version}
                    onChange={(e) => setVersion(e.target.value)}
                    required
                  />
                </div>
              </div>

              <div className="space-y-1.5 max-w-lg">
                <Label htmlFor="consent-evidence">Evidence URL (Optional)</Label>
                <Input
                  id="consent-evidence"
                  value={evidenceUrl}
                  onChange={(e) => setEvidenceUrl(e.target.value)}
                  placeholder="https://acmefintech.in/consent-logs/123"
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
                  Save Consent Record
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
            aria-label="Search consent records"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search name, email, phone, version..."
            className="pl-8 h-9 text-xs"
          />
        </div>

        <select
          aria-label="Filter by consent type"
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="h-9 rounded-md border border-input bg-background px-3 text-xs"
        >
          <option value="ALL">All Types</option>
          <option value="MARKETING">MARKETING</option>
          <option value="ANALYTICS">ANALYTICS</option>
          <option value="COOKIES">COOKIES</option>
          <option value="DATA_PROCESSING">DATA_PROCESSING</option>
        </select>

        <select
          aria-label="Filter by consent status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="h-9 rounded-md border border-input bg-background px-3 text-xs"
        >
          <option value="ALL">All Statuses</option>
          <option value="GRANTED">GRANTED</option>
          <option value="WITHDRAWN">WITHDRAWN</option>
          <option value="EXPIRED">EXPIRED</option>
        </select>

        <select
          aria-label="Filter by source"
          value={sourceFilter}
          onChange={(e) => setSourceFilter(e.target.value)}
          className="h-9 rounded-md border border-input bg-background px-3 text-xs"
        >
          <option value="ALL">All Sources</option>
          <option value="WEB_FORM">WEB_FORM</option>
          <option value="APP">APP</option>
          <option value="WHATSAPP">WHATSAPP</option>
          <option value="OFFLINE">OFFLINE</option>
        </select>
      </div>

      {loading ? (
        <div className="flex items-center justify-center py-14">
          <Loader2 className="h-6 w-6 animate-spin text-emerald-600" />
          <span className="ml-2 text-sm text-muted-foreground">
            Loading consent ledger...
          </span>
        </div>
      ) : records.length === 0 ? (
        <Card className="border-dashed">
          <CardHeader className="text-center py-10">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-50 dark:bg-emerald-950 text-emerald-600">
              <CheckCircle2 className="h-6 w-6" />
            </div>
            <CardTitle className="text-base mt-3">No consent records found</CardTitle>
            <CardDescription className="text-xs max-w-md mx-auto">
              Record your first customer consent capture to track notice versions,
              sources, and withdrawal history.
            </CardDescription>
          </CardHeader>
        </Card>
      ) : (
        <div className="space-y-3">
          {records.map((rec) => (
            <Card key={rec.id}>
              <CardContent className="p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge
                      variant="outline"
                      className={CONSENT_STATUS_BADGES[rec.consent_status]}
                    >
                      {rec.consent_status}
                    </Badge>
                    <Badge variant="secondary" className="text-[11px]">
                      {rec.consent_type}
                    </Badge>
                    <Badge variant="outline" className="text-[11px]">
                      {rec.source}
                    </Badge>
                    <span className="text-xs font-mono text-muted-foreground">
                      {rec.consent_text_version}
                    </span>
                  </div>
                  <p className="text-sm font-bold">{rec.data_subject_name}</p>
                  <p className="text-xs text-muted-foreground">
                    {[rec.data_subject_email, rec.data_subject_phone]
                      .filter(Boolean)
                      .join(" • ")}{" "}
                    • Captured {new Date(rec.captured_at).toLocaleString()}
                    {rec.withdrawn_at
                      ? ` • Withdrawn ${new Date(rec.withdrawn_at).toLocaleString()}`
                      : ""}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {rec.consent_status !== "WITHDRAWN" && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => void handleStatusChange(rec.id, "WITHDRAWN")}
                      className="text-xs text-red-700 border-red-200 hover:bg-red-50"
                    >
                      Withdraw
                    </Button>
                  )}
                  {rec.consent_status === "GRANTED" && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => void handleStatusChange(rec.id, "EXPIRED")}
                      className="text-xs"
                    >
                      Mark Expired
                    </Button>
                  )}
                  {rec.consent_status !== "GRANTED" && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => void handleStatusChange(rec.id, "GRANTED")}
                      className="text-xs text-emerald-700 border-emerald-200 hover:bg-emerald-50"
                    >
                      Re-grant
                    </Button>
                  )}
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
      />
    </div>
  );
}
