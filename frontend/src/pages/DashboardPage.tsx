import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  BarChart3,
  BriefcaseBusiness,
  Download,
  FileSearch,
  Target,
} from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateBlocks";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiClientError } from "@/lib/apiClient";
import {
  fetchDashboardSummary,
  triggerAnalysisPdfDownload,
} from "@/services/dashboardService";
import type { DashboardSummary } from "@/types/dashboard";

export function DashboardPage() {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchDashboardSummary();
      setSummary(data);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Failed to load dashboard metrics.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const trendChartData =
    summary?.score_trends.map((pt, idx) => ({
      label: `#${idx + 1} ${pt.source_filename.slice(0, 12)}`,
      resumeScore: pt.resume_score,
      atsScore: pt.ats_score,
    })) ?? [];

  return (
    <AppShell
      title="Dashboard"
      subtitle="Real-time overview of your resume scores, ATS diagnostics, matches, and roadmap"
    >
      {loading ? (
        <LoadingState label="Loading your career dashboard..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadDashboard} />
      ) : !summary || summary.total_analyses === 0 ? (
        <EmptyState
          icon={<FileSearch className="h-6 w-6" aria-hidden="true" />}
          title="No Resume Analyses Saved Yet"
          description="Upload your PDF or DOCX resume to extract structured skills, compute your deterministic Resume Quality Score, and unlock job matching."
          action={
            <Button asChild>
              <Link to="/analyze">Upload &amp; Analyze Resume</Link>
            </Button>
          }
        />
      ) : (
        <div className="space-y-6">
          {/* Top KPI Cards */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Latest Resume Score</CardDescription>
                <CardTitle className="font-mono text-3xl">
                  {summary.latest_resume_score !== null ? `${summary.latest_resume_score}` : "—"}
                  <span className="text-sm font-normal text-muted-foreground"> / 100</span>
                </CardTitle>
              </CardHeader>
              <CardContent>
                <Badge variant={summary.latest_resume_score !== null ? "default" : "secondary"}>
                  {summary.latest_resume_score !== null ? "Deterministic v1.0.0" : "Pending Score"}
                </Badge>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>ATS Compatibility</CardDescription>
                <CardTitle className="font-mono text-3xl">
                  {summary.latest_ats_score !== null ? `${summary.latest_ats_score}` : "—"}
                  <span className="text-sm font-normal text-muted-foreground"> / 100</span>
                </CardTitle>
              </CardHeader>
              <CardContent>
                <Badge variant={summary.latest_ats_score !== null ? "success" : "secondary"}>
                  {summary.latest_ats_score !== null ? "Diagnostics Ready" : "Pending Check"}
                </Badge>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Current Career Goal</CardDescription>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Target className="h-4 w-4 text-primary" aria-hidden="true" />
                  <span className="truncate">
                    {summary.current_career_goal ?? "Not set in Settings"}
                  </span>
                </CardTitle>
              </CardHeader>
              <CardContent>
                <Link to="/settings" className="text-xs font-medium text-primary hover:underline">
                  Update goal
                </Link>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription>Roadmap Progress</CardDescription>
                <CardTitle className="font-mono text-3xl">
                  {summary.roadmap_progress.percent}%
                </CardTitle>
              </CardHeader>
              <CardContent>
                <span className="text-xs text-muted-foreground">
                  {summary.roadmap_progress.completed} of {summary.roadmap_progress.total} tasks completed
                </span>
              </CardContent>
            </Card>
          </div>

          {/* Score Trends + Best Matches */}
          <div className="grid gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-7">
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <BarChart3 className="h-4 w-4 text-primary" aria-hidden="true" />
                  Resume &amp; ATS Score Trends
                </CardTitle>
                <CardDescription>
                  Progression across your {summary.total_analyses} saved resume analysis(es)
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={trendChartData} margin={{ top: 8, right: 16, left: -16, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#475569" }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#475569" }} />
                      <Tooltip />
                      <Legend />
                      <Line
                        type="monotone"
                        dataKey="resumeScore"
                        name="Resume Score"
                        stroke="#4f46e5"
                        strokeWidth={2}
                      />
                      <Line
                        type="monotone"
                        dataKey="atsScore"
                        name="ATS Score"
                        stroke="#059669"
                        strokeWidth={2}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </CardContent>
            </Card>

            <Card className="lg:col-span-5">
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <BriefcaseBusiness className="h-4 w-4 text-primary" aria-hidden="true" />
                  Best Matching Roles
                </CardTitle>
                <CardDescription>Top evaluated matches from your saved history</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {summary.best_matching_roles.length === 0 ? (
                  <p className="text-xs text-muted-foreground">
                    No job matches evaluated yet.{" "}
                    <Link to="/jobs" className="font-medium text-primary hover:underline">
                      Run Job Matching
                    </Link>
                  </p>
                ) : (
                  summary.best_matching_roles.map((m) => (
                    <div
                      key={m.match_id}
                      className="flex items-center justify-between rounded-lg border p-3 text-xs"
                    >
                      <span className="font-medium text-slate-900">{m.target_title}</span>
                      <Badge variant="default" className="font-mono">
                        {m.match_score}%
                      </Badge>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          </div>

          {/* Strongest vs Missing Skills + Recent Analyses */}
          <div className="grid gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-5">
              <CardHeader>
                <CardTitle className="text-base">Strongest vs. Missing Skills</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 text-xs">
                <div>
                  <p className="mb-1.5 font-semibold text-emerald-700">
                    Strongest Evidenced Skills
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {summary.strongest_skills.length === 0 ? (
                      <span className="text-muted-foreground">None evidenced yet</span>
                    ) : (
                      summary.strongest_skills.map((s) => (
                        <Badge key={s} variant="success">
                          {s}
                        </Badge>
                      ))
                    )}
                  </div>
                </div>
                <div>
                  <p className="mb-1.5 font-semibold text-amber-800">
                    Top Gaps (Not Demonstrated in Resume)
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {summary.missing_skills.length === 0 ? (
                      <span className="text-muted-foreground">No missing skills flagged</span>
                    ) : (
                      summary.missing_skills.map((s) => (
                        <Badge key={s} variant="warning">
                          {s}
                        </Badge>
                      ))
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card className="lg:col-span-7">
              <CardHeader className="flex flex-row items-center justify-between">
                <div>
                  <CardTitle className="text-base">Recent Resume Analyses</CardTitle>
                  <CardDescription>Download PDF reports or browse full history</CardDescription>
                </div>
                <Button asChild variant="outline" size="sm">
                  <Link to="/history">View All History</Link>
                </Button>
              </CardHeader>
              <CardContent className="space-y-2.5 text-xs">
                {summary.recent_analyses.map((a) => (
                  <div
                    key={a.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-3"
                  >
                    <div>
                      <p className="font-semibold text-slate-900">{a.source_filename}</p>
                      <p className="text-muted-foreground">
                        Status: {a.analysis_status}
                        {a.total_score !== null ? ` · Score ${a.total_score}/100` : ""}
                        {a.ats_score !== null ? ` · ATS ${a.ats_score}/100` : ""}
                      </p>
                    </div>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => void triggerAnalysisPdfDownload(a.id)}
                    >
                      <Download className="h-3.5 w-3.5" aria-hidden="true" />
                      PDF Report
                    </Button>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </AppShell>
  );
}
