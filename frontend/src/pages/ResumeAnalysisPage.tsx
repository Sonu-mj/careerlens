import { useRef, useState, type ChangeEvent, type DragEvent } from "react";
import {
  CheckCircle2,
  FileUp,
  Lock,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from "lucide-react";

import { EmptyState, ErrorState } from "@/components/common/StateBlocks";
import { AppShell } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert } from "@/components/ui/index";
import { ExtractedProfileEditor } from "@/features/analysis/ExtractedProfileEditor";
import { ScoreAndAtsReport } from "@/features/analysis/ScoreAndAtsReport";
import { ApiClientError, UploadCancelledError, type UploadTask } from "@/lib/apiClient";
import { cn } from "@/lib/utils";
import { extractResumeUpload, validateResumeFileClient } from "@/services/resumeService";
import type { ExtractResumeResponse, SavedAnalysisDetail } from "@/types/extraction";

type UploadStage = "idle" | "uploading" | "processing" | "success" | "error" | "cancelled";

export function ResumeAnalysisPage() {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const activeTaskRef = useRef<UploadTask<ExtractResumeResponse> | null>(null);

  const [dragActive, setDragActive] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [stage, setStage] = useState<UploadStage>("idle");
  const [progress, setProgress] = useState(0);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [extractionResult, setExtractionResult] = useState<ExtractResumeResponse | null>(null);
  const [savedAnalysis, setSavedAnalysis] = useState<SavedAnalysisDetail | null>(null);

  const startExtraction = async (file: File) => {
    const clientError = validateResumeFileClient(file);
    if (clientError) {
      setSelectedFile(file);
      setExtractionResult(null);
      setSavedAnalysis(null);
      setStage("error");
      setErrorMessage(clientError);
      return;
    }

    setSelectedFile(file);
    setExtractionResult(null);
    setSavedAnalysis(null);
    setErrorMessage(null);
    setProgress(0);
    setStage("uploading");

    const task = extractResumeUpload(file, (pct) => {
      setProgress(pct);
      if (pct >= 100) {
        setStage("processing");
      }
    });
    activeTaskRef.current = task;

    try {
      const response = await task.promise;
      activeTaskRef.current = null;
      setProgress(100);
      setExtractionResult(response);
      setStage("success");
    } catch (err) {
      activeTaskRef.current = null;
      if (err instanceof UploadCancelledError) {
        setStage("cancelled");
        setErrorMessage("Resume upload and AI extraction were cancelled.");
      } else if (err instanceof ApiClientError) {
        setStage("error");
        setErrorMessage(err.message);
      } else {
        setStage("error");
        setErrorMessage("Unexpected error during AI resume extraction.");
      }
    }
  };

  const handleFileSelection = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      void startExtraction(file);
    }
    e.target.value = "";
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer.files?.[0];
    if (file) {
      void startExtraction(file);
    }
  };

  const handleCancel = () => {
    activeTaskRef.current?.cancel();
    activeTaskRef.current = null;
  };

  const handleRetry = () => {
    if (selectedFile) {
      void startExtraction(selectedFile);
    }
  };

  const isBusy = stage === "uploading" || stage === "processing";

  return (
    <AppShell
      title="Resume Analysis &amp; AI Extraction"
      subtitle="In-memory PDF/DOCX parsing followed by Gemini structured extraction for user review"
    >
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-4">
          <CardHeader>
            <CardTitle className="text-base">Upload Resume (PDF or DOCX)</CardTitle>
            <CardDescription>
              Max 8 MB. Processed in RAM and structured via Gemini without saving raw files.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div
              role="region"
              aria-label="Resume file dropzone"
              onDragOver={(e) => {
                e.preventDefault();
                if (!isBusy) setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={handleDrop}
              className={cn(
                "flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-10 text-center transition-colors",
                dragActive
                  ? "border-primary bg-indigo-50/70"
                  : "border-slate-300 bg-slate-50/70",
              )}
            >
              <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-indigo-50 text-primary">
                <FileUp className="h-6 w-6" aria-hidden="true" />
              </div>
              <p className="text-sm font-medium text-slate-900">
                Drag and drop your PDF or DOCX resume
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                Supported formats: .pdf, .docx · Max size: 8 MB
              </p>

              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx"
                onChange={handleFileSelection}
                className="hidden"
                aria-label="Choose resume file"
                disabled={isBusy}
              />

              <div className="mt-4 flex flex-wrap justify-center gap-2">
                <Button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={isBusy}
                >
                  Browse File
                </Button>
                {isBusy && (
                  <Button type="button" variant="outline" onClick={handleCancel}>
                    <XCircle className="h-4 w-4" aria-hidden="true" />
                    Cancel
                  </Button>
                )}
              </div>
            </div>

            {selectedFile && (
              <div className="rounded-lg border border-border bg-card p-3.5 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate font-medium text-slate-900">{selectedFile.name}</span>
                  <span className="shrink-0 font-mono text-muted-foreground">
                    {(selectedFile.size / 1024).toFixed(1)} KB
                  </span>
                </div>

                {(stage === "uploading" || stage === "processing") && (
                  <div className="mt-3 space-y-1.5">
                    <div className="flex items-center justify-between text-slate-600">
                      <span>
                        {stage === "uploading"
                          ? "Uploading securely..."
                          : "Extracting structured intelligence via Gemini..."}
                      </span>
                      <span className="font-mono">{progress}%</span>
                    </div>
                    <div
                      role="progressbar"
                      aria-valuenow={progress}
                      aria-valuemin={0}
                      aria-valuemax={100}
                      className="h-2 w-full overflow-hidden rounded-full bg-slate-200"
                    >
                      <div
                        className="h-full bg-primary transition-all duration-200"
                        style={{ width: `${progress}%` }}
                      />
                    </div>
                  </div>
                )}
              </div>
            )}

            {stage === "success" && extractionResult && (
              <Alert variant="success" className="flex items-start gap-2.5">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
                <div>
                  <p className="font-semibold">Extraction complete</p>
                  <p className="mt-0.5 text-xs text-emerald-800">
                    {extractionResult.privacy_notice}
                  </p>
                </div>
              </Alert>
            )}

            {stage === "cancelled" && errorMessage && (
              <Alert variant="warning" className="flex items-center justify-between gap-3">
                <span>{errorMessage}</span>
                {selectedFile && (
                  <Button type="button" size="sm" variant="outline" onClick={handleRetry}>
                    <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                    Retry
                  </Button>
                )}
              </Alert>
            )}

            {stage === "error" && errorMessage && (
              <ErrorState
                title="Extraction failed"
                message={errorMessage}
                onRetry={selectedFile ? handleRetry : undefined}
              />
            )}

            <div className="rounded-lg border border-border p-3.5 text-xs text-slate-600">
              <div className="flex items-center gap-2 font-medium text-slate-900">
                <Lock className="h-4 w-4 text-primary" aria-hidden="true" />
                Zero-Hallucination &amp; Privacy Guard
              </div>
              <p className="mt-1.5 leading-relaxed">
                Gemini extracts only stated evidence and never invents skills or numeric grades.
                Review and correct any field before saving.
              </p>
            </div>
          </CardContent>
        </Card>

        <div className="space-y-6 lg:col-span-8">
          {!extractionResult ? (
            <EmptyState
              icon={<ShieldCheck className="h-6 w-6" aria-hidden="true" />}
              title="Upload a Resume to Extract &amp; Review Structured Data"
              description="Once uploaded, Gemini extracts your profile, normalized skills with evidence, projects, education, experience, and certifications for your review."
              action={<Badge variant="outline">Backend-Only Gemini AI · Configurable Model</Badge>}
            />
          ) : (
            <>
              <ExtractedProfileEditor
                extraction={extractionResult}
                onSaved={(saved) => setSavedAnalysis(saved)}
              />
              {savedAnalysis && <ScoreAndAtsReport analysisId={savedAnalysis.id} />}
            </>
          )}
        </div>
      </div>
    </AppShell>
  );
}
