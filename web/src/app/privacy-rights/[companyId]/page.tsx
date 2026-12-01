"use client";

import * as React from "react";
import { ShieldCheck, CheckCircle2, AlertCircle, Loader2, Languages } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";

export default function PrivacyRightsPortalPage({
  params,
}: {
  params: { companyId: string };
}) {
  const [lang, setLang] = React.useState<"EN" | "TA">("EN");
  const [name, setName] = React.useState("");
  const [email, setEmail] = React.useState("");
  const [requestType, setRequestType] = React.useState("ERASURE");
  const [notes, setNotes] = React.useState("");
  const [otp, setOtp] = React.useState("");
  const [otpSent, setOtpSent] = React.useState(false);
  const [demoOtpHint, setDemoOtpHint] = React.useState<string | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);
  const [receipt, setReceipt] = React.useState<{ receipt_id: string; due_date: string } | null>(null);

  const handleRequestOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await fetch(`/api/privacy-rights/${params.companyId}/otp`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
      });
      const json = await res.json();
      if (!res.ok || !json.success) {
        setErrorMsg(json.error?.message || "Could not send verification OTP.");
      } else {
        setOtpSent(true);
        if (json.data?.demo_otp) {
          setDemoOtpHint(json.data.demo_otp);
        }
      }
    } catch {
      setErrorMsg("Network error while requesting OTP.");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmitRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await fetch(`/api/privacy-rights/${params.companyId}/submit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          requester_name: name,
          email,
          otp,
          request_type: requestType,
          notes: notes || undefined,
        }),
      });
      const json = await res.json();
      if (!res.ok || !json.success) {
        setErrorMsg(json.error?.message || "Failed to verify OTP or submit request.");
      } else {
        setReceipt({
          receipt_id: json.data.receipt_id,
          due_date: json.data.due_date,
        });
      }
    } catch {
      setErrorMsg("Network error while submitting request.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 py-10 px-4">
      <div className="max-w-xl mx-auto space-y-6">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-6 w-6 text-emerald-600" />
            <h1 className="text-xl font-bold">
              {lang === "EN"
                ? "Data Principal Rights Portal (DPDP Act)"
                : "தரவு முதன்மையாளர் உரிமைகள் தளம்"}
            </h1>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => setLang(lang === "EN" ? "TA" : "EN")}
            className="gap-1.5"
          >
            <Languages className="h-4 w-4" />
            {lang === "EN" ? "தமிழ்" : "English"}
          </Button>
        </div>

        {errorMsg && (
          <Alert variant="destructive">
            <AlertCircle className="h-4 w-4" />
            <AlertTitle>Error</AlertTitle>
            <AlertDescription>{errorMsg}</AlertDescription>
          </Alert>
        )}

        {receipt ? (
          <Card className="border-emerald-300 bg-emerald-50/40 dark:bg-emerald-950/20">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-emerald-700 dark:text-emerald-400">
                <CheckCircle2 className="h-5 w-5" />
                {lang === "EN" ? "Request Recorded" : "கோரிக்கை பதிவு செய்யப்பட்டது"}
              </CardTitle>
              <CardDescription>
                {lang === "EN"
                  ? "Your OTP-verified privacy request has been logged for statutory SLA processing."
                  : "உங்கள் OTP சரிபார்க்கப்பட்ட கோரிக்கை பதிவு செய்யப்பட்டுள்ளது."}
              </CardDescription>
            </CardHeader>
            <CardContent className="text-sm space-y-2">
              <p>
                <strong>Receipt ID:</strong> <code>{receipt.receipt_id}</code>
              </p>
              <p>
                <strong>Target SLA Date:</strong> {new Date(receipt.due_date).toLocaleDateString()}
              </p>
            </CardContent>
          </Card>
        ) : (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                {lang === "EN"
                  ? "Submit Access, Correction, Erasure, or Grievance Request"
                  : "அணுகல், திருத்தம், நீக்கம் அல்லது புகார் கோரிக்கை"}
              </CardTitle>
              <CardDescription>
                {lang === "EN"
                  ? "Step 1: Verify your email via 6-digit OTP. Step 2: Submit your statutory request."
                  : "படி 1: மின்னஞ்சல் OTP சரிபார்க்கவும். படி 2: கோரிக்கையைச் சமர்ப்பிக்கவும்."}
              </CardDescription>
            </CardHeader>
            <CardContent>
              {!otpSent ? (
                <form onSubmit={handleRequestOtp} className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="dpName">{lang === "EN" ? "Full Name" : "முழு பெயர்"}</Label>
                    <Input
                      id="dpName"
                      required
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      placeholder="Priya Nair"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="dpEmail">{lang === "EN" ? "Registered Email" : "மின்னஞ்சல்"}</Label>
                    <Input
                      id="dpEmail"
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="priya@example.in"
                    />
                  </div>
                  <Button type="submit" disabled={loading} className="w-full bg-emerald-600 hover:bg-emerald-700 text-white">
                    {loading && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
                    {lang === "EN" ? "Send Verification OTP" : "OTP குறியீடு அனுப்பு"}
                  </Button>
                </form>
              ) : (
                <form onSubmit={handleSubmitRequest} className="space-y-4">
                  {demoOtpHint && (
                    <Alert>
                      <AlertTitle>Development OTP Preview</AlertTitle>
                      <AlertDescription>
                        Use verification code: <strong>{demoOtpHint}</strong>
                      </AlertDescription>
                    </Alert>
                  )}
                  <div className="space-y-2">
                    <Label htmlFor="dpOtp">6-Digit OTP</Label>
                    <Input
                      id="dpOtp"
                      required
                      value={otp}
                      onChange={(e) => setOtp(e.target.value)}
                      placeholder="123456"
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="dpType">{lang === "EN" ? "Request Type" : "கோரிக்கை வகை"}</Label>
                    <select
                      id="dpType"
                      value={requestType}
                      onChange={(e) => setRequestType(e.target.value)}
                      className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                    >
                      <option value="ERASURE">Erasure / Right to Delete</option>
                      <option value="ACCESS">Access / Data Summary</option>
                      <option value="CORRECTION">Correction / Update</option>
                      <option value="PORTABILITY">Data Portability</option>
                      <option value="GRIEVANCE">Grievance Redressal</option>
                    </select>
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="dpNotes">{lang === "EN" ? "Additional Details (No raw Aadhaar/PAN)" : "கூடுதல் விவரங்கள்"}</Label>
                    <Input
                      id="dpNotes"
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                      placeholder="Optional context for DPO review"
                    />
                  </div>
                  <Button type="submit" disabled={loading} className="w-full bg-emerald-600 hover:bg-emerald-700 text-white">
                    {loading && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
                    {lang === "EN" ? "Verify OTP & Submit Request" : "சரிபார்த்து சமர்ப்பிக்கவும்"}
                  </Button>
                </form>
              )}
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
