"use client";

import * as React from "react";
import {
  AlertTriangle,
  Download,
  Filter,
  Loader2,
  Printer,
  RefreshCw,
} from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ReadinessReportResponse } from "@/types";
import { ExecutiveReportSheet } from "./report-sections";

type DatePreset = "ALL" | "7D" | "30D" | "90D" | "CUSTOM";

function computePresetDates(preset: DatePreset): { start: string; end: string } {
  if (preset === "ALL" || preset === "CUSTOM") {
    return { start: "", end: "" };
  }
  const days = preset === "7D" ? 7 : preset === "30D" ? 30 : 90;
  const end = new Date();
  const start = new Date(end.getTime() - days * 24 * 3600 * 1000);
  return {
    start: start.toISOString().slice(0, 10),
    end: end.toISOString().slice(0, 10),
  };
}

export function ReadinessReportClient() {
  const [report, setReport] = React.useState<ReadinessReportResponse | null>(null);
  const [loading, setLoading] = React.useState<boolean>(true);
  const [exportingPdf, setExportingPdf] = React.useState<boolean>(false);
  const [error, setError] = React.useState<string | null>(null);

  const [preset, setPreset] = React.useState<DatePreset>("ALL");
  const [startDate, setStartDate] = React.useState<string>("");
  const [endDate, setEndDate] = React.useState<string>("");
  const [dataSourceId, setDataSourceId] = React.useState<string>("");

  const buildQueryString = React.useCallback(
    (format: "json" | "pdf") => {
      const params = new URLSearchParams();
      params.set("format", format);
      if (startDate) params.set("start_date", startDate);
      if (endDate) params.set("end_date", endDate);
      if (dataSourceId) params.set("data_source_id", dataSourceId);
      return params.toString();
    },
    [startDate, endDate, dataSourceId]
  );

  const loadReport = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = buildQueryString("json");
      const res = await fetch(`/api/reports/readiness?${qs}`, { cache: "no-store" });
      const json = (await res.json()) as {
        success: boolean;
        data?: ReadinessReportResponse;
        error?: { message?: string };
      };

      if (!res.ok || !json.success || !json.data) {
        throw new Error(
          json.error?.message || "Failed to generate the DPDP Readiness Report."
        );
      }

      setReport(json.data);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Unable to load executive readiness report."
      );
    } finally {
      setLoading(false);
    }
  }, [buildQueryString]);

  React.useEffect(() => {
    void loadReport();
  }, [loadReport]);

  const handlePresetChange = (nextPreset: DatePreset) => {
    setPreset(nextPreset);
    if (nextPreset === "ALL") {
      setStartDate("");
      setEndDate("");
    } else if (nextPreset !== "CUSTOM") {
      const range = computePresetDates(nextPreset);
      setStartDate(range.start);
      setEndDate(range.end);
    }
  };

  const handleExportPdf = async () => {
    setExportingPdf(true);
    setError(null);
    try {
      const qs = buildQueryString("pdf");
      const res = await fetch(`/api/reports/readiness?${qs}`, { cache: "no-store" });
      if (!res.ok) {
        let message = "Failed to export readiness report PDF.";
        try {
          const errJson = (await res.json()) as { error?: { message?: string } };
          if (errJson.error?.message) message = errJson.error.message;
        } catch {
          // ignore non-JSON error body
        }
        throw new Error(message);
      }

      const blob = await res.blob();
      const disposition = res.headers.get("content-disposition") || "";
      const match = disposition.match(/filename="?([^"]+)"?/i);
      const filename = match?.[1] || "dpdp-readiness-report.pdf";

      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to export PDF.");
    } finally {
      setExportingPdf(false);
    }
  };

  const handlePrint = () => {
    window.print();
  };

  const brandColor = report?.company_overview.brand_color || "#059669";

  return (
    <div className="space-y-6 max-w-6xl">
      {/* Toolbar (hidden in print) */}
      <div className="space-y-4 print:hidden">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
              Executive DPDP Readiness Report
            </h1>
            <p className="text-sm text-muted-foreground mt-1">
              One-page compliance assessment designed for management, auditors, and legal review.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => void loadReport()}
              disabled={loading}
              className="gap-1.5 text-xs"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </Button>

            <Button
              variant="outline"
              size="sm"
              onClick={handlePrint}
              disabled={!report || loading}
              className="gap-1.5 text-xs"
            >
              <Printer className="h-3.5 w-3.5" />
              Print Report
            </Button>

            <Button
              size="sm"
              onClick={() => void handleExportPdf()}
              disabled={!report || loading || exportingPdf}
              className="gap-1.5 text-xs text-white"
              style={{ backgroundColor: brandColor }}
            >
              {exportingPdf ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Download className="h-3.5 w-3.5" />
              )}
              {exportingPdf ? "Exporting PDF..." : "Export PDF"}
            </Button>
          </div>
        </div>

        {/* Filters Bar */}
        <div className="rounded-xl border bg-card p-4 shadow-xs">
          <div className="flex items-center gap-2 text-xs font-semibold text-muted-foreground mb-3">
            <Filter className="h-3.5 w-3.5" />
            <span>Report Scope &amp; Filters</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="space-y-1.5">
              <Label htmlFor="date-preset" className="text-xs">
                Date Range
              </Label>
              <select
                id="date-preset"
                value={preset}
                onChange={(e) => handlePresetChange(e.target.value as DatePreset)}
                className="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-xs shadow-xs focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
              >
                <option value="ALL">All Time</option>
                <option value="7D">Last 7 Days</option>
                <option value="30D">Last 30 Days</option>
                <option value="90D">Last 90 Days</option>
                <option value="CUSTOM">Custom Range</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="start-date" className="text-xs">
                From Date
              </Label>
              <Input
                id="start-date"
                type="date"
                value={startDate}
                onChange={(e) => {
                  setPreset("CUSTOM");
                  setStartDate(e.target.value);
                }}
                className="h-9 text-xs"
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="end-date" className="text-xs">
                To Date
              </Label>
              <Input
                id="end-date"
                type="date"
                value={endDate}
                onChange={(e) => {
                  setPreset("CUSTOM");
                  setEndDate(e.target.value);
                }}
                className="h-9 text-xs"
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="data-source-filter" className="text-xs">
                Data Source
              </Label>
              <select
                id="data-source-filter"
                value={dataSourceId}
                onChange={(e) => setDataSourceId(e.target.value)}
                className="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-xs shadow-xs focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
              >
                <option value="">All Data Sources</option>
                {(report?.company_overview.available_data_sources || []).map((ds) => (
                  <option key={ds.id} value={ds.id}>
                    {ds.name} ({ds.type})
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>
      </div>

      {/* Error State */}
      {error && (
        <Alert variant="destructive" className="print:hidden">
          <AlertTriangle className="h-4 w-4" />
          <AlertTitle>Report Generation Issue</AlertTitle>
          <AlertDescription className="mt-1 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
            <span>{error}</span>
            <Button size="sm" variant="outline" onClick={() => void loadReport()}>
              Try Again
            </Button>
          </AlertDescription>
        </Alert>
      )}

      {/* Loading State */}
      {loading && !report && (
        <div className="flex flex-col items-center justify-center py-20 text-center space-y-3 rounded-xl border bg-card">
          <Loader2 className="h-8 w-8 animate-spin text-emerald-600" />
          <p className="text-sm font-medium text-muted-foreground">
            Compiling your executive DPDP Readiness Report...
          </p>
        </div>
      )}

      {/* Report Body */}
      {report && <ExecutiveReportSheet report={report} />}
    </div>
  );
}
