"use client";

import * as React from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  ComplianceTasksSummarySection,
  PersonalDataCategoryCount,
  ScoreTrendPoint,
  SeverityCountItem,
} from "@/types";

interface ScoreTrendChartProps {
  data: ScoreTrendPoint[];
  brandColor: string;
}

export function ScoreTrendChart({ data, brandColor }: ScoreTrendChartProps) {
  if (!data || data.length === 0) {
    return (
      <div className="flex h-48 items-center justify-center rounded-lg border border-dashed text-xs text-slate-500">
        No historical trend checkpoints available for this period.
      </div>
    );
  }

  return (
    <div className="h-52 w-full min-w-0">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}>
          <defs>
            <linearGradient id="dpdpScoreFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor={brandColor} stopOpacity={0.28} />
              <stop offset="95%" stopColor={brandColor} stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#64748b" }} />
          <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#64748b" }} />
          <Tooltip
            contentStyle={{
              fontSize: "12px",
              borderRadius: "8px",
              borderColor: "#cbd5e1",
            }}
            formatter={(value: number) => [`${value}/100`, "Readiness Score"]}
          />
          <Area
            type="monotone"
            dataKey="score"
            stroke={brandColor}
            strokeWidth={2.5}
            fill="url(#dpdpScoreFill)"
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

interface FindingsSeverityChartProps {
  data: SeverityCountItem[];
}

export function FindingsSeverityChart({ data }: FindingsSeverityChartProps) {
  const chartData = data.map((item) => ({
    severity: item.severity,
    Open: item.open_count,
    Resolved: item.resolved_count,
  }));

  return (
    <div className="h-52 w-full min-w-0">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={chartData} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis dataKey="severity" tick={{ fontSize: 11, fill: "#64748b" }} />
          <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#64748b" }} />
          <Tooltip
            contentStyle={{
              fontSize: "12px",
              borderRadius: "8px",
              borderColor: "#cbd5e1",
            }}
          />
          <Legend wrapperStyle={{ fontSize: "11px" }} />
          <Bar dataKey="Open" stackId="a" fill="#dc2626" radius={[0, 0, 0, 0]} isAnimationActive={false} />
          <Bar dataKey="Resolved" stackId="a" fill="#10b981" radius={[4, 4, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

interface PersonalDataCategoriesChartProps {
  categories: PersonalDataCategoryCount[];
  brandColor: string;
}

const CATEGORY_PALETTE = [
  "#059669",
  "#0284c7",
  "#d97706",
  "#7c3aed",
  "#dc2626",
  "#64748b",
];

export function PersonalDataCategoriesChart({
  categories,
  brandColor,
}: PersonalDataCategoriesChartProps) {
  if (!categories || categories.length === 0) {
    return (
      <div className="flex h-52 items-center justify-center rounded-lg border border-dashed text-xs text-slate-500">
        No personal-data categories mapped yet. Connect and scan a data source.
      </div>
    );
  }

  const palette = [brandColor, ...CATEGORY_PALETTE.filter((c) => c !== brandColor)];

  return (
    <div className="h-52 w-full min-w-0">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={categories}
          layout="vertical"
          margin={{ top: 4, right: 18, left: 12, bottom: 0 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: "#64748b" }} />
          <YAxis
            type="category"
            dataKey="label"
            width={132}
            tick={{ fontSize: 10.5, fill: "#334155" }}
          />
          <Tooltip
            contentStyle={{
              fontSize: "12px",
              borderRadius: "8px",
              borderColor: "#cbd5e1",
            }}
            formatter={(value: number) => [`${value} field(s)`, "Detected Fields"]}
          />
          <Bar dataKey="field_count" radius={[0, 4, 4, 0]} isAnimationActive={false}>
            {categories.map((entry, idx) => (
              <Cell key={entry.category_key} fill={palette[idx % palette.length]} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

interface TaskCompletionChartProps {
  tasks: ComplianceTasksSummarySection;
  brandColor: string;
}

export function TaskCompletionChart({ tasks, brandColor }: TaskCompletionChartProps) {
  const remaining = Math.max(0, tasks.total_tasks - tasks.completed_tasks);
  const pieData =
    tasks.total_tasks > 0
      ? [
          { name: "Completed", value: tasks.completed_tasks, color: brandColor },
          { name: "Remaining", value: remaining, color: "#e2e8f0" },
        ]
      : [{ name: "No Tasks", value: 1, color: "#e2e8f0" }];

  return (
    <div className="relative h-44 w-full min-w-0 flex items-center justify-center">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={pieData}
            dataKey="value"
            nameKey="name"
            cx="50%"
            cy="50%"
            innerRadius={48}
            outerRadius={66}
            startAngle={90}
            endAngle={-270}
            stroke="none"
            isAnimationActive={false}
          >
            {pieData.map((entry) => (
              <Cell key={entry.name} fill={entry.color} />
            ))}
          </Pie>
          <Tooltip
            contentStyle={{
              fontSize: "12px",
              borderRadius: "8px",
              borderColor: "#cbd5e1",
            }}
          />
        </PieChart>
      </ResponsiveContainer>
      <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-2xl font-extrabold tabular-nums text-slate-900">
          {tasks.completion_rate}%
        </span>
        <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
          Completed
        </span>
      </div>
    </div>
  );
}
