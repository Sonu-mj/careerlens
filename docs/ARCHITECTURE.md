# CareerLens AI — System Architecture

**Document Status:** Phase 00 Blueprint (Baseline)  

---

## 1. Architectural Overview

CareerLens AI follows a **decoupled client-server monorepo architecture** with a React + TypeScript Single Page Application (SPA) frontend and a modular Python + FastAPI backend communicating exclusively via versioned REST APIs under `/api/v1/`.

### Core Architectural Principles
1. **Strict Layer Isolation:** HTTP transport (FastAPI routes) is separated from business orchestration (services), persistence (SQLAlchemy models/repositories), AI integration (Gemini client + strict Pydantic schemas), document parsing (PyMuPDF/`python-docx`), and deterministic math (scoring/matching engines).
2. **In-Memory Document Processing:** Uploaded PDF and DOCX bytes are validated and parsed in memory (`io.BytesIO`). Zero raw resume files are written to disk.
3. **Deterministic Core + Bounded AI:** Gemini performs semantic extraction and grounded guidance generation; Python performs all scoring, ATS checks, job matching, and what-if simulations deterministically.
4. **Backend-Only AI & Secrets:** Only the FastAPI service holds `GEMINI_API_KEY`, `JWT_SECRET_KEY`, and `DATABASE_URL`.

---

## 2. System Architecture Diagram

```mermaid
flowchart TB
    User["User Browser (Desktop / Tablet / Mobile)"]

    subgraph Frontend["Render Static Site — React + TypeScript + Vite"]
        UI["shadcn/ui + Tailwind + Recharts"]
        Router["React Router + Auth Context"]
        APIClient["Typed API Client (/api/v1/*)"]
        UI --> Router --> APIClient
    end

    subgraph Backend["Render Python Web Service — FastAPI"]
        Gateway["API v1 Routers + CORS + Rate Limiter + Auth Middleware"]
        Services["Application Services Layer"]

        subgraph Ingestion["In-Memory Ingestion"]
            Validator["File Magic-Bytes & Size Validator"]
            Parsers["PyMuPDF (PDF) & python-docx (DOCX)"]
            Validator --> Parsers
        end

        subgraph AI["AI Integration Layer"]
            GeminiAdapter["Gemini API Client (Configurable Model)"]
            PydanticGuard["Structured Output & Anti-Hallucination Schemas"]
            GeminiAdapter --> PydanticGuard
        end

        subgraph Deterministic["Deterministic Engines"]
            ScoringEngine["Resume Quality & ATS Engine (v1.0.0)"]
            MatchingEngine["Job Match & Skill-Gap Engine (v1.0.0)"]
            SimEngine["What-If Simulator Engine"]
        end

        PDFReport["PDF Report Generator"]
        ORM["SQLAlchemy 2.x Models + Alembic"]

        Gateway --> Services
        Services --> Ingestion
        Services --> AI
        Services --> Deterministic
        Services --> PDFReport
        Services --> ORM
    end

    DB[("Render PostgreSQL")]
    GeminiAPI["Google Gemini API"]

    User <-->|"HTTPS"| Frontend
    APIClient <-->|"HTTPS JSON / Multipart / PDF"| Gateway
    ORM <-->|"SQL / TLS"| DB
    GeminiAdapter <-->|"HTTPS (Backend-Only Key)"| GeminiAPI
```

---

## 3. Monorepo Directory Structure

