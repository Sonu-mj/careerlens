import { apiRequest } from "@/lib/apiClient";
import type {
  CreateJobDescriptionPayload,
  JobMatchResult,
  JobRoleTemplate,
  RoleRecommendationItem,
  SavedAnalysisSummary,
  UserJobDescription,
} from "@/types/matching";

export async function fetchUserAnalyses(): Promise<SavedAnalysisSummary[]> {
  const res = await apiRequest<{ items: SavedAnalysisSummary[] }>("/api/v1/resumes/analyses?limit=50");
  return res.items;
}

export function fetchJobTemplates(params?: {
  category?: string;
  search?: string;
}): Promise<JobRoleTemplate[]> {
  const query = new URLSearchParams();
  if (params?.category) query.set("category", params.category);
  if (params?.search) query.set("search", params.search);
  const qs = query.toString();
  return apiRequest<JobRoleTemplate[]>(`/api/v1/jobs/templates${qs ? `?${qs}` : ""}`);
}

export function fetchCustomJobDescriptions(): Promise<UserJobDescription[]> {
  return apiRequest<UserJobDescription[]>("/api/v1/jobs/descriptions");
}

export function createCustomJobDescription(
  payload: CreateJobDescriptionPayload,
): Promise<UserJobDescription> {
  return apiRequest<UserJobDescription>("/api/v1/jobs/descriptions", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function deleteCustomJobDescription(jdId: string): Promise<void> {
  return apiRequest<void>(`/api/v1/jobs/descriptions/${jdId}`, {
    method: "DELETE",
  });
}

export function evaluateJobMatch(payload: {
  analysis_id: string;
  job_template_id?: string | null;
  user_jd_id?: string | null;
}): Promise<JobMatchResult> {
  return apiRequest<JobMatchResult>("/api/v1/matches/evaluate", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchRoleRecommendations(
  analysisId: string,
  limit = 6,
): Promise<RoleRecommendationItem[]> {
  return apiRequest<RoleRecommendationItem[]>(
    `/api/v1/matches/recommendations?analysis_id=${encodeURIComponent(analysisId)}&limit=${limit}`,
    { method: "POST" },
  );
}
