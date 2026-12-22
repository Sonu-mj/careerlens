import { useCallback, useEffect, useState } from "react";
import {
  CheckSquare,
  Compass,
  FlaskConical,
  Info,
  MessageSquareCode,
  Sparkles,
  Square,
} from "lucide-react";

import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateBlocks";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, Input, Label } from "@/components/ui/index";
import { ApiClientError } from "@/lib/apiClient";
import {
  askResumeAssistant,
  confirmSimulatedSkills,
  fetchSavedMatches,
  fetchSavedRoadmap,
  generateInterviewQuestions,
  generateLearningRoadmap,
  runWhatIfSimulation,
  toggleRoadmapTask,
} from "@/services/careerService";
import { fetchUserAnalyses } from "@/services/matchingService";
import type {
  AssistantPromptType,
  InterviewPrepResponse,
  PlanDays,
  ResumeAssistantResponse,
  RoadmapResponse,
  WhatIfSimulateResponse,
} from "@/types/career";
import type { JobMatchResult, SavedAnalysisSummary } from "@/types/matching";

type StudioTab = "roadmap" | "assistant" | "interview" | "simulator";

const ASSISTANT_PROMPTS: { type: AssistantPromptType; label: string }[] = [
  { type: "improve_summary", label: "Improve my summary" },
  { type: "improve_projects", label: "Improve project descriptions" },
  { type: "stronger_bullets", label: "Suggest stronger bullets" },
  { type: "identify_weak_areas", label: "Identify weak areas" },
  { type: "recommend_projects", label: "Recommend target projects" },
  { type: "explain_missing_skills", label: "Explain missing skills" },
  { type: "job_tailored_improvements", label: "Tailor for selected job" },
];

