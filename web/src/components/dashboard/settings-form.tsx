"use client";

import * as React from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2, CheckCircle2, AlertCircle, Building2, Shield, Lock } from "lucide-react";
import { updateCompanySchema, UpdateCompanyInput } from "@/lib/validations/company";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

interface SettingsFormProps {
  initialCompany: {
    id: string;
    name: string;
    industry?: string | null;
    website?: string | null;
    country: string;
    state?: string | null;
    brand_color?: string | null;
    ai_enabled?: boolean;
    dpdp_readiness_score: number;
  };
  userRole: string;
}

export function SettingsForm({ initialCompany, userRole }: SettingsFormProps) {
  const isPrivileged = userRole === "OWNER" || userRole === "ADMIN";
  const [isLoading, setIsLoading] = React.useState(false);
  const [successMessage, setSuccessMessage] = React.useState<string | null>(null);
  const [errorMessage, setErrorMessage] = React.useState<string | null>(null);

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors, isDirty },
    reset,
  } = useForm<UpdateCompanyInput>({
    resolver: zodResolver(updateCompanySchema),
    defaultValues: {
      name: initialCompany.name,
      industry: initialCompany.industry || "",
      website: initialCompany.website || "",
      country: initialCompany.country || "IN",
      state: initialCompany.state || "",
      brand_color: initialCompany.brand_color || "",
      ai_enabled: initialCompany.ai_enabled ?? true,
    },
  });

  const watchedBrandColor = watch("brand_color");
  const watchedAiEnabled = watch("ai_enabled");

  const onSubmit = async (data: UpdateCompanyInput) => {
    if (!isPrivileged) return;
    setIsLoading(true);
    setSuccessMessage(null);
    setErrorMessage(null);

    try {
      const res = await fetch("/api/company", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      });

      const json = await res.json();
      if (!res.ok || !json.success) {
        setErrorMessage(json.error?.message || "Failed to update company settings.");
      } else {
        setSuccessMessage("Company settings successfully updated.");
        reset(data);
      }
    } catch {
      setErrorMessage("Network error: Failed to reach company settings API.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {!isPrivileged && (
        <Alert className="border-amber-500/50 bg-amber-500/10 text-amber-800 dark:text-amber-200">
          <Lock className="h-4 w-4 text-amber-600" />
          <AlertTitle className="text-sm font-semibold">Read-only Workspace Access</AlertTitle>
          <AlertDescription className="text-xs">
            You are logged in as a <strong>MEMBER</strong>. Only <strong>OWNER</strong> and{" "}
            <strong>ADMIN</strong> roles have permissions to edit company settings and billing details.
          </AlertDescription>
        </Alert>
      )}

      {successMessage && (
        <Alert className="border-emerald-500/50 bg-emerald-500/10 text-emerald-800 dark:text-emerald-200">
          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          <AlertDescription className="text-sm">{successMessage}</AlertDescription>
        </Alert>
      )}

      {errorMessage && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription className="text-sm">{errorMessage}</AlertDescription>
        </Alert>
      )}

      <form onSubmit={handleSubmit(onSubmit)}>
        <Card className="border shadow-sm">
          <CardHeader>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Building2 className="h-5 w-5 text-emerald-600" />
                <CardTitle className="text-lg">Company Profile & Fiduciary Details</CardTitle>
              </div>
              <Badge variant="outline" className="text-xs">
                Tenant ID: {initialCompany.id.slice(0, 8)}...
              </Badge>
            </div>
            <CardDescription className="text-xs">
              Manage your company information, jurisdiction, and statutory entity profile under DPDP Act, 2023.
            </CardDescription>
          </CardHeader>

          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="name">
                  Company Name <span className="text-destructive">*</span>
                </Label>
                <Input
                  id="name"
                  placeholder="Acme FinTech Ltd."
                  disabled={!isPrivileged || isLoading}
                  {...register("name")}
                />
                {errors.name && (
                  <p className="text-xs text-destructive">{errors.name.message}</p>
                )}
              </div>

              <div className="space-y-2">
                <Label htmlFor="industry">Industry Sector</Label>
                <Input
                  id="industry"
                  placeholder="e.g. Banking, E-Commerce, HealthTech"
                  disabled={!isPrivileged || isLoading}
                  {...register("industry")}
                />
                {errors.industry && (
                  <p className="text-xs text-destructive">{errors.industry.message}</p>
                )}
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="space-y-2 sm:col-span-2">
                <Label htmlFor="website">Official Website</Label>
                <Input
                  id="website"
                  type="url"
                  placeholder="https://example.com"
                  disabled={!isPrivileged || isLoading}
                  {...register("website")}
                />
                {errors.website && (
                  <p className="text-xs text-destructive">{errors.website.message}</p>
                )}
              </div>

              <div className="space-y-2">
                <Label htmlFor="country">Jurisdiction Country</Label>
                <Input
                  id="country"
                  placeholder="IN"
                  disabled={!isPrivileged || isLoading}
                  {...register("country")}
                />
                {errors.country && (
                  <p className="text-xs text-destructive">{errors.country.message}</p>
                )}
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="state">State / Union Territory (India)</Label>
                <Input
                  id="state"
                  placeholder="e.g. Karnataka, Maharashtra, Delhi"
                  disabled={!isPrivileged || isLoading}
                  {...register("state")}
                />
                {errors.state && (
                  <p className="text-xs text-destructive">{errors.state.message}</p>
                )}
              </div>

              <div className="space-y-2">
                <Label>DPDP Readiness Score</Label>
                <div className="flex items-center gap-3 h-10 px-3 rounded-md border bg-muted/40 text-sm">
                  <Shield className="h-4 w-4 text-emerald-600" />
                  <span className="font-bold text-emerald-700 dark:text-emerald-300">
                    {initialCompany.dpdp_readiness_score}% Readiness
                  </span>
                  <span className="text-xs text-muted-foreground ml-auto">
                    Automated metric
                  </span>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="brand_color">Executive Report Brand Color</Label>
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    aria-label="Pick brand color"
                    disabled={!isPrivileged || isLoading}
                    value={
                      watchedBrandColor && /^#[0-9A-Fa-f]{6}$/.test(watchedBrandColor)
                        ? watchedBrandColor
                        : "#059669"
                    }
                    onChange={(e) =>
                      setValue("brand_color", e.target.value, { shouldDirty: true })
                    }
                    className="h-10 w-12 rounded-md border bg-background p-1 cursor-pointer disabled:opacity-50"
                  />
                  <Input
                    id="brand_color"
                    placeholder="#059669"
                    disabled={!isPrivileged || isLoading}
                    {...register("brand_color")}
                  />
                </div>
                {errors.brand_color && (
                  <p className="text-xs text-destructive">{errors.brand_color.message}</p>
                )}
              </div>

              <div className="space-y-2">
                <Label htmlFor="ai_enabled">Controlled AI Assistant</Label>
                <div className="flex items-start gap-3 rounded-md border p-3 bg-muted/20">
                  <input
                    id="ai_enabled"
                    type="checkbox"
                    disabled={!isPrivileged || isLoading}
                    checked={Boolean(watchedAiEnabled)}
                    onChange={(e) =>
                      setValue("ai_enabled", e.target.checked, { shouldDirty: true })
                    }
                    className="mt-0.5 h-4 w-4 rounded border-input accent-emerald-600 cursor-pointer"
                  />
                  <div className="space-y-0.5">
                    <span className="text-xs font-semibold block">
                      {watchedAiEnabled ? "AI Guidance Enabled" : "AI Guidance Disabled"}
                    </span>
                    <span className="text-[11px] text-muted-foreground block">
                      Helps explain findings, improve document drafts, and suggest remediation steps using masked metadata only (never sends raw PII).
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </CardContent>

          {isPrivileged && (
            <CardFooter className="flex justify-end border-t pt-4">
              <Button
                type="submit"
                disabled={isLoading || !isDirty}
                className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs gap-2"
              >
                {isLoading && <Loader2 className="h-4 w-4 animate-spin" />}
                Save Changes
              </Button>
            </CardFooter>
          )}
        </Card>
      </form>
    </div>
  );
}
