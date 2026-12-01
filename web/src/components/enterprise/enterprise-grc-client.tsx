"use client";

import * as React from "react";
import { Building, Plug, ShieldAlert, Code2, Loader2, AlertCircle, CheckCircle2, ExternalLink, Lock, Bot, Scale } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";

interface Processor {
  id: string;
  name: string;
  purpose: string;
  data_categories: string[];
  location: string;
  dpa_signed: boolean;
  risk_rating: string;
}

interface RiskItem {
  id: string;
  title: string;
  category: string;
  likelihood: number;
  impact: number;
  residual_score: number;
  status: string;
}

interface ConnectorItem {
  id: string;
  provider: string;
  name: string;
  status: string;
  scopes: string[];
}

interface DetectiveFinding {
  code: string;
  title: string;
  severity: string;
  resource: string;
  dpdp_reference: string;
  recommended_action: string;
}

interface EvidenceEntry {
  id: string;
  control_code: string;
  title: string;
  verification_method: string;
  entry_hash: string;
}

interface AiToolItem {
  id: string;
  name: string;
  vendor: string;
  approval_status: string;
  pii_redaction_enforced: boolean;
  risk_level: string;
}

interface RegulatoryItem {
  id: string;
  name: string;
  kind: string;
  jurisdiction: string;
  effective_date: string;
}

