# CareerLens AI

**AI-Powered Resume Analyzer and Intelligent Job Matching Platform**

CareerLens AI pairs structured resume extraction (Google Gemini API, backend-only) with deterministic, explainable scoring rubrics (`standard_v1` and `fresher_v1`), independent ATS diagnostics, 32 curated sample job-role templates, custom JD matching, personalized learning roadmaps, an AI career assistant, a What-If career simulator, and downloadable PDF reports.

---

## Repository Structure

```text
careerlens-ai/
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
# Edit .env with your DATABASE_URL, JWT_SECRET_KEY (32+ chars), and GEMINI_API_KEY
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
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
npm ci
npm run build
npm test
npm run dev
```

---

## Production Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) and [`render.yaml`](render.yaml) for Render Static Site + Python Web Service + PostgreSQL deployment instructions.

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
