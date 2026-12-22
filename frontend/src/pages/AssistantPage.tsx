import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Bot, Send, Sparkles, User } from "lucide-react";

import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateBlocks";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, Input, Label } from "@/components/ui/index";
import { ApiClientError } from "@/lib/apiClient";
import { askResumeAssistant, fetchSavedMatches } from "@/services/careerService";
import { fetchUserAnalyses } from "@/services/matchingService";
import type { AssistantPromptType, BulletSuggestion } from "@/types/career";
import type { JobMatchResult, SavedAnalysisSummary } from "@/types/matching";

interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  text: string;
  suggestions?: BulletSuggestion[];
  verificationNotice?: string;
}

const STARTER_PROMPTS: { type: AssistantPromptType; label: string }[] = [
  { type: "improve_summary", label: "Improve my professional summary" },
  { type: "improve_projects", label: "Improve my project descriptions" },
  { type: "stronger_bullets", label: "Suggest stronger resume bullet points" },
  { type: "identify_weak_areas", label: "Identify weak areas" },
  { type: "recommend_projects", label: "Recommend projects for my target role" },
  { type: "explain_missing_skills", label: "Explain my missing skills" },
  { type: "job_tailored_improvements", label: "Suggest resume improvements for a selected job" },
];

export function AssistantPage() {
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [analyses, setAnalyses] = useState<SavedAnalysisSummary[]>([]);
  const [matches, setMatches] = useState<JobMatchResult[]>([]);
  const [selectedAnalysisId, setSelectedAnalysisId] = useState("");
  const [selectedMatchId, setSelectedMatchId] = useState("");

  const [inputText, setInputText] = useState("");
  const [messages, setMessages] = useState<ChatTurn[]>([]);

  const loadContext = useCallback(async () => {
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
      if (matchesData.length > 0) setSelectedMatchId(matchesData[0].id);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load assistant context.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadContext();
  }, [loadContext]);

  const sendPrompt = async (promptType: AssistantPromptType, displayText: string, customQ?: string) => {
    if (!selectedAnalysisId || sending) return;
    setError(null);

    const userMsg: ChatTurn = {
      id: `u-${Date.now()}`,
      role: "user",
      text: displayText,
    };
    setMessages((prev) => [...prev, userMsg]);
    setSending(true);

    try {
      const res = await askResumeAssistant({
        analysis_id: selectedAnalysisId,
        match_id: selectedMatchId || null,
        prompt_type: promptType,
        question: customQ,
      });
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          text: res.answer,
          suggestions: res.suggestions,
          verificationNotice: res.verification_notice,
        },
      ]);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "AI Assistant request failed.");
    } finally {
      setSending(false);
    }
  };

  const handleFormSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const trimmed = inputText.trim();
    if (!trimmed) return;
    setInputText("");
    void sendPrompt("custom_question", trimmed, trimmed);
  };

  return (
    <AppShell
      title="AI Career Assistant"
      subtitle="Conversational resume coaching grounded strictly in your saved profile"
    >
      {loading ? (
        <LoadingState label="Loading AI Assistant context..." />
      ) : analyses.length === 0 ? (
        <EmptyState
          icon={<Sparkles className="h-6 w-6" aria-hidden="true" />}
          title="Save a Resume Analysis First"
          description="Upload and save a resume analysis before starting a grounded coaching conversation."
        />
      ) : (
        <div className="space-y-6">
          <Card>
            <CardContent className="grid gap-4 pt-6 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="asst-analysis">Resume Context</Label>
                <select
                  id="asst-analysis"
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
                <Label htmlFor="asst-match">Target Job Match (Optional)</Label>
                <select
                  id="asst-match"
                  value={selectedMatchId}
                  onChange={(e) => setSelectedMatchId(e.target.value)}
                  className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm"
                >
                  <option value="">General Resume Review</option>
                  {matches.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.target_title} ({m.match_score}%)
                    </option>
                  ))}
                </select>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Suggested Starter Questions</CardTitle>
              <CardDescription>
                Responses are isolated to your account and never invent work history or metrics.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
              {STARTER_PROMPTS.map((item) => (
                <Button
                  key={item.type}
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={sending}
                  onClick={() => void sendPrompt(item.type, item.label)}
                >
                  {item.label}
                </Button>
              ))}
            </CardContent>
          </Card>

          {error && <ErrorState message={error} />}

          {/* Conversation Feed */}
          <Card>
            <CardContent className="space-y-4 pt-6">
              {messages.length === 0 ? (
                <p className="py-8 text-center text-sm text-muted-foreground">
                  Choose a starter question above or ask your own question below.
                </p>
              ) : (
                <div className="space-y-4 max-h-[28rem] overflow-y-auto pr-1">
                  {messages.map((msg) => (
                    <div
                      key={msg.id}
                      className={
                        msg.role === "user"
                          ? "ml-auto max-w-2xl rounded-xl bg-primary px-4 py-3 text-sm text-primary-foreground"
                          : "mr-auto max-w-3xl space-y-2.5 rounded-xl border bg-slate-50 p-4 text-sm text-slate-800"
                      }
                    >
                      <div className="flex items-center gap-2 text-xs font-semibold opacity-80">
                        {msg.role === "user" ? (
                          <User className="h-3.5 w-3.5" aria-hidden="true" />
                        ) : (
                          <Bot className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
                        )}
                        {msg.role === "user" ? "You" : "CareerLens AI Coach"}
                      </div>
                      <p className="whitespace-pre-wrap leading-relaxed">{msg.text}</p>
                      {msg.suggestions && msg.suggestions.length > 0 && (
                        <div className="space-y-2 pt-1">
                          {msg.suggestions.map((sug, i) => (
                            <div key={i} className="rounded-lg border bg-card p-3 text-xs space-y-1">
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
                      {msg.verificationNotice && (
                        <Alert variant="warning" className="text-xs">
                          {msg.verificationNotice}
                        </Alert>
                      )}
                    </div>
                  ))}
                  {sending && (
                    <p className="text-xs font-medium text-muted-foreground">
                      CareerLens AI Coach is reviewing your saved profile...
                    </p>
                  )}
                </div>
              )}

              <form onSubmit={handleFormSubmit} className="flex gap-2 border-t pt-4">
                <Input
                  aria-label="Ask CareerLens AI Coach"
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  placeholder="Ask about your resume, missing skills, or target role..."
                  disabled={sending}
                />
                <Button type="submit" disabled={sending || !inputText.trim()}>
                  <Send className="h-4 w-4" aria-hidden="true" />
                  Send
                </Button>
              </form>
            </CardContent>
          </Card>
        </div>
      )}
    </AppShell>
  );
}
