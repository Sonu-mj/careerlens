import { apiRequest, getCsrfToken, setCsrfToken } from "@/lib/apiClient";
import type {
  AuthResponse,
  AuthUser,
  CandidateProfile,
  LoginPayload,
  ProfileUpdatePayload,
  RegisterPayload,
} from "@/types/auth";

export async function ensureCsrfToken(): Promise<string> {
  const existing = getCsrfToken();
  if (existing) {
    return existing;
  }
  const res = await apiRequest<{ csrf_token: string }>("/api/v1/auth/csrf", {
    method: "GET",
    skipAuthRefresh: true,
  });
  setCsrfToken(res.csrf_token);
  return res.csrf_token;
}

export function registerAccount(payload: RegisterPayload): Promise<AuthResponse> {
  return apiRequest<AuthResponse>("/api/v1/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
    skipAuthRefresh: true,
  });
}

export function loginAccount(payload: LoginPayload): Promise<AuthResponse> {
  return apiRequest<AuthResponse>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
    skipAuthRefresh: true,
  });
}

export async function refreshAuthSession(): Promise<AuthResponse> {
  await ensureCsrfToken();
  return apiRequest<AuthResponse>("/api/v1/auth/refresh", {
    method: "POST",
    skipAuthRefresh: true,
    includeCsrf: true,
  });
}

export async function logoutAccount(): Promise<void> {
  await ensureCsrfToken();
  return apiRequest<void>("/api/v1/auth/logout", {
    method: "POST",
    skipAuthRefresh: true,
    includeCsrf: true,
  });
}

export function fetchCurrentUser(): Promise<AuthUser> {
  return apiRequest<AuthUser>("/api/v1/auth/me", { method: "GET" });
}

export function fetchCandidateProfile(): Promise<CandidateProfile> {
  return apiRequest<CandidateProfile>("/api/v1/profile", { method: "GET" });
}

export function updateCandidateProfile(payload: ProfileUpdatePayload): Promise<CandidateProfile> {
  return apiRequest<CandidateProfile>("/api/v1/profile", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}
