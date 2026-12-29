# CareerLens AI

**AI-Powered Resume Analyzer and Intelligent Job Matching Platform**

CareerLens AI pairs structured resume extraction (Google Gemini API, backend-only) with deterministic, explainable scoring rubrics (`standard_v1` and `fresher_v1`), independent ATS diagnostics, 32 curated sample job-role templates, custom job description matching, personalized learning roadmaps, an AI resume improvement assistant, interview preparation, a What-If career simulator, and downloadable PDF reports.

---

## Project Links

- **GitHub Repository:** https://github.com/Apurb004/careerlens
- **Live Application URL:** Public deployment on Render is **pending** (local development only).

---

## Key Features

1. **Authentication & Security:** User registration, login, logout, and session restoration using Argon2id password hashing, short-lived JWT access tokens, HttpOnly rotating refresh cookies, and CSRF token protection.
2. **In-Memory Resume Parsing:** PDF (`PyMuPDF`) and DOCX (`python-docx`) validation (extension, magic-byte signature, 8 MB limit) and section extraction without storing original resume files on disk.
3. **Gemini AI Resume Intelligence:** Backend-only structured extraction of candidate profile, categorized/normalized skills, projects, education, experience, and certifications with evidence snippets.
4. **Explainable Resume Scoring & ATS Analysis:** Deterministic 0–100 Resume Quality Score (`standard_v1` and `fresher_v1` rubrics) plus independent ATS compatibility checks.
5. **Intelligent Job Matching & Skill-Gap Analysis:** 32 curated entry-level/early-career role templates (sample templates, not live vacancies) and user-provided custom job description matching with skill-gap prioritization.
6. **AI Career Coach & What-If Simulator:** 7/30/60/90-day learning roadmaps with persisted progress, grounded AI resume assistant, tailored interview question generator, and hypothetical skill-addition match projections.
7. **Dashboard, History & PDF Reports:** Analytics visualizations (`Recharts`), saved analysis history, account/analysis deletion, and streamed downloadable PDF reports (`ReportLab`).

---

## Technology Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, React Router, Recharts, Vitest, React Testing Library
- **Backend:** Python, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic, psycopg 3, Argon2id, PyJWT, Pytest, HTTPX
- **AI & Documents:** Google Gemini API (`google-genai`, backend-only), PyMuPDF, python-docx, ReportLab
- **Database:** PostgreSQL

---

## Architecture & Repository Structure

The frontend communicates with the FastAPI backend over versioned REST APIs under `/api/v1/` with strict separation between routes, business services, database models, Pydantic schemas, AI integration, document parsing, deterministic scoring, and job matching.

```text
careerlens/
├── backend/              # FastAPI + SQLAlchemy 2.x + Alembic + PyMuPDF + python-docx + ReportLab
├── frontend/             # React + TypeScript + Vite + Tailwind CSS + Recharts
├── docs/                 # Architecture, API contract, DB schema, scoring & security specs
├── render.yaml           # Render Blueprint (Static Site + Python Web Service + PostgreSQL)
├── DEPLOYMENT.md         # Step-by-step Render production deployment guide
├── .gitignore
└── README.md
```

---

## Local Development & Testing

### 1. Backend (FastAPI + PostgreSQL)

Requirements: Python 3.11+ and PostgreSQL 15+

```bash
cd backend
cp .env.example .env
# Edit .env with:
#   DATABASE_URL="postgresql+psycopg://<user>@127.0.0.1:5432/careerlens"
#   JWT_SECRET_KEY="<32+ char random secret>"
#   GEMINI_API_KEY="<your-gemini-api-key>"
#   GEMINI_MODEL="gemini-3.5-flash-lite"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8080
```

Run backend test suite:
```bash
cd backend
.venv/bin/pytest -v
```

### 2. Frontend (React + Vite)

Requirements: Node.js 20+ LTS and npm

```bash
cd frontend
cp .env.example .env
# Set VITE_API_BASE_URL=http://127.0.0.1:8080
npm ci
npm test
npm run dev -- --host 127.0.0.1 --port 5173
```

---

## Production Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) and [`render.yaml`](render.yaml) for Render Static Site + Python Web Service + PostgreSQL deployment instructions. Public deployment is currently pending.

---

## Documentation Index

- [Project Specification](docs/PROJECT_SPEC.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [REST API Contract](docs/API_CONTRACT.md)
- [Deterministic Scoring & Matching Spec](docs/SCORING_SPEC.md)
- [Security & Privacy Spec](docs/SECURITY_SPEC.md)
- [File Ownership Boundaries](docs/FILE_OWNERSHIP.md)
- [Phase Status](docs/PHASE_STATUS.md)
- [Implementation Roadmap](docs/IMPLEMENTATION_ROADMAP.md)
- [Render Deployment Guide](DEPLOYMENT.md)
