# CareerLens AI — File Ownership & Module Boundaries

**Document Status:** Phase 00 Blueprint (Frozen Boundary Rules)  

---

## 1. Purpose

To preserve strict modularity and phase isolation across Phases 01–09, every file and directory has a single clear responsibility, owning phase, and permitted dependency set.

---

## 2. Backend Module Ownership Matrix

| Path / Module | Owning Phase | Responsibility | Allowed Dependencies | Forbidden Dependencies |
| :--- | :---: | :--- | :--- | :--- |
| `backend/app/core/*` | Phase 01 | Config, Argon2id/JWT security, PII-safe logging, rate limiting, domain exceptions | Stdlib, Pydantic Settings, `pwdlib`, `PyJWT` | `models`, `services`, `api`, `ai`, `scoring` |
| `backend/app/db/*` | Phase 01 | Engine, session factory, `Base`, template seeder | `core`, `models`, SQLAlchemy | `api`, `ai`, `parsers` |
| `backend/app/models/*` | Phase 01 (extended Ph 02–06) | SQLAlchemy 2.x ORM table definitions & relationships | `db.base`, SQLAlchemy | `api`, `services`, `ai`, `scoring`, `parsers` |
| `backend/app/schemas/*` | Phase 01 (extended Ph 02–07) | Pydantic v2 request/response & AI DTO contracts | Pydantic | `db`, `models`, `api`, `ai` |
| `backend/app/api/deps.py` | Phase 01 | FastAPI dependencies (`get_db`, `get_current_user`) | `core`, `db`, `models`, FastAPI | `ai`, `scoring`, `matching`, `parsers` |
| `backend/app/api/v1/auth.py`, `health.py`, `profile.py` | Phase 01 | Auth, health, and candidate profile HTTP routes | `schemas`, `services`, `api.deps`, `core.rate_limit` | Direct SQLAlchemy queries, `ai`, `parsers` |
| `backend/app/parsers/*` | Phase 02 | In-memory file validation, PyMuPDF PDF & `python-docx` DOCX extraction | `core.exceptions`, `fitz`, `docx`, stdlib | `db`, `models`, `ai`, `api` |
| `backend/app/ai/*` | Phase 02 (extended Ph 04–05) | Gemini API client, prompt templates, structured extraction & guidance | `core.config`, `core.exceptions`, `schemas`, Gemini SDK | `db`, `models`, `scoring`, `matching`, `api` |
| `backend/app/scoring/*` | Phase 03 | Skill taxonomy, deterministic ATS analyzer & Resume Quality Scorer (`v1.0.0`) | `schemas`, stdlib | `ai`, `db`, `models`, `api`, FastAPI |
| `backend/app/matching/*` | Phase 04 (Sim in Ph 06) | Deterministic Job Matcher, Skill-Gap analyzer, What-If Simulator | `scoring`, `schemas`, stdlib | `ai`, `db`, `models`, `api`, FastAPI |
| `backend/app/reports/*` | Phase 07 | In-memory PDF analysis report rendering | `schemas`, ReportLab/WeasyPrint | `ai`, `db`, `api` |
| `backend/app/services/*` | Phase 01–07 | Use-case orchestration across DB, parsers, AI, scoring, matching, reports | `models`, `schemas`, `parsers`, `ai`, `scoring`, `matching`, `reports`, `core` | FastAPI `Request`/`Response` objects |

---

## 3. Frontend Module Ownership Matrix

| Path / Module | Owning Phase | Responsibility | Allowed Dependencies | Forbidden Dependencies |
| :--- | :---: | :--- | :--- | :--- |
| `frontend/src/types/*` | Phase 01 (extended Ph 02–07) | TypeScript DTO interfaces matching `API_CONTRACT.md` | TypeScript only | React components, API secrets |
| `frontend/src/lib/*` | Phase 01 | `apiClient` (`fetch` wrapper, token refresh interceptor), utilities | `types`, `import.meta.env.VITE_API_BASE_URL` | Page components, backend code |
| `frontend/src/services/*` | Phase 01–07 | Domain-grouped API calls (`/api/v1/*`) | `lib`, `types` | UI components |
| `frontend/src/hooks/*` | Phase 01–08 | Auth state, async query/mutation hooks | `services`, `types`, React | Direct `fetch` bypassing `apiClient` |
| `frontend/src/components/ui/*` | Phase 01 / 08 | Accessible shadcn/ui primitives | Tailwind, Radix UI | `services`, business logic |
| `frontend/src/components/layout/*` | Phase 01 / 08 | App shell, responsive navigation, error boundaries | `components/ui`, `hooks`, React Router | Direct API calls |
| `frontend/src/features/*` | Phase 01–08 | Feature-scoped components (`auth`, `upload`, `analysis`, `jobs`, `matching`, `career`, `simulator`, `dashboard`) | `components/ui`, `hooks`, `services`, `types`, Recharts | Cross-feature internal imports unless via public barrel |
| `frontend/src/pages/*` | Phase 01–08 | Route-level views composing features | `features`, `components/layout`, `hooks` | Direct raw `fetch` |

---

## 4. Boundary Enforcement Rules

1. **Contract Freeze:** Once a phase is signed off, its endpoints in `API_CONTRACT.md`, table columns in `DATABASE_SCHEMA.md`, and deterministic weights in `SCORING_SPEC.md` are **frozen**. Backward-compatible additions require explicit documentation; breaking changes require stopping and asking for approval.
2. **Single Source of Truth for Math:** Frontend components NEVER re-implement Resume Score or Job Match formulas in TypeScript; they display server-computed values (and for What-If simulations, call `POST /api/v1/simulator/run`).
3. **No Secret Leakage:** `frontend/` must never reference `GEMINI_API_KEY`, `JWT_SECRET_KEY`, or `DATABASE_URL`. Only `VITE_API_BASE_URL` and `VITE_APP_NAME` are permitted in frontend env configuration.
4. **Deployment Files Isolation:** `deploy/render.yaml` and production build scripts belong strictly to **Phase 09** and must not be created prematurely.
