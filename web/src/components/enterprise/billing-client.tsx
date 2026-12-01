"use client";

import * as React from "react";
import { CreditCard, CheckCircle2, AlertCircle, Loader2, Receipt } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";

interface PlanItem {
  tier: "STARTER" | "GROWTH" | "BUSINESS" | "ENTERPRISE";
  name: string;
  monthlyPriceInr: number;
  monthlyPriceUsd: number;
  entitlements: {
    maxUsers: number;
    maxDataSources: number;
    maxScansPerMonth: number;
    ssoScim: boolean;
  };
}

interface InvoiceItem {
  id: string;
  invoice_number: string;
  currency: string;
  total_minor: number;
  gst_rate_pct: number;
  status: string;
  issued_at: string;
}

export function BillingClient() {
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [success, setSuccess] = React.useState<string | null>(null);
  const [catalog, setCatalog] = React.useState<PlanItem[]>([]);
  const [currentTier, setCurrentTier] = React.useState<string>("STARTER");
  const [invoices, setInvoices] = React.useState<InvoiceItem[]>([]);
  const [updatingTier, setUpdatingTier] = React.useState<string | null>(null);

  const loadBilling = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/billing");
      const json = await res.json();
      if (!res.ok || !json.success) {
        setError(json.error?.message || "Failed to load billing details.");
      } else {
        setCatalog(json.data.catalog || []);
        setCurrentTier(json.data.subscription?.tier || "STARTER");
        setInvoices(json.data.invoices || []);
      }
    } catch {
      setError("Network error loading billing data.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void loadBilling();
  }, [loadBilling]);

  const selectPlan = async (tier: PlanItem["tier"]) => {
    setUpdatingTier(tier);
    setError(null);
    setSuccess(null);
    try {
      const res = await fetch("/api/billing", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tier, provider: "RAZORPAY" }),
      });
      const json = await res.json();
      if (!res.ok || !json.success) {
        setError(json.error?.message || "Plan update failed.");
      } else {
        setSuccess(`Workspace upgraded to ${tier} plan with GST invoice generated.`);
        await loadBilling();
      }
    } catch {
      setError("Network error updating plan.");
    } finally {
      setUpdatingTier(null);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-16 text-muted-foreground">
        <Loader2 className="h-5 w-5 animate-spin mr-2" />
        Loading subscription & GST invoices...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {error && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertTitle>Billing Notice</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      {success && (
        <Alert className="border-emerald-300 bg-emerald-50/40 dark:bg-emerald-950/20">
          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          <AlertTitle>Subscription Updated</AlertTitle>
          <AlertDescription>{success}</AlertDescription>
        </Alert>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {catalog.map((plan) => {
          const isCurrent = plan.tier === currentTier;
          return (
            <Card key={plan.tier} className={isCurrent ? "border-emerald-500 ring-1 ring-emerald-500" : ""}>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle className="text-base">{plan.name}</CardTitle>
                  {isCurrent && <Badge className="bg-emerald-600 text-white">Active</Badge>}
                </div>
                <CardDescription>
                  ₹{plan.monthlyPriceInr.toLocaleString("en-IN")}/mo • \${plan.monthlyPriceUsd}/mo
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <ul className="space-y-1 text-muted-foreground">
                  <li>Up to {plan.entitlements.maxUsers} users</li>
                  <li>Up to {plan.entitlements.maxDataSources} data sources</li>
                  <li>{plan.entitlements.maxScansPerMonth} scans / month</li>
                  <li>SSO / SCIM: {plan.entitlements.ssoScim ? "Included" : "Upgrade"}</li>
                </ul>
                <Button
                  size="sm"
                  disabled={isCurrent || updatingTier !== null}
                  onClick={() => selectPlan(plan.tier)}
                  className="w-full bg-emerald-600 hover:bg-emerald-700 text-white"
                >
                  {updatingTier === plan.tier && <Loader2 className="h-3.5 w-3.5 mr-1.5 animate-spin" />}
                  {isCurrent ? "Current Plan" : `Switch to ${plan.name}`}
                </Button>
              </CardContent>
            </Card>
          );
        })}
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base flex items-center gap-2">
            <Receipt className="h-4 w-4 text-emerald-600" />
            GST Invoices & Payment History
          </CardTitle>
        </CardHeader>
        <CardContent>
          {invoices.length === 0 ? (
            <div className="text-xs text-muted-foreground flex items-center gap-2 py-4">
              <CreditCard className="h-4 w-4" />
              No invoices issued yet. Trial or Starter workspace active.
            </div>
          ) : (
            <div className="space-y-2">
              {invoices.map((inv) => (
                <div key={inv.id} className="flex items-center justify-between border rounded-md p-3 text-xs">
                  <div>
                    <p className="font-semibold">{inv.invoice_number}</p>
                    <p className="text-muted-foreground">
                      {new Date(inv.issued_at).toLocaleDateString()} • GST {inv.gst_rate_pct}%
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="font-semibold">
                      {inv.currency} {(inv.total_minor / 100).toFixed(2)}
                    </p>
                    <Badge variant="outline">{inv.status}</Badge>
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
