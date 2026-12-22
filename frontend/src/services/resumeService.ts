import { apiRequest, uploadFileWithProgress, type UploadTask } from "@/lib/apiClient";
import type {
  ExtractResumeResponse,
  SaveExtractedAnalysisRequest,
  SavedAnalysisDetail,
} from "@/types/extraction";
import type { ParsedResumeResponse } from "@/types/parser";
import type { ScoreAnalysisRequest, ScoredAnalysisResponse } from "@/types/scoring";

export const MAX_RESUME_BYTES = 8 * 1024 * 1024; // 8 MB

export function validateResumeFileClient(file: File): string | null {
  const lower = file.name.toLowerCase();
  if (!lower.endsWith(".pdf") && !lower.endsWith(".docx")) {
    return "Unsupported file format. Please choose a .pdf or .docx file.";
  }
  if (file.size === 0) {
    return "The selected file is empty (0 bytes).";
  }
  if (file.size > MAX_RESUME_BYTES) {
    return "File exceeds the 8 MB maximum upload size.";
  }
  return null;
}

export function parseResumeUpload(
  file: File,
  onProgress?: (percent: number) => void,
): UploadTask<ParsedResumeResponse> {
  return uploadFileWithProgress<ParsedResumeResponse>("/api/v1/resumes/parse", file, onProgress);
}

export function extractResumeUpload(
  file: File,
  onProgress?: (percent: number) => void,
): UploadTask<ExtractResumeResponse> {
  return uploadFileWithProgress<ExtractResumeResponse>("/api/v1/resumes/extract", file, onProgress);
}

export function saveReviewedAnalysis(
  payload: SaveExtractedAnalysisRequest,
): Promise<SavedAnalysisDetail> {
  return apiRequest<SavedAnalysisDetail>("/api/v1/resumes/analyses", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function scoreSavedAnalysis(
  analysisId: string,
  payload: ScoreAnalysisRequest,
): Promise<ScoredAnalysisResponse> {
  return apiRequest<ScoredAnalysisResponse>(`/api/v1/resumes/analyses/${analysisId}/score`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchSavedScoreReport(analysisId: string): Promise<ScoredAnalysisResponse> {
  return apiRequest<ScoredAnalysisResponse>(`/api/v1/resumes/analyses/${analysisId}/score`, {
    method: "GET",
  });
}
