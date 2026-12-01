import Link from "next/link";
import { getServerSession } from "next-auth/next";
import {
  Database,
  Plus,
  FileSpreadsheet,
  Globe,
  ListPlus,
  FileText,
  Clock,
  CheckCircle2,
  AlertCircle,
  ArrowRight,
  Loader2,
  Calendar,
} from "lucide-react";

import { authOptions } from "@/lib/auth";
import { DataSourceService } from "@/lib/services/data-source-service";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export const metadata = {
  title: "Data Sources | DPDP Ready",
  description: "Manage uploaded CSV files, SQL schemas, manual field definitions, and web targets",
};

export default async function DataSourcesPage() {
  const session = await getServerSession(authOptions);
  const companyId = session?.user?.companyId;

  const dataSources = companyId
    ? await DataSourceService.listDataSources(companyId)
    : [];

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "QUEUED":
      case "PENDING":
        return (
          <Badge variant="outline" className="bg-amber-50 text-amber-800 border-amber-300 gap-1 text-[11px]">
            <Clock className="h-3 w-3" />
            Queued
          </Badge>
        );
      case "RUNNING":
      case "SCANNING":
        return (
          <Badge className="bg-blue-600 text-white gap-1 text-[11px]">
            <Loader2 className="h-3 w-3 animate-spin" />
            Scanning
          </Badge>
        );
      case "COMPLETED":
        return (
          <Badge className="bg-emerald-600 text-white gap-1 text-[11px]">
            <CheckCircle2 className="h-3 w-3" />
            Completed
          </Badge>
        );
      case "FAILED":
        return (
          <Badge variant="destructive" className="gap-1 text-[11px]">
            <AlertCircle className="h-3 w-3" />
            Failed
          </Badge>
        );
      default:
        return <Badge variant="secondary" className="text-[11px]">{status}</Badge>;
    }
  };

  const getTypeIcon = (type: string) => {
    switch (type) {
      case "CSV_FILE":
        return <FileSpreadsheet className="h-4 w-4 text-emerald-600" />;
      case "DATABASE_SCHEMA":
        return <Database className="h-4 w-4 text-blue-600" />;
      case "MANUAL_ENTRY":
        return <ListPlus className="h-4 w-4 text-indigo-600" />;
      case "WEBSITE_FORM":
        return <Globe className="h-4 w-4 text-purple-600" />;
      default:
        return <FileText className="h-4 w-4 text-slate-600" />;
    }
  };

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
            Data Sources
          </h1>
          <p className="text-sm text-muted-foreground mt-1">
            Connect data files, SQL schemas, and endpoints for automated DPDP personal data discovery.
          </p>
        </div>

        <Button asChild className="bg-emerald-600 hover:bg-emerald-700 text-white gap-2 text-xs">
          <Link href="/dashboard/data-sources/new">
            <Plus className="h-4 w-4" />
            Add Data Source
          </Link>
        </Button>
      </div>

      {/* Requirement 9: Empty State when no data sources exist */}
      {dataSources.length === 0 ? (
        <Card className="border-dashed border-2">
          <CardHeader className="text-center py-16">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-emerald-50 dark:bg-emerald-950 text-emerald-600 mb-2">
              <Database className="h-7 w-7" />
            </div>
            <CardTitle className="text-xl font-bold">No Data Sources Configured</CardTitle>
            <CardDescription className="max-w-md mx-auto text-xs sm:text-sm mt-1">
              Add a CSV data export, database SQL schema, or manual schema fields to initiate automated PII discovery and compliance scanning.
            </CardDescription>
            <div className="pt-6">
              <Button asChild className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs gap-2">
                <Link href="/dashboard/data-sources/new">
                  <Plus className="h-4 w-4" />
                  Add Your First Data Source
                </Link>
              </Button>
            </div>
          </CardHeader>
        </Card>
      ) : (
        /* Data Sources Grid */
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {dataSources.map((source) => (
            <Card
              key={source.id}
              className="border shadow-xs hover:border-emerald-600/40 hover:shadow-sm transition-all flex flex-col justify-between"
            >
              <CardHeader className="pb-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <div className="p-2 rounded-lg border bg-muted/30">
                      {getTypeIcon(source.type)}
                    </div>
                    <div>
                      <CardTitle className="text-base font-bold leading-tight">
                        {source.name}
                      </CardTitle>
                      <CardDescription className="text-[11px] mt-0.5">
                        {source.type.replace("_", " ")}
                      </CardDescription>
                    </div>
                  </div>
                  {getStatusBadge(source.status)}
                </div>
              </CardHeader>

              <CardContent className="space-y-3 pb-3">
                {source.description && (
                  <p className="text-xs text-muted-foreground line-clamp-2">
                    {source.description}
                  </p>
                )}

                <div className="flex items-center justify-between text-xs text-muted-foreground pt-1 border-t border-border/50">
                  <div className="flex items-center gap-1.5">
                    <Calendar className="h-3.5 w-3.5 text-emerald-600" />
                    <span>{new Date(source.created_at).toLocaleDateString()}</span>
                  </div>
                  <span className="font-mono text-[11px] truncate max-w-[150px]">
                    {source.file_url ? "File attached" : "Manual schema"}
                  </span>
                </div>
              </CardContent>

              <div className="p-4 pt-0">
                <Button
                  asChild
                  variant="outline"
                  size="sm"
                  className="w-full text-xs justify-between group hover:border-emerald-600 hover:text-emerald-700"
                >
                  <Link href={`/dashboard/data-sources/${source.id}`}>
                    <span>View Scan Status & Details</span>
                    <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-1" />
                  </Link>
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