```text
careerlens-ai/
├── README.md
├── .gitignore
├── .env.example
├── docs/
│   ├── PROJECT_SPEC.md
│   ├── ARCHITECTURE.md
│   ├── API_CONTRACT.md
│   ├── DATABASE_SCHEMA.md
│   ├── SCORING_SPEC.md
│   ├── SECURITY_SPEC.md
│   ├── FILE_OWNERSHIP.md
│   ├── PHASE_STATUS.md
│   └── IMPLEMENTATION_ROADMAP.md
├── deploy/                          # Introduced in Phase 09
│   └── render.yaml
├── backend/
│   ├── alembic.ini
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   ├── app/
│   │   ├── main.py                  # FastAPI app factory, lifespan, middleware
│   │   ├── core/
│   │   │   ├── config.py            # Pydantic BaseSettings
│   │   │   ├── logging.py           # Structured PII-safe logger
│   │   │   ├── security.py          # Argon2id hashing, JWT encode/decode
│   │   │   ├── rate_limit.py        # Per-user / per-IP rate limiting
│   │   │   └── exceptions.py        # Domain exceptions & HTTP handlers
│   │   ├── db/
│   │   │   ├── base.py              # SQLAlchemy DeclarativeBase
│   │   │   ├── session.py           # Engine & SessionLocal / get_db
│   │   │   └── seed.py              # Sample job-role templates seeder
│   │   ├── models/                  # SQLAlchemy 2.x ORM models
│   │   ├── schemas/                 # Pydantic v2 request/response & AI schemas
│   │   ├── api/
│   │   │   ├── deps.py              # Auth & DB dependencies
│   │   │   └── v1/
│   │   │       ├── router.py        # Aggregates v1 routers
│   │   │       ├── health.py
│   │   │       ├── auth.py
│   │   │       ├── profile.py
│   │   │       ├── resumes.py
│   │   │       ├── jobs.py
│   │   │       ├── matches.py
│   │   │       ├── career.py
│   │   │       ├── simulator.py
│   │   │       └── dashboard.py
│   │   ├── parsers/
│   │   │   ├── validator.py         # Extension, MIME, magic-bytes, zip safety
│   │   │   ├── pdf_parser.py        # PyMuPDF text + layout signal extraction
│   │   │   └── docx_parser.py       # python-docx text + structure extraction
│   │   ├── ai/
│   │   │   ├── client.py            # Google Gemini SDK wrapper + retry/timeout
│   │   │   ├── prompts.py           # Prompt templates with injection guards
│   │   │   ├── resume_extractor.py  # Structured resume parsing via Gemini
│   │   │   ├── jd_parser.py         # Structured custom JD parsing via Gemini
│   │   │   └── career_advisor.py    # Roadmap, rewrite assistant, interview Qs
│   │   ├── scoring/
│   │   │   ├── taxonomy.py          # Canonical skill aliases & normalization
│   │   │   ├── ats_analyzer.py      # Deterministic ATS checks
│   │   │   └── resume_scorer.py     # Standard & Fresher deterministic scoring
│   │   ├── matching/
│   │   │   ├── matcher.py           # Deterministic Job Match & dynamic weights
│   │   │   └── simulator.py         # Deterministic What-If calculation
│   │   ├── reports/
│   │   │   └── pdf_generator.py     # Downloadable PDF report builder
│   │   └── services/                # Use-case orchestration layer
│   └── tests/
│       ├── conftest.py
│       ├── unit/
│       └── integration/
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── tailwind.config.ts
│   ├── components.json              # shadcn/ui config
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx
│   │   ├── routes/                  # React Router definitions & protected routes
│   │   ├── types/                   # TypeScript interfaces aligned to API_CONTRACT
│   │   ├── lib/                     # apiClient, auth storage, formatters, utils
│   │   ├── services/                # Endpoint-specific typed API functions
│   │   ├── hooks/                   # Custom React hooks (useAuth, useAnalysis...)
│   │   ├── components/
│   │   │   ├── ui/                  # shadcn/ui primitives
│   │   │   └── layout/              # Navbar, Sidebar, PageShell, ErrorBoundary
│   │   ├── features/
│   │   │   ├── auth/
│   │   │   ├── upload/
│   │   │   ├── analysis/
│   │   │   ├── jobs/
│   │   │   ├── matching/
│   │   │   ├── career/
│   │   │   ├── simulator/
│   │   │   └── dashboard/
│   │   └── pages/                   # Route-level page components
│   └── tests/
│       ├── setup.ts
│       └── ...                      # Vitest + React Testing Library specs
└── tests/                           # Cross-stack contract / smoke test docs & scripts
```

---

## 4. Module Dependency Map

Dependencies flow strictly downward/inward. Cyclic imports between modules are prohibited.

```mermaid
flowchart LR
    subgraph API["API Layer (api/v1/*)"]
        Routes["FastAPI Routers & Deps"]
    end

    subgraph AppServices["Service Layer (services/*)"]
        Services["Auth, Resume, Job, Match, Career, Simulator, Report Services"]
    end

    subgraph Domain["Domain & Integration Engines"]
        Parsers["parsers/* (PyMuPDF, python-docx)"]
        AI["ai/* (Gemini Client & Prompts)"]
        Scoring["scoring/* (ATS & Resume Scorer)"]
        Matching["matching/* (Job Matcher & Simulator)"]
        Reports["reports/* (PDF Generator)"]
    end

    subgraph Data["Data & Contracts"]
        Schemas["schemas/* (Pydantic v2)"]
        Models["models/* (SQLAlchemy 2.x)"]
        DB["db/* (Session & Seed)"]
    end

    subgraph Core["Cross-Cutting Core"]
        CoreMod["core/* (Config, Security, Logging, RateLimit, Exceptions)"]
    end

    Routes --> Services
    Routes --> Schemas
    Routes --> CoreMod

    Services --> Parsers
    Services --> AI
    Services --> Scoring
    Services --> Matching
    Services --> Reports
    Services --> Models
    Services --> Schemas
    Services --> DB

    AI --> Schemas
    AI --> CoreMod
    Scoring --> Schemas
    Matching --> Scoring
    Matching --> Schemas
    Reports --> Schemas
    Parsers --> CoreMod
    Models --> DB
    DB --> CoreMod
```

