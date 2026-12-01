"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Download,
  History,
  Languages,
  Loader2,
  Save,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

import { AiDisclaimerBanner } from "@/components/ai/ai-disclaimer";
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
} from "@/lib/document-labels";
import {
  AiGenerateDocumentResponse,
  DocumentDetailRecord,
  DocumentExportFormat,
  DocumentLanguage,
  DocumentStatus,
  DocumentVersionRecord,
} from "@/types";

interface DiffLine {
  kind: "same" | "added" | "removed";
  text: string;
}

function computeSimpleLineDiff(older: string, newer: string): DiffLine[] {
  const oldLines = older.split(/\r?\n/);
  const newLines = newer.split(/\r?\n/);
  const oldSet = new Set(oldLines);
  const newSet = new Set(newLines);
  const result: DiffLine[] = [];

  for (const line of oldLines) {
    if (!newSet.has(line)) {
      result.push({ kind: "removed", text: line });
    }
  }
  for (const line of newLines) {
    if (oldSet.has(line)) {
      result.push({ kind: "same", text: line });
    } else {
      result.push({ kind: "added", text: line });
    }
  }
  return result;
}

export function DocumentEditorClient({ documentId }: { documentId: string }) {
  const [doc, setDoc] = useState<DocumentDetailRecord | null>(null);
  const [title, setTitle] = useState<string>("");
  const [content, setContent] = useState<string>("");
  const [changeSummary, setChangeSummary] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(true);
  const [saving, setSaving] = useState<boolean>(false);
  const [exporting, setExporting] = useState<DocumentExportFormat | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [compareVersion, setCompareVersion] =
    useState<DocumentVersionRecord | null>(null);
  const [aiEnabled, setAiEnabled] = useState<boolean>(true);
  const [improving, setImproving] = useState<boolean>(false);
  const [aiDraft, setAiDraft] = useState<AiGenerateDocumentResponse | null>(null);
  const [aiError, setAiError] = useState<string | null>(null);

  const loadDocument = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [res, compRes] = await Promise.all([
        fetch(`/api/documents/${documentId}`, { cache: "no-store" }),
        fetch("/api/company", { cache: "no-store" }).catch(() => null),
      ]);
      const json = (await res.json()) as {
        success: boolean;
        data?: DocumentDetailRecord;
        error?: { message?: string };
      };
      if (!res.ok || !json.success || !json.data) {
        throw new Error(json.error?.message || "Compliance document not found.");
      }
      setDoc(json.data);
      setTitle(json.data.title);
      setContent(json.data.content);
      if (json.data.versions.length > 1) {
        setCompareVersion(json.data.versions[1]);
      } else {
        setCompareVersion(null);
      }

      if (compRes && compRes.ok) {
        try {
          const compJson = (await compRes.json()) as {
            success?: boolean;
            data?: { ai_enabled?: boolean };
          };
          if (compJson.success && typeof compJson.data?.ai_enabled === "boolean") {
            setAiEnabled(compJson.data.ai_enabled);
          }
        } catch {
          // ignore optional company metadata parse errors
        }
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load document.");
    } finally {
      setLoading(false);
    }
  }, [documentId]);

  useEffect(() => {
    void loadDocument();
  }, [loadDocument]);

  const applyPatch = async (
    payload: Record<string, unknown>,
    feedback: string
  ) => {
    setSaving(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const res = await fetch(`/api/documents/${documentId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const json = (await res.json()) as {
        success: boolean;
        data?: DocumentDetailRecord;
        error?: { message?: string };
      };
      if (!res.ok || !json.success || !json.data) {
        throw new Error(json.error?.message || "Failed to update document.");
      }
      setDoc(json.data);
      setTitle(json.data.title);
      setContent(json.data.content);
      setChangeSummary("");
      if (json.data.versions.length > 1) {
        setCompareVersion(json.data.versions[1]);
      }
      setSuccessMsg(feedback);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to save changes.");
    } finally {
      setSaving(false);
    }
  };

  const handleSaveDraft = async (e: React.FormEvent) => {
    e.preventDefault();
    await applyPatch(
      {
        title: title.trim(),
        content,
        change_summary: changeSummary.trim() || "Manual draft edit",
      },
      "Saved new document version."
    );
  };

  const handleLanguageChange = async (newLanguage: DocumentLanguage) => {
    if (!doc || doc.language === newLanguage) return;
    await applyPatch(
      {
        language: newLanguage,
        regenerate_on_language_change: true,
        change_summary: `Switched language to ${DOCUMENT_LANGUAGE_LABELS[newLanguage]}`,
      },
      `Language switched to ${DOCUMENT_LANGUAGE_LABELS[newLanguage]} and new version created.`
    );
  };

  const handleStatusTransition = async (newStatus: DocumentStatus) => {
    await applyPatch(
      {
        status: newStatus,
        change_summary:
          newStatus === "REVIEW"
            ? "Marked draft as reviewed"
            : "Approved compliance document",
      },
      newStatus === "REVIEW"
        ? "Document marked as reviewed."
        : "Document approved."
    );
  };

  const handleExport = async (format: DocumentExportFormat) => {
    setExporting(format);
    setError(null);
    try {
      const res = await fetch(`/api/documents/${documentId}/export`, {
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
      setError(err instanceof Error ? err.message : "Export failed.");
    } finally {
      setExporting(null);
    }
  };

  const handleImproveDocument = async () => {
    if (!doc) return;
    setImproving(true);
    setAiError(null);
    try {
      const res = await fetch("/api/ai/generate-document", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_id: doc.id,
          document_type: doc.type,
          language: doc.language,
          current_content: content,
        }),
      });
      const json = (await res.json()) as {
        success: boolean;
        data?: AiGenerateDocumentResponse;
        error?: { message?: string };
      };
      if (!res.ok || !json.success || !json.data) {
        throw new Error(
          json.error?.message || "Unable to generate AI document improvements."
        );
      }
      setAiDraft(json.data);
    } catch (err: unknown) {
      setAiError(
        err instanceof Error ? err.message : "Failed to improve document."
      );
    } finally {
      setImproving(false);
    }
  };

  const handleApplyAiDraft = () => {
    if (!aiDraft) return;
    setTitle(aiDraft.improved_title);
    setContent(aiDraft.improved_content);
    setChangeSummary("Applied AI plain-language draft improvement for review");
    setAiDraft(null);
    setSuccessMsg(
      "AI draft applied to the editor. Review carefully and save a new version when ready."
    );
  };

  const diffLines = useMemo(() => {
    if (!doc || !compareVersion) return [];
    return computeSimpleLineDiff(compareVersion.content, doc.content);
  }, [doc, compareVersion]);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <Loader2 className="h-6 w-6 animate-spin text-emerald-600" />
        <span className="ml-2 text-sm text-muted-foreground">
          Loading document draft and version history...
        </span>
      </div>
    );
  }

  if (!doc) {
    return (
      <div className="space-y-4 max-w-4xl">
        <Link
          href="/dashboard/documents"
          className={buttonVariants({ variant: "outline", size: "sm", className: "gap-1.5" })}
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Documents
        </Link>
        <Alert variant="destructive">
          <AlertTitle>Document unavailable</AlertTitle>
          <AlertDescription>{error || "This document could not be found."}</AlertDescription>
        </Alert>
      </div>
    );
  }

  const statusMeta = DOCUMENT_STATUS_BADGE[doc.status];
  const isDirty = title !== doc.title || content !== doc.content;

  return (
    <div className="space-y-6 max-w-6xl">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="space-y-1">
          <Link
            href="/dashboard/documents"
            className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            All Compliance Documents
          </Link>
          <div className="flex flex-wrap items-center gap-2 pt-1">
            <h1 className="text-2xl font-extrabold tracking-tight">{doc.title}</h1>
            <Badge variant="outline" className={statusMeta.className}>
              {statusMeta.label}
            </Badge>
            <Badge variant="secondary" className="text-[11px]">
              {DOCUMENT_TYPE_LABELS[doc.type]}
            </Badge>
            <Badge variant="outline" className="font-mono text-[11px]">
              v{doc.current_version}
            </Badge>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            disabled={exporting !== null}
            onClick={() => void handleExport("markdown")}
            className="text-xs gap-1.5"
          >
            <Download className="h-3.5 w-3.5" />
            {exporting === "markdown" ? "Exporting..." : "Markdown"}
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={exporting !== null}
            onClick={() => void handleExport("html")}
            className="text-xs gap-1.5"
          >
            <Download className="h-3.5 w-3.5" />
            {exporting === "html" ? "Exporting..." : "HTML"}
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={exporting !== null}
            onClick={() => void handleExport("pdf")}
            className="text-xs gap-1.5"
          >
            <Download className="h-3.5 w-3.5" />
            {exporting === "pdf" ? "Exporting..." : "PDF"}
          </Button>
        </div>
      </div>

      <Alert className="border-amber-300 bg-amber-50/70 text-amber-950 dark:bg-amber-950/30 dark:text-amber-200 dark:border-amber-800">
        <AlertTriangle className="h-4 w-4 text-amber-600" />
        <AlertTitle className="text-xs font-semibold uppercase tracking-wide">
          Disclaimer — Draft Only (Not Legal Advice)
        </AlertTitle>
        <AlertDescription className="text-xs mt-1">
          {doc.disclaimer || DOCUMENT_DISCLAIMER_TEXT}
        </AlertDescription>
      </Alert>

      {error && (
        <Alert variant="destructive">
          <AlertTitle>Update Error</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {successMsg && (
        <Alert className="border-emerald-300 bg-emerald-50 text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          <AlertDescription className="text-xs font-medium">
            {successMsg}
          </AlertDescription>
        </Alert>
      )}

      {/* Workflow & Language Toolbar */}
      <Card>
        <CardContent className="p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
              <Languages className="h-4 w-4" />
              <span>Document Language:</span>
            </div>
            <div className="inline-flex rounded-md border p-0.5 bg-muted/30">
              {(["EN", "TA"] as DocumentLanguage[]).map((lang) => (
                <Button
                  key={lang}
                  type="button"
                  size="sm"
                  variant={doc.language === lang ? "default" : "ghost"}
                  disabled={saving}
                  onClick={() => void handleLanguageChange(lang)}
                  className={
                    doc.language === lang
                      ? "bg-emerald-600 hover:bg-emerald-700 text-white h-7 text-xs"
                      : "h-7 text-xs"
                  }
                >
                  {DOCUMENT_LANGUAGE_LABELS[lang]}
                </Button>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={!aiEnabled || improving}
              title={
                aiEnabled
                  ? "Improve clarity and alignment using masked inventory metadata"
                  : "AI assistant is disabled in Workspace Settings"
              }
              onClick={() => void handleImproveDocument()}
              className="text-xs gap-1.5 border-indigo-200 text-indigo-700 hover:bg-indigo-50 dark:border-indigo-800 dark:text-indigo-300"
            >
              {improving ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Sparkles className="h-3.5 w-3.5" />
              )}
              {improving ? "Improving..." : "Improve this document"}
            </Button>
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={saving || doc.status === "REVIEW"}
              onClick={() => void handleStatusTransition("REVIEW")}
              className="text-xs gap-1.5"
            >
              <CheckCircle2 className="h-3.5 w-3.5 text-blue-600" />
              Mark as Reviewed
            </Button>
            <Button
              type="button"
              size="sm"
              disabled={saving || doc.status === "APPROVED"}
              onClick={() => void handleStatusTransition("APPROVED")}
              className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs gap-1.5"
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              Approve Draft
            </Button>
          </div>
        </CardContent>
      </Card>

      {aiError && (
        <Alert variant="destructive">
          <AlertTriangle className="h-4 w-4" />
          <AlertTitle>AI Assistant Error</AlertTitle>
          <AlertDescription className="text-xs">{aiError}</AlertDescription>
        </Alert>
      )}

      {aiDraft && (
        <Card className="border-indigo-300 bg-indigo-50/40 dark:border-indigo-900 dark:bg-indigo-950/20">
          <CardHeader className="pb-3">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
              <CardTitle className="text-base flex items-center gap-2 text-indigo-950 dark:text-indigo-200">
                <Sparkles className="h-4 w-4 text-indigo-600" />
                AI-Improved Draft Suggestion (For Review)
              </CardTitle>
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => setAiDraft(null)}
                  className="text-xs"
                >
                  Dismiss
                </Button>
                <Button
                  type="button"
                  size="sm"
                  onClick={handleApplyAiDraft}
                  className="bg-indigo-600 hover:bg-indigo-700 text-white text-xs"
                >
                  Apply to Editor
                </Button>
              </div>
            </div>
            <CardDescription className="text-xs">
              Review the suggested improvements below before applying them to your draft.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            {aiDraft.improvement_notes.length > 0 && (
              <div className="space-y-1">
                <p className="font-semibold text-foreground">What was improved:</p>
                <ul className="list-disc pl-5 space-y-0.5 text-muted-foreground">
                  {aiDraft.improvement_notes.map((note, idx) => (
                    <li key={idx}>{note}</li>
                  ))}
                </ul>
              </div>
            )}
            <pre className="whitespace-pre-wrap rounded-md border bg-background p-3 font-mono text-[11px] max-h-64 overflow-y-auto">
              {aiDraft.improved_content}
            </pre>
            <AiDisclaimerBanner
              disclaimer={aiDraft.disclaimer}
              modelName={aiDraft.model_name}
              tokenUsage={aiDraft.token_usage}
              latencyMs={aiDraft.latency_ms}
            />
          </CardContent>
        </Card>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Editor Column */}
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="text-base">Edit Document Draft</CardTitle>
            <CardDescription className="text-xs">
              Edit Markdown content directly. Saving automatically creates an immutable
              version snapshot.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={(e) => void handleSaveDraft(e)} className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="editor-title">Title</Label>
                <Input
                  id="editor-title"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  required
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="editor-content">Draft Content (Markdown)</Label>
                <textarea
                  id="editor-content"
                  rows={20}
                  value={content}
                  onChange={(e) => setContent(e.target.value)}
                  className="w-full rounded-md border border-input bg-background px-3 py-2 text-xs font-mono leading-relaxed focus:outline-none focus:ring-2 focus:ring-emerald-600"
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="change-summary">Version Change Note (Optional)</Label>
                <Input
                  id="change-summary"
                  value={changeSummary}
                  onChange={(e) => setChangeSummary(e.target.value)}
                  placeholder="e.g., Added grievance officer details and updated retention SLA"
                />
              </div>

              <div className="flex items-center justify-between pt-1">
                <span className="text-xs text-muted-foreground">
                  {isDirty ? "Unsaved edits" : "All changes saved"}
                </span>
                <Button
                  type="submit"
                  size="sm"
                  disabled={saving || !isDirty}
                  className="bg-emerald-600 hover:bg-emerald-700 text-white gap-1.5 text-xs"
                >
                  {saving ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Save className="h-3.5 w-3.5" />
                  )}
                  Save New Version
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>

        {/* Version History Column */}
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-base flex items-center gap-2">
                <History className="h-4 w-4 text-emerald-600" />
                Version History ({doc.versions.length})
              </CardTitle>
              <CardDescription className="text-xs">
                Select any earlier version to inspect changes against the current draft.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5 max-h-[360px] overflow-y-auto">
              {doc.versions.map((ver) => {
                const isSelected = compareVersion?.id === ver.id;
                return (
                  <button
                    key={ver.id}
                    type="button"
                    onClick={() => setCompareVersion(ver)}
                    className={`w-full text-left rounded-lg border p-3 transition-colors ${
                      isSelected
                        ? "border-emerald-500 bg-emerald-50/50 dark:bg-emerald-950/30"
                        : "hover:bg-muted/40"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold font-mono">
                        v{ver.version_number}
                      </span>
                      <div className="flex items-center gap-1.5">
                        <Badge variant="outline" className="text-[10px]">
                          {ver.language}
                        </Badge>
                        <Badge variant="secondary" className="text-[10px]">
                          {ver.status}
                        </Badge>
                      </div>
                    </div>
                    <p className="text-xs text-foreground mt-1">
                      {ver.change_summary || "Document snapshot"}
                    </p>
                    <p className="text-[11px] text-muted-foreground mt-0.5">
                      {new Date(ver.created_at).toLocaleString()}
                    </p>
                  </button>
                );
              })}
            </CardContent>
          </Card>

          {compareVersion && (
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">
                  Changes: v{compareVersion.version_number} → Current (v
                  {doc.current_version})
                </CardTitle>
              </CardHeader>
              <CardContent className="max-h-[300px] overflow-y-auto">
                <div className="font-mono text-[11px] space-y-0.5">
                  {diffLines
                    .filter((d) => d.kind !== "same")
                    .slice(0, 80)
                    .map((d, idx) => (
                      <div
                        key={idx}
                        className={
                          d.kind === "added"
                            ? "bg-emerald-100/70 text-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-200 px-1.5 py-0.5 rounded"
                            : "bg-red-100/70 text-red-900 dark:bg-red-950/50 dark:text-red-200 px-1.5 py-0.5 rounded"
                        }
                      >
                        {d.kind === "added" ? "+ " : "- "}
                        {d.text || " "}
                      </div>
                    ))}
                  {diffLines.every((d) => d.kind === "same") && (
                    <p className="text-xs text-muted-foreground font-sans">
                      No content text differences between v
                      {compareVersion.version_number} and v{doc.current_version}.
                    </p>
                  )}
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
