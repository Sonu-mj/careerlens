export interface JobRoleTemplate {
  id: string;
  slug: string;
  title: string;
  category: string;
  seniority_level: string;
  is_sample_template: boolean;
  notice: string;
  summary: string;
  required_skills: string[];
  preferred_skills: string[];
  project_keywords: string[];
  min_experience_months: number | null;
  required_education_level: string | null;
}

export interface UserJobDescription {
  id: string;
  title: string;
  company_label: string | null;
  required_skills: string[];
  preferred_skills: string[];
  project_keywords: string[];
  min_experience_months: number | null;
  required_education_level: string | null;
  parse_status: string;
  created_at: string;
}

export interface CreateJobDescriptionPayload {
  title: string;
  company_label: string | null;
  raw_jd_text: string;
}

export interface SkillGapItem {
  id: string | null;
  skill_name: string;
  canonical_name: string;
  requirement_type: "required" | "preferred";
  priority_level: "high" | "medium" | "low";
  potential_score_gain: number;
  rationale: string;
}

export interface JobMatchResult {
  id: string;
  analysis_id: string;
  job_template_id: string | null;
  user_jd_id: string | null;
  target_title: string;
  target_source: "sample_template" | "custom_jd";
  matching_version: string;
  match_score: number;
  applied_weights: Record<string, number>;
  component_scores: Record<string, { score: number; max: number; [key: string]: unknown }>;
  demonstrated_skills: string[];
  partially_demonstrated_skills: string[];
  missing_required_skills: string[];
  missing_preferred_skills: string[];
  relevant_projects: string[];
  strong_alignment_areas: string[];
  recommended_next_actions: string[];
  skill_gaps: SkillGapItem[];
  created_at: string;
}

export interface RoleRecommendationItem {
  template: JobRoleTemplate;
  match_score: number;
  strong_alignment_areas: string[];
  missing_required_skills: string[];
  recommended_next_actions: string[];
  component_scores: Record<string, { score: number; max: number }>;
}

export interface SavedAnalysisSummary {
  id: string;
  source_filename: string;
  file_type: string;
  analysis_status: string;
  total_score: number | null;
  ats_score: number | null;
  created_at: string;
}