export function EnterpriseGrcClient({ companyId }: { companyId: string }) {
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [success, setSuccess] = React.useState<string | null>(null);
  const [processors, setProcessors] = React.useState<Processor[]>([]);
  const [risks, setRisks] = React.useState<RiskItem[]>([]);
  const [connectors, setConnectors] = React.useState<ConnectorItem[]>([]);
  const [providers, setProviders] = React.useState<string[]>([]);
  const [detectiveFindings, setDetectiveFindings] = React.useState<DetectiveFinding[]>([]);
  const [evidenceChain, setEvidenceChain] = React.useState<EvidenceEntry[]>([]);
  const [chainValid, setChainValid] = React.useState(true);
  const [aiTools, setAiTools] = React.useState<AiToolItem[]>([]);
  const [frameworks, setFrameworks] = React.useState<RegulatoryItem[]>([]);
  const [aiToolName, setAiToolName] = React.useState("");

  const [procName, setProcName] = React.useState("");
  const [procPurpose, setProcPurpose] = React.useState("");
  const [riskTitle, setRiskTitle] = React.useState("");
  const [connProvider, setConnProvider] = React.useState("ZOHO_CRM");
  const [connName, setConnName] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);

  const loadAll = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [pRes, rRes, cRes, gRes] = await Promise.all([
        fetch("/api/enterprise/processors"),
        fetch("/api/enterprise/risks"),
        fetch("/api/enterprise/connectors"),
        fetch("/api/enterprise/governance"),
      ]);
      const [pJson, rJson, cJson, gJson] = await Promise.all([
        pRes.json(),
        rRes.json(),
        cRes.json(),
        gRes.json(),
      ]);
      if (pJson.success && Array.isArray(pJson.data)) setProcessors(pJson.data);
      if (rJson.success && Array.isArray(rJson.data)) setRisks(rJson.data);
      if (cJson.success) {
        setConnectors(Array.isArray(cJson.data?.connectors) ? cJson.data.connectors : []);
        setProviders(Array.isArray(cJson.data?.supported_providers) ? cJson.data.supported_providers : []);
      }
      if (gJson.success && gJson.data) {
        setDetectiveFindings(Array.isArray(gJson.data.detective_findings) ? gJson.data.detective_findings : []);
        setEvidenceChain(Array.isArray(gJson.data.evidence_chain) ? gJson.data.evidence_chain : []);
        setChainValid(gJson.data.chain_integrity?.valid ?? true);
        setAiTools(Array.isArray(gJson.data.ai_tools) ? gJson.data.ai_tools : []);
        setFrameworks(Array.isArray(gJson.data.regulatory_catalogue) ? gJson.data.regulatory_catalogue : []);
      }
    } catch {
      setError("Failed to load Enterprise GRC & Connector data.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const addProcessor = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await fetch("/api/enterprise/processors", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: procName,
          purpose: procPurpose,
          data_categories: ["CONTACT", "IDENTITY"],
          location: "IN",
          dpa_signed: true,
        }),
      });
      const json = await res.json();
      if (!res.ok || !json.success) {
        setError(json.error?.message || "Failed to add processor.");
      } else {
        setProcessors((prev) => [json.data, ...prev]);
        setProcName("");
        setProcPurpose("");
        setSuccess("Third-party processor registered.");
      }
    } catch {
      setError("Network error creating processor.");
    } finally {
      setSubmitting(false);
    }
  };

  const addRisk = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await fetch("/api/enterprise/risks", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: riskTitle,
          category: "DPDP_GOVERNANCE",
          likelihood: 3,
          impact: 4,
        }),
      });
      const json = await res.json();
      if (!res.ok || !json.success) {
        setError(json.error?.message || "Failed to log risk item.");
      } else {
        setRisks((prev) => [json.data, ...prev]);
        setRiskTitle("");
        setSuccess("Risk register item added.");
      }
    } catch {
      setError("Network error creating risk item.");
    } finally {
      setSubmitting(false);
    }
  };

  const addConnector = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await fetch("/api/enterprise/connectors", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          provider: connProvider,
          name: connName,
        }),
      });
      const json = await res.json();
      if (!res.ok || !json.success) {
        setError(json.error?.message || "Failed to connect integration.");
      } else {
        setConnectors((prev) => [json.data, ...prev]);
        setConnName("");
        setSuccess("Connector configured with metadata minimization.");
      }
    } catch {
      setError("Network error configuring connector.");
    } finally {
      setSubmitting(false);
    }
  };

  const embedSnippet = `<script src="${typeof window !== "undefined" ? window.location.origin : "http://localhost:3000"}/api/widget/${companyId}?format=js" async></script>`;

  if (loading) {
    return (
      <div className="flex items-center justify-center py-16 text-muted-foreground">
        <Loader2 className="h-5 w-5 animate-spin mr-2" />
        Loading Enterprise GRC & Connectors...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {error && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertTitle>Error</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      {success && (
        <Alert className="border-emerald-300 bg-emerald-50/40 dark:bg-emerald-950/20">
          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          <AlertTitle>Updated</AlertTitle>
          <AlertDescription>{success}</AlertDescription>
        </Alert>
      )}

      {/* Bilingual Consent SDK & Public Rights Portal */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base flex items-center gap-2">
            <Code2 className="h-4 w-4 text-emerald-600" />
            Bilingual Consent Widget SDK & Data Principal Rights Portal
          </CardTitle>
          <CardDescription>
            Embed the English + Tamil DPDP consent banner on any website and share your OTP-verified Data Principal Rights Portal.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 text-xs">
          <div>
            <Label className="text-xs">Website Embed Snippet</Label>
            <pre className="mt-1 p-3 rounded-md bg-muted overflow-x-auto">{embedSnippet}</pre>
          </div>
          <div className="flex items-center gap-2">
            <a
              href={`/privacy-rights/${companyId}`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 text-emerald-700 hover:underline font-medium"
            >
              Open Public Data Principal Rights Portal (/privacy-rights/{companyId})
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          </div>
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Third-Party Processor Register */}
        <Card>
          <CardHeader>
            <CardTitle className="text-base flex items-center gap-2">
              <Building className="h-4 w-4 text-emerald-600" />
              Third-Party Processor Register
            </CardTitle>
            <CardDescription>Track DPDP Section 8 Data Processors and DPA status.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <form onSubmit={addProcessor} className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              <Input
                placeholder="Processor (e.g. Razorpay)"
                value={procName}
                onChange={(e) => setProcName(e.target.value)}
                required
              />
              <Input
                placeholder="Purpose (e.g. Payments)"
                value={procPurpose}
                onChange={(e) => setProcPurpose(e.target.value)}
                required
              />
              <Button type="submit" size="sm" disabled={submitting} className="sm:col-span-2 bg-emerald-600 hover:bg-emerald-700 text-white">
                Add Processor
              </Button>
            </form>
            {processors.length === 0 ? (
              <p className="text-xs text-muted-foreground">No third-party processors registered yet.</p>
            ) : (
              <div className="space-y-2">
                {processors.map((p) => (
                  <div key={p.id} className="flex items-center justify-between border rounded-md p-2.5 text-xs">
                    <div>
                      <p className="font-semibold">{p.name}</p>
                      <p className="text-muted-foreground">{p.purpose} • {p.location}</p>
                    </div>
                    <Badge variant="outline">{p.dpa_signed ? "DPA Signed" : "DPA Pending"}</Badge>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Risk Register */}
        <Card>
          <CardHeader>
            <CardTitle className="text-base flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-amber-600" />
              Privacy Risk Register
            </CardTitle>
            <CardDescription>Score likelihood x impact and track DPDP mitigation plans.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <form onSubmit={addRisk} className="flex gap-2">
              <Input
                placeholder="Risk title (e.g. Unencrypted legacy export)"
                value={riskTitle}
                onChange={(e) => setRiskTitle(e.target.value)}
                required
              />
              <Button type="submit" size="sm" disabled={submitting} className="bg-emerald-600 hover:bg-emerald-700 text-white">
                Log Risk
              </Button>
            </form>
            {risks.length === 0 ? (
              <p className="text-xs text-muted-foreground">No risks logged yet.</p>
            ) : (
              <div className="space-y-2">
                {risks.map((r) => (
                  <div key={r.id} className="flex items-center justify-between border rounded-md p-2.5 text-xs">
                    <div>
                      <p className="font-semibold">{r.title}</p>
                      <p className="text-muted-foreground">{r.category}</p>
                    </div>
                    <Badge variant="outline">Score {r.residual_score}/25</Badge>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Connectors */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base flex items-center gap-2">
            <Plug className="h-4 w-4 text-emerald-600" />
            Enterprise Connectors ({providers.length} Supported Providers)
          </CardTitle>
          <CardDescription>
            Connect CRM, workspace, billing, and schema sources with encrypted credential storage.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <form onSubmit={addConnector} className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <select
              value={connProvider}
              onChange={(e) => setConnProvider(e.target.value)}
              className="flex h-9 rounded-md border border-input bg-background px-3 py-1 text-sm"
            >
              {(providers.length ? providers : ["ZOHO_CRM", "SALESFORCE", "GOOGLE_WORKSPACE", "MICROSOFT_365"]).map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
            <Input
              placeholder="Connection label"
              value={connName}
              onChange={(e) => setConnName(e.target.value)}
              required
            />
            <Button type="submit" size="sm" disabled={submitting} className="bg-emerald-600 hover:bg-emerald-700 text-white">
              Connect Source
            </Button>
          </form>
          {connectors.length === 0 ? (
            <p className="text-xs text-muted-foreground">No external connectors configured yet.</p>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {connectors.map((c) => (
                <div key={c.id} className="border rounded-md p-3 text-xs space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">{c.name}</span>
                    <Badge variant="outline">{c.status}</Badge>
                  </div>
                  <p className="text-muted-foreground">{c.provider}</p>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Privacy Risk Detective & Hash-Chained Evidence Vault */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle className="text-base flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-rose-600" />
              Privacy Risk Detective ({detectiveFindings.length} Active)
            </CardTitle>
            <CardDescription>
              Automated technical posture checks across inventory, vendor DPAs, Shadow AI, and safeguards.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {detectiveFindings.length === 0 ? (
              <p className="text-emerald-700 font-medium">No automated privacy risk gaps detected.</p>
            ) : (
              detectiveFindings.map((f) => (
                <div key={f.code} className="border rounded-md p-2.5 space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">{f.title}</span>
                    <Badge variant="outline">{f.severity}</Badge>
                  </div>
                  <p className="text-muted-foreground">{f.dpdp_reference} • {f.recommended_action}</p>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle className="text-base flex items-center gap-2">
                <Lock className="h-4 w-4 text-emerald-600" />
                Tamper-Evident Evidence Vault
              </CardTitle>
              <Badge variant="outline">
                {chainValid ? "SHA-256 Chain Verified" : "Chain Mismatch"}
              </Badge>
            </div>
            <CardDescription>
              Cryptographically hash-chained control snapshots (DPDP Rule 6 & Rule 8 1-year log proof).
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={async () => {
                const res = await fetch("/api/enterprise/governance", {
                  method: "POST",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({
                    action: "add_evidence",
                    control_code: "CTRL-AES256-RBAC",
                    title: "Verified AES-256-GCM Encryption & RBAC Snapshot",
                    verification_method: "AUTOMATED_RUNTIME_CHECK",
                    source: "dpdp-ready-crypto",
                  }),
                });
                if (res.ok) {
                  setSuccess("Hash-chained control evidence recorded.");
                  await loadAll();
                }
              }}
            >
              Record Encryption & RBAC Proof
            </Button>
            {evidenceChain.length === 0 ? (
              <p className="text-muted-foreground">No control evidence snapshots recorded yet.</p>
            ) : (
              evidenceChain.slice(0, 4).map((e) => (
                <div key={e.id} className="border rounded-md p-2 space-y-0.5">
                  <p className="font-semibold">{e.control_code}: {e.title}</p>
                  <p className="text-muted-foreground font-mono text-[10px] truncate">
                    hash: {e.entry_hash}
                  </p>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* Shadow AI & Regulatory Intelligence */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle className="text-base flex items-center gap-2">
              <Bot className="h-4 w-4 text-emerald-600" />
              Shadow AI & LLM Privacy Governance
            </CardTitle>
            <CardDescription>
              Track approved vs unapproved AI tools and enforce PII redaction before external prompts.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <form
              className="flex gap-2"
              onSubmit={async (e) => {
                e.preventDefault();
                if (!aiToolName.trim()) return;
                const res = await fetch("/api/enterprise/governance", {
                  method: "POST",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({
                    action: "register_ai_tool",
                    name: aiToolName.trim(),
                    vendor: "External AI",
                    approval_status: "SHADOW_UNAPPROVED",
                    pii_redaction_enforced: false,
                  }),
                });
                if (res.ok) {
                  setAiToolName("");
                  setSuccess("AI tool logged and evaluated by Risk Detective.");
                  await loadAll();
                }
              }}
            >
              <Input
                placeholder="AI tool name (e.g. Unapproved ChatGPT Team)"
                value={aiToolName}
                onChange={(e) => setAiToolName(e.target.value)}
              />
              <Button type="submit" size="sm" className="bg-emerald-600 hover:bg-emerald-700 text-white">
                Register AI
              </Button>
            </form>
            {aiTools.length === 0 ? (
              <p className="text-muted-foreground">No AI tools registered yet.</p>
            ) : (
              aiTools.map((t) => (
                <div key={t.id} className="flex items-center justify-between border rounded-md p-2">
                  <div>
                    <p className="font-semibold">{t.name}</p>
                    <p className="text-muted-foreground">{t.approval_status}</p>
                  </div>
                  <Badge variant="outline">{t.risk_level}</Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base flex items-center gap-2">
              <Scale className="h-4 w-4 text-emerald-600" />
              Regulatory-to-Control Intelligence
            </CardTitle>
            <CardDescription>
              Distinguishes statutory laws (DPDP Rules 2025, CERT-In, GDPR, EU AI Act) from standards (ISO 27001/42001, NIST).
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {frameworks.map((fw) => (
              <div key={fw.id} className="border rounded-md p-2.5 space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">{fw.name}</span>
                  <Badge variant="outline">{fw.kind}</Badge>
                </div>
                <p className="text-muted-foreground">{fw.jurisdiction} • {fw.effective_date}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
