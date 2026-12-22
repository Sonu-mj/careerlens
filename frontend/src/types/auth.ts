export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface TokenSession {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  csrf_token: string;
}

export interface AuthResponse {
  user: AuthUser;
  tokens: TokenSession;
}

export interface RegisterPayload {
  full_name: string;
  email: string;
  password: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export type ExperienceLevel = "fresher" | "junior" | "mid" | "senior";
export type PreferredRubric = "auto" | "fresher_v1" | "standard_v1";

export interface CandidateProfile {
  target_role: string | null;
  experience_level: ExperienceLevel;
  preferred_rubric: PreferredRubric;
  graduation_year: number | null;
  current_status: string | null;
  updated_at: string;
}

export interface ProfileUpdatePayload {
  target_role: string | null;
  experience_level: ExperienceLevel;
  preferred_rubric: PreferredRubric;
  graduation_year: number | null;
  current_status: string | null;
}
