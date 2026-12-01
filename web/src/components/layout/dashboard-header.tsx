"use client";

import Link from "next/link";
import { useSession, signOut } from "next-auth/react";
import { ShieldCheck, LogOut, Building2, User, Menu, Bell } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

interface DashboardHeaderProps {
  onMobileMenuToggle?: () => void;
}

export function DashboardHeader({ onMobileMenuToggle }: DashboardHeaderProps) {
  const { data: session } = useSession();

  const userRole = session?.user?.role || "MEMBER";
  const companyName = session?.user?.companyName || "Company Workspace";

  const getRoleBadgeVariant = (role: string) => {
    switch (role) {
      case "OWNER":
        return "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300 border-emerald-300";
      case "ADMIN":
        return "bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300 border-blue-300";
      default:
        return "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300 border-slate-300";
    }
  };

  return (
    <header className="sticky top-0 z-40 flex h-16 w-full items-center justify-between border-b bg-background/95 backdrop-blur px-4 sm:px-6 print:hidden">
      <div className="flex items-center gap-3">
        {onMobileMenuToggle && (
          <Button
            variant="ghost"
            size="icon"
            className="lg:hidden"
            onClick={onMobileMenuToggle}
            aria-label="Toggle navigation menu"
          >
            <Menu className="h-5 w-5" />
          </Button>
        )}

        <Link href="/dashboard" className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-600 text-white shadow">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <span className="font-bold text-lg hidden sm:inline-block">
            DPDP<span className="text-emerald-600">Ready</span>
          </span>
        </Link>

        {/* Company Workspace Badge */}
        <div className="flex items-center gap-1.5 rounded-full border bg-muted/40 px-3 py-1 text-xs font-medium text-foreground">
          <Building2 className="h-3.5 w-3.5 text-emerald-600" />
          <span className="max-w-[140px] sm:max-w-[220px] truncate" title={companyName}>
            {companyName}
          </span>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <Button variant="ghost" size="icon" className="hidden sm:flex text-muted-foreground">
          <Bell className="h-4 w-4" />
        </Button>

        {/* User Info & Role Badge */}
        <div className="flex items-center gap-2.5 border-l pl-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300 font-semibold text-xs border border-emerald-200">
            {session?.user?.name ? (
              session.user.name
                .split(" ")
                .map((n) => n[0])
                .slice(0, 2)
                .join("")
                .toUpperCase()
            ) : (
              <User className="h-4 w-4" />
            )}
          </div>
          <div className="hidden md:flex flex-col text-left">
            <div className="flex items-center gap-1.5">
              <span className="text-xs font-semibold text-foreground leading-tight">
                {session?.user?.name || "User"}
              </span>
              <Badge
                variant="outline"
                className={`text-[9px] px-1.5 py-0 uppercase font-bold ${getRoleBadgeVariant(
                  userRole
                )}`}
              >
                {userRole}
              </Badge>
            </div>
            <span className="text-[11px] text-muted-foreground truncate max-w-[160px]">
              {session?.user?.email || ""}
            </span>
          </div>
        </div>

        <Button
          variant="outline"
          size="sm"
          onClick={() => signOut({ callbackUrl: "/login" })}
          className="text-xs gap-1.5 text-muted-foreground hover:text-destructive"
        >
          <LogOut className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Logout</span>
        </Button>
      </div>
    </header>
  );
}
