"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowRight,
  Download,
  FileText,
  Languages,
  Loader2,
  Plus,
  RefreshCw,
  Sparkles,
} from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  DOCUMENT_DISCLAIMER_TEXT,
  DOCUMENT_LANGUAGE_LABELS,
  DOCUMENT_STATUS_BADGE,
  DOCUMENT_TYPE_LABELS,
  DOCUMENT_TYPE_OPTIONS,
} from "@/lib/document-labels";
import {
  DocumentExportFormat,
  DocumentLanguage,
  DocumentRecord,
  DocumentType,
  ThirdPartyProcessorInput,
} from "@/types";

function parseProcessorsInput(raw: string): ThirdPartyProcessorInput[] {
  return raw
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const [name, purpose, dataShared] = line.split("|").map((s) => s.trim());
      return {
        name: name || "External Vendor",
        purpose: purpose || "Cloud & operational support",
        data_shared: dataShared || "Customer metadata",
        location: "India",
        dpa_signed: false,
      };
    });
}

export function DocumentsClient() {
  const router = useRouter();
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [showGenerator, setShowGenerator] = useState<boolean>(false);

  // Filters
  const [typeFilter, setTypeFilter] = useState<string>("ALL");
  const [languageFilter, setLanguageFilter] = useState<string>("ALL");
  const [statusFilter, setStatusFilter] = useState<string>("ALL");

  // Generator state
  const [docType, setDocType] = useState<DocumentType>("PRIVACY_NOTICE");
  const [language, setLanguage] = useState<DocumentLanguage>("EN");
  const [customTitle, setCustomTitle] = useState<string>("");
  const [grievanceEmail, setGrievanceEmail] = useState<string>("");
  const [retentionPeriod, setRetentionPeriod] = useState<string>(
    "3 years after account closure"
  );
  const [purposesRaw, setPurposesRaw] = useState<string>(
    "Customer onboarding and service delivery\nStatutory KYC and regulatory compliance"
  );
  const [processorsRaw, setProcessorsRaw] = useState<string>("");
  const [generating, setGenerating] = useState<boolean>(false);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);

  const loadDocuments = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/documents", { cache: "no-store" });
      const json = (await res.json()) as {
        success: boolean;
        data?: DocumentRecord[];
        error?: { message?: string };
      };
      if (!res.ok || !json.success || !json.data) {
        throw new Error(json.error?.message || "Failed to load compliance documents.");
      }
      setDocuments(json.data);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Unable to load compliance documents."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDocuments();
  }, [loadDocuments]);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setGenerating(true);
    setError(null);
    try {
      const purposes = purposesRaw
        .split(/\r?\n|,/)
        .map((s) => s.trim())
        .filter(Boolean);
      const processors = parseProcessorsInput(processorsRaw);

      const res = await fetch("/api/documents/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_type: docType,
          language,
          title: customTitle.trim() || undefined,
          grievance_officer_email: grievanceEmail.trim() || undefined,
          purposes: purposes.length > 0 ? purposes : undefined,
          third_party_processors: processors.length > 0 ? processors : undefined,
          retention_settings: retentionPeriod.trim()
            ? { default_period: retentionPeriod.trim() }
            : undefined,
        }),
      });
      const json = (await res.json()) as {
        success: boolean;
        data?: DocumentRecord;
        error?: { message?: string };
      };
      if (!res.ok || !json.success || !json.data) {
        throw new Error(json.error?.message || "Could not generate document draft.");
      }
      router.push(`/dashboard/documents/${json.data.id}`);
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to generate document draft."
      );
    } finally {
      setGenerating(false);
    }
  };

  const handleDownload = async (docId: string, format: DocumentExportFormat) => {
    setDownloadingId(docId);
    setError(null);
    try {
      const res = await fetch(`/api/documents/${docId}/export`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ format }),
      });
      if (!res.ok) {
        throw new Error("Failed to export document.");
      }
      const blob = await res.blob();
      const disposition = res.headers.get("content-disposition") || "";
      const match = disposition.match(/filename="?([^"]+)"?/i);
      const ext = format === "markdown" ? "md" : format;
      const filename = match?.[1] || `dpdp-document.${ext}`;

      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Export download failed.");
    } finally {
      setDownloadingId(null);
    }
  };

  const filtered = documents.filter((doc) => {
    if (typeFilter !== "ALL" && doc.type !== typeFilter) return false;
    if (languageFilter !== "ALL" && doc.language !== languageFilter) return false;
    if (statusFilter !== "ALL" && doc.status !== statusFilter) return false;
    return true;
  });

  return (
    <div className="space-y-6 max-w-6xl">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
            Compliance Documents
          </h1>
          <p className="text-sm text-muted-foreground mt-1">
            Generate editable DPDP compliance drafts from your company profile, detected
            data fields, retention settings, and third-party processors.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => void loadDocuments()}
            disabled={loading}
            className="gap-1.5"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
          <Button
            onClick={() => setShowGenerator((prev) => !prev)}
            className="bg-emerald-600 hover:bg-emerald-700 text-white gap-2 text-xs"
          >
            <Plus className="h-4 w-4" />
            {showGenerator ? "Hide Generator" : "Generate Document"}
          </Button>
        </div>
      </div>

      <Alert className="border-amber-300 bg-amber-50/70 text-amber-950 dark:bg-amber-950/30 dark:text-amber-200 dark:border-amber-800">
        <AlertTriangle className="h-4 w-4 text-amber-600" />
        <AlertTitle className="text-xs font-semibold uppercase tracking-wide">
          Internal Review Notice (Not Legal Advice)
        </AlertTitle>
        <AlertDescription className="text-xs mt-1">
          {DOCUMENT_DISCLAIMER_TEXT}
        </AlertDescription>
      </Alert>

      {error && (
        <Alert variant="destructive">
          <AlertTitle>Action failed</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {showGenerator && (
        <Card className="border-emerald-200 dark:border-emerald-900">
          <CardHeader>
            <CardTitle className="text-lg">Generate Compliance Draft</CardTitle>
            <CardDescription className="text-xs">
              Uses deterministic Jinja2 templates populated with your organization&apos;s
              profile, scanned data inventory, retention policy, and processors.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={(e) => void handleGenerate(e)} className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label htmlFor="doc-type">Document Type</Label>
                  <select
                    id="doc-type"
                    value={docType}
                    onChange={(e) => setDocType(e.target.value as DocumentType)}
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  >
                    {DOCUMENT_TYPE_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label} ({opt.section})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="doc-language">Language</Label>
                  <select
                    id="doc-language"
                    value={language}
                    onChange={(e) => setLanguage(e.target.value as DocumentLanguage)}
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  >
                    <option value="EN">English (EN)</option>
                    <option value="TA">Tamil — தமிழ் (TA)</option>
                  </select>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="doc-title">Custom Title (Optional)</Label>
                  <Input
                    id="doc-title"
                    value={customTitle}
                    onChange={(e) => setCustomTitle(e.target.value)}
                    placeholder="Leave blank for standard DPDP title"
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="grievance-email">
                    Grievance / Privacy Contact Email (Optional)
                  </Label>
                  <Input
                    id="grievance-email"
                    type="email"
                    value={grievanceEmail}
                    onChange={(e) => setGrievanceEmail(e.target.value)}
                    placeholder="privacy@yourcompany.in"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label htmlFor="purposes-input">
                    Processing Purposes (One per line)
                  </Label>
                  <textarea
                    id="purposes-input"
                    rows={3}
                    value={purposesRaw}
                    onChange={(e) => setPurposesRaw(e.target.value)}
                    className="w-full rounded-md border border-input bg-background px-3 py-2 text-xs"
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="processors-input">
                    Third-Party Processors (Optional: Name | Purpose | Data Shared)
                  </Label>
                  <textarea
                    id="processors-input"
                    rows={3}
                    value={processorsRaw}
                    onChange={(e) => setProcessorsRaw(e.target.value)}
                    placeholder="Razorpay | Payment processing | UPI & Billing Metadata"
                    className="w-full rounded-md border border-input bg-background px-3 py-2 text-xs"
                  />
                </div>
              </div>

              <div className="space-y-2 max-w-md">
                <Label htmlFor="retention-period">Default Retention Period</Label>
                <Input
                  id="retention-period"
                  value={retentionPeriod}
                  onChange={(e) => setRetentionPeriod(e.target.value)}
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setShowGenerator(false)}
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  size="sm"
                  disabled={generating}
                  className="bg-emerald-600 hover:bg-emerald-700 text-white gap-2"
                >
                  {generating && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  Generate Editable Draft
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center gap-3">
        <select
          aria-label="Filter by document type"
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="h-9 rounded-md border border-input bg-background px-3 text-xs"
        >
          <option value="ALL">All Document Types</option>
          {DOCUMENT_TYPE_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by language"
          value={languageFilter}
          onChange={(e) => setLanguageFilter(e.target.value)}
          className="h-9 rounded-md border border-input bg-background px-3 text-xs"
        >
          <option value="ALL">All Languages</option>
          <option value="EN">English (EN)</option>
          <option value="TA">Tamil (TA)</option>
        </select>

        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="h-9 rounded-md border border-input bg-background px-3 text-xs"
        >
          <option value="ALL">All Statuses</option>
          <option value="DRAFT">Draft</option>
          <option value="REVIEW">Reviewed</option>
          <option value="APPROVED">Approved</option>
        </select>
      </div>

      {loading ? (
        <div className="flex items-center justify-center py-16">
          <Loader2 className="h-6 w-6 animate-spin text-emerald-600" />
          <span className="ml-2 text-sm text-muted-foreground">
            Loading compliance documents...
          </span>
        </div>
      ) : filtered.length === 0 ? (
        <Card className="border-dashed">
          <CardHeader className="text-center py-12">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-50 dark:bg-emerald-950 text-emerald-600">
              <FileText className="h-6 w-6" />
            </div>
            <CardTitle className="text-lg mt-4">No compliance documents found</CardTitle>
            <CardDescription className="max-w-md mx-auto text-xs mt-1">
              Generate your first Privacy Notice, Consent Text, Retention Policy, Breach
              Checklist, Processing Register, or Data-Subject Request Workflow in English
              or Tamil.
            </CardDescription>
            <div className="pt-4">
              <Button
                size="sm"
                onClick={() => setShowGenerator(true)}
                className="bg-emerald-600 hover:bg-emerald-700 text-white gap-1.5"
              >
                <Plus className="h-4 w-4" />
                Generate First Draft
              </Button>
            </div>
          </CardHeader>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4">
          {filtered.map((doc) => {
            const statusMeta = DOCUMENT_STATUS_BADGE[doc.status];
            return (
              <Card key={doc.id} className="hover:border-emerald-300 transition-colors">
                <CardContent className="p-5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="outline" className={statusMeta.className}>
                        {statusMeta.label}
                      </Badge>
                      <Badge variant="secondary" className="text-[11px]">
                        {DOCUMENT_TYPE_LABELS[doc.type]}
                      </Badge>
                      <Badge variant="outline" className="text-[11px] gap-1">
                        <Languages className="h-3 w-3" />
                        {DOCUMENT_LANGUAGE_LABELS[doc.language]}
                      </Badge>
                      <span className="text-xs font-mono text-muted-foreground">
                        v{doc.current_version}
                      </span>
                    </div>
                    <h2 className="text-base font-bold">{doc.title}</h2>
                    <p className="text-xs text-muted-foreground">
                      Updated {new Date(doc.updated_at).toLocaleString()}
                      {doc.reviewed_at
                        ? ` • Reviewed ${new Date(doc.reviewed_at).toLocaleDateString()}`
                        : ""}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={downloadingId === doc.id}
                      onClick={() => void handleDownload(doc.id, "pdf")}
                      className="text-xs gap-1"
                    >
                      <Download className="h-3.5 w-3.5" />
                      PDF
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={downloadingId === doc.id}
                      onClick={() => void handleDownload(doc.id, "markdown")}
                      className="text-xs gap-1"
                    >
                      <Download className="h-3.5 w-3.5" />
                      MD
                    </Button>
                    <Link
                      href={`/dashboard/documents/${doc.id}`}
                      className={buttonVariants({
                        variant: "outline",
                        size: "sm",
                        className:
                          "text-xs gap-1 border-indigo-200 text-indigo-700 hover:bg-indigo-50 dark:border-indigo-800 dark:text-indigo-300",
                      })}
                    >
                      <Sparkles className="h-3.5 w-3.5" />
                      Improve this document
                    </Link>
                    <Link
                      href={`/dashboard/documents/${doc.id}`}
                      className={buttonVariants({
                        size: "sm",
                        className:
                          "bg-emerald-600 hover:bg-emerald-700 text-white text-xs gap-1",
                      })}
                    >
                      Edit &amp; Versions
                      <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
