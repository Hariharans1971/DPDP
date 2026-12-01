"use client";

import * as React from "react";
import {
  AlertOctagon,
  AlertTriangle,
  Building2,
  CalendarClock,
  CheckCircle2,
  Database,
  Globe,
  Info,
  ShieldAlert,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { getReadinessTheme } from "@/lib/readiness-colors";
import { ReadinessReportResponse } from "@/types";
import {
  FindingsSeverityChart,
  PersonalDataCategoriesChart,
  ScoreTrendChart,
  TaskCompletionChart,
} from "./report-charts";

interface ReportSheetProps {
  report: ReadinessReportResponse;
}

const SEVERITY_BADGE_MAP: Record<string, string> = {
  CRITICAL: "bg-red-100 text-red-900 border-red-300",
  HIGH: "bg-orange-100 text-orange-900 border-orange-300",
  MEDIUM: "bg-yellow-100 text-yellow-900 border-yellow-300",
  LOW: "bg-slate-100 text-slate-700 border-slate-300",
};

const PHASE_BADGE_MAP: Record<string, string> = {
  DAYS_1_7: "bg-red-50 text-red-800 border-red-200",
  DAYS_8_15: "bg-amber-50 text-amber-800 border-amber-200",
  DAYS_16_30: "bg-emerald-50 text-emerald-800 border-emerald-200",
};

function formatDisplayDate(iso?: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString("en-IN", {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export function ExecutiveReportSheet({ report }: ReportSheetProps) {
  const {
    company_overview: overview,
    overall_score: overall,
    score_breakdown: breakdown,
    data_inventory_summary: inventory,
    critical_risks_summary: criticalSummary,
    critical_risks: criticalRisks,
    findings_by_severity: findingsBySeverity,
    high_priority_findings: highFindings,
    compliance_tasks: tasks,
    consent_and_requests: ops,
    breach_readiness: breach,
    recommended_action_plan: actionPlan,
    disclaimer,
  } = report;

  const brandColor = overview.brand_color || "#059669";
  const scoreTheme = getReadinessTheme(overall.overall_score);
  const openCriticalCount = criticalSummary.open_count + criticalSummary.in_progress_count;

  return (
    <article
      className="bg-white text-slate-900 rounded-xl border border-slate-200 shadow-sm p-5 sm:p-8 space-y-6 print:shadow-none print:border-0 print:p-0 print:space-y-4"
      aria-label="DPDP Executive Readiness Report"
    >
      {/* 1. Company Overview & 2. Overall DPDP Readiness Score */}
      <header
        className="border-b-2 pb-5 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-5"
        style={{ borderColor: brandColor }}
      >
        <div className="space-y-2 max-w-2xl">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wider text-white"
              style={{ backgroundColor: brandColor }}
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              DPDP Readiness Report
            </span>
            <span className="text-xs text-slate-500">
              Generated {formatDisplayDate(overview.generated_at)}
            </span>
          </div>

          <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900 flex items-center gap-2.5">
            <Building2 className="h-6 w-6 shrink-0" style={{ color: brandColor }} />
            <span>{overview.company_name}</span>
          </h2>

          <div className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-600">
            <span>
              <strong>Industry:</strong> {overview.industry || "Not specified"}
            </span>
            <span>
              <strong>Jurisdiction:</strong> {overview.country}
              {overview.state ? `, ${overview.state}` : ""}
            </span>
            {overview.website && (
              <span className="inline-flex items-center gap-1">
                <Globe className="h-3 w-3 text-slate-400" />
                {overview.website}
              </span>
            )}
            <span>
              <strong>Scope:</strong>{" "}
              {overview.selected_data_source_name || "All Data Sources"}
            </span>
            {(overview.date_range_start || overview.date_range_end) && (
              <span>
                <strong>Period:</strong> {overview.date_range_start || "Start"} to{" "}
                {overview.date_range_end || "Present"}
              </span>
            )}
          </div>
        </div>

        {/* Section 2: Overall Score Callout */}
        <div
          className="shrink-0 rounded-xl border-2 bg-slate-50/80 px-6 py-4 min-w-[215px]"
          style={{ borderColor: brandColor }}
        >
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
            Overall DPDP Readiness Score
          </div>
          <div className="mt-1 flex items-baseline gap-2">
            <span
              className="text-4xl font-black tabular-nums"
              style={{ color: brandColor }}
            >
              {Math.round(overall.overall_score)}
            </span>
            <span className="text-sm font-semibold text-slate-500">/ {overall.max_score}</span>
            <Badge variant="outline" className={`ml-auto text-[11px] font-bold ${scoreTheme.badgeClass}`}>
              {overall.readiness_label}
            </Badge>
          </div>
          <div className="mt-2 flex items-center justify-between text-[11px] text-slate-600">
            <span>Band: {overall.color_band}</span>
            <span>
              Trend:{" "}
              <strong className={overall.score_delta >= 0 ? "text-emerald-700" : "text-red-700"}>
                {overall.score_delta >= 0 ? `+${overall.score_delta}` : overall.score_delta} pts
              </strong>
            </span>
          </div>
        </div>
      </header>

      {/* Baseline Empty Inventory Notice (when no data sources scanned) */}
      {!overall.has_data_inventory && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-xs text-amber-900 flex items-start gap-2.5">
          <Info className="h-4 w-4 shrink-0 mt-0.5 text-amber-700" />
          <div>
            <strong>Baseline Assessment (No Scanned Data Inventory):</strong> Connect and scan at
            least one customer database, CSV, or form under Data Sources to populate personal-data
            discovery metrics and raise the readiness score above 0.
          </div>
        </div>
      )}

      {/* Charts Row: Score Trend Over Time & Score Breakdown */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-5 print:grid-cols-12">
        {/* 2b. Score Trend Over Time */}
        <div className="lg:col-span-6 print:col-span-6 rounded-xl border border-slate-200 p-4 space-y-2 break-inside-avoid">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-bold uppercase tracking-wider" style={{ color: brandColor }}>
              Score Trend Over Time
            </h3>
            <span className="text-[11px] text-slate-500">0–100 scale</span>
          </div>
          <ScoreTrendChart data={overall.score_trend} brandColor={brandColor} />
        </div>

        {/* 3. Score Breakdown */}
        <div className="lg:col-span-6 print:col-span-6 rounded-xl border border-slate-200 p-4 space-y-2.5 break-inside-avoid">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-bold uppercase tracking-wider" style={{ color: brandColor }}>
              3. Score Breakdown (8 DPDP Pillars)
            </h3>
            <span className="text-[11px] text-slate-500">Weighted 100 pts</span>
          </div>
          <div className="space-y-2">
            {breakdown.map((cat) => (
              <div key={cat.category_key} className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-slate-800">{cat.label}</span>
                  <span className="tabular-nums font-semibold text-slate-700">
                    {cat.score}/{cat.max_score}{" "}
                    <span className="text-[11px] font-normal text-slate-500">
                      ({cat.status})
                    </span>
                  </span>
                </div>
                <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
                  <div
                    className="h-full rounded-full transition-all"
                    style={{
                      width: `${Math.min(100, Math.max(0, cat.percentage))}%`,
                      backgroundColor:
                        cat.status === "PASS"
                          ? brandColor
                          : cat.status === "WARNING"
                          ? "#eab308"
                          : "#ef4444",
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 4. Personal-Data Inventory Summary & 6b. Findings by Severity */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-5 print:grid-cols-12">
        <div className="lg:col-span-6 print:col-span-6 rounded-xl border border-slate-200 p-4 space-y-3 break-inside-avoid">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-bold uppercase tracking-wider flex items-center gap-1.5" style={{ color: brandColor }}>
              <Database className="h-3.5 w-3.5" />
              4. Personal-Data Inventory Summary
            </h3>
            <span className="text-[11px] text-slate-500">
              {inventory.scanned_data_sources}/{inventory.total_data_sources} sources scanned
            </span>
          </div>

          <div className="grid grid-cols-4 gap-2 text-center">
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-2">
              <div className="text-base font-extrabold tabular-nums text-slate-900">
                {inventory.personal_data_fields_count}
              </div>
              <div className="text-[10px] text-slate-500 font-medium">PII Fields</div>
            </div>
            <div className="rounded-lg bg-red-50 border border-red-200 p-2">
              <div className="text-base font-extrabold tabular-nums text-red-800">
                {inventory.critical_fields_count}
              </div>
              <div className="text-[10px] text-red-700 font-medium">Critical</div>
            </div>
            <div className="rounded-lg bg-orange-50 border border-orange-200 p-2">
              <div className="text-base font-extrabold tabular-nums text-orange-800">
                {inventory.high_fields_count}
              </div>
              <div className="text-[10px] text-orange-700 font-medium">High</div>
            </div>
            <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-2">
              <div className="text-base font-extrabold tabular-nums text-emerald-800">
                {inventory.encrypted_critical_fields_count}
              </div>
              <div className="text-[10px] text-emerald-700 font-medium">Encrypted Crit.</div>
            </div>
          </div>

          <PersonalDataCategoriesChart
            categories={inventory.categories}
            brandColor={brandColor}
          />
        </div>

        {/* Findings by Severity Chart + Task Completion Chart */}
        <div className="lg:col-span-6 print:col-span-6 rounded-xl border border-slate-200 p-4 space-y-3 break-inside-avoid">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-bold uppercase tracking-wider flex items-center gap-1.5" style={{ color: brandColor }}>
              <ShieldAlert className="h-3.5 w-3.5" />
              Findings by Severity
            </h3>
            <span className="text-[11px] text-slate-500">Open vs Resolved</span>
          </div>
          <FindingsSeverityChart data={findingsBySeverity} />
          <div className="grid grid-cols-4 gap-2 pt-1 text-center text-[11px]">
            {findingsBySeverity.map((sev) => (
              <div key={sev.severity} className="rounded border border-slate-200 py-1 px-2">
                <div className="font-bold text-slate-800">{sev.severity}</div>
                <div className="text-slate-600 tabular-nums">
                  {sev.open_count} open / {sev.total_count}
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 5. Critical Risks & 6. High-Priority Findings */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-5 print:grid-cols-12">
        <div className="lg:col-span-6 print:col-span-6 rounded-xl border border-slate-200 p-4 space-y-3 break-inside-avoid">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-bold uppercase tracking-wider flex items-center gap-1.5 text-red-700">
              <AlertTriangle className="h-3.5 w-3.5" />
              5. Critical Risks ({openCriticalCount} Open)
            </h3>
            <span className="text-[11px] text-slate-500">
              {criticalSummary.resolved_count} resolved
            </span>
          </div>

          {criticalRisks.length === 0 ? (
            <div className="rounded-lg border border-dashed border-emerald-200 bg-emerald-50/40 p-4 text-xs text-emerald-800">
              No critical risks identified in the selected scope.
            </div>
          ) : (
            <ul className="space-y-2.5">
              {criticalRisks.map((risk) => (
                <li
                  key={risk.id}
                  className="rounded-lg border border-red-200 bg-red-50/40 p-3 space-y-1"
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-bold text-slate-900">{risk.title}</span>
                    <Badge
                      variant="outline"
                      className={`text-[10px] shrink-0 ${SEVERITY_BADGE_MAP[risk.severity]}`}
                    >
                      {risk.status}
                    </Badge>
                  </div>
                  <p className="text-[11px] text-slate-600">{risk.business_impact}</p>
                  <p className="text-[11px] text-slate-800">
                    <strong>Action:</strong> {risk.recommendation}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="lg:col-span-6 print:col-span-6 rounded-xl border border-slate-200 p-4 space-y-3 break-inside-avoid">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-bold uppercase tracking-wider" style={{ color: brandColor }}>
              6. High-Priority Findings ({highFindings.length})
            </h3>
            <span className="text-[11px] text-slate-500">DPDP Statutory Controls</span>
          </div>

          {highFindings.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-200 p-4 text-xs text-slate-600">
              No high-priority findings recorded in the selected scope.
            </div>
          ) : (
            <ul className="space-y-2">
              {highFindings.slice(0, 6).map((item) => (
                <li
                  key={item.id}
                  className="rounded-lg border border-slate-200 p-2.5 space-y-1"
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-semibold text-slate-900">{item.title}</span>
                    <Badge
                      variant="outline"
                      className={`text-[10px] shrink-0 ${SEVERITY_BADGE_MAP[item.severity]}`}
                    >
                      {item.status}
                    </Badge>
                  </div>
                  <div className="text-[11px] text-slate-500">{item.dpdp_control_category}</div>
                  <p className="text-[11px] text-slate-700">{item.recommendation}</p>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>

      {/* 7. Compliance Tasks, 8. Consent & Request Status, 9. Breach Readiness */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-5 print:grid-cols-12">
        {/* 7. Compliance Tasks */}
        <div className="lg:col-span-4 print:col-span-4 rounded-xl border border-slate-200 p-4 space-y-2 break-inside-avoid">
          <h3 className="text-xs font-bold uppercase tracking-wider" style={{ color: brandColor }}>
            7. Compliance Tasks
          </h3>
          <TaskCompletionChart tasks={tasks} brandColor={brandColor} />
          <div className="grid grid-cols-2 gap-1.5 text-[11px] text-slate-700">
            <div className="rounded bg-slate-50 px-2.5 py-1.5 flex justify-between">
              <span>Completed</span>
              <strong className="tabular-nums">{tasks.completed_tasks}</strong>
            </div>
            <div className="rounded bg-slate-50 px-2.5 py-1.5 flex justify-between">
              <span>In Progress</span>
              <strong className="tabular-nums">{tasks.in_progress_tasks}</strong>
            </div>
            <div className="rounded bg-slate-50 px-2.5 py-1.5 flex justify-between">
              <span>To Do</span>
              <strong className="tabular-nums">{tasks.todo_tasks}</strong>
            </div>
            <div className="rounded bg-slate-50 px-2.5 py-1.5 flex justify-between">
              <span>Overdue</span>
              <strong className="tabular-nums text-red-700">{tasks.overdue_tasks}</strong>
            </div>
          </div>
        </div>

        {/* 8. Consent and Request Status */}
        <div className="lg:col-span-4 print:col-span-4 rounded-xl border border-slate-200 p-4 space-y-3 break-inside-avoid">
          <h3 className="text-xs font-bold uppercase tracking-wider flex items-center gap-1.5" style={{ color: brandColor }}>
            <UserCheck className="h-3.5 w-3.5" />
            8. Consent &amp; Request Status
          </h3>

          <div className="rounded-lg border border-slate-200 p-3 space-y-1.5">
            <div className="flex items-center justify-between text-xs font-semibold">
              <span className="flex items-center gap-1">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                Consent Register
              </span>
              <span className="tabular-nums">{ops.consent.active_rate}% active</span>
            </div>
            <div className="grid grid-cols-3 gap-1 text-[11px] text-slate-600 pt-1">
              <div>
                Total: <strong className="text-slate-900">{ops.consent.total_records}</strong>
              </div>
              <div>
                Granted: <strong className="text-emerald-700">{ops.consent.granted_count}</strong>
              </div>
              <div>
                Withdrawn: <strong className="text-red-700">{ops.consent.withdrawn_count}</strong>
              </div>
            </div>
          </div>

          <div className="rounded-lg border border-slate-200 p-3 space-y-1.5">
            <div className="flex items-center justify-between text-xs font-semibold">
              <span>Data Subject Requests</span>
              <span className="tabular-nums">{ops.requests.sla_compliance_rate}% SLA</span>
            </div>
            <div className="grid grid-cols-2 gap-1.5 text-[11px] text-slate-600 pt-1">
              <div>
                Total: <strong className="text-slate-900">{ops.requests.total_requests}</strong>
              </div>
              <div>
                Open: <strong className="text-slate-900">{ops.requests.open_requests}</strong>
              </div>
              <div>
                Completed: <strong className="text-emerald-700">{ops.requests.completed_requests}</strong>
              </div>
              <div>
                Overdue: <strong className="text-red-700">{ops.requests.overdue_requests}</strong>
              </div>
            </div>
          </div>
        </div>

        {/* 9. Breach Readiness */}
        <div className="lg:col-span-4 print:col-span-4 rounded-xl border border-slate-200 p-4 space-y-3 break-inside-avoid">
          <h3 className="text-xs font-bold uppercase tracking-wider flex items-center gap-1.5" style={{ color: brandColor }}>
            <AlertOctagon className="h-3.5 w-3.5" />
            9. Breach Readiness
          </h3>

          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-700">Playbook Status</span>
              <Badge
                variant="outline"
                className={
                  breach.playbook_status === "APPROVED"
                    ? "bg-emerald-100 text-emerald-800 border-emerald-300"
                    : "bg-amber-100 text-amber-900 border-amber-300"
                }
              >
                {breach.playbook_status}
              </Badge>
            </div>
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-700">Control Score</span>
              <span className="font-bold tabular-nums">
                {breach.breach_score}/{breach.breach_max_score} ({breach.readiness_status})
              </span>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-1.5 text-[11px] text-slate-700">
            <div className="rounded bg-slate-50 px-2.5 py-1.5 flex justify-between">
              <span>Total Incidents</span>
              <strong className="tabular-nums">{breach.total_incidents}</strong>
            </div>
            <div className="rounded bg-slate-50 px-2.5 py-1.5 flex justify-between">
              <span>Open / Active</span>
              <strong className="tabular-nums">
                {breach.open_incidents + breach.investigating_incidents}
              </strong>
            </div>
            <div className="rounded bg-slate-50 px-2.5 py-1.5 flex justify-between">
              <span>Overdue 72h</span>
              <strong className="tabular-nums text-red-700">{breach.overdue_72h_count}</strong>
            </div>
            <div className="rounded bg-slate-50 px-2.5 py-1.5 flex justify-between">
              <span>Affected Subjects</span>
              <strong className="tabular-nums">{breach.total_affected_subjects}</strong>
            </div>
          </div>
        </div>
      </section>

      {/* 10. Recommended 30-Day Action Plan */}
      <section className="rounded-xl border border-slate-200 p-4 space-y-3 break-inside-avoid">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-bold uppercase tracking-wider flex items-center gap-1.5" style={{ color: brandColor }}>
            <CalendarClock className="h-3.5 w-3.5" />
            10. Recommended 30-Day Action Plan
          </h3>
          <span className="text-[11px] text-slate-500">
            Deterministic compliance remediation roadmap
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-xs">
            <thead>
              <tr className="border-b bg-slate-50 text-left text-[11px] text-slate-600">
                <th className="py-2 px-2.5 font-semibold">Timeline</th>
                <th className="py-2 px-2.5 font-semibold">Priority</th>
                <th className="py-2 px-2.5 font-semibold">Action &amp; Rationale</th>
                <th className="py-2 px-2.5 font-semibold">DPDP Control</th>
                <th className="py-2 px-2.5 font-semibold">Suggested Owner</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {actionPlan.map((step, index) => (
                <tr key={`${step.phase}-${index}`} className="align-top">
                  <td className="py-2 px-2.5 whitespace-nowrap">
                    <Badge
                      variant="outline"
                      className={`text-[10px] ${PHASE_BADGE_MAP[step.phase] || ""}`}
                    >
                      {step.phase.replace("DAYS_", "Days ").replace("_", "–")}
                    </Badge>
                  </td>
                  <td className="py-2 px-2.5 whitespace-nowrap">
                    <Badge
                      variant="outline"
                      className={`text-[10px] ${SEVERITY_BADGE_MAP[step.priority] || ""}`}
                    >
                      {step.priority}
                    </Badge>
                  </td>
                  <td className="py-2 px-2.5">
                    <div className="font-semibold text-slate-900">{step.title}</div>
                    <div className="text-[11px] text-slate-600 mt-0.5">{step.rationale}</div>
                  </td>
                  <td className="py-2 px-2.5 text-[11px] text-slate-600">{step.dpdp_reference}</td>
                  <td className="py-2 px-2.5 text-[11px] font-medium text-slate-700 whitespace-nowrap">
                    {step.owner_role}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* 11. Disclaimer */}
      <footer className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-xs text-amber-950">
        <strong>11. Disclaimer:</strong> {disclaimer}
      </footer>
    </article>
  );
}