export function CareerRoadmapPage() {
  const [activeTab, setActiveTab] = useState<StudioTab>("roadmap");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [analyses, setAnalyses] = useState<SavedAnalysisSummary[]>([]);
  const [matches, setMatches] = useState<JobMatchResult[]>([]);
  const [selectedAnalysisId, setSelectedAnalysisId] = useState("");
  const [selectedMatchId, setSelectedMatchId] = useState("");

  // Roadmap state
  const [planDays, setPlanDays] = useState<PlanDays>(30);
  const [roadmap, setRoadmap] = useState<RoadmapResponse | null>(null);
  const [roadmapLoading, setRoadmapLoading] = useState(false);

  // Assistant state
  const [customQuestion, setCustomQuestion] = useState("");
  const [assistantResult, setAssistantResult] = useState<ResumeAssistantResponse | null>(null);
  const [assistantLoading, setAssistantLoading] = useState(false);

  // Interview state
  const [difficulty, setDifficulty] = useState<"fresher" | "junior" | "mid">("fresher");
  const [interviewResult, setInterviewResult] = useState<InterviewPrepResponse | null>(null);
  const [interviewLoading, setInterviewLoading] = useState(false);

  // Simulator state
  const [hypotheticalInput, setHypotheticalInput] = useState("SQL, Docker, TensorFlow");
  const [simResult, setSimResult] = useState<WhatIfSimulateResponse | null>(null);
  const [simLoading, setSimLoading] = useState(false);
  const [confirmMessage, setConfirmMessage] = useState<string | null>(null);

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [analysesData, matchesData] = await Promise.all([
        fetchUserAnalyses(),
        fetchSavedMatches(),
      ]);
      setAnalyses(analysesData);
      setMatches(matchesData);
      if (analysesData.length > 0) setSelectedAnalysisId(analysesData[0].id);
      if (matchesData.length > 0) {
        setSelectedMatchId(matchesData[0].id);
        const existingRoadmap = await fetchSavedRoadmap(matchesData[0].id).catch(() => null);
        if (existingRoadmap && existingRoadmap.tasks.length > 0) {
          setRoadmap(existingRoadmap);
        }
      }
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to load Career Studio.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  const handleGenerateRoadmap = async () => {
    if (!selectedMatchId) return;
    setRoadmapLoading(true);
    setError(null);
    try {
      const res = await generateLearningRoadmap({
        match_id: selectedMatchId,
        plan_days: planDays,
        weekly_hours: 10,
      });
      setRoadmap(res);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Roadmap generation failed.");
    } finally {
      setRoadmapLoading(false);
    }
  };

  const handleToggleTask = async (taskId: string, current: boolean) => {
    try {
      const updated = await toggleRoadmapTask(taskId, !current);
      setRoadmap((prev) =>
        prev
          ? {
              ...prev,
              tasks: prev.tasks.map((t) => (t.id === taskId ? updated : t)),
            }
          : prev,
      );
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to update task.");
    }
  };

  const handleAskAssistant = async (promptType: AssistantPromptType) => {
    if (!selectedAnalysisId) return;
    setAssistantLoading(true);
    setError(null);
    try {
      const res = await askResumeAssistant({
        analysis_id: selectedAnalysisId,
        match_id: selectedMatchId || null,
        prompt_type: promptType,
        question: promptType === "custom_question" ? customQuestion : undefined,
      });
      setAssistantResult(res);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Resume assistant request failed.");
    } finally {
      setAssistantLoading(false);
    }
  };

  const handleGenerateInterview = async () => {
    if (!selectedAnalysisId) return;
    setInterviewLoading(true);
    setError(null);
    try {
      const res = await generateInterviewQuestions({
        analysis_id: selectedAnalysisId,
        match_id: selectedMatchId || null,
        difficulty,
      });
      setInterviewResult(res);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Interview question generation failed.",
      );
    } finally {
      setInterviewLoading(false);
    }
  };

  const handleRunSimulation = async () => {
    if (!selectedAnalysisId || !selectedMatchId) return;
    const skills = hypotheticalInput
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    if (skills.length === 0) return;

    setSimLoading(true);
    setConfirmMessage(null);
    setError(null);
    try {
      const res = await runWhatIfSimulation({
        analysis_id: selectedAnalysisId,
        match_id: selectedMatchId,
        hypothetical_skills: skills,
      });
      setSimResult(res);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Simulation failed.");
    } finally {
      setSimLoading(false);
    }
  };

  const handleConfirmSimulatedSkills = async () => {
    if (!simResult || simResult.added_skills.length === 0) return;
    try {
      await confirmSimulatedSkills({
        analysis_id: simResult.analysis_id,
        confirmed_skills: simResult.added_skills,
      });
      setConfirmMessage("Confirmed skills were added to your saved resume profile.");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to update saved profile.");
    }
  };

  return (
    <AppShell
      title="Career Coach &amp; What-If Simulator"
      subtitle="Personalized learning roadmaps, grounded resume coaching, interview prep, and score projections"
    >
      {loading ? (
        <LoadingState label="Loading Career Studio..." />
      ) : analyses.length === 0 ? (
        <EmptyState
          icon={<Compass className="h-6 w-6" aria-hidden="true" />}
          title="Save a Resume Analysis First"
          description="Upload, review, and save a resume analysis and run a job match before using the Career Studio."
        />
      ) : (
        <div className="space-y-6">
          {error && <ErrorState message={error} />}

          {/* Context Selectors */}
          <Card>
            <CardContent className="grid gap-4 pt-6 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="studio-analysis">Saved Resume Analysis</Label>
                <select
                  id="studio-analysis"
                  value={selectedAnalysisId}
                  onChange={(e) => setSelectedAnalysisId(e.target.value)}
                  className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm"
                >
                  {analyses.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.source_filename}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="studio-match">Target Job Match</Label>
                <select
                  id="studio-match"
                  value={selectedMatchId}
                  onChange={(e) => setSelectedMatchId(e.target.value)}
                  className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm"
                >
                  {matches.length === 0 ? (
                    <option value="">No job matches evaluated yet</option>
                  ) : (
                    matches.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.target_title} ({m.match_score}%)
                      </option>
                    ))
                  )}
                </select>
              </div>
            </CardContent>
          </Card>

          {/* Studio Tabs */}
          <div className="flex flex-wrap gap-2" role="tablist" aria-label="Career Coach Tools">
            <Button
              type="button"
              variant={activeTab === "roadmap" ? "default" : "outline"}
              onClick={() => setActiveTab("roadmap")}
            >
              <Compass className="h-4 w-4" aria-hidden="true" />
              Learning Roadmap
            </Button>
            <Button
              type="button"
              variant={activeTab === "assistant" ? "default" : "outline"}
              onClick={() => setActiveTab("assistant")}
            >
              <Sparkles className="h-4 w-4" aria-hidden="true" />
              Resume Assistant
            </Button>
            <Button
              type="button"
              variant={activeTab === "interview" ? "default" : "outline"}
              onClick={() => setActiveTab("interview")}
            >
              <MessageSquareCode className="h-4 w-4" aria-hidden="true" />
              Interview Prep
            </Button>
            <Button
              type="button"
              variant={activeTab === "simulator" ? "default" : "outline"}
              onClick={() => setActiveTab("simulator")}
            >
              <FlaskConical className="h-4 w-4" aria-hidden="true" />
              What-If Simulator
            </Button>
          </div>

          {/* Tab 1: Learning Roadmap */}
          {activeTab === "roadmap" && (
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <CardTitle className="text-base">Personalized Learning Roadmap</CardTitle>
                    <CardDescription>
                      Prioritized by missing required skills and partial skills for your target role.
                    </CardDescription>
                  </div>
                  <div className="flex items-center gap-2">
                    <select
                      aria-label="Plan duration"
                      value={planDays}
                      onChange={(e) => setPlanDays(Number(e.target.value) as PlanDays)}
                      className="h-9 rounded-md border border-input bg-card px-3 text-xs"
                    >
                      <option value={7}>7-Day Plan</option>
                      <option value={30}>30-Day Plan</option>
                      <option value={60}>60-Day Plan</option>
                      <option value={90}>90-Day Plan</option>
                    </select>
                    <Button
                      type="button"
                      size="sm"
                      disabled={!selectedMatchId || roadmapLoading}
                      onClick={handleGenerateRoadmap}
                    >
                      {roadmapLoading ? "Generating..." : "Generate Roadmap"}
                    </Button>
                  </div>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                {roadmap && (
                  <>
                    <Alert variant="info" className="text-xs">
                      {roadmap.advisory_note}
                    </Alert>
                    <div className="space-y-3">
                      {roadmap.tasks.map((task) => (
                        <div key={task.id} className="rounded-lg border p-4 text-xs">
                          <div className="flex flex-wrap items-start justify-between gap-2">
                            <button
                              type="button"
                              onClick={() => handleToggleTask(task.id, task.is_completed)}
                              className="flex items-center gap-2 text-left font-semibold text-slate-900"
                            >
                              {task.is_completed ? (
                                <CheckSquare className="h-4 w-4 text-emerald-600" />
                              ) : (
                                <Square className="h-4 w-4 text-slate-400" />
                              )}
                              <span className={task.is_completed ? "line-through text-slate-400" : ""}>
                                {task.skill_to_develop}
                              </span>
                            </button>
                            <div className="flex gap-1.5">
                              <Badge variant="default">{task.phase_label}</Badge>
                              <Badge variant="outline">~{task.estimated_hours} hrs</Badge>
                            </div>
                          </div>
                          <p className="mt-2 text-slate-700">
                            <strong>Why it matters:</strong> {task.why_it_matters}
                          </p>
                          <p className="mt-1 text-slate-700">
                            <strong>Objective:</strong> {task.learning_objective}
                          </p>
                          <p className="mt-1 text-slate-700">
                            <strong>Practice:</strong> {task.practice_exercise}
                          </p>
                          <p className="mt-1 text-primary">
                            <strong>Mini-project:</strong> {task.mini_project_recommendation}
                          </p>
                        </div>
                      ))}
                    </div>
                  </>
                )}
              </CardContent>
            </Card>
          )}

          {/* Tab 2: Resume Assistant */}
          {activeTab === "assistant" && (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">AI Resume Improvement Assistant</CardTitle>
                <CardDescription>
                  Grounded strictly in your saved resume—never fabricates roles, metrics, or credentials.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex flex-wrap gap-2">
                  {ASSISTANT_PROMPTS.map((item) => (
                    <Button
                      key={item.type}
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={assistantLoading}
                      onClick={() => handleAskAssistant(item.type)}
                    >
                      {item.label}
                    </Button>
                  ))}
                </div>
                <div className="flex gap-2">
                  <Input
                    aria-label="Ask custom resume question"
                    value={customQuestion}
                    onChange={(e) => setCustomQuestion(e.target.value)}
                    placeholder="Ask a specific question about your resume..."
                  />
                  <Button
                    type="button"
                    disabled={assistantLoading || !customQuestion.trim()}
                    onClick={() => handleAskAssistant("custom_question")}
                  >
                    Ask
                  </Button>
                </div>

                {assistantResult && (
                  <div className="space-y-3 pt-2 text-xs">
                    <Alert variant="warning">{assistantResult.verification_notice}</Alert>
                    <div className="rounded-lg border bg-slate-50 p-4 text-sm text-slate-800 whitespace-pre-wrap">
                      {assistantResult.answer}
                    </div>
                    {assistantResult.suggestions.map((sug, idx) => (
                      <div key={idx} className="rounded-lg border p-3.5 space-y-1.5">
                        <Badge variant="outline">{sug.section}</Badge>
                        <p className="text-muted-foreground">
                          <strong>Original:</strong> {sug.original_text}
                        </p>
                        <p className="text-slate-900">
                          <strong>Suggested:</strong> {sug.suggested_rewrite}
                        </p>
                        <p className="text-amber-800">
                          <strong>Verify:</strong> {sug.verification_prompt}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          {/* Tab 3: Interview Prep */}
          {activeTab === "interview" && (
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <CardTitle className="text-base">Tailored Interview Preparation</CardTitle>
                    <CardDescription>
                      Technical, conceptual, project-based, scenario-based, and HR practice questions.
                    </CardDescription>
                  </div>
                  <div className="flex items-center gap-2">
                    <select
                      aria-label="Interview difficulty"
                      value={difficulty}
                      onChange={(e) =>
                        setDifficulty(e.target.value as "fresher" | "junior" | "mid")
                      }
                      className="h-9 rounded-md border border-input bg-card px-3 text-xs"
                    >
                      <option value="fresher">Fresher</option>
                      <option value="junior">Junior</option>
                      <option value="mid">Mid-level</option>
                    </select>
                    <Button
                      type="button"
                      size="sm"
                      disabled={interviewLoading}
                      onClick={handleGenerateInterview}
                    >
                      {interviewLoading ? "Generating..." : "Generate Questions"}
                    </Button>
                  </div>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                {interviewResult && (
                  <>
                    <Alert variant="info" className="text-xs">
                      {interviewResult.disclaimer}
                    </Alert>
                    <div className="space-y-3">
                      {interviewResult.questions.map((q, idx) => (
                        <div key={idx} className="rounded-lg border p-4 text-xs space-y-1.5">
                          <div className="flex items-center justify-between gap-2">
                            <Badge variant="default">{q.category.replace("_", " ")}</Badge>
                            <span className="text-muted-foreground">{q.focus_area}</span>
                          </div>
                          <p className="text-sm font-semibold text-slate-900">{q.question}</p>
                          {q.sample_answer && (
                            <p className="text-slate-700">
                              <strong>Sample approach:</strong> {q.sample_answer}
                            </p>
                          )}
                          {q.explanation && (
                            <p className="text-muted-foreground">
                              <strong>Why asked:</strong> {q.explanation}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  </>
                )}
              </CardContent>
            </Card>
          )}

          {/* Tab 4: What-If Simulator */}
          {activeTab === "simulator" && (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">What-If Career Simulator</CardTitle>
                <CardDescription>
                  Preview projected job match scores by adding hypothetical skills—never modifies
                  your saved profile unless you explicitly confirm.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex flex-wrap gap-2">
                  <Input
                    aria-label="Hypothetical skills comma separated"
                    value={hypotheticalInput}
                    onChange={(e) => setHypotheticalInput(e.target.value)}
                    placeholder="e.g., SQL, Docker, TensorFlow"
                    className="max-w-md"
                  />
                  <Button
                    type="button"
                    disabled={!selectedMatchId || simLoading}
                    onClick={handleRunSimulation}
                  >
                    {simLoading ? "Simulating..." : "Run Simulation"}
                  </Button>
                </div>

                {simResult && (
                  <div className="space-y-4 pt-2">
                    <Alert variant="warning" className="flex items-start gap-2 text-xs">
                      <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                      <span>{simResult.projection_notice}</span>
                    </Alert>

                    <div className="grid gap-4 sm:grid-cols-3">
                      <div className="rounded-lg border p-4">
                        <p className="text-xs text-muted-foreground">Current Job Match</p>
                        <p className="font-mono text-2xl font-bold">
                          {simResult.current_match_score}%
                        </p>
                      </div>
                      <div className="rounded-lg border border-indigo-200 bg-indigo-50/40 p-4">
                        <p className="text-xs text-muted-foreground">Simulated Projection</p>
                        <p className="font-mono text-2xl font-bold text-primary">
                          {simResult.simulated_match_score}%
                        </p>
                      </div>
                      <div className="rounded-lg border p-4">
                        <p className="text-xs text-muted-foreground">Projected Gain</p>
                        <p className="font-mono text-2xl font-bold text-emerald-700">
                          {simResult.match_score_delta >= 0 ? "+" : ""}
                          {simResult.match_score_delta}%
                        </p>
                      </div>
                    </div>

                    <div className="grid gap-4 sm:grid-cols-2 text-xs">
                      <div className="rounded-lg border p-3.5">
                        <p className="font-semibold text-emerald-700">Requirements Addressed</p>
                        <p className="mt-1 text-slate-700">
                          {simResult.addressed_requirements.join(", ") || "None"}
                        </p>
                      </div>
                      <div className="rounded-lg border p-3.5">
                        <p className="font-semibold text-amber-800">Remaining Gaps</p>
                        <p className="mt-1 text-slate-700">
                          {simResult.remaining_gaps.join(", ") || "None"}
                        </p>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-3">
                      <Button
                        type="button"
                        variant="outline"
                        onClick={handleConfirmSimulatedSkills}
                      >
                        Confirm &amp; Add These Skills to My Real Profile
                      </Button>
                      {confirmMessage && (
                        <span className="text-xs font-medium text-emerald-700">
                          {confirmMessage}
                        </span>
                      )}
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </AppShell>
  );
}
