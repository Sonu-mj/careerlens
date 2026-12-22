import { apiRequest, downloadAuthenticatedBlob } from "@/lib/apiClient";
import type { DashboardSummary, HistoryItem } from "@/types/dashboard";

export function fetchDashboardSummary(): Promise<DashboardSummary> {
  return apiRequest<DashboardSummary>("/api/v1/dashboard/summary");
}

export function fetchAnalysisHistory(): Promise<HistoryItem[]> {
  return apiRequest<HistoryItem[]>("/api/v1/history");
}

export function deleteSavedAnalysis(analysisId: string): Promise<void> {
  return apiRequest<void>(`/api/v1/resumes/analyses/${analysisId}`, {
    method: "DELETE",
  });
}

export function deleteCurrentUserAccount(confirmPassword: string): Promise<void> {
  return apiRequest<void>("/api/v1/auth/me", {
    method: "DELETE",
    body: JSON.stringify({ confirm_password: confirmPassword }),
  });
}

export async function triggerAnalysisPdfDownload(analysisId: string): Promise<void> {
  const blob = await downloadAuthenticatedBlob(`/api/v1/resumes/analyses/${analysisId}/report`);
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `careerlens-report-${analysisId}.pdf`;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
