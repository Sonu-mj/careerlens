import { useCallback, useEffect, useState } from "react";
import { Download, Eye, GitCompare, History, Trash2 } from "lucide-react";

import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateBlocks";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiClientError } from "@/lib/apiClient";
import {
  deleteSavedAnalysis,
  fetchAnalysisHistory,
  triggerAnalysisPdfDownload,
} from "@/services/dashboardService";
import { fetchSavedScoreReport } from "@/services/resumeService";
import type { HistoryItem } from "@/types/dashboard";
import type { ScoredAnalysisResponse } from "@/types/scoring";

export function HistoryPage() {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [items, setItems] = useState<HistoryItem[]>([]);

  const [selectedReport, setSelectedReport] = useState<ScoredAnalysisResponse | null>(null);
  const [compareLeftId, setCompareLeftId] = useState("");
  const [compareRightId, setCompareRightId] = useState("");

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchAnalysisHistory();
      setItems(data);
      if (data.length >= 2) {
        setCompareLeftId(data[0].id);
        setCompareRightId(data[1].id);
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load analysis history.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  const handleOpenReport = async (analysisId: string) => {
    setError(null);
    try {
      const report = await fetchSavedScoreReport(analysisId);
      setSelectedReport(report);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "This analysis has not been scored yet.",
      );
    }
  };

  const handleDelete = async (analysisId: string) => {
    setError(null);
    try {
      await deleteSavedAnalysis(analysisId);
      setItems((prev) => prev.filter((item) => item.id !== analysisId));
      if (selectedReport?.analysis_id === analysisId) {
        setSelectedReport(null);
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to delete analysis.");
    }
  };

  const leftItem = items.find((i) => i.id === compareLeftId);
  const rightItem = items.find((i) => i.id === compareRightId);

  return (
    <AppShell
      title="Analysis History &amp; Reports"
      subtitle="Browse saved analyses, compare previous scores, download PDFs, or delete records"
    >
      {loading ? (
        <LoadingState label="Loading analysis history..." />
      ) : error ? (
        <ErrorState message={error} onRetry={loadHistory} />
      ) : items.length === 0 ? (
        <EmptyState
          icon={<History className="h-6 w-6" aria-hidden="true" />}
          title="No Saved Analyses"
          description="Your saved resume analyses and downloadable PDF reports will appear here."
        />
      ) : (
        <div className="space-y-6">
          {/* Score Comparison */}
          {items.length >= 2 && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <GitCompare className="h-4 w-4 text-primary" aria-hidden="true" />
                  Compare Two Saved Analyses
                </CardTitle>
              </CardHeader>
              <CardContent className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-2 rounded-lg border p-3.5 text-xs">
                  <select
                    aria-label="First analysis to compare"
                    value={compareLeftId}
                    onChange={(e) => setCompareLeftId(e.target.value)}
                    className="h-9 w-full rounded-md border border-input bg-card px-2.5"
                  >
                    {items.map((i) => (
                      <option key={i.id} value={i.id}>
                        {i.source_filename} ({new Date(i.created_at).toLocaleDateString()})
                      </option>
                    ))}
                  </select>
                  {leftItem && (
                    <p className="font-mono">
                      Resume: {leftItem.total_score ?? "—"} / 100 · ATS:{" "}
                      {leftItem.ats_score ?? "—"} / 100
                    </p>
                  )}
                </div>

                <div className="space-y-2 rounded-lg border p-3.5 text-xs">
                  <select
                    aria-label="Second analysis to compare"
                    value={compareRightId}
                    onChange={(e) => setCompareRightId(e.target.value)}
                    className="h-9 w-full rounded-md border border-input bg-card px-2.5"
                  >
                    {items.map((i) => (
                      <option key={i.id} value={i.id}>
                        {i.source_filename} ({new Date(i.created_at).toLocaleDateString()})
                      </option>
                    ))}
                  </select>
                  {rightItem && (
                    <p className="font-mono">
                      Resume: {rightItem.total_score ?? "—"} / 100 · ATS:{" "}
                      {rightItem.ats_score ?? "—"} / 100
                    </p>
                  )}
                </div>
              </CardContent>
            </Card>
          )}

          {/* History List */}
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Saved Resume Analyses ({items.length})</CardTitle>
              <CardDescription>
                Original PDF/DOCX binaries are never stored; only structured results are retained.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {items.map((item) => (
                <div
                  key={item.id}
                  className="flex flex-col gap-3 rounded-lg border p-4 text-xs sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-slate-900">
                        {item.source_filename}
                      </span>
                      <Badge variant="outline">{item.file_type.toUpperCase()}</Badge>
                      <Badge variant={item.analysis_status === "scored" ? "success" : "secondary"}>
                        {item.analysis_status}
                      </Badge>
                    </div>
                    <p className="text-muted-foreground">
                      Saved {new Date(item.created_at).toLocaleString()} · Rubric:{" "}
                      {item.rubric_used} · Resume Score:{" "}
                      <strong>{item.total_score ?? "—"}</strong> · ATS:{" "}
                      <strong>{item.ats_score ?? "—"}</strong>
                    </p>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => void handleOpenReport(item.id)}
                    >
                      <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                      Open Report
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => void triggerAnalysisPdfDownload(item.id)}
                    >
                      <Download className="h-3.5 w-3.5" aria-hidden="true" />
                      Download PDF
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="destructive"
                      aria-label={`Delete ${item.source_filename}`}
                      onClick={() => void handleDelete(item.id)}
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      Delete
                    </Button>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>

          {/* Opened Older Report Detail */}
          {selectedReport && (
            <Card className="border-indigo-200">
              <CardHeader className="flex flex-row items-center justify-between">
                <div>
                  <CardTitle className="text-base">
                    Saved Report: {selectedReport.source_filename}
                  </CardTitle>
                  <CardDescription>
                    Resume Score: {selectedReport.resume_score.total_score}/100 · ATS Score:{" "}
                    {selectedReport.ats_report.ats_score}/100
                  </CardDescription>
                </div>
                <Button
                  type="button"
                  size="sm"
                  onClick={() => void triggerAnalysisPdfDownload(selectedReport.analysis_id)}
                >
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                  Download PDF
                </Button>
              </CardHeader>
              <CardContent className="grid gap-2.5 sm:grid-cols-3 text-xs">
                {selectedReport.resume_score.categories.map((cat) => (
                  <div key={cat.key} className="rounded-lg border p-3">
                    <p className="font-semibold text-slate-900">{cat.label}</p>
                    <p className="mt-1 font-mono text-primary">
                      {cat.awarded_points} / {cat.max_points}
                    </p>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </AppShell>
  );
}
