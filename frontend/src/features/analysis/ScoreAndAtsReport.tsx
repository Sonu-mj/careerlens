import { useState } from "react";
import {
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  ClipboardCheck,
  Download,
  Info,
  ShieldAlert,
  SlidersHorizontal,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { ErrorState } from "@/components/common/StateBlocks";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, Label } from "@/components/ui/index";
import { ApiClientError } from "@/lib/apiClient";
import { triggerAnalysisPdfDownload } from "@/services/dashboardService";
import { scoreSavedAnalysis } from "@/services/resumeService";
import type { RubricMode, ScoredAnalysisResponse } from "@/types/scoring";

export function ScoreAndAtsReport({ analysisId }: { analysisId: string }) {
  const [rubricMode, setRubricMode] = useState<RubricMode>("auto");
  const [optionalJd, setOptionalJd] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<ScoredAnalysisResponse | null>(null);

  const runScoring = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await scoreSavedAnalysis(analysisId, {
        rubric_mode: rubricMode,
        optional_jd_text: optionalJd.trim() || null,
      });
      setReport(res);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to calculate resume score and ATS report.",
      );
    } finally {
      setLoading(false);
    }
  };

  const chartData =
    report?.resume_score.categories.map((cat) => ({
      name: cat.label.split("&")[0].trim(),
      awarded: cat.awarded_points,
      max: cat.max_points,
    })) ?? [];

  return (
    <div className="space-y-6">
      <Card className="border-indigo-200">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <SlidersHorizontal className="h-4 w-4 text-primary" aria-hidden="true" />
            Deterministic Resume Score &amp; ATS Compatibility
          </CardTitle>
          <CardDescription>
            Scores are computed deterministically in Python from your saved profile—never guessed by AI.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="score-rubric-select">Scoring Rubric</Label>
              <select
                id="score-rubric-select"
                value={rubricMode}
                onChange={(e) => setRubricMode(e.target.value as RubricMode)}
                className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm"
              >
                <option value="auto">Auto (Fresher vs Standard)</option>
                <option value="fresher_v1">Fresher Track (fresher_v1)</option>
                <option value="standard_v1">Standard Track (standard_v1)</option>
              </select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="score-optional-jd">Optional JD Text (for ATS Terminology Check)</Label>
              <input
                id="score-optional-jd"
                type="text"
                value={optionalJd}
                onChange={(e) => setOptionalJd(e.target.value)}
                placeholder="Paste target JD keywords or requirements (optional)"
                className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <Button type="button" onClick={runScoring} disabled={loading}>
              {loading ? "Computing Deterministic Scores..." : "Calculate Resume Score & ATS Report"}
            </Button>
            {report && (
              <Button
                type="button"
                variant="outline"
                onClick={() => void triggerAnalysisPdfDownload(analysisId)}
              >
                <Download className="h-4 w-4" aria-hidden="true" />
                Download PDF Report
              </Button>
            )}
          </div>

          {error && <ErrorState message={error} onRetry={runScoring} />}
        </CardContent>
      </Card>

      {report && (
        <>
          {/* Top Score Summary */}
          <div className="grid gap-4 sm:grid-cols-2">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Resume Quality Score</CardDescription>
                <CardTitle className="font-mono text-4xl text-slate-900">
                  {report.resume_score.total_score}
                  <span className="text-lg font-normal text-muted-foreground"> / 100</span>
                </CardTitle>
              </CardHeader>
              <CardContent className="flex flex-wrap gap-2">
                <Badge variant="default">{report.resume_score.rubric_used}</Badge>
                <Badge variant="outline">Spec {report.resume_score.scoring_version}</Badge>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>ATS Compatibility Score</CardDescription>
                <CardTitle className="font-mono text-4xl text-slate-900">
                  {report.ats_report.ats_score}
                  <span className="text-lg font-normal text-muted-foreground"> / 100</span>
                </CardTitle>
              </CardHeader>
              <CardContent className="flex flex-wrap gap-2">
                <Badge
                  variant={
                    report.ats_report.overall_status === "good"
                      ? "success"
                      : report.ats_report.overall_status === "fair"
                        ? "warning"
                        : "destructive"
                  }
                >
                  Status: {report.ats_report.overall_status.replace("_", " ")}
                </Badge>
              </CardContent>
            </Card>
          </div>

          {/* Category Visualization */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <BarChart3 className="h-4 w-4 text-primary" aria-hidden="true" />
                Category Score Breakdown
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#475569" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#475569" }} domain={[0, 40]} />
                    <Tooltip />
                    <Bar dataKey="awarded" name="Awarded" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="max" name="Max Points" fill="#cbd5e1" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              <div className="space-y-3">
                {report.resume_score.categories.map((cat) => (
                  <div key={cat.key} className="rounded-lg border border-border p-4 text-sm">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span className="font-semibold text-slate-900">{cat.label}</span>
                        <span className="ml-2 font-mono text-xs text-muted-foreground">
                          [{cat.rule_id}]
                        </span>
                      </div>
                      <Badge variant="default" className="font-mono">
                        {cat.awarded_points} / {cat.max_points}
                      </Badge>
                    </div>
                    <p className="mt-1.5 text-xs text-slate-600">{cat.explanation}</p>

                    {cat.supporting_evidence.length > 0 && (
                      <p className="mt-2 text-xs text-slate-700">
                        <strong>Evidence:</strong> {cat.supporting_evidence.join(" · ")}
                      </p>
                    )}
                    {cat.improvement_opportunities.length > 0 && (
                      <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-amber-800">
                        {cat.improvement_opportunities.map((imp) => (
                          <li key={imp}>{imp}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          {/* Strengths, Weaknesses & Improvement Checklist */}
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Strengths &amp; Weaknesses</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 text-xs">
                <div>
                  <p className="mb-1.5 font-semibold text-emerald-700">Strengths</p>
                  {report.resume_score.strengths.length === 0 ? (
                    <p className="text-muted-foreground">None highlighted yet.</p>
                  ) : (
                    <ul className="list-disc space-y-1 pl-4 text-slate-700">
                      {report.resume_score.strengths.map((s) => (
                        <li key={s}>{s}</li>
                      ))}
                    </ul>
                  )}
                </div>
                <div>
                  <p className="mb-1.5 font-semibold text-amber-800">Weaknesses</p>
                  {report.resume_score.weaknesses.length === 0 ? (
                    <p className="text-muted-foreground">No major weaknesses flagged.</p>
                  ) : (
                    <ul className="list-disc space-y-1 pl-4 text-slate-700">
                      {report.resume_score.weaknesses.map((w) => (
                        <li key={w}>{w}</li>
                      ))}
                    </ul>
                  )}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <ClipboardCheck className="h-4 w-4 text-primary" aria-hidden="true" />
                  Improvement Checklist
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs">
                {report.resume_score.improvement_checklist.length === 0 ? (
                  <p className="text-emerald-700">All core rubric checkpoints look strong.</p>
                ) : (
                  <ul className="space-y-2">
                    {report.resume_score.improvement_checklist.map((item) => (
                      <li key={item} className="flex items-start gap-2 rounded-md border p-2.5">
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" aria-hidden="true" />
                        <span>{item}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>
          </div>

          {/* ATS Compatibility Diagnostics */}
          <Card>
            <CardHeader>
              <CardTitle className="text-base">ATS Compatibility Report</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <Alert variant="info" className="flex items-start gap-2.5 text-xs">
                <Info className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
                <span>{report.ats_report.limitation_notice}</span>
              </Alert>

              <div className="space-y-2.5">
                {report.ats_report.issues.map((issue) => (
                  <div
                    key={issue.key}
                    className="flex flex-col gap-1.5 rounded-lg border border-border p-3.5 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="flex items-center gap-2 font-semibold text-slate-900">
                        {issue.passed ? (
                          <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                        ) : issue.severity === "critical" ? (
                          <ShieldAlert className="h-4 w-4 text-red-600" aria-hidden="true" />
                        ) : (
                          <AlertTriangle className="h-4 w-4 text-amber-600" aria-hidden="true" />
                        )}
                        {issue.title}
                      </span>
                      <Badge
                        variant={
                          issue.passed
                            ? "success"
                            : issue.severity === "critical"
                              ? "destructive"
                              : "warning"
                        }
                      >
                        {issue.passed ? "Passed" : issue.severity}
                      </Badge>
                    </div>
                    <p className="text-slate-700">{issue.message}</p>
                    {issue.suggested_correction && (
                      <p className="text-primary">
                        <strong>Suggested fix:</strong> {issue.suggested_correction}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
