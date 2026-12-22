export type PlanDays = 7 | 30 | 60 | 90;

export interface RoadmapTask {
  id: string;
  phase_label: string;
  skill_to_develop: string;
  why_it_matters: string;
  learning_objective: string;
  practice_exercise: string;
  mini_project_recommendation: string;
  estimated_hours: number;
  priority_rank: number;
  is_completed: boolean;
}

export interface RoadmapResponse {
  match_id: string;
  target_title: string;
  plan_days: PlanDays;
  tasks: RoadmapTask[];
  advisory_note: string;
}

export type AssistantPromptType =
  | "improve_summary"
  | "improve_projects"
  | "stronger_bullets"
  | "identify_weak_areas"
  | "recommend_projects"
  | "explain_missing_skills"
  | "job_tailored_improvements"
  | "custom_question";

export interface BulletSuggestion {
  section: string;
  original_text: string;
  suggested_rewrite: string;
  rationale: string;
  verification_prompt: string;
}

export interface ResumeAssistantResponse {
  analysis_id: string;
  prompt_type: AssistantPromptType;
  answer: string;
  suggestions: BulletSuggestion[];
  verification_notice: string;
}

export type InterviewCategory =
  | "technical"
  | "conceptual"
  | "project_based"
  | "scenario_based"
  | "hr";

export interface InterviewQuestion {
  category: InterviewCategory;
  question: string;
  focus_area: string;
  sample_answer: string | null;
  explanation: string | null;
}

export interface InterviewPrepResponse {
  analysis_id: string;
  target_title: string | null;
  questions: InterviewQuestion[];
  disclaimer: string;
}

export interface WhatIfSimulateResponse {
  analysis_id: string;
  match_id: string;
  target_title: string;
  current_match_score: number;
  simulated_match_score: number;
  match_score_delta: number;
  added_skills: string[];
  addressed_requirements: string[];
  remaining_gaps: string[];
  projection_notice: string;
}
