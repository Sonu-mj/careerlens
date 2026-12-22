import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Shield, Trash2, UserCog } from "lucide-react";

import { ErrorState, LoadingState } from "@/components/common/StateBlocks";
import { AppShell } from "@/components/layout/AppShell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, Input, Label } from "@/components/ui/index";
import { useAuth } from "@/hooks/useAuth";
import { ApiClientError } from "@/lib/apiClient";
import { fetchCandidateProfile, updateCandidateProfile } from "@/services/authService";
import { deleteCurrentUserAccount } from "@/services/dashboardService";
import type { ExperienceLevel, PreferredRubric } from "@/types/auth";

export function SettingsPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);

  const [targetRole, setTargetRole] = useState("");
  const [experienceLevel, setExperienceLevel] = useState<ExperienceLevel>("fresher");
  const [preferredRubric, setPreferredRubric] = useState<PreferredRubric>("auto");
  const [graduationYear, setGraduationYear] = useState("");
  const [currentStatus, setCurrentStatus] = useState("");

  const [deletePassword, setDeletePassword] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const loadProfile = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const profile = await fetchCandidateProfile();
      setTargetRole(profile.target_role ?? "");
      setExperienceLevel(profile.experience_level);
      setPreferredRubric(profile.preferred_rubric);
      setGraduationYear(profile.graduation_year ? String(profile.graduation_year) : "");
      setCurrentStatus(profile.current_status ?? "");
    } catch (err) {
      setLoadError(
        err instanceof ApiClientError ? err.message : "Failed to load candidate profile.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadProfile();
  }, [loadProfile]);

  const handleSave = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setSaveMessage(null);
    setSaveError(null);

    let parsedGradYear: number | null = null;
    if (graduationYear.trim()) {
      const num = Number(graduationYear.trim());
      if (!Number.isInteger(num) || num < 1970 || num > 2035) {
        setSaveError("Graduation year must be a valid year between 1970 and 2035.");
        return;
      }
      parsedGradYear = num;
    }

    setSaving(true);
    try {
      await updateCandidateProfile({
        target_role: targetRole.trim() || null,
        experience_level: experienceLevel,
        preferred_rubric: preferredRubric,
        graduation_year: parsedGradYear,
        current_status: currentStatus.trim() || null,
      });
      setSaveMessage("Profile preferences saved.");
    } catch (err) {
      setSaveError(
        err instanceof ApiClientError ? err.message : "Could not save profile preferences.",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell
      title="Settings &amp; Privacy"
      subtitle="Candidate rubric preferences, account details, and privacy controls"
    >
      {loading ? (
        <LoadingState label="Loading candidate profile..." />
      ) : loadError ? (
        <ErrorState message={loadError} onRetry={loadProfile} />
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <UserCog className="h-4 w-4 text-primary" aria-hidden="true" />
                Candidate Profile Preferences
              </CardTitle>
              <CardDescription>
                Signed in as <strong>{user?.full_name}</strong> ({user?.email}).
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSave} className="space-y-4">
                {saveMessage && <Alert variant="success">{saveMessage}</Alert>}
                {saveError && <Alert variant="error">{saveError}</Alert>}

                <div className="space-y-2">
                  <Label htmlFor="settings-role">Target Role</Label>
                  <Input
                    id="settings-role"
                    placeholder="e.g., Backend Python Developer"
                    value={targetRole}
                    onChange={(e) => setTargetRole(e.target.value)}
                    maxLength={120}
                  />
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor="settings-experience">Experience Level</Label>
                    <select
                      id="settings-experience"
                      value={experienceLevel}
                      onChange={(e) => setExperienceLevel(e.target.value as ExperienceLevel)}
                      className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    >
                      <option value="fresher">Fresher / Student</option>
                      <option value="junior">Junior (0–2 yrs)</option>
                      <option value="mid">Mid-level (2–5 yrs)</option>
                      <option value="senior">Senior (5+ yrs)</option>
                    </select>
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="settings-rubric">Preferred Scoring Track</Label>
                    <select
                      id="settings-rubric"
                      value={preferredRubric}
                      onChange={(e) => setPreferredRubric(e.target.value as PreferredRubric)}
                      className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                    >
                      <option value="auto">Auto (fresher_v1 / standard_v1)</option>
                      <option value="fresher_v1">Fresher Rubric (fresher_v1)</option>
                      <option value="standard_v1">Standard Rubric (standard_v1)</option>
                    </select>
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label htmlFor="settings-grad-year">Graduation Year</Label>
                    <Input
                      id="settings-grad-year"
                      type="number"
                      min={1970}
                      max={2035}
                      placeholder="2026"
                      value={graduationYear}
                      onChange={(e) => setGraduationYear(e.target.value)}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="settings-status">Current Status</Label>
                    <Input
                      id="settings-status"
                      placeholder="student / graduate / working"
                      value={currentStatus}
                      onChange={(e) => setCurrentStatus(e.target.value)}
                      maxLength={64}
                    />
                  </div>
                </div>

                <Button type="submit" disabled={saving}>
                  {saving ? "Saving..." : "Save Preferences"}
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card className="border-red-200/80">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base text-red-900">
                <Shield className="h-4 w-4 text-red-600" aria-hidden="true" />
                Privacy &amp; Data Deletion
              </CardTitle>
              <CardDescription>
                Original resume binaries are never saved. Permanently purge your account and all
                associated analyses, job descriptions, matches, and roadmaps.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  setDeleteError(null);
                  if (!deletePassword) {
                    setDeleteError("Enter your current password to confirm account deletion.");
                    return;
                  }
                  setDeleting(true);
                  try {
                    await deleteCurrentUserAccount(deletePassword);
                    await logout();
                    navigate("/login", { replace: true });
                  } catch (err) {
                    setDeleteError(
                      err instanceof ApiClientError
                        ? err.message
                        : "Account deletion failed.",
                    );
                  } finally {
                    setDeleting(false);
                  }
                }}
                className="space-y-4"
              >
                {deleteError && <Alert variant="error">{deleteError}</Alert>}
                <div className="space-y-2">
                  <Label htmlFor="delete-confirm-pw">Confirm Current Password</Label>
                  <Input
                    id="delete-confirm-pw"
                    type="password"
                    value={deletePassword}
                    onChange={(e) => setDeletePassword(e.target.value)}
                    placeholder="Enter password to permanently delete account"
                    disabled={deleting}
                  />
                </div>
                <Button type="submit" variant="destructive" disabled={deleting}>
                  <Trash2 className="h-4 w-4" aria-hidden="true" />
                  {deleting ? "Deleting Account..." : "Delete Account & All Data"}
                </Button>
              </form>
            </CardContent>
          </Card>
        </div>
      )}
    </AppShell>
  );
}