### Dependency Rules
- **Routes** never access `db.session` directly for business queries without going through `services/` (except simple health checks or `deps.py` auth resolution) and never invoke `ai/`, `scoring/`, or `parsers/` directly.
- **Scoring & Matching** are pure Python modules operating on Pydantic/dataclass inputs. They have **zero** dependencies on FastAPI, SQLAlchemy, or Gemini.
- **Parsers** operate purely on `bytes` / `BytesIO` and return structured extraction DTOs; they have zero database or AI dependencies.
- **AI Layer** talks only to Google Gemini and validates outputs into Pydantic schemas; it never reads/writes the database or computes numeric scores.

---

## 5. Key Runtime Data Flows

### 5.1 Resume Upload & Analysis Flow
1. Client sends `POST /api/v1/resumes/analyze` (`multipart/form-data`: file + optional `track_override`).
2. Auth middleware verifies JWT; rate limiter checks user quota.
3. `parsers/validator.py` checks file size ($\le 5$ MB), extension, and magic bytes in memory.
4. `parsers/pdf_parser.py` or `docx_parser.py` extracts text, page count, section headings, bullet metrics, and layout/ATS signals (`has_tables`, `image_only_suspected`, `font_count`, etc.). Original bytes are discarded immediately after extraction.
5. `ai/resume_extractor.py` calls Gemini with untrusted-input delimiters and strict Pydantic schema to extract structured skills (with evidence quotes), education, projects, work experience, certifications, and achievements.
6. If Gemini fails or returns invalid data, a `502`/`503` structured error is returned with a retry path—no fake results are created.
7. `scoring/ats_analyzer.py` and `scoring/resume_scorer.py` deterministically compute the Resume Quality Score (0–100) using `fresher_v1` or `standard_v1` rubric, plus the ATS compatibility breakdown.
8. `services/resume_service.py` persists the structured analysis, child records, and an `analysis_history_events` entry inside a single PostgreSQL transaction, then returns the full JSON payload.

### 5.2 Intelligent Job Matching Flow
1. User selects a seeded `JobRoleTemplate` or submits/selects a `UserJobDescription`.
2. For custom JDs, `ai/jd_parser.py` extracts structured mandatory skills, preferred skills, minimum experience, and education requirement (with deterministic fallback regex/keyword validation).
3. `matching/matcher.py` aligns normalized candidate skills, evidence, projects, experience, and education against target requirements, dynamically redistributing weights for omitted job criteria.
4. `services/match_service.py` persists `job_match_results` and `skill_gaps`, returning match scores and prioritized gap breakdowns.

### 5.3 What-If Career Simulator Flow
1. Client posts hypothetical adjustments (added skills, hypothetical project, certification, or experience months) to `POST /api/v1/simulator/run` referencing an existing `analysis_id` and optional `target_job`.
2. `matching/simulator.py` clones the extracted structured representation in memory and re-runs `resume_scorer` and (if target specified) `matcher` deterministically.
3. Returns baseline vs simulated scores and category deltas without mutating the stored resume analysis.

---

## 6. Render Deployment Architecture (Target for Phase 09)

| Component | Render Service Type | Configuration Highlights |
| :--- | :--- | :--- |
| **Frontend** | Render Static Site | Build command: `npm ci && npm run build`; Publish dir: `frontend/dist`; SPA rewrite rule `/* -> /index.html`; `VITE_API_BASE_URL` points to backend URL. |
| **Backend** | Render Python Web Service | Root dir: `backend`; Build: `pip install -r requirements.txt`; Pre-deploy / start runs `alembic upgrade head`; served via `uvicorn` / `gunicorn -k uvicorn.workers.UvicornWorker`; CORS restricted to frontend origin. |
| **Database** | Render PostgreSQL | Managed PostgreSQL instance connected via internal `DATABASE_URL` with SSL enforced in production. |

### Ephemeral Filesystem Consideration
Render Python Web Services use an ephemeral disk that resets on deploy/restart. Because CareerLens AI processes resume uploads purely in `BytesIO` and generates PDF analysis reports on demand in memory (`StreamingResponse`), **zero persistent local filesystem storage is required**.
