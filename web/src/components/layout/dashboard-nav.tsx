"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Database,
  Layers,
  ShieldAlert,
  CheckSquare,
  FileText,
  BarChart3,
  Settings,
  Users,
  CheckCircle2,
  UserCheck,
  AlertOctagon,
  Plug,
  CreditCard,
  Shield,
} from "lucide-react";
import { cn } from "@/lib/utils";

interface DashboardNavProps {
  onItemClick?: () => void;
  className?: string;
  role?: string;
}

export const navItems = [
  {
    title: "Overview",
    href: "/dashboard/overview",
    icon: LayoutDashboard,
  },
  {
    title: "Data Sources",
    href: "/dashboard/data-sources",
    icon: Database,
  },
  {
    title: "Data Inventory",
    href: "/dashboard/data-inventory",
    icon: Layers,
  },
  {
    title: "Findings",
    href: "/dashboard/findings",
    icon: ShieldAlert,
  },
  {
    title: "Tasks",
    href: "/dashboard/tasks",
    icon: CheckSquare,
  },
  {
    title: "Documents",
    href: "/dashboard/documents",
    icon: FileText,
  },
  {
    title: "Consent",
    href: "/dashboard/consent",
    icon: CheckCircle2,
  },
  {
    title: "Data Requests",
    href: "/dashboard/requests",
    icon: UserCheck,
  },
  {
    title: "Breaches",
    href: "/dashboard/breaches",
    icon: AlertOctagon,
  },
  {
    title: "Reports",
    href: "/dashboard/reports",
    icon: BarChart3,
  },
  {
    title: "Enterprise GRC",
    href: "/dashboard/enterprise",
    icon: Plug,
  },
  {
    title: "Billing",
    href: "/dashboard/billing",
    icon: CreditCard,
  },
  {
    title: "Team",
    href: "/dashboard/team",
    icon: Users,
  },
  {
    title: "Settings",
    href: "/dashboard/settings",
    icon: Settings,
  },
];

export function DashboardNav({ onItemClick, className, role }: DashboardNavProps) {
  const pathname = usePathname();

  return (
    <aside
      className={cn(
        "flex flex-col border-r bg-muted/10 p-4 space-y-6 h-full",
        className
      )}
    >
      <div className="space-y-1">
        <div className="flex items-center justify-between px-3 mb-2">
          <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
            DPDP Workspace
          </p>
          {role && (
            <span
              className={cn(
                "text-[10px] font-bold px-1.5 py-0.5 rounded uppercase tracking-wider",
                role === "OWNER"
                  ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300 border border-emerald-300"
                  : role === "ADMIN"
                  ? "bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300 border border-blue-300"
                  : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
              )}
            >
              {role}
            </span>
          )}
        </div>

        <nav className="space-y-1">
          {[
            ...navItems,
            ...(role === "SUPER_ADMIN"
              ? [{ title: "Trident Admin", href: "/dashboard/admin", icon: Shield }]
              : []),
          ].map((item) => {
            const Icon = item.icon;
            const isActive =
              pathname === item.href ||
              (item.href === "/dashboard/overview" && pathname === "/dashboard") ||
              (item.href !== "/dashboard/overview" && pathname.startsWith(item.href));

            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={onItemClick}
                className={cn(
                  "flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition-all group",
                  isActive
                    ? "bg-emerald-600 text-white shadow-sm"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                )}
              >
                <div className="flex items-center gap-3">
                  <Icon
                    className={cn(
                      "h-4 w-4 transition-colors",
                      isActive ? "text-white" : "text-muted-foreground group-hover:text-foreground"
                    )}
                  />
                  <span>{item.title}</span>
                </div>
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="mt-auto border rounded-xl p-4 bg-card/60 shadow-xs space-y-2">
        <div className="flex items-center gap-1.5 text-xs font-semibold text-foreground">
          <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
          <span>DPDP Act Compliance</span>
        </div>
        <p className="text-[11px] text-muted-foreground leading-relaxed">
          Digital Personal Data Protection Act compliance active for Indian jurisdiction.
        </p>
      </div>
    </aside>
  );
}
