import { apiRequest } from "@/lib/apiClient";
import type {
  AssistantPromptType,
  InterviewPrepResponse,
  PlanDays,
  ResumeAssistantResponse,
  RoadmapResponse,
  RoadmapTask,
  WhatIfSimulateResponse,
} from "@/types/career";
import type { JobMatchResult } from "@/types/matching";

export function fetchSavedMatches(): Promise<JobMatchResult[]> {
  return apiRequest<JobMatchResult[]>("/api/v1/matches");
}

export function generateLearningRoadmap(payload: {
  match_id: string;
  plan_days: PlanDays;
  weekly_hours: number;
}): Promise<RoadmapResponse> {
  return apiRequest<RoadmapResponse>("/api/v1/career/roadmap", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchSavedRoadmap(matchId: string): Promise<RoadmapResponse> {
  return apiRequest<RoadmapResponse>(`/api/v1/career/roadmap/${matchId}`);
}

export function toggleRoadmapTask(taskId: string, isCompleted: boolean): Promise<RoadmapTask> {
  return apiRequest<RoadmapTask>(`/api/v1/career/roadmap/tasks/${taskId}`, {
    method: "PATCH",
    body: JSON.stringify({ is_completed: isCompleted }),
  });
}

export function askResumeAssistant(payload: {
  analysis_id: string;
  match_id: string | null;
  prompt_type: AssistantPromptType;
  question?: string;
}): Promise<ResumeAssistantResponse> {
  return apiRequest<ResumeAssistantResponse>("/api/v1/career/resume-assistant", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function generateInterviewQuestions(payload: {
  analysis_id: string;
  match_id: string | null;
  difficulty: "fresher" | "junior" | "mid";
}): Promise<InterviewPrepResponse> {
  return apiRequest<InterviewPrepResponse>("/api/v1/career/interview-questions", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function runWhatIfSimulation(payload: {
  analysis_id: string;
  match_id: string;
  hypothetical_skills: string[];
}): Promise<WhatIfSimulateResponse> {
  return apiRequest<WhatIfSimulateResponse>("/api/v1/simulator/run", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function confirmSimulatedSkills(payload: {
  analysis_id: string;
  confirmed_skills: string[];
}): Promise<unknown> {
  return apiRequest("/api/v1/simulator/confirm-skills", {
    method: "POST",
    body: JSON.stringify({ ...payload, confirm_update: true }),
  });
}
