# CareerLens AI — Implementation Roadmap & Phase Acceptance Criteria

**Document Status:** Phase 00 Blueprint (Baseline)  

---

## Phase 00 — Project Blueprint and Architecture
- **Goal:** Establish complete system architecture, data model, REST contracts, deterministic scoring specs, security rules, and file boundaries before writing code.
- **Deliverables:** All 9 markdown specifications in `docs/`.
- **Acceptance Criteria:**
  - Repository state inspected and documented.
  - Architecture and ER diagrams provided in Mermaid.
  - Standard and Fresher resume scoring rubrics + dynamic-weight job matching formulas fully specified.
  - Zero application source code created or modified.

---

## Phase 01 — Monorepo Scaffold, Database, Alembic & Authentication
- **Goal:** Bootstrap the `frontend/` and `backend/` workspaces, core configuration, PostgreSQL/Alembic setup, and full user authentication + candidate profile.
- **Key Deliverables:**
  - `.gitignore`, `.env.example`, `README.md`.
  - `backend/` FastAPI app factory, `core/config.py`, `core/logging.py`, `core/security.py` (Argon2id + JWT + refresh rotation), `core/exceptions.py`.
  - SQLAlchemy 2.x models (`User`, `CandidateProfile`, `RefreshToken`) + initial Alembic migration.
  - Routes: `/api/v1/health`, `/api/v1/health/db`, `/api/v1/auth/*`, `/api/v1/profile`.
  - `frontend/` Vite + React + TypeScript + Tailwind + shadcn/ui setup, React Router, typed `apiClient`, Login/Register/Profile pages.
- **Acceptance Criteria:**
  - Alembic migrates cleanly against PostgreSQL.
  - Pytest + HTTPX tests verify registration, Argon2id hashing, login, token refresh rotation/replay revocation, logout, `/me`, and profile updates.
  - Vitest + RTL tests verify login/register form validation and auth state flow.
  - Zero secrets in frontend code or logs.

---

## Phase 02 — In-Memory Resume Ingestion & Gemini Structured Extraction
- **Goal:** Accept PDF and DOCX uploads in memory, validate strictly, extract text/layout metadata, and run Pydantic-validated Gemini structured extraction.
- **Key Deliverables:**
  - `parsers/validator.py` (extension, 5 MB limit, magic bytes, DOCX zip-bomb guard).
  - `parsers/pdf_parser.py` (PyMuPDF) and `parsers/docx_parser.py` (`python-docx`).
  - `ai/client.py` (configurable `GEMINI_MODEL`, timeout, retry) and `ai/resume_extractor.py` with anti-hallucination Pydantic schemas.
  - Models & Alembic migration for `resume_analyses`, `extracted_skills`, `education_entries`, `project_entries`, `work_experience_entries`, `certification_entries`.
  - Temporary extraction persistence endpoint (`POST /api/v1/resumes/analyze`, `GET`, `RETRY`) ready for scoring hookup in Phase 03.
- **Acceptance Criteria:**
  - Corrupt/oversized/renamed `.txt`-as-`.pdf` files are rejected with clear `400`/`413` errors.
  - Scanned/image-only PDFs return `422 EMPTY_OR_SCANNED_DOCUMENT`.
  - Zero uploaded files are saved to disk.
  - Mocked Gemini failure tests verify clean `502`/`503` errors with retry support and zero fabricated data.

---

## Phase 03 — Deterministic Resume Scoring Engine & ATS Analyzer
- **Goal:** Implement `scoring/taxonomy.py`, `scoring/ats_analyzer.py`, and `scoring/resume_scorer.py` (`standard_v1` & `fresher_v1`) and wire them into `POST /api/v1/resumes/analyze`.
- **Key Deliverables:**
  - Skill normalization & alias mapping dictionary.
  - Deterministic `standard_v1` and `fresher_v1` scoring engines producing itemized `score_breakdown`.
  - Deterministic ATS compatibility checks (`ats_score` + `ats_diagnostics`).
  - Frontend Resume Upload + Analysis Breakdown UI (category bars, ATS checklist, extracted evidence badges).
- **Acceptance Criteria:**
  - Unit tests verify a zero-experience student with strong projects/skills/education scores fairly under `fresher_v1` (up to 100 possible) without an automatic 15-point penalty.
  - Identical structured inputs always yield identical deterministic scores.
  - Integration tests confirm scores and breakdowns persist accurately in PostgreSQL.

---

## Phase 04 — Curated Job-Role Templates, Custom JDs & Job Matching Engine
- **Goal:** Seed sample job-role templates, support user-provided custom JDs, and implement the deterministic Job Matching & Skill-Gap engine.
- **Key Deliverables:**
  - Models & Alembic migration for `job_role_templates`, `user_job_descriptions`, `job_match_results`, `skill_gaps`.
  - Idempotent seeder (`db/seed.py`) with 8–10 curated sample templates explicitly flagged `is_sample_template = True`.
  - `ai/jd_parser.py` for parsing user-pasted custom job descriptions.
  - `matching/matcher.py` implementing base `50/20/15/10/5` weights + dynamic weight recalculation for omitted criteria + prioritized `skill_gaps`.
  - Frontend Job Explorer, Custom JD input, and Match & Skill-Gap results view.
