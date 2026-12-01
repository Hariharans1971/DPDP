"use client";

import * as React from "react";
import { Shield, Flag, Loader2, AlertCircle, CheckCircle2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";

interface TenantRow {
  id: string;
  name: string;
  tenant_status: string;
  plan_tier: string;
  data_residency: string;
  user_count: number;
}

interface FlagRow {
  key: string;
  description: string | null;
  enabled: boolean;
}

export function AdminConsoleClient() {
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [success, setSuccess] = React.useState<string | null>(null);
  const [tenants, setTenants] = React.useState<TenantRow[]>([]);
  const [flags, setFlags] = React.useState<FlagRow[]>([]);

  const loadAdmin = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/admin/tenants");
      const json = await res.json();
      if (!res.ok || !json.success) {
        setError(json.error?.message || "Forbidden: SUPER_ADMIN access required.");
      } else {
        setTenants(json.data.tenants || []);
        setFlags(json.data.flags || []);
      }
    } catch {
      setError("Failed to load Trident Admin Console.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void loadAdmin();
  }, [loadAdmin]);

  const toggleTenantStatus = async (companyId: string, nextStatus: string) => {
    setError(null);
    setSuccess(null);
    const res = await fetch("/api/admin/tenants", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ company_id: companyId, tenant_status: nextStatus }),
    });
    const json = await res.json();
    if (!res.ok || !json.success) {
      setError(json.error?.message || "Failed to update tenant status.");
    } else {
      setSuccess(`Tenant ${companyId} updated to ${nextStatus}.`);
      await loadAdmin();
    }
  };

  const toggleFlag = async (flag: FlagRow) => {
    setError(null);
    setSuccess(null);
    const res = await fetch("/api/admin/flags", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ key: flag.key, enabled: !flag.enabled }),
    });
    const json = await res.json();
    if (!res.ok || !json.success) {
      setError(json.error?.message || "Failed to update feature flag.");
    } else {
      setSuccess(`Feature flag '${flag.key}' set to ${!flag.enabled}.`);
      await loadAdmin();
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-16 text-muted-foreground">
        <Loader2 className="h-5 w-5 animate-spin mr-2" />
        Loading Trident Platform Operations...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {error && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertTitle>Access / Error</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      {success && (
        <Alert className="border-emerald-300 bg-emerald-50/40 dark:bg-emerald-950/20">
          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          <AlertTitle>Admin Action Audited</AlertTitle>
          <AlertDescription>{success}</AlertDescription>
        </Alert>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="text-base flex items-center gap-2">
            <Shield className="h-4 w-4 text-emerald-600" />
            All Client Workspaces ({tenants.length})
          </CardTitle>
          <CardDescription>Suspend, reactivate, and inspect tenant plan/residency status.</CardDescription>
        </CardHeader>
        <CardContent>
          {tenants.length === 0 ? (
            <p className="text-xs text-muted-foreground">No tenants available.</p>
          ) : (
            <div className="space-y-2">
              {tenants.map((t) => (
                <div key={t.id} className="flex flex-wrap items-center justify-between gap-2 border rounded-md p-3 text-xs">
                  <div>
                    <p className="font-semibold">{t.name}</p>
                    <p className="text-muted-foreground">
                      Plan: {t.plan_tier} • Region: {t.data_residency} • Users: {t.user_count}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant="outline">{t.tenant_status}</Badge>
                    {t.tenant_status !== "SUSPENDED" ? (
                      <Button size="sm" variant="outline" onClick={() => toggleTenantStatus(t.id, "SUSPENDED")}>
                        Suspend
                      </Button>
                    ) : (
                      <Button size="sm" onClick={() => toggleTenantStatus(t.id, "ACTIVE")}>
                        Reactivate
                      </Button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base flex items-center gap-2">
            <Flag className="h-4 w-4 text-emerald-600" />
            Platform Feature Flags
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {flags.map((f) => (
            <div key={f.key} className="flex items-center justify-between border rounded-md p-3 text-xs">
              <div>
                <p className="font-semibold">{f.key}</p>
                <p className="text-muted-foreground">{f.description || "Platform capability flag"}</p>
              </div>
              <Button size="sm" variant="outline" onClick={() => toggleFlag(f)}>
                {f.enabled ? "Disable" : "Enable"}
              </Button>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
