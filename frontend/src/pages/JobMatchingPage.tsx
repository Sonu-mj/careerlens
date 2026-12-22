import { useCallback, useEffect, useState, type FormEvent } from "react";
import { BriefcaseBusiness, Info, Sparkles, Trash2 } from "lucide-react";

import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateBlocks";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, Input, Label } from "@/components/ui/index";
import { ApiClientError } from "@/lib/apiClient";
import {
  createCustomJobDescription,
  deleteCustomJobDescription,
  evaluateJobMatch,
  fetchCustomJobDescriptions,
  fetchJobTemplates,
  fetchRoleRecommendations,
  fetchUserAnalyses,
} from "@/services/matchingService";
import type {
  JobMatchResult,
  JobRoleTemplate,
  RoleRecommendationItem,
  SavedAnalysisSummary,
  UserJobDescription,
} from "@/types/matching";

export function JobMatchingPage() {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [analyses, setAnalyses] = useState<SavedAnalysisSummary[]>([]);
  const [selectedAnalysisId, setSelectedAnalysisId] = useState("");
  const [templates, setTemplates] = useState<JobRoleTemplate[]>([]);
  const [customJds, setCustomJds] = useState<UserJobDescription[]>([]);

  const [categoryFilter, setCategoryFilter] = useState("");
  const [searchFilter, setSearchFilter] = useState("");

  const [jdTitle, setJdTitle] = useState("");
  const [jdCompany, setJdCompany] = useState("");
  const [jdText, setJdText] = useState("");
  const [jdSubmitting, setJdSubmitting] = useState(false);
  const [jdError, setJdError] = useState<string | null>(null);

  const [recommendations, setRecommendations] = useState<RoleRecommendationItem[]>([]);
  const [activeMatch, setActiveMatch] = useState<JobMatchResult | null>(null);
  const [evaluating, setEvaluating] = useState(false);

  const loadInitialData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [analysesData, templatesData, jdsData] = await Promise.all([
        fetchUserAnalyses(),
        fetchJobTemplates(),
        fetchCustomJobDescriptions(),
      ]);
      setAnalyses(analysesData);
      if (analysesData.length > 0) {
        setSelectedAnalysisId((prev) => prev || analysesData[0].id);
      }
      setTemplates(templatesData);
      setCustomJds(jdsData);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Failed to load job matching workspace.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadInitialData();
  }, [loadInitialData]);

  const categories = Array.from(new Set(templates.map((t) => t.category))).sort();
  const filteredTemplates = templates.filter((t) => {
    if (categoryFilter && t.category !== categoryFilter) return false;
    if (
      searchFilter.trim() &&
      !t.title.toLowerCase().includes(searchFilter.trim().toLowerCase())
    ) {
      return false;
    }
    return true;
  });

  const handleRecommend = async () => {
    if (!selectedAnalysisId) return;
    setEvaluating(true);
    setError(null);
    try {
      const recs = await fetchRoleRecommendations(selectedAnalysisId, 6);
      setRecommendations(recs);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to compute recommendations.");
    } finally {
      setEvaluating(false);
    }
  };

  const handleEvaluateTarget = async (opts: { templateId?: string; jdId?: string }) => {
    if (!selectedAnalysisId) return;
    setEvaluating(true);
    setError(null);
    try {
      const result = await evaluateJobMatch({
        analysis_id: selectedAnalysisId,
        job_template_id: opts.templateId ?? null,
        user_jd_id: opts.jdId ?? null,
      });
      setActiveMatch(result);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to evaluate job match.");
    } finally {
      setEvaluating(false);
    }
  };

  const handleCreateCustomJd = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setJdError(null);
    if (jdTitle.trim().length < 2 || jdText.trim().length < 50) {
      setJdError("Enter a role title (2+ chars) and job description text (50+ chars).");
      return;
    }
    setJdSubmitting(true);
    try {
      const created = await createCustomJobDescription({
        title: jdTitle.trim(),
        company_label: jdCompany.trim() || null,
        raw_jd_text: jdText.trim(),
      });
      setCustomJds((prev) => [created, ...prev]);
      setJdTitle("");
      setJdCompany("");
      setJdText("");
    } catch (err) {
      setJdError(err instanceof ApiClientError ? err.message : "Unable to parse job description.");
    } finally {
      setJdSubmitting(false);
    }
  };

  const handleDeleteJd = async (jdId: string) => {
    try {
      await deleteCustomJobDescription(jdId);
      setCustomJds((prev) => prev.filter((item) => item.id !== jdId));
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Unable to delete job description.");
    }
  };

  return (
    <AppShell
      title="Intelligent Job Matching"
      subtitle="Benchmark saved resumes against curated sample role templates or custom job descriptions"
    >
      <Alert variant="warning" className="flex items-start gap-3">
        <Info className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" aria-hidden="true" />
        <div>
          <p className="font-semibold">Sample Role Templates — Not Open Vacancies</p>
          <p className="mt-0.5 text-amber-900">
            Role templates represent curated industry requirement benchmarks—not live company job
            openings or salary claims. You can also paste your own target job descriptions below.
          </p>
        </div>
      </Alert>

      {loading ? (
        <LoadingState label="Loading job catalog and saved analyses..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadInitialData} />
      ) : analyses.length === 0 ? (
        <EmptyState
          icon={<BriefcaseBusiness className="h-6 w-6" aria-hidden="true" />}
          title="Save a Resume Analysis First"
          description="Upload, review, and save a resume on the Resume Analysis page before running job matching."
        />
      ) : (
        <div className="space-y-6">
          {/* Active Resume Selector + Recommend Button */}
          <Card>
            <CardContent className="flex flex-col gap-4 pt-6 sm:flex-row sm:items-end sm:justify-between">
              <div className="flex-1 space-y-1.5">
                <Label htmlFor="match-analysis-select">Select Saved Resume Analysis</Label>
                <select
                  id="match-analysis-select"
                  value={selectedAnalysisId}
                  onChange={(e) => setSelectedAnalysisId(e.target.value)}
                  className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm"
                >
                  {analyses.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.source_filename} ({a.analysis_status}
                      {a.total_score !== null ? ` · Score ${a.total_score}/100` : ""})
                    </option>
                  ))}
                </select>
              </div>
              <Button type="button" onClick={handleRecommend} disabled={evaluating}>
                <Sparkles className="h-4 w-4" aria-hidden="true" />
                {evaluating ? "Evaluating..." : "Find Best Matching Roles"}
              </Button>
            </CardContent>
          </Card>

          {/* Recommendations Results */}
          {recommendations.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Top Recommended Sample Role Templates</CardTitle>
                <CardDescription>
                  Ranked deterministically against your selected resume (sample benchmarks only).
                </CardDescription>
              </CardHeader>
              <CardContent className="grid gap-4 md:grid-cols-2">
                {recommendations.map((rec) => (
                  <div key={rec.template.id} className="space-y-2.5 rounded-lg border p-4 text-xs">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold text-slate-900">{rec.template.title}</p>
                        <p className="text-muted-foreground">
                          {rec.template.category} · Sample Template
                        </p>
                      </div>
                      <Badge variant="default" className="font-mono text-sm">
                        {rec.match_score}%
                      </Badge>
                    </div>
                    {rec.strong_alignment_areas.length > 0 && (
                      <p className="text-emerald-700">{rec.strong_alignment_areas[0]}</p>
                    )}
                    {rec.missing_required_skills.length > 0 && (
                      <p className="text-amber-800">
                        Not demonstrated in resume: {rec.missing_required_skills.join(", ")}
                      </p>
                    )}
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => handleEvaluateTarget({ templateId: rec.template.id })}
                    >
                      Inspect Full Match Breakdown
                    </Button>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}

          {/* Active Match Detail */}
          {activeMatch && (
            <Card className="border-indigo-200">
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <CardTitle className="text-base">{activeMatch.target_title}</CardTitle>
                    <CardDescription>
                      {activeMatch.target_source === "sample_template"
                        ? "Sample Role Template Benchmark"
                        : "Custom User Job Description"}{" "}
                      · Matching {activeMatch.matching_version}
                    </CardDescription>
                  </div>
                  <Badge variant="default" className="font-mono text-base px-3 py-1">
                    {activeMatch.match_score}% Match
                  </Badge>
                </div>
              </CardHeader>
              <CardContent className="space-y-4 text-xs">
                <div className="grid gap-2.5 sm:grid-cols-3">
                  {Object.entries(activeMatch.component_scores).map(([key, val]) => (
                    <div key={key} className="rounded-lg border p-3">
                      <p className="capitalize text-muted-foreground">{key.replace("_", " ")}</p>
                      <p className="mt-1 font-mono text-sm font-semibold">
                        {val.score} / {val.max}
                      </p>
                    </div>
                  ))}
                </div>
                {activeMatch.recommended_next_actions.length > 0 && (
                  <div className="rounded-lg bg-slate-50 p-3">
                    <p className="font-semibold text-slate-900">Recommended Next Actions</p>
                    <ul className="mt-1.5 list-disc space-y-1 pl-4 text-slate-700">
                      {activeMatch.recommended_next_actions.map((act) => (
                        <li key={act}>{act}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          {/* Catalog + Custom JD */}
          <div className="grid gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-7">
              <CardHeader>
                <CardTitle className="text-base">
                  Curated Role Templates ({filteredTemplates.length})
                </CardTitle>
                <div className="flex flex-wrap gap-2 pt-2">
                  <select
                    aria-label="Filter by category"
                    value={categoryFilter}
                    onChange={(e) => setCategoryFilter(e.target.value)}
                    className="h-9 rounded-md border border-input bg-card px-2.5 text-xs"
                  >
                    <option value="">All Categories</option>
                    {categories.map((cat) => (
                      <option key={cat} value={cat}>
                        {cat}
                      </option>
                    ))}
                  </select>
                  <Input
                    aria-label="Search role templates"
                    placeholder="Search roles..."
                    value={searchFilter}
                    onChange={(e) => setSearchFilter(e.target.value)}
                    className="h-9 max-w-xs text-xs"
                  />
                </div>
              </CardHeader>
              <CardContent className="max-h-96 space-y-3 overflow-y-auto">
                {filteredTemplates.map((tpl) => (
                  <div
                    key={tpl.id}
                    className="flex flex-col gap-2 rounded-lg border p-3.5 text-xs sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div>
                      <p className="font-semibold text-slate-900">{tpl.title}</p>
                      <p className="text-muted-foreground">
                        {tpl.category} · {tpl.seniority_level} · Required:{" "}
                        {tpl.required_skills.join(", ")}
                      </p>
                    </div>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={evaluating}
                      onClick={() => handleEvaluateTarget({ templateId: tpl.id })}
                    >
                      Match Role
                    </Button>
                  </div>
                ))}
              </CardContent>
            </Card>

            <Card className="lg:col-span-5">
              <CardHeader>
                <CardTitle className="text-base">Paste Custom Job Description</CardTitle>
                <CardDescription>
                  Saved strictly to your account with delete controls.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <form onSubmit={handleCreateCustomJd} className="space-y-3">
                  {jdError && <Alert variant="error">{jdError}</Alert>}
                  <div className="space-y-1">
                    <Label htmlFor="custom-jd-title">Role Title</Label>
                    <Input
                      id="custom-jd-title"
                      value={jdTitle}
                      onChange={(e) => setJdTitle(e.target.value)}
                      placeholder="e.g., Junior Python Developer"
                      required
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="custom-jd-company">Label (Optional)</Label>
                    <Input
                      id="custom-jd-company"
                      value={jdCompany}
                      onChange={(e) => setJdCompany(e.target.value)}
                      placeholder="e.g., Target Role A"
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="custom-jd-text">Job Description Text</Label>
                    <textarea
                      id="custom-jd-text"
                      rows={4}
                      value={jdText}
                      onChange={(e) => setJdText(e.target.value)}
                      placeholder="Paste full job requirements..."
                      className="w-full rounded-md border border-input bg-card px-3 py-2 text-xs"
                      required
                    />
                  </div>
                  <Button type="submit" className="w-full" disabled={jdSubmitting}>
                    {jdSubmitting ? "Extracting Requirements..." : "Save & Parse Custom JD"}
                  </Button>
                </form>

                {customJds.length > 0 && (
                  <div className="space-y-2 border-t pt-3">
                    <p className="text-xs font-semibold text-slate-900">Your Saved JDs</p>
                    {customJds.map((jd) => (
                      <div
                        key={jd.id}
                        className="flex items-center justify-between gap-2 rounded-md border p-2.5 text-xs"
                      >
                        <div className="min-w-0">
                          <p className="truncate font-medium">{jd.title}</p>
                          <p className="truncate text-muted-foreground">
                            {jd.required_skills.join(", ")}
                          </p>
                        </div>
                        <div className="flex shrink-0 gap-1">
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() => handleEvaluateTarget({ jdId: jd.id })}
                          >
                            Match
                          </Button>
                          <Button
                            type="button"
                            size="icon"
                            variant="ghost"
                            aria-label={`Delete ${jd.title}`}
                            onClick={() => handleDeleteJd(jd.id)}
                          >
                            <Trash2 className="h-3.5 w-3.5 text-red-600" />
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </AppShell>
  );
}
