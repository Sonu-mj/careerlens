import type { DetectedSection, LayoutSignals } from "@/types/parser";

export type SkillCategory =
  | "programming_language"
  | "framework"
  | "database"
  | "ai_ml"
  | "data_science"
  | "cloud_platform"
  | "devops"
  | "tool"
  | "soft_skill";

export type ConfidenceLevel = "high" | "medium" | "low";

export interface ExtractedSkill {
  raw_name: string;
  canonical_name: string;
  category: SkillCategory;
  has_evidence: boolean;
  evidence_source:
    | "project"
    | "experience"
    | "internship"
    | "certification"
    | "education"
    | "skills_only";
  evidence_snippet: string | null;
  source_section: string | null;
  page_number: number | null;
  confidence: ConfidenceLevel;
}

export interface ExtractedEducation {
  degree: string;
  field_of_study: string | null;
  institution: string | null;
  start_year: number | null;
  end_year: number | null;
  grade_or_gpa: string | null;
  relevant_coursework: string[];
  evidence_snippet: string | null;
  source_section: string | null;
  page_number: number | null;
  confidence: ConfidenceLevel;
}

export interface ExtractedProject {
  title: string;
  problem_solved: string;
  technologies_used: string[];
  candidate_contribution: string;
  outcomes: string | null;
  has_quantified_impact: boolean;
  has_deployment_or_repo: boolean;
  complexity_tier: number;
  evidence_snippet: string | null;
  source_section: string | null;
  page_number: number | null;
  confidence: ConfidenceLevel;
}

export interface ExtractedExperience {
  job_title: string;
  organization: string | null;
  employment_type: "full_time" | "internship" | "part_time" | "freelance";
  duration_months: number;
  is_current: boolean;
  responsibilities: string[];
  has_quantified_impact: boolean;
  evidence_snippet: string | null;
  source_section: string | null;
  page_number: number | null;
  confidence: ConfidenceLevel;
}

export interface ExtractedCertification {
  name: string;
  issuer: string | null;
  issue_year: number | null;
  entry_type: "certification" | "achievement" | "hackathon" | "award";
  evidence_snippet: string | null;
  source_section: string | null;
  page_number: number | null;
  confidence: ConfidenceLevel;
}

export interface ExtractedResumeProfile {
  candidate_name: string | null;
  professional_summary: string | null;
  graduation_year: number | null;
  skills: ExtractedSkill[];
  education: ExtractedEducation[];
  experience: ExtractedExperience[];
  internships: ExtractedExperience[];
  projects: ExtractedProject[];
  certifications: ExtractedCertification[];
  achievements: ExtractedCertification[];
}

export interface ExtractResumeResponse {
  source_filename: string;
  file_type: "pdf" | "docx";
  file_size_bytes: number;
  layout_signals: LayoutSignals;
  sections: DetectedSection[];
  extracted_profile: ExtractedResumeProfile;
  privacy_notice: string;
}

export interface SaveExtractedAnalysisRequest {
  source_filename: string;
  file_type: "pdf" | "docx";
  file_size_bytes: number;
  layout_signals: LayoutSignals;
  extracted_profile: ExtractedResumeProfile;
}

export interface SavedAnalysisDetail {
  id: string;
  source_filename: string;
  file_type: string;
  file_size_bytes: number;
  analysis_status: string;
  rubric_used: string;
  scoring_version: string;
  total_score: number | null;
  ats_score: number | null;
  extracted_profile: ExtractedResumeProfile;
  created_at: string;
}
