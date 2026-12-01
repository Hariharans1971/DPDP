"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  CheckSquare,
  Database,
  Layers,
  Loader2,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";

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
import { getReadinessTheme } from "@/lib/readiness-colors";
import { FindingRecord, ReadinessScoreResponse } from "@/types";

interface ReadinessOverviewClientProps {
  companyName: string;
}

export function ReadinessOverviewClient({
  companyName,
}: ReadinessOverviewClientProps) {
  const [readiness, setReadiness] = useState<ReadinessScoreResponse | null>(null);
  const [criticalFindings, setCriticalFindings] = useState<FindingRecord[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [rRes, fRes] = await Promise.all([
        fetch("/api/readiness", { cache: "no-store" }),
        fetch("/api/findings?status=OPEN", { cache: "no-store" }),
      ]);

      const rJson = (await rRes.json()) as {
        success: boolean;
        data?: ReadinessScoreResponse;
        error?: { message?: string };
      };
      if (!rRes.ok || !rJson.success || !rJson.data) {
        throw new Error(rJson.error?.message || "Could not load your DPDP readiness score.");
      }

      const fJson = (await fRes.json()) as {
        success: boolean;
        data?: FindingRecord[];
      };

      setReadiness(rJson.data);
      const allOpen = fJson.success && fJson.data ? fJson.data : [];
      const prioritized = allOpen
        .filter((f) => f.severity === "CRITICAL" || f.severity === "HIGH")
        .slice(0, 4);
      setCriticalFindings(prioritized);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Unable to load compliance overview."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-center space-y-3">
        <Loader2 className="h-8 w-8 animate-spin text-emerald-600" />
        <p className="text-sm font-medium text-muted-foreground">
          Checking your business compliance score...
        </p>
      </div>
    );
  }

  if (error || !readiness) {
    return (
      <Alert variant="destructive" className="max-w-2xl">
        <AlertTriangle className="h-4 w-4" />
        <AlertTitle>Unable to load Compliance Overview</AlertTitle>
        <AlertDescription className="mt-2 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <span>{error || "Something went wrong while calculating your score."}</span>
          <Button size="sm" variant="outline" onClick={() => void loadData()}>
            <RefreshCw className="h-3.5 w-3.5 mr-1.5" />
            Try Again
          </Button>
        </AlertDescription>
      </Alert>
    );
  }

  const theme = getReadinessTheme(readiness.overall_score);
  const scoreRounded = Math.round(readiness.overall_score);

  return (
    <div className="space-y-6 max-w-6xl">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
            DPDP Readiness Overview
          </h1>
          <p className="text-sm text-muted-foreground mt-1">
            A simple health check of how ready{" "}
            <span className="font-semibold text-foreground">{companyName}</span> is for
            India&apos;s Digital Personal Data Protection Act.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => void loadData()}
            className="gap-1.5 text-xs"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh Score
          </Button>
          <Link
            href="/dashboard/data-sources/new"
            className={buttonVariants({
              size: "sm",
              className: "bg-emerald-600 hover:bg-emerald-700 text-white text-xs gap-1.5",
            })}
          >
            <Database className="h-3.5 w-3.5" />
            Add Data Source
          </Link>
        </div>
      </div>

      {/* Overall Score & Compliance Progress Bar */}
      <Card className={`border-2 ${theme.ringClass} ${theme.bgSoftClass}`}>
        <CardContent className="p-6 space-y-5">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
            <div className="space-y-2 max-w-xl">
              <div className="flex items-center gap-2.5">
                <Badge variant="outline" className={`font-bold ${theme.badgeClass}`}>
                  {theme.label}
                </Badge>
                <span className="text-xs text-muted-foreground">
                  Green: 80–100 • Yellow: 50–79 • Orange: 30–49 • Red: 0–29
                </span>
              </div>
              <h2 className="text-xl font-bold text-foreground">
                {readiness.has_data_inventory
                  ? theme.summaryText
                  : "No data scanned yet — your score starts at 0"}
              </h2>
              <p className="text-sm text-muted-foreground">
                {readiness.has_data_inventory
                  ? "Resolve the highlighted issues and complete tasks below to move your score into the green zone (80+)."
                  : "Upload a customer spreadsheet, database schema, or form list so we can check where personal data lives and guide your compliance steps."}
              </p>
            </div>

            <div className="flex items-center gap-4 shrink-0 bg-background/90 border rounded-2xl px-6 py-4 shadow-xs">
              <div className="text-center">
                <div className={`text-4xl sm:text-5xl font-black tabular-nums ${theme.textClass}`}>
                  {scoreRounded}
                  <span className="text-lg font-semibold text-muted-foreground">/100</span>
                </div>
                <p className="text-xs font-medium text-muted-foreground mt-1">
                  Overall Readiness Score
                </p>
              </div>
            </div>
          </div>

          {/* Compliance Progress Bar */}
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs font-semibold">
              <span>Compliance Progress</span>
              <span className={theme.textClass}>{scoreRounded}% Complete</span>
            </div>
            <div
              className="h-3.5 w-full rounded-full bg-muted overflow-hidden border"
              role="progressbar"
              aria-valuenow={scoreRounded}
              aria-valuemin={0}
              aria-valuemax={100}
            >
              <div
                className={`h-full transition-all duration-500 rounded-full ${theme.barClass}`}
                style={{ width: `${Math.max(scoreRounded, 2)}%` }}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Empty State Banner when no data inventory exists */}
      {!readiness.has_data_inventory && (
        <Card className="border-dashed">
          <CardHeader className="text-center py-10">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-red-100 text-red-700">
              <Database className="h-6 w-6" />
            </div>
            <CardTitle className="text-lg mt-3">Start with your first Data Source</CardTitle>
            <CardDescription className="max-w-md mx-auto text-sm mt-1">
              Because no data inventory exists yet, your DPDP readiness score is 0. Add a CSV
              export, SQL schema, or form definition to begin.
            </CardDescription>
            <div className="pt-4">
              <Link
                href="/dashboard/data-sources/new"
                className={buttonVariants({
                  className: "bg-emerald-600 hover:bg-emerald-700 text-white",
                })}
              >
                Connect Your First Data Source
                <ArrowRight className="h-4 w-4 ml-1.5" />
              </Link>
            </div>
          </CardHeader>
        </Card>
      )}

      {/* 4 Key Business Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-xs font-semibold text-muted-foreground">
              Data Sources Scanned
            </CardTitle>
            <Database className="h-4 w-4 text-emerald-600" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {readiness.data_sources_scanned}
              <span className="text-sm font-normal text-muted-foreground">
                {" "}
                / {readiness.total_data_sources}
              </span>
            </div>
            <p className="text-xs text-muted-foreground mt-1">
              Files, databases &amp; forms checked
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-xs font-semibold text-muted-foreground">
              Personal-Data Fields Detected
            </CardTitle>
            <Layers className="h-4 w-4 text-blue-600" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {readiness.personal_data_fields_detected}
            </div>
            <p className="text-xs text-muted-foreground mt-1">
              {readiness.critical_fields_count} critical ID / sensitive field(s)
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-xs font-semibold text-muted-foreground">
              Critical Findings
            </CardTitle>
            <ShieldAlert
              className={`h-4 w-4 ${
                readiness.critical_findings_count > 0 ? "text-red-600" : "text-emerald-600"
              }`}
            />
          </CardHeader>
          <CardContent>
            <div
              className={`text-2xl font-bold ${
                readiness.critical_findings_count > 0 ? "text-red-600" : "text-emerald-600"
              }`}
            >
              {readiness.critical_findings_count}
            </div>
            <p className="text-xs text-muted-foreground mt-1">
              {readiness.open_findings_count} total open finding(s)
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-xs font-semibold text-muted-foreground">
              Open Tasks
            </CardTitle>
            <CheckSquare className="h-4 w-4 text-amber-600" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{readiness.open_tasks_count}</div>
            <Link
              href="/dashboard/tasks"
              className="text-xs text-emerald-600 hover:underline inline-flex items-center mt-1"
            >
              View action checklist
              <ArrowRight className="h-3 w-3 ml-1" />
            </Link>
          </CardContent>
        </Card>
      </div>

      {/* Category Score Breakdown (8 Categories = 100 Points) */}
      <Card>
        <CardHeader>
          <CardTitle className="text-lg font-bold">
            Score Breakdown by DPDP Area (100 Points Total)
          </CardTitle>
          <CardDescription>
            Each area shows how well your business protects customer and employee data.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {readiness.categories.map((cat) => {
              const catTheme = getReadinessTheme(cat.percentage);
              return (
                <div
                  key={cat.category_key}
                  className="rounded-xl border p-4 space-y-2.5 bg-card"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="font-semibold text-sm text-foreground">
                        {cat.label}
                      </h3>
                      <p className="text-xs text-muted-foreground mt-0.5">
                        {cat.description}
                      </p>
                    </div>
                    <Badge
                      variant="outline"
                      className={`shrink-0 font-bold tabular-nums ${catTheme.badgeClass}`}
                    >
                      {cat.score} / {cat.max_score} pts
                    </Badge>
                  </div>

                  <div className="h-2 w-full rounded-full bg-muted overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all duration-300 ${catTheme.barClass}`}
                      style={{ width: `${Math.max(cat.percentage, 3)}%` }}
                    />
                  </div>

                  <p className="text-xs text-muted-foreground flex items-center gap-1.5">
                    {cat.status === "PASS" ? (
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
                    ) : (
                      <AlertTriangle className="h-3.5 w-3.5 text-amber-600 shrink-0" />
                    )}
                    <span>{cat.reason}</span>
                  </p>
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Priority Findings Spotlight */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between gap-4">
          <div>
            <CardTitle className="text-lg font-bold">
              Top Issues to Fix First
            </CardTitle>
            <CardDescription>
              Addressing critical and high-risk items boosts your readiness score fastest.
            </CardDescription>
          </div>
          <Link
            href="/dashboard/findings"
            className={buttonVariants({ variant: "outline", size: "sm", className: "text-xs" })}
          >
            View All Findings
            <ArrowRight className="h-3.5 w-3.5 ml-1" />
          </Link>
        </CardHeader>
        <CardContent>
          {criticalFindings.length === 0 ? (
            <div className="flex items-center gap-3 p-4 rounded-xl border bg-emerald-50/50 dark:bg-emerald-950/20 text-sm">
              <ShieldCheck className="h-5 w-5 text-emerald-600 shrink-0" />
              <span>
                {readiness.has_data_inventory
                  ? "Great job! There are no open critical or high-severity findings right now."
                  : "No findings yet. Scan a data source to run your first compliance check."}
              </span>
            </div>
          ) : (
            <div className="space-y-3">
              {criticalFindings.map((finding) => (
                <div
                  key={finding.id}
                  className="rounded-xl border p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <Badge
                        variant={
                          finding.severity === "CRITICAL" ? "destructive" : "outline"
                        }
                        className={
                          finding.severity === "HIGH"
                            ? "bg-orange-100 text-orange-900 border-orange-300"
                            : ""
                        }
                      >
                        {finding.severity}
                      </Badge>
                      <span className="font-semibold text-sm text-foreground">
                        {finding.title}
                      </span>
                    </div>
                    <p className="text-xs text-muted-foreground">
                      {finding.business_impact}
                    </p>
                  </div>
                  <Link
                    href="/dashboard/findings"
                    className={buttonVariants({
                      size: "sm",
                      variant: "outline",
                      className: "shrink-0 text-xs",
                    })}
                  >
                    Fix Issue
                  </Link>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
