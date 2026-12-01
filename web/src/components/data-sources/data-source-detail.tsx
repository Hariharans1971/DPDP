"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Database,
  FileSpreadsheet,
  Globe,
  ListPlus,
  RefreshCw,
  Play,
  Trash2,
  Clock,
  CheckCircle2,
  AlertCircle,
  ArrowLeft,
  FileText,
  Calendar,
  Tag,
  Loader2,
} from "lucide-react";

import { DataSourceRecord, ScanJobRecord, DataSourceStatus, ScanJobStatus } from "@/lib/db-store";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Alert, AlertDescription } from "@/components/ui/alert";

interface DataSourceDetailProps {
  initialDataSource: DataSourceRecord;
  initialScanJobs: ScanJobRecord[];
  userRole: string;
}

export function DataSourceDetail({
  initialDataSource,
  initialScanJobs,
  userRole,
}: DataSourceDetailProps) {
  const router = useRouter();
  const [dataSource, setDataSource] = React.useState<DataSourceRecord>(initialDataSource);
  const [scanJobs, setScanJobs] = React.useState<ScanJobRecord[]>(initialScanJobs);
  const [isRefreshing, setIsRefreshing] = React.useState(false);
  const [isTriggering, setIsTriggering] = React.useState(false);
  const [isDeleting, setIsDeleting] = React.useState(false);
  const [actionError, setActionError] = React.useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = React.useState<string | null>(null);

  const isPrivileged = userRole === "OWNER" || userRole === "ADMIN";
  const latestJob = scanJobs[0];

  // Refresh status function
  const fetchStatus = React.useCallback(
    async (isPoll: boolean = false) => {
      if (!isPoll) setIsRefreshing(true);
      try {
        const res = await fetch(`/api/data-sources/${dataSource.id}?poll=true`);
        if (res.ok) {
          const json = await res.json();
          if (json.success && json.data) {
            setDataSource(json.data.dataSource);
            setScanJobs(json.data.scanJobs);
          }
        }
      } catch {
        // Silently skip background poll failure
      } finally {
        if (!isPoll) setIsRefreshing(false);
      }
    },
    [dataSource.id]
  );

  // Requirement 7: Automatic Polling while status is QUEUED or SCANNING
  React.useEffect(() => {
    const isJobActive =
      latestJob?.status === "QUEUED" ||
      latestJob?.status === "RUNNING" ||
      dataSource.status === "PENDING" ||
      dataSource.status === "SCANNING";

    if (!isJobActive) return;

    const interval = setInterval(() => {
      fetchStatus(true);
    }, 3000);

    return () => clearInterval(interval);
  }, [latestJob?.status, dataSource.status, fetchStatus]);

  // Trigger New Scan
  const handleTriggerScan = async () => {
    setIsTriggering(true);
    setActionError(null);
    setActionSuccess(null);

    try {
      const res = await fetch(`/api/data-sources/${dataSource.id}/scan`, {
        method: "POST",
      });
      const json = await res.json();
      if (!res.ok || !json.success) {
        setActionError(json.error?.message || "Failed to trigger scan.");
      } else {
        setActionSuccess("Scan job enqueued to Celery queue.");
        await fetchStatus(false);
      }
    } catch {
      setActionError("Network error: Failed to trigger scan.");
    } finally {
      setIsTriggering(false);
    }
  };

  // Requirement 8: Delete Data Source with Confirmation
  const handleDelete = async () => {
    if (
      !confirm(
        `Are you sure you want to delete '${dataSource.name}'? This will permanently remove the data source, scan jobs, and stored files.`
      )
    ) {
      return;
    }

    setIsDeleting(true);
    setActionError(null);

    try {
      const res = await fetch(`/api/data-sources/${dataSource.id}`, {
        method: "DELETE",
      });
      const json = await res.json();
      if (!res.ok || !json.success) {
        setActionError(json.error?.message || "Failed to delete data source.");
        setIsDeleting(false);
      } else {
        router.push("/dashboard/data-sources");
        router.refresh();
      }
    } catch {
      setActionError("Network error: Failed to delete data source.");
      setIsDeleting(false);
    }
  };

  const getStatusBadge = (status: DataSourceStatus | ScanJobStatus) => {
    switch (status) {
      case "QUEUED":
      case "PENDING":
        return (
          <Badge variant="outline" className="bg-amber-50 text-amber-800 border-amber-300 gap-1 text-xs">
            <Clock className="h-3 w-3" />
            Queued
          </Badge>
        );
      case "RUNNING":
      case "SCANNING":
        return (
          <Badge className="bg-blue-600 text-white gap-1 text-xs">
            <Loader2 className="h-3 w-3 animate-spin" />
            Scanning
          </Badge>
        );
      case "COMPLETED":
        return (
          <Badge className="bg-emerald-600 text-white gap-1 text-xs">
            <CheckCircle2 className="h-3 w-3" />
            Completed
          </Badge>
        );
      case "FAILED":
        return (
          <Badge variant="destructive" className="gap-1 text-xs">
            <AlertCircle className="h-3 w-3" />
            Failed
          </Badge>
        );
      default:
        return <Badge variant="secondary">{status}</Badge>;
    }
  };

  const getTypeIcon = (type: string) => {
    switch (type) {
      case "CSV_FILE":
        return <FileSpreadsheet className="h-5 w-5 text-emerald-600" />;
      case "DATABASE_SCHEMA":
        return <Database className="h-5 w-5 text-blue-600" />;
      case "MANUAL_ENTRY":
        return <ListPlus className="h-5 w-5 text-indigo-600" />;
      case "WEBSITE_FORM":
        return <Globe className="h-5 w-5 text-purple-600" />;
      default:
        return <FileText className="h-5 w-5 text-slate-600" />;
    }
  };

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      {/* Top Navigation & Actions */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-3">
          <Button asChild variant="ghost" size="icon" className="h-8 w-8">
            <Link href="/dashboard/data-sources">
              <ArrowLeft className="h-4 w-4" />
            </Link>
          </Button>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-2xl font-bold tracking-tight text-foreground">
                {dataSource.name}
              </h1>
              {getStatusBadge(dataSource.status)}
            </div>
            <p className="text-xs text-muted-foreground mt-0.5">
              Configured for automated digital personal data classification
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {/* Refresh Button */}
          <Button
            variant="outline"
            size="sm"
            onClick={() => fetchStatus(false)}
            disabled={isRefreshing}
            className="text-xs gap-1.5"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isRefreshing ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </Button>

          {/* Trigger Scan Button */}
          {isPrivileged && (
            <Button
              size="sm"
              onClick={handleTriggerScan}
              disabled={isTriggering || isRefreshing}
              className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs gap-1.5"
            >
              {isTriggering ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Play className="h-3.5 w-3.5" />
              )}
              <span>Trigger Scan</span>
            </Button>
          )}

          {/* Delete Option with Confirmation */}
          {isPrivileged && (
            <Button
              variant="outline"
              size="sm"
              onClick={handleDelete}
              disabled={isDeleting}
              className="text-xs gap-1.5 text-destructive hover:bg-destructive/10 border-destructive/30"
            >
              {isDeleting ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Trash2 className="h-3.5 w-3.5" />
              )}
              <span>Delete</span>
            </Button>
          )}
        </div>
      </div>

      {/* Notifications */}
      {actionSuccess && (
        <Alert className="border-emerald-500/50 bg-emerald-500/10 text-emerald-800 dark:text-emerald-200">
          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          <AlertDescription className="text-xs">{actionSuccess}</AlertDescription>
        </Alert>
      )}

      {actionError && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription className="text-xs">{actionError}</AlertDescription>
        </Alert>
      )}

      {/* Active Scan Status Banner (Requirement 6) */}
      <Card className="border shadow-xs bg-muted/20">
        <CardContent className="p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-lg border bg-background shrink-0">
              {getTypeIcon(dataSource.type)}
            </div>
            <div>
              <div className="text-xs text-muted-foreground uppercase font-semibold tracking-wider">
                Current Scan Lifecycle
              </div>
              <div className="flex items-center gap-2 mt-0.5">
                <span className="text-base font-bold text-foreground">
                  Status: {latestJob?.status || dataSource.status}
                </span>
                {getStatusBadge(latestJob?.status || dataSource.status)}
              </div>
            </div>
          </div>

          <div className="flex flex-col sm:items-end text-xs text-muted-foreground gap-1">
            <div className="flex items-center gap-1.5">
              <Clock className="h-3.5 w-3.5" />
              <span>
                {latestJob?.started_at
                  ? `Started: ${new Date(latestJob.started_at).toLocaleTimeString()}`
                  : "Awaiting execution"}
              </span>
            </div>
            {latestJob?.completed_at && (
              <div className="flex items-center gap-1.5 text-emerald-700 dark:text-emerald-400 font-medium">
                <CheckCircle2 className="h-3.5 w-3.5" />
                <span>Finished: {new Date(latestJob.completed_at).toLocaleTimeString()}</span>
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Overview Metadata */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <Card className="md:col-span-2 border shadow-xs">
          <CardHeader>
            <CardTitle className="text-base">Resource Overview</CardTitle>
            <CardDescription className="text-xs">
              Storage and ingestion parameters registered under India DPDP Act.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <span className="text-muted-foreground block mb-1">Source Type</span>
                <span className="font-semibold text-foreground">{dataSource.type.replace("_", " ")}</span>
              </div>
              <div>
                <span className="text-muted-foreground block mb-1">Location / Path</span>
                <span className="font-mono text-muted-foreground truncate block max-w-xs" title={dataSource.file_url || "Local manual schema"}>
                  {dataSource.file_url || "Manual schema"}
                </span>
              </div>
            </div>

            {dataSource.description && (
              <div>
                <span className="text-muted-foreground block mb-1">Description</span>
                <p className="text-foreground leading-relaxed">{dataSource.description}</p>
              </div>
            )}

            {dataSource.tags && dataSource.tags.length > 0 && (
              <div>
                <span className="text-muted-foreground block mb-1.5">Classification Tags</span>
                <div className="flex flex-wrap gap-1.5">
                  {dataSource.tags.map((t, idx) => (
                    <Badge key={idx} variant="outline" className="text-[10px] gap-1">
                      <Tag className="h-2.5 w-2.5 text-emerald-600" />
                      {t}
                    </Badge>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Audit Details */}
        <Card className="border shadow-xs">
          <CardHeader>
            <CardTitle className="text-base">Audit Metadata</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div>
              <span className="text-muted-foreground block mb-0.5">Created At</span>
              <div className="flex items-center gap-1.5 text-foreground font-medium">
                <Calendar className="h-3.5 w-3.5 text-emerald-600" />
                <span>{new Date(dataSource.created_at).toLocaleString()}</span>
              </div>
            </div>
            <div>
              <span className="text-muted-foreground block mb-0.5">Last Updated</span>
              <div className="flex items-center gap-1.5 text-foreground font-medium">
                <Clock className="h-3.5 w-3.5 text-emerald-600" />
                <span>{new Date(dataSource.updated_at).toLocaleString()}</span>
              </div>
            </div>
            <div>
              <span className="text-muted-foreground block mb-0.5">Tenant Company ID</span>
              <span className="font-mono text-[11px] text-muted-foreground">
                {dataSource.company_id.slice(0, 8)}...
              </span>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Scan Jobs History Table */}
      <Card className="border shadow-xs">
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="text-base">Scan Jobs History</CardTitle>
              <CardDescription className="text-xs">
                Asynchronous worker task records dispatched to Celery pipeline.
              </CardDescription>
            </div>
            <Badge variant="outline" className="text-xs">
              {scanJobs.length} {scanJobs.length === 1 ? "Job" : "Jobs"}
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="p-0">
          {scanJobs.length === 0 ? (
            <div className="p-8 text-center text-xs text-muted-foreground">
              No scan jobs executed yet. Click &quot;Trigger Scan&quot; to queue a job.
            </div>
          ) : (
            <div className="divide-y divide-border">
              {scanJobs.map((job) => (
                <div
                  key={job.id}
                  className="p-4 sm:px-6 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="font-mono font-semibold text-foreground">
                        Job #{job.id.slice(0, 8)}
                      </span>
                      {getStatusBadge(job.status)}
                    </div>
                    <div className="flex items-center gap-3 text-muted-foreground text-[11px]">
                      <span>Queued: {new Date(job.created_at).toLocaleTimeString()}</span>
                      {job.completed_at && (
                        <>
                          <span>•</span>
                          <span>Completed: {new Date(job.completed_at).toLocaleTimeString()}</span>
                        </>
                      )}
                    </div>
                  </div>

                  <div className="text-right">
                    {job.result_summary ? (
                      <div className="text-[11px] text-emerald-700 dark:text-emerald-400 font-medium bg-emerald-50 dark:bg-emerald-950/40 px-2.5 py-1 rounded border border-emerald-200 dark:border-emerald-900">
                        Summary: {JSON.stringify(job.result_summary)}
                      </div>
                    ) : job.error_message ? (
                      <div className="text-[11px] text-destructive">
                        {job.error_message}
                      </div>
                    ) : (
                      <span className="text-muted-foreground italic text-[11px]">
                        Pending worker output
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
