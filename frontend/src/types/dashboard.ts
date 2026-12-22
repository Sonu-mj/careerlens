import type { SavedAnalysisSummary } from "@/types/matching";

export interface ScoreTrendPoint {
  analysis_id: string;
  source_filename: string;
  created_at: string;
  resume_score: number | null;
  ats_score: number | null;
}

export interface BestMatchSummary {
  match_id: string;
  analysis_id: string;
  target_title: string;
  match_score: number;
  created_at: string;
}

export interface RoadmapProgress {
  completed: number;
  total: number;
  percent: number;
}

export interface DashboardSummary {
  total_analyses: number;
  latest_resume_score: number | null;
  latest_ats_score: number | null;
  current_career_goal: string | null;
  best_matching_roles: BestMatchSummary[];
  strongest_skills: string[];
  missing_skills: string[];
  roadmap_progress: RoadmapProgress;
  recent_analyses: SavedAnalysisSummary[];
  score_trends: ScoreTrendPoint[];
}

export interface HistoryItem {
  id: string;
  source_filename: string;
  file_type: string;
  analysis_status: string;
  rubric_used: string;
  total_score: number | null;
  ats_score: number | null;
  created_at: string;
}
