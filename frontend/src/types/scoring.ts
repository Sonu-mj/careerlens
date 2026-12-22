export type RubricMode = "auto" | "fresher_v1" | "standard_v1";

export interface CategoryScore {
  rule_id: string;
  key: string;
  label: string;
  awarded_points: number;
  max_points: number;
  explanation: string;
  positive_findings: string[];
  improvement_opportunities: string[];
  supporting_evidence: string[];
}

export interface ResumeScoreReport {
  total_score: number;
  rubric_used: "fresher_v1" | "standard_v1";
  scoring_version: string;
  categories: CategoryScore[];
  strengths: string[];
  weaknesses: string[];
  improvement_checklist: string[];
}

export interface ATSIssue {
  key: string;
  title: string;
  passed: boolean;
  severity: "critical" | "warning" | "info";
  message: string;
  suggested_correction: string | null;
  supporting_evidence: string[];
}

export interface ATSCompatibilityReport {
  ats_score: number;
  overall_status: "good" | "fair" | "needs_work";
  issues: ATSIssue[];
  limitation_notice: string;
}

export interface ScoreAnalysisRequest {
  rubric_mode: RubricMode;
  optional_jd_text: string | null;
}

export interface ScoredAnalysisResponse {
  analysis_id: string;
  source_filename: string;
  resume_score: ResumeScoreReport;
  ats_report: ATSCompatibilityReport;
}