- **Acceptance Criteria:**
  - Unit tests verify exact dynamic weight normalization when `preferred_skills`, `min_experience_months`, or `required_education_level` are omitted.
  - Required, preferred, and missing skills are accurately categorized with zero invented skills.
  - All seeded templates clearly display sample-template disclaimers in UI and API responses.

---

## Phase 05 — AI Career Guidance & Rate Limiting
- **Goal:** Implement personalized career improvement roadmap, AI resume improvement assistant, interview question generator, and production rate limiting.
- **Key Deliverables:**
  - Model & migration for `learning_recommendations`.
  - `ai/career_advisor.py` generating grounded roadmaps, bullet rewrites (with metric placeholders instead of invented numbers), and tailored interview questions.
  - `core/rate_limit.py` enforcing limits on auth and Gemini-backed endpoints with standard `X-RateLimit-*` headers.
  - Endpoints: `/api/v1/career/roadmap`, `/api/v1/career/resume-suggestions`, `/api/v1/career/interview-questions`.
  - Frontend Career Studio tabs (Roadmap, Resume Assistant, Interview Prep).
- **Acceptance Criteria:**
  - AI outputs validate strictly against Pydantic schemas and never fabricate candidate experience or numbers.
  - Rate limit tests verify `429 Too Many Requests` when thresholds are exceeded.
  - Graceful error + retry UX verified when Gemini is unavailable.

---

## Phase 06 — What-If Career Simulator, Dashboard & Analysis History
- **Goal:** Implement deterministic What-If score simulations, dashboard KPIs/charts, and historical timeline tracking.
- **Key Deliverables:**
  - `matching/simulator.py` + `POST /api/v1/simulator/run`.
  - Model & migration for `analysis_history_events` + event recording across analyses, matches, roadmaps, and reports.
  - Endpoints: `/api/v1/dashboard/summary`, `/api/v1/history`.
  - Frontend What-If Simulator interactive panel and Dashboard with Recharts visualizations (score trend line chart, category radar/bar chart) + History table.
- **Acceptance Criteria:**
  - Simulator calls never mutate saved `resume_analyses` or `job_match_results` rows.
  - Baseline + delta calculations match deterministic Python engine outputs exactly.
  - Empty, loading, and multi-entry dashboard states render cleanly.

---

## Phase 07 — Downloadable PDF Reports & Data Privacy Controls
- **Goal:** Generate downloadable PDF analysis reports in memory and implement complete deletion controls for analyses and user accounts.
- **Key Deliverables:**
  - `reports/pdf_generator.py` generating formatted PDF reports in `BytesIO`.
  - `GET /api/v1/resumes/analyses/{analysis_id}/report`.
  - `DELETE /api/v1/resumes/analyses/{analysis_id}`, `DELETE /api/v1/jobs/descriptions/{jd_id}`, `DELETE /api/v1/matches/{match_id}`, and `DELETE /api/v1/auth/me`.
  - Frontend report download button and Account & Privacy Settings page with confirmation dialogs.
- **Acceptance Criteria:**
  - Downloaded PDF returns `application/pdf` with valid `%PDF-` header and contains score breakdown, ATS diagnostics, and skill gaps without writing temp files to disk.
  - Integration tests confirm `DELETE /api/v1/auth/me` removes all cascaded user rows across every table.

---

## Phase 08 — Frontend Polish, Accessibility, Responsiveness & End-to-End QA
- **Goal:** Refine UI/UX across desktop, tablet, and mobile viewports, audit accessibility, verify all error/empty/loading states, and expand frontend + backend test coverage.
- **Key Deliverables:**
  - WCAG-friendly form labels, keyboard navigation, focus states, ARIA attributes, and responsive layouts.
  - Comprehensive Vitest + React Testing Library suite and Pytest integration suite.
  - Cross-stack contract audit against `API_CONTRACT.md`.
- **Acceptance Criteria:**
  - All backend Pytest unit & integration tests pass.
  - All frontend Vitest + RTL tests pass and `npm run build` succeeds with zero TypeScript errors.
  - No console errors or unhandled promise rejections across primary user flows.

---

## Phase 09 — Render Deployment Configuration & Viva Readiness
- **Goal:** Package the application for Render deployment (Static Site + Python Web Service + PostgreSQL) and finalize documentation for viva demonstration.
- **Key Deliverables:**
  - `deploy/render.yaml` (Render Blueprint), build/start scripts, SPA rewrite config, production CORS/SSL settings.
  - Final `README.md` with local setup, test commands, Render deployment guide, and viva walkthrough script.
- **Acceptance Criteria:**
  - Production build & startup commands validated cleanly.
  - `/api/v1/health` and `/api/v1/health/db` verified.
  - `.env.example` covers all required variables without committing any real secrets.
