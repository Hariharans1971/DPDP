import Link from "next/link";
import {
  ShieldCheck,
  Search,
  FileCheck2,
  Lock,
  ArrowRight,
  Database,
  Cpu,
  Layers,
  CheckCircle2,
  Scale,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Navbar } from "@/components/layout/navbar";
import { Footer } from "@/components/layout/footer";

export default function LandingPage() {
  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />

      <main className="flex-1">
        {/* Hero Section */}
        <section className="relative overflow-hidden py-20 md:py-32 bg-gradient-to-b from-emerald-50/50 via-background to-background dark:from-emerald-950/10">
          <div className="container relative z-10 flex flex-col items-center text-center space-y-6 max-w-4xl">
            <Badge variant="outline" className="border-emerald-600/30 text-emerald-700 bg-emerald-50/80 px-3 py-1">
              Aligned with Digital Personal Data Protection Act, 2023
            </Badge>

            <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl md:text-6xl text-foreground">
              Automated DPDP Compliance for Modern Indian Enterprises
            </h1>

            <p className="text-lg text-muted-foreground md:text-xl max-w-2xl leading-relaxed">
              Discover personal data assets across your databases, orchestrate verified consent lifecycles, and fulfill Data Principal rights before statutory audits begin.
            </p>

            <div className="flex flex-col sm:flex-row gap-4 pt-4 w-full sm:w-auto">
              <Link href="/signup">
                <Button size="lg" className="w-full sm:w-auto gap-2 bg-emerald-600 hover:bg-emerald-700 text-white shadow-lg">
                  Get Started Free
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <Link href="/login">
                <Button size="lg" variant="outline" className="w-full sm:w-auto">
                  View Demo Dashboard
                </Button>
              </Link>
            </div>

            <div className="pt-8 flex flex-wrap justify-center items-center gap-6 text-xs text-muted-foreground">
              <div className="flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                <span>Section 4-9 Consent Governance</span>
              </div>
              <div className="flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                <span>Section 8 Breach Readiness</span>
              </div>
              <div className="flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                <span>Zero Data Vendor Lock-in</span>
              </div>
            </div>
          </div>
        </section>

        {/* Feature Highlights */}
        <section id="features" className="py-20 border-t bg-muted/20">
          <div className="container space-y-12">
            <div className="text-center space-y-3 max-w-2xl mx-auto">
              <h2 className="text-3xl font-bold tracking-tight">Enterprise Pillars for DPDP Readiness</h2>
              <p className="text-sm text-muted-foreground">
                Engineered for Data Fiduciaries and Significant Data Fiduciaries (SDFs) across Fintech, Healthcare, and SaaS.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <Card className="hover:shadow-md transition-shadow">
                <CardHeader>
                  <div className="h-10 w-10 rounded-lg bg-emerald-100 dark:bg-emerald-950 flex items-center justify-center text-emerald-600 mb-2">
                    <Search className="h-5 w-5" />
                  </div>
                  <CardTitle className="text-lg">PII & Metadata Scanner</CardTitle>
                  <CardDescription>
                    Asynchronous Python FastAPI service crawling structured and unstructured data stores for Indian personal identifiers (Aadhaar, PAN, Phone, Email).
                  </CardDescription>
                </CardHeader>
                <CardContent className="text-xs text-muted-foreground">
                  Powered by background Celery workers, Redis queues, and pluggable storage drivers.
                </CardContent>
              </Card>

              <Card className="hover:shadow-md transition-shadow">
                <CardHeader>
                  <div className="h-10 w-10 rounded-lg bg-blue-100 dark:bg-blue-950 flex items-center justify-center text-blue-600 mb-2">
                    <FileCheck2 className="h-5 w-5" />
                  </div>
                  <CardTitle className="text-lg">Consent Ledger & Notices</CardTitle>
                  <CardDescription>
                    Multilingual notice templates and immutable consent capture logs ensuring notice validity under Section 5 of the DPDP Act.
                  </CardDescription>
                </CardHeader>
                <CardContent className="text-xs text-muted-foreground">
                  Tracks consent grants, withdrawals, and purpose limitations with verifiable timestamps.
                </CardContent>
              </Card>

              <Card className="hover:shadow-md transition-shadow">
                <CardHeader>
                  <div className="h-10 w-10 rounded-lg bg-amber-100 dark:bg-amber-950 flex items-center justify-center text-amber-600 mb-2">
                    <Scale className="h-5 w-5" />
                  </div>
                  <CardTitle className="text-lg">Data Principal Rights (SRR)</CardTitle>
                  <CardDescription>
                    Automated workflows for Right to Access, Right to Correction, Right to Erasure, and Grievance Redressal mechanism.
                  </CardDescription>
                </CardHeader>
                <CardContent className="text-xs text-muted-foreground">
                  Built-in SLA timers ensuring responses within statutory regulatory windows.
                </CardContent>
              </Card>
            </div>
          </div>
        </section>

        {/* Architecture & Stack Section */}
        <section id="architecture" className="py-20 border-t">
          <div className="container max-w-4xl space-y-10">
            <div className="text-center space-y-3">
              <h2 className="text-3xl font-bold tracking-tight">Production-Grade Architecture</h2>
              <p className="text-sm text-muted-foreground">
                Decoupled Next.js web application and FastAPI scanning engine designed for high-scale data isolation.
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
              <div className="p-4 rounded-xl border bg-card flex flex-col items-center text-center space-y-2">
                <Layers className="h-6 w-6 text-emerald-600" />
                <h3 className="font-semibold text-sm">Next.js 14 App Router</h3>
                <p className="text-xs text-muted-foreground">TypeScript Strict Mode, Tailwind CSS, shadcn/ui</p>
              </div>

              <div className="p-4 rounded-xl border bg-card flex flex-col items-center text-center space-y-2">
                <Cpu className="h-6 w-6 text-emerald-600" />
                <h3 className="font-semibold text-sm">FastAPI Engine</h3>
                <p className="text-xs text-muted-foreground">Python 3.11+, Pydantic v2, SQLAlchemy 2.0 Async</p>
              </div>

              <div className="p-4 rounded-xl border bg-card flex flex-col items-center text-center space-y-2">
                <Database className="h-6 w-6 text-emerald-600" />
                <h3 className="font-semibold text-sm">PostgreSQL 16</h3>
                <p className="text-xs text-muted-foreground">Alembic migrations, relational audit tables</p>
              </div>

              <div className="p-4 rounded-xl border bg-card flex flex-col items-center text-center space-y-2">
                <Lock className="h-6 w-6 text-emerald-600" />
                <h3 className="font-semibold text-sm">Celery + Redis</h3>
                <p className="text-xs text-muted-foreground">Distributed job queues and local/S3 storage abstraction</p>
              </div>
            </div>

            <div className="rounded-xl border bg-muted/40 p-6 flex flex-col md:flex-row items-center justify-between gap-4">
              <div className="space-y-1 text-center md:text-left">
                <h4 className="font-bold text-base">Ready to deploy DPDP Ready?</h4>
                <p className="text-xs text-muted-foreground">
                  Get both services up with a single `docker compose up` command.
                </p>
              </div>
              <Link href="/signup">
                <Button className="bg-emerald-600 hover:bg-emerald-700 text-white shrink-0">
                  Launch Local Stack
                </Button>
              </Link>
            </div>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}
