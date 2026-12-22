import { useCallback, useEffect, useState } from "react";
import { BarChart3, Radar } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateBlocks";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/index";
import { ApiClientError } from "@/lib/apiClient";
import {
  evaluateJobMatch,
  fetchJobTemplates,
  fetchUserAnalyses,
} from "@/services/matchingService";
import type {
  JobMatchResult,
  JobRoleTemplate,
  SavedAnalysisSummary,
} from "@/types/matching";

export function SkillGapPage() {
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [analyses, setAnalyses] = useState<SavedAnalysisSummary[]>([]);
  const [templates, setTemplates] = useState<JobRoleTemplate[]>([]);
  const [selectedAnalysisId, setSelectedAnalysisId] = useState("");
  const [selectedTemplateId, setSelectedTemplateId] = useState("");
  const [gapResult, setGapResult] = useState<JobMatchResult | null>(null);

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [analysesData, templatesData] = await Promise.all([
        fetchUserAnalyses(),
        fetchJobTemplates(),
      ]);
      setAnalyses(analysesData);
      setTemplates(templatesData);
      if (analysesData.length > 0 && templatesData.length > 0) {
        setSelectedAnalysisId(analysesData[0].id);
        setSelectedTemplateId(templatesData[0].id);
      }
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to load Skill Gap Analyzer.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  useEffect(() => {
    if (!selectedAnalysisId || !selectedTemplateId) return;
    let active = true;
    setUpdating(true);
    evaluateJobMatch({
      analysis_id: selectedAnalysisId,
      job_template_id: selectedTemplateId,
    })
      .then((res) => {
        if (active) setGapResult(res);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof ApiClientError ? err.message : "Skill gap evaluation failed.");
        }
      })
      .finally(() => {
        if (active) setUpdating(false);
      });
    return () => {
      active = false;
    };
  }, [selectedAnalysisId, selectedTemplateId]);

  const coverageChartData = gapResult
    ? [
        {
          bucket: "Demonstrated",
          count: gapResult.demonstrated_skills.length,
        },
        {
          bucket: "Partial (Listed)",
          count: gapResult.partially_demonstrated_skills.length,
        },
        {
          bucket: "Not Demonstrated (Req)",
          count: gapResult.missing_required_skills.length,
        },
        {
          bucket: "Not Demonstrated (Pref)",
          count: gapResult.missing_preferred_skills.length,
        },
      ]
    : [];

  return (
    <AppShell
      title="Skill-Gap Analyzer"
      subtitle="Switch target roles dynamically without altering your saved resume quality score"
    >
      {loading ? (
        <LoadingState label="Loading skill-gap analyzer..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadWorkspace} />
      ) : analyses.length === 0 || templates.length === 0 ? (
        <EmptyState
          icon={<Radar className="h-6 w-6" aria-hidden="true" />}
          title="No Saved Resume Analysis Available"
          description="Upload, review, and save a resume on the Resume Analysis page to inspect role-specific skill gaps."
        />
      ) : (
        <div className="space-y-6">
          {/* Selectors */}
          <Card>
            <CardContent className="grid gap-4 pt-6 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="gap-analysis-select">Saved Resume</Label>
                <select
                  id="gap-analysis-select"
                  value={selectedAnalysisId}
                  onChange={(e) => setSelectedAnalysisId(e.target.value)}
                  className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm"
                >
                  {analyses.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.source_filename}
                      {a.total_score !== null ? ` (Resume Score: ${a.total_score}/100)` : ""}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="gap-role-select">Target Job-Role Template (Sample)</Label>
                <select
                  id="gap-role-select"
                  value={selectedTemplateId}
                  onChange={(e) => setSelectedTemplateId(e.target.value)}
                  className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm"
                >
                  {templates.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.title} ({t.category})
                    </option>
                  ))}
                </select>
              </div>
            </CardContent>
          </Card>

          {updating && <LoadingState label="Recalculating skill gaps for target role..." />}

          {gapResult && !updating && (
            <>
              <div className="grid gap-4 md:grid-cols-3">
                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm">Demonstrated Skills</CardTitle>
                    <CardDescription>Backed by project or experience evidence</CardDescription>
                  </CardHeader>
                  <CardContent className="flex flex-wrap gap-1.5">
                    {gapResult.demonstrated_skills.length === 0 ? (
                      <span className="text-xs text-muted-foreground">None matched</span>
                    ) : (
                      gapResult.demonstrated_skills.map((s) => (
                        <Badge key={s} variant="success">
                          {s}
                        </Badge>
                      ))
                    )}
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm">Partially Demonstrated</CardTitle>
                    <CardDescription>Listed in skills without project/work proof</CardDescription>
                  </CardHeader>
                  <CardContent className="flex flex-wrap gap-1.5">
                    {gapResult.partially_demonstrated_skills.length === 0 ? (
                      <span className="text-xs text-muted-foreground">None</span>
                    ) : (
                      gapResult.partially_demonstrated_skills.map((s) => (
                        <Badge key={s} variant="warning">
                          {s}
                        </Badge>
                      ))
                    )}
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm">Not Demonstrated in Resume</CardTitle>
                    <CardDescription>Required &amp; preferred gaps for target role</CardDescription>
                  </CardHeader>
                  <CardContent className="flex flex-wrap gap-1.5">
                    {gapResult.missing_required_skills.map((s) => (
                      <Badge key={`req-${s}`} variant="destructive">
                        {s} (Req)
                      </Badge>
                    ))}
                    {gapResult.missing_preferred_skills.map((s) => (
                      <Badge key={`pref-${s}`} variant="outline">
                        {s} (Pref)
                      </Badge>
                    ))}
                  </CardContent>
                </Card>
              </div>

              <div className="grid gap-6 lg:grid-cols-12">
                <Card className="lg:col-span-5">
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2 text-base">
                      <BarChart3 className="h-4 w-4 text-primary" aria-hidden="true" />
                      Skill Coverage Chart
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="h-60 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={coverageChartData} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis dataKey="bucket" tick={{ fontSize: 10, fill: "#475569" }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#475569" }} />
                          <Tooltip />
                          <Bar dataKey="count" name="Skills" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </CardContent>
                </Card>

                <Card className="lg:col-span-7">
                  <CardHeader>
                    <CardTitle className="text-base">
                      Prioritized Skill Gaps ({gapResult.skill_gaps.length})
                    </CardTitle>
                    <CardDescription>
                      Required vs. preferred gaps ranked by match-score impact.
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-2.5 text-xs">
                    {gapResult.skill_gaps.length === 0 ? (
                      <p className="text-emerald-700">
                        All required and preferred skills for this template are demonstrated!
                      </p>
                    ) : (
                      gapResult.skill_gaps.map((gap) => (
                        <div key={gap.canonical_name} className="rounded-lg border p-3">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-semibold text-slate-900">{gap.skill_name}</span>
                            <div className="flex items-center gap-1.5">
                              <Badge
                                variant={
                                  gap.priority_level === "high"
                                    ? "destructive"
                                    : gap.priority_level === "medium"
                                      ? "warning"
                                      : "secondary"
                                }
                              >
                                {gap.priority_level} priority ({gap.requirement_type})
                              </Badge>
                              <Badge variant="outline" className="font-mono">
                                +{gap.potential_score_gain} pts
                              </Badge>
                            </div>
                          </div>
                          <p className="mt-1.5 text-slate-600">{gap.rationale}</p>
                        </div>
                      ))
                    )}
                  </CardContent>
                </Card>
              </div>
            </>
          )}
        </div>
      )}
    </AppShell>
  );
}
