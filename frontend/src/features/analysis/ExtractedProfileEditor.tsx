import { useState } from "react";
import {
  Award,
  Briefcase,
  CheckCircle2,
  FolderGit2,
  GraduationCap,
  Plus,
  Save,
  Sparkles,
  Trash2,
  User,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, Input, Label } from "@/components/ui/index";
import { ApiClientError } from "@/lib/apiClient";
import { saveReviewedAnalysis } from "@/services/resumeService";
import type {
  ExtractResumeResponse,
  ExtractedResumeProfile,
  SavedAnalysisDetail,
  SkillCategory,
} from "@/types/extraction";

const CATEGORY_LABELS: Record<SkillCategory, string> = {
  programming_language: "Programming Language",
  framework: "Framework",
  database: "Database",
  ai_ml: "AI & ML",
  data_science: "Data Science",
  cloud_platform: "Cloud Platform",
  devops: "DevOps",
  tool: "Tool",
  soft_skill: "Soft Skill",
};

export function ExtractedProfileEditor({
  extraction,
  onSaved,
}: {
  extraction: ExtractResumeResponse;
  onSaved?: (saved: SavedAnalysisDetail) => void;
}) {
  const [profile, setProfile] = useState<ExtractedResumeProfile>(extraction.extracted_profile);
  const [newSkillName, setNewSkillName] = useState("");
  const [newSkillCategory, setNewSkillCategory] = useState<SkillCategory>("tool");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [savedRecord, setSavedRecord] = useState<SavedAnalysisDetail | null>(null);

  const handleAddSkill = () => {
    const trimmed = newSkillName.trim();
    if (!trimmed) return;
    setProfile((prev) => ({
      ...prev,
      skills: [
        ...prev.skills,
        {
          raw_name: trimmed,
          canonical_name: trimmed.toLowerCase(),
          category: newSkillCategory,
          has_evidence: false,
          evidence_source: "skills_only",
          evidence_snippet: "Added manually during user review",
          source_section: "user_review",
          page_number: null,
          confidence: "high",
        },
      ],
    }));
    setNewSkillName("");
  };

  const handleRemoveSkill = (index: number) => {
    setProfile((prev) => ({
      ...prev,
      skills: prev.skills.filter((_, i) => i !== index),
    }));
  };

  const handleSave = async () => {
    setSaving(true);
    setSaveError(null);
    try {
      const saved = await saveReviewedAnalysis({
        source_filename: extraction.source_filename,
        file_type: extraction.file_type,
        file_size_bytes: extraction.file_size_bytes,
        layout_signals: extraction.layout_signals,
        extracted_profile: profile,
      });
      setSavedRecord(saved);
      onSaved?.(saved);
    } catch (err) {
      setSaveError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to save reviewed analysis. Please try again.",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Review & Save Action Bar */}
      <Card className="border-indigo-200 bg-indigo-50/40">
        <CardContent className="flex flex-col gap-3 pt-6 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-sm font-semibold text-slate-900">
              Review &amp; Correct Extracted Information Before Saving
            </p>
            <p className="text-xs text-slate-600">
              Original PDF/DOCX is not stored. Only your approved structured profile is saved.
            </p>
          </div>
          <Button type="button" onClick={handleSave} disabled={saving || savedRecord !== null}>
            <Save className="h-4 w-4" aria-hidden="true" />
            {saving
              ? "Saving..."
              : savedRecord
                ? "Analysis Saved"
                : "Approve & Save Analysis"}
          </Button>
        </CardContent>
      </Card>

      {saveError && <Alert variant="error">{saveError}</Alert>}
      {savedRecord && (
        <Alert variant="success" className="flex items-start gap-2.5">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
          <div>
            <p className="font-semibold">Structured analysis saved to your account</p>
            <p className="mt-0.5 font-mono text-xs text-emerald-800">
              ID: {savedRecord.id} · Status: {savedRecord.analysis_status}
            </p>
          </div>
        </Alert>
      )}

      {/* Candidate Profile Info */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <User className="h-4 w-4 text-primary" aria-hidden="true" />
            Candidate Profile
          </CardTitle>
          <CardDescription>Verify or correct extracted identity and summary fields.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="ext-name">Candidate Name</Label>
              <Input
                id="ext-name"
                value={profile.candidate_name ?? ""}
                onChange={(e) =>
                  setProfile((prev) => ({ ...prev, candidate_name: e.target.value || null }))
                }
                placeholder="Not specified in resume"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="ext-grad">Graduation Year</Label>
              <Input
                id="ext-grad"
                type="number"
                value={profile.graduation_year ?? ""}
                onChange={(e) => {
                  const val = e.target.value.trim();
                  setProfile((prev) => ({
                    ...prev,
                    graduation_year: val ? Number(val) : null,
                  }));
                }}
                placeholder="e.g., 2026"
              />
            </div>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="ext-summary">Professional Summary</Label>
            <textarea
              id="ext-summary"
              rows={3}
              value={profile.professional_summary ?? ""}
              onChange={(e) =>
                setProfile((prev) => ({
                  ...prev,
                  professional_summary: e.target.value || null,
                }))
              }
              className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              placeholder="No summary extracted"
            />
          </div>
        </CardContent>
      </Card>

      {/* Skills & Evidence */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Sparkles className="h-4 w-4 text-primary" aria-hidden="true" />
            Identified Skills &amp; Evidence ({profile.skills.length})
          </CardTitle>
          <CardDescription>
            Normalized across 9 categories with supporting evidence and confidence.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap gap-2">
            <Input
              aria-label="Add skill name"
              placeholder="Add missing skill (e.g., PostgreSQL)"
              value={newSkillName}
              onChange={(e) => setNewSkillName(e.target.value)}
              className="max-w-xs"
            />
            <select
              aria-label="New skill category"
              value={newSkillCategory}
              onChange={(e) => setNewSkillCategory(e.target.value as SkillCategory)}
              className="h-10 rounded-md border border-input bg-card px-3 text-sm"
            >
              {Object.entries(CATEGORY_LABELS).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
            <Button type="button" variant="outline" onClick={handleAddSkill}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              Add Skill
            </Button>
          </div>

          <div className="grid gap-2.5 sm:grid-cols-2">
            {profile.skills.map((skill, idx) => (
              <div
                key={`${skill.canonical_name}-${idx}`}
                className="flex flex-col justify-between rounded-lg border border-border bg-slate-50/70 p-3 text-xs"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="font-semibold text-slate-900">{skill.raw_name}</span>
                    {skill.canonical_name !== skill.raw_name.toLowerCase() && (
                      <span className="ml-1.5 font-mono text-[11px] text-muted-foreground">
                        ({skill.canonical_name})
                      </span>
                    )}
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      <Badge variant="default">{CATEGORY_LABELS[skill.category]}</Badge>
                      <Badge variant={skill.has_evidence ? "success" : "secondary"}>
                        {skill.has_evidence ? "Evidenced" : "Listed Only"}
                      </Badge>
                      <Badge variant="outline">{skill.confidence}</Badge>
                    </div>
                  </div>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    aria-label={`Remove ${skill.raw_name}`}
                    onClick={() => handleRemoveSkill(idx)}
                  >
                    <Trash2 className="h-3.5 w-3.5 text-slate-500" />
                  </Button>
                </div>
                {skill.evidence_snippet && (
                  <p className="mt-2 line-clamp-2 text-[11px] text-slate-600">
                    “{skill.evidence_snippet}”
                    {skill.page_number ? ` (p. ${skill.page_number})` : ""}
                  </p>
                )}
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Projects */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <FolderGit2 className="h-4 w-4 text-primary" aria-hidden="true" />
            Projects ({profile.projects.length})
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {profile.projects.length === 0 ? (
            <p className="text-sm text-muted-foreground">No projects extracted.</p>
          ) : (
            profile.projects.map((proj, idx) => (
              <div key={`${proj.title}-${idx}`} className="space-y-2.5 rounded-lg border p-4 text-sm">
                <div className="flex items-center justify-between gap-2">
                  <Input
                    aria-label={`Project ${idx + 1} title`}
                    value={proj.title}
                    onChange={(e) =>
                      setProfile((prev) => ({
                        ...prev,
                        projects: prev.projects.map((p, i) =>
                          i === idx ? { ...p, title: e.target.value } : p,
                        ),
                      }))
                    }
                    className="font-semibold"
                  />
                  <Badge variant="outline">{proj.confidence}</Badge>
                </div>
                <Input
                  aria-label={`Project ${idx + 1} problem solved`}
                  value={proj.problem_solved}
                  placeholder="Problem solved"
                  onChange={(e) =>
                    setProfile((prev) => ({
                      ...prev,
                      projects: prev.projects.map((p, i) =>
                        i === idx ? { ...p, problem_solved: e.target.value } : p,
                      ),
                    }))
                  }
                />
                <Input
                  aria-label={`Project ${idx + 1} contribution`}
                  value={proj.candidate_contribution}
                  placeholder="Your contribution"
                  onChange={(e) =>
                    setProfile((prev) => ({
                      ...prev,
                      projects: prev.projects.map((p, i) =>
                        i === idx ? { ...p, candidate_contribution: e.target.value } : p,
                      ),
                    }))
                  }
                />
                {proj.outcomes && (
                  <p className="text-xs text-emerald-700">Outcome: {proj.outcomes}</p>
                )}
                <div className="flex flex-wrap gap-1.5">
                  {proj.technologies_used.map((t) => (
                    <Badge key={t} variant="secondary">
                      {t}
                    </Badge>
                  ))}
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      {/* Education, Experience/Internships & Certifications */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <GraduationCap className="h-4 w-4 text-primary" aria-hidden="true" />
              Education ({profile.education.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {profile.education.length === 0 ? (
              <p className="text-muted-foreground">No education entries extracted.</p>
            ) : (
              profile.education.map((edu, idx) => (
                <div key={`${edu.degree}-${idx}`} className="rounded-lg border p-3">
                  <p className="font-semibold text-slate-900">
                    {edu.degree} {edu.field_of_study ? `— ${edu.field_of_study}` : ""}
                  </p>
                  <p className="text-xs text-slate-600">
                    {edu.institution ?? "Institution not specified"}
                    {edu.end_year ? ` · ${edu.end_year}` : ""}
                    {edu.grade_or_gpa ? ` · ${edu.grade_or_gpa}` : ""}
                  </p>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Briefcase className="h-4 w-4 text-primary" aria-hidden="true" />
              Experience &amp; Internships ({profile.experience.length + profile.internships.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {profile.experience.length + profile.internships.length === 0 ? (
              <p className="text-muted-foreground">No work or internship experience extracted.</p>
            ) : (
              [...profile.experience, ...profile.internships].map((exp, idx) => (
                <div key={`${exp.job_title}-${idx}`} className="rounded-lg border p-3">
                  <div className="flex items-center justify-between gap-2">
                    <p className="font-semibold text-slate-900">{exp.job_title}</p>
                    <Badge variant="secondary">{exp.employment_type}</Badge>
                  </div>
                  <p className="text-xs text-slate-600">
                    {exp.organization ?? "Organization unspecified"} · {exp.duration_months} mo
                  </p>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Award className="h-4 w-4 text-primary" aria-hidden="true" />
            Certifications &amp; Achievements (
            {profile.certifications.length + profile.achievements.length})
          </CardTitle>
        </CardHeader>
        <CardContent className="grid gap-2.5 sm:grid-cols-2">
          {profile.certifications.length + profile.achievements.length === 0 ? (
            <p className="text-sm text-muted-foreground">No certifications or achievements extracted.</p>
          ) : (
            [...profile.certifications, ...profile.achievements].map((cert, idx) => (
              <div key={`${cert.name}-${idx}`} className="rounded-lg border p-3 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900">{cert.name}</span>
                  <Badge variant="outline">{cert.entry_type}</Badge>
                </div>
                <p className="mt-1 text-muted-foreground">
                  {cert.issuer ?? "Issuer unspecified"}
                  {cert.issue_year ? ` · ${cert.issue_year}` : ""}
                </p>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
