"use client";

import * as React from "react";
import { KeyRound, CheckCircle2, AlertCircle, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";

export function MfaSecurityCard() {
  const [otpAuthUri, setOtpAuthUri] = React.useState<string | null>(null);
  const [code, setCode] = React.useState("");
  const [enabled, setEnabled] = React.useState(false);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const startEnrollment = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/auth/mfa", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "enroll" }),
      });
      const json = await res.json();
      if (!res.ok || !json.success) {
        setError(json.error?.message || "Failed to initiate MFA enrollment.");
      } else {
        setOtpAuthUri(json.data.otpauth_uri);
      }
    } catch {
      setError("Network error initiating MFA.");
    } finally {
      setLoading(false);
    }
  };

  const verifyEnrollment = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/auth/mfa", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "verify", code }),
      });
      const json = await res.json();
      if (!res.ok || !json.success) {
        setError(json.error?.message || "Invalid 6-digit TOTP code.");
      } else {
        setEnabled(true);
        setOtpAuthUri(null);
      }
    } catch {
      setError("Network error verifying MFA.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base flex items-center gap-2">
          <KeyRound className="h-4 w-4 text-emerald-600" />
          Multi-Factor Authentication (TOTP MFA)
        </CardTitle>
        <CardDescription>
          Protect DPO, Owner, and Admin accounts with RFC 6238 authenticator app codes.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {error && (
          <Alert variant="destructive">
            <AlertCircle className="h-4 w-4" />
            <AlertTitle>MFA Error</AlertTitle>
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        {enabled ? (
          <Alert className="border-emerald-300 bg-emerald-50/40 dark:bg-emerald-950/20">
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
            <AlertTitle>TOTP MFA Enabled</AlertTitle>
            <AlertDescription>Your account is protected with two-factor authentication.</AlertDescription>
          </Alert>
        ) : otpAuthUri ? (
          <form onSubmit={verifyEnrollment} className="space-y-3">
            <div className="text-xs space-y-1">
              <Label>Authenticator Provisioning URI</Label>
              <pre className="p-2 bg-muted rounded text-[11px] overflow-x-auto">{otpAuthUri}</pre>
            </div>
            <div className="flex gap-2">
              <Input
                placeholder="Enter 6-digit code"
                value={code}
                onChange={(e) => setCode(e.target.value)}
                required
              />
              <Button type="submit" disabled={loading} className="bg-emerald-600 hover:bg-emerald-700 text-white">
                {loading && <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />}
                Verify & Enable
              </Button>
            </div>
          </form>
        ) : (
          <Button type="button" variant="outline" onClick={startEnrollment} disabled={loading}>
            {loading && <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />}
            Configure TOTP MFA
          </Button>
        )}
      </CardContent>
    </Card>
  );
}
