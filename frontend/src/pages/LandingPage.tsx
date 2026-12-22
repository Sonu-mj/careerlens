import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  CheckCircle2,
  Compass,
  FileCheck2,
  Lock,
  Radar,
  Scale,
  ShieldCheck,
} from "lucide-react";

import { PublicHeader } from "@/components/layout/PublicHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchBackendHealth } from "@/services/healthService";
import type { HealthResponse } from "@/types/api";

const PILLARS = [
  {
    icon: Scale,
    title: "Explainable Deterministic Scoring",
    description:
      "AI extracts structured facts and evidence; deterministic Python rubrics compute transparent 0–100 scores—including a fairer Fresher Track.",
  },
  {
    icon: FileCheck2,
    title: "ATS Compatibility Diagnostics",
    description:
      "In-memory PDF and DOCX parsing flags scanned documents, complex layouts, missing sections, and contact discoverability issues.",
  },
  {
    icon: Radar,
    title: "Intelligent Role & JD Matching",
    description:
      "Benchmark against curated sample role templates or paste custom job descriptions with dynamic weight recalculation for omitted criteria.",
  },
  {
    icon: Compass,
    title: "Grounded Career Roadmaps",
    description:
      "Identify prioritized missing skills, receive metric-safe bullet improvements, and simulate score deltas before rewriting your resume.",
  },
  {
    icon: Lock,
    title: "Privacy-First Ingestion",
    description:
      "Uploaded resumes are processed purely in RAM and never written to disk. Delete saved analyses or your entire account anytime.",
  },
  {
    icon: ShieldCheck,
    title: "Zero Hallucinated Metrics",
    description:
      "Strict schema validation prevents invented skills, degrees, or fabricated percentages across every extraction and advisory step.",
  },
];

export function LandingPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState(false);

  useEffect(() => {
    let mounted = true;
    fetchBackendHealth()
      .then((res) => {
        if (mounted) {
          setHealth(res);
          setHealthError(false);
        }
      })
      .catch(() => {
        if (mounted) {
          setHealthError(true);
        }
      });
    return () => {
      mounted = false;
    };
  }, []);

  return (
    <div className="min-h-screen bg-background">
      <PublicHeader />

      <main>
        {/* Hero Section */}
        <section className="border-b border-border bg-card">
          <div className="mx-auto grid max-w-6xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-12 lg:items-center lg:py-20">
            <div className="space-y-6 lg:col-span-7">
              <Badge variant="default" className="px-3 py-1">
                Phase 01 Foundation Shell · Versioned API /api/v1
              </Badge>
              <h1 className="text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl lg:text-5xl">
                Transparent Resume Intelligence &amp; Job Matching
              </h1>
              <p className="max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
                CareerLens AI pairs structured Gemini extraction with deterministic scoring rubrics
                so students and professionals know exactly why their resume scores the way it does—and
                what closes the gap to their target role.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Button asChild size="lg">
                  <Link to="/dashboard">
                    Explore Workspace Shell
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                </Button>
                <Button asChild variant="outline" size="lg">
                  <Link to="/login">Sign In Layout</Link>
                </Button>
              </div>
            </div>

            <div className="lg:col-span-5">
              <Card className="border-slate-200 bg-slate-950 text-slate-100 shadow-md">
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <CardTitle className="text-base text-white">Platform Status</CardTitle>
                    <Badge variant={health ? "success" : healthError ? "warning" : "secondary"}>
                      {health ? "Backend Connected" : healthError ? "Backend Unreachable" : "Checking..."}
                    </Badge>
                  </div>
                  <CardDescription className="text-slate-400">
                    Live connectivity check against FastAPI <code className="text-indigo-300">/health</code>
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 text-sm">
                  <div className="flex items-center justify-between rounded-lg bg-slate-900 px-3.5 py-2.5">
                    <span className="text-slate-400">Service</span>
                    <span className="font-mono text-xs text-slate-100">
                      {health?.service ?? "CareerLens AI API"}
                    </span>
                  </div>
                  <div className="flex items-center justify-between rounded-lg bg-slate-900 px-3.5 py-2.5">
                    <span className="text-slate-400">API Version</span>
                    <span className="font-mono text-xs text-slate-100">
                      {health?.version ?? "0.1.0"} (/api/v1)
                    </span>
                  </div>
                  <div className="flex items-center justify-between rounded-lg bg-slate-900 px-3.5 py-2.5">
                    <span className="text-slate-400">Scoring Engine</span>
                    <span className="font-mono text-xs text-indigo-300">
                      Deterministic (Upcoming)
                    </span>
                  </div>
                  <div className="flex items-start gap-2 pt-2 text-xs text-slate-400">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" aria-hidden="true" />
                    <span>
                      Phase 01 establishes routing, design system, CORS, logging redaction, and
                      health checks. No mock resume scores are fabricated.
                    </span>
                  </div>
                </CardContent>
              </Card>
            </div>
          </div>
        </section>

        {/* Capabilities Grid */}
        <section className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
          <div className="mb-8 max-w-2xl">
            <h2 className="text-2xl font-bold tracking-tight text-slate-900">
              Built for Explainability, Privacy &amp; Academic Rigor
            </h2>
            <p className="mt-2 text-sm text-slate-600 sm:text-base">
              Every module in CareerLens AI enforces strict boundaries between AI extraction,
              deterministic evaluation, and user-controlled persistence.
            </p>
          </div>

          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {PILLARS.map((item) => {
              const Icon = item.icon;
              return (
                <Card key={item.title} className="transition-shadow hover:shadow-md">
                  <CardHeader>
                    <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-lg bg-accent text-accent-foreground">
                      <Icon className="h-5 w-5" aria-hidden="true" />
                    </div>
                    <CardTitle className="text-base">{item.title}</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <p className="text-sm leading-relaxed text-muted-foreground">
                      {item.description}
                    </p>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </section>
      </main>
    </div>
  );
}
