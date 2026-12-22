import { apiRequest } from "@/lib/apiClient";
import type { ApiVersionResponse, HealthResponse } from "@/types/api";

export function fetchBackendHealth(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health");
}

export function fetchApiV1Info(): Promise<ApiVersionResponse> {
  return apiRequest<ApiVersionResponse>("/api/v1/");
}
