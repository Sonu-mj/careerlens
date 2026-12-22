# CareerLens AI — Project Specification

**Document Status:** Phase 00 Blueprint (Baseline)  
**Project Title:** CareerLens AI — AI-Powered Resume Analyzer and Intelligent Job Matching Platform  

---

## 1. Purpose & Vision

CareerLens AI is a production-oriented, full-stack web platform that helps students, fresh graduates, and early-to-mid-career professionals evaluate their resumes objectively, understand ATS compatibility, benchmark themselves against target job roles or custom job descriptions, identify skill gaps, and plan actionable career improvements.

Designed for both real-world engineering rigor and clear demonstration in a university mini-project viva, CareerLens AI emphasizes:
- **Explainability:** Every score is deterministic, transparent, and backed by itemized evidence—never a black-box AI number.
- **Reliability:** AI is used strictly for structured extraction and grounded guidance; all scoring and matching use versioned deterministic algorithms.
- **Privacy:** Uploaded resumes are processed in memory and never persisted as raw files on disk; users retain full control to delete analyses and account data.

---

## 2. Fixed Technology Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend** | React, TypeScript, Vite, Tailwind CSS, shadcn/ui (Radix-based accessible primitives), React Router, Recharts |
| **Backend** | Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic |
| **Database** | PostgreSQL |
| **AI Provider** | Google Gemini API (backend-only access, configurable model via environment variable) |
| **Document Processing** | PyMuPDF (`fitz`) for PDF extraction, `python-docx` for DOCX extraction |
| **Testing** | Pytest, HTTPX, Vitest, React Testing Library |
| **Deployment (Phase 09)** | Render Static Site (Frontend), Render Python Web Service (Backend), Render PostgreSQL |

---

## 3. Functional Requirements

| ID | Requirement | Description |
| :--- | :--- | :--- |
| **FR-01** | User Registration & Authentication | Secure signup, login, token refresh, logout, profile retrieval, and account deletion using Argon2id password hashing and JWT tokens. |
| **FR-02** | Resume Upload (PDF & DOCX) | Upload resumes via drag-and-drop or file picker. Strictly validate extension, MIME/magic bytes, and max size (5 MB) in memory. |
| **FR-03** | Text & Structured Info Extraction | Extract raw text and layout signals via PyMuPDF / `python-docx`; parse structured candidate sections (skills, education, projects, experience, certifications) via Pydantic-validated Gemini output. |
| **FR-04** | AI-Based Skill Identification | Identify technical and soft skills along with exact supporting evidence quotes/contexts from the resume—without fabricating unstated skills. |
| **FR-05** | Explainable Resume Score (0–100) | Deterministic scoring across 6 categories with explicit Standard and Fresher-specific rubrics and itemized point breakdowns. |
| **FR-06** | ATS Compatibility Analysis | Deterministic checks for section headers, contact fields, formatting/readability traps (tables/columns/image-only PDFs), keyword density, and length norms. |
| **FR-07** | Intelligent Job Matching | Compare a resume analysis against curated sample job-role templates or user-provided job descriptions to produce a deterministic 0–100 Job Match Score. |
| **FR-08** | Skill Categorization | Classify target role requirements into **Matched Required**, **Missing Required**, **Matched Preferred**, and **Missing Preferred** skills. |
| **FR-09** | Skill-Gap Analysis | Rank missing skills by impact on match score and role criticality, explaining why each gap matters. |
| **FR-10** | Personalized Career Improvement Roadmap | Generate a structured, phased learning and project roadmap grounded strictly in verified skill gaps and target role needs. |
| **FR-11** | AI Resume Improvement Assistant | Provide grounded bullet-point rewrites, quantification prompts (never inventing metrics), and phrasing improvements tied to actual resume entries. |
| **FR-12** | Interview Question Generator | Generate tailored technical, project-deep-dive, and behavioral interview questions based on the candidate's actual resume and target role/gaps. |
| **FR-13** | What-If Career Simulator | Interactive simulation allowing users to toggle hypothetical added skills, projects, certifications, or experience to preview deterministic Resume Score and Job Match Score deltas. |
| **FR-14** | User Dashboard & Analysis History | View score trends (Recharts), past resume analyses, saved job matches, custom job descriptions, and score comparisons over time. |
| **FR-15** | Downloadable PDF Analysis Reports | Generate and download a clean, structured PDF summary containing scores, ATS diagnostics, matched/missing skills, and action items. |

---

## 4. Non-Functional Requirements

- **API Versioning:** All backend REST endpoints live under `/api/v1/`.
- **Strict Separation of Concerns:** Routes, business services, database models, Pydantic schemas, parsers, AI adapters, deterministic scoring, job matching, and PDF report generation are cleanly decoupled.
- **No Fabricated Results:** On AI failure, return an explicit error state with a retry mechanism—never synthesize fake scores or mock analysis outputs in production paths.
- **Rate Limiting:** Enforce request limits on authentication and Gemini-backed AI endpoints to prevent abuse and quota exhaustion.
- **Accessibility & Responsiveness:** WCAG-aligned labels, keyboard-navigable shadcn/ui controls, clear loading/empty/error states, responsive across desktop, tablet, and mobile viewports.
- **Privacy-First Logging:** Structured logs must never contain raw resume text, PII excerpts, passwords, JWTs, or API keys.

---

## 5. Explicit Scope Boundaries & Non-Goals

1. **No Live Job Scraping or Fake Vacancies:** CareerLens AI supports **curated sample job-role templates** (explicitly labelled as sample templates, not active vacancies) and **user-provided job descriptions**. It will never scrape external job boards or invent real-time job listings.
2. **No Permanent Storage of Original Files:** Original PDF/DOCX binaries are processed purely in RAM (`BytesIO`) and discarded immediately after extraction.
3. **No AI-Assigned Numeric Grades:** Google Gemini must never invent a numerical resume score or match score. All numeric scores are computed deterministically in Python.
4. **No AI Hallucinations:** Gemini prompts and Pydantic validators forbid inventing skills, degrees, employment history, projects, achievements, certifications, or quantified metrics not present in the source resume.
5. **No Frontend Secrets:** Gemini API keys, JWT signing secrets, and database credentials exist exclusively in backend environment variables.

---

## 6. Domain Glossary

- **Candidate Profile:** Optional user-level career context (target role, experience track preference such as `fresher` vs `experienced`, graduation year).
- **Resume Analysis:** A single evaluated snapshot of an uploaded resume containing extracted structured entities, Resume Quality Score (0–100), ATS diagnostics, and rubric metadata.
- **Fresher Rubric:** A specialized scoring configuration that reallocates formal employment weight to projects, practical coursework, and evidenced technical skills so students without full-time work history are evaluated fairly.
- **Job-Role Template:** A curated, seeded reference profile (e.g., *Junior Backend Developer (Sample Template)*) containing standardized mandatory skills, preferred skills, project expectations, and qualification criteria.
- **User Job Description (JD):** Custom job text pasted by a user and parsed into structured requirements for matching.
- **What-If Simulation:** A non-destructive calculation previewing how hypothetical skill/project/certification additions would alter deterministic scores.
