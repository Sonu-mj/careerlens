# CareerLens AI — Render Deployment Guide

This guide describes how to deploy **CareerLens AI** to Render using the root-level [`render.yaml`](render.yaml) Blueprint across three managed resources:

1. **`careerlens-frontend`** — Render Static Site (React + TypeScript + Vite)
2. **`careerlens-backend`** — Render Python Web Service (FastAPI + Gunicorn/Uvicorn + Alembic)
3. **`careerlens-db`** — Render PostgreSQL (Singapore region, co-located with backend)

> **Paid Production vs. Free Demo Plans:**  
> `render.yaml` specifies paid `starter` (Web Service) and `basic-256mb` (PostgreSQL) plans so `preDeployCommand: alembic upgrade head` is supported, services do not spin down, and PostgreSQL data persists beyond 30 days.  
> **DEMO ONLY (Free Plan Warning):** If you switch `plan` to `free` for a temporary university viva demo, note that Render Free Web Services spin down after 15 minutes of inactivity (slow cold starts), do not support `preDeployCommand` (you must run migrations manually or in start command), and Free PostgreSQL instances expire after 30 days. Free plans are **DEMO ONLY**, not production hosting.

---

## 1. Required Environment Variables

### Backend (`careerlens-backend`)

| Variable | Required | Example / Source | Purpose |
| :--- | :---: | :--- | :--- |
| `APP_ENV` | Yes | `production` | Enables production validation, `Secure; SameSite=None` cookies, and disables debug docs |
| `DATABASE_URL` | Yes | `fromDatabase: careerlens-db` | Internal Render PostgreSQL connection string (auto-normalized to `postgresql+psycopg://`) |
| `JWT_SECRET_KEY` | Yes | `generateValue: true` | 32+ char secret signing short-lived access JWTs |
| `GEMINI_API_KEY` | Yes | `AIza...` (prompted) | Backend-only Google Gemini API key |
| `GEMINI_MODEL` | Yes | `gemini-2.5-flash` | Configurable Gemini model name |
| `FRONTEND_ORIGIN` | Yes | `https://careerlens-frontend.onrender.com` | Explicit allowed CORS origin for browser requests with credentials |
| `MAX_UPLOAD_MB` | No | `8` | Maximum resume upload size in MB (default `8`) |
| `LOG_LEVEL` | No | `INFO` | Structured logging level (`INFO`, `WARNING`, `ERROR`) |

### Frontend (`careerlens-frontend` — Build-Time)

| Variable | Required | Example | Purpose |
| :--- | :---: | :--- | :--- |
| `VITE_API_BASE_URL` | Yes | `https://careerlens-backend.onrender.com` | Public HTTPS URL of the backend **without** `/api/v1` (the client appends `/api/v1/...` and `/health`) |
| `VITE_APP_NAME` | No | `CareerLens AI` | Display title |

---

## 2. Step-by-Step Deployment Instructions

### Step 1: Push the Repository to GitHub
1. Verify `.env` files are **not** tracked (`git status` should never show `backend/.env` or `frontend/.env`).
2. Commit and push your repository to GitHub (`main` branch).

### Step 2: Connect the Repository to Render
1. Sign in to the [Render Dashboard](https://dashboard.render.com/).
2. Click **New +** -> **Blueprint**.
3. Connect your GitHub account and select your `careerlens-ai` repository.

### Step 3: Deploy the Blueprint (`render.yaml`)
1. Render will detect [`render.yaml`](render.yaml) and preview `careerlens-db`, `careerlens-backend`, and `careerlens-frontend`.
2. When prompted for `sync: false` variables:
   - For **`GEMINI_API_KEY`**: Paste your Google Gemini API key.
   - For **`FRONTEND_ORIGIN`**: Temporarily enter `https://careerlens-frontend.onrender.com` (or update after Static Site URL is assigned).
   - For **`VITE_API_BASE_URL`**: Enter the public HTTPS URL of `careerlens-backend` (e.g., `https://careerlens-backend.onrender.com`).
3. Click **Apply** to provision the resources.

### Step 4: Connect Final Frontend & Backend URLs
1. Once both services finish their first deploy, copy the exact assigned URL of `careerlens-frontend` (`https://<your-frontend>.onrender.com`) and `careerlens-backend` (`https://<your-backend>.onrender.com`).
2. In `careerlens-backend` -> **Environment**, verify `FRONTEND_ORIGIN` matches the exact `https://` frontend URL (no trailing slash).
3. In `careerlens-frontend` -> **Environment**, verify `VITE_API_BASE_URL` matches the exact `https://` backend URL (no trailing `/api/v1`), then trigger **Manual Deploy -> Clear build cache & deploy** so Vite bakes the URL into the static bundle.

### Step 5: Verify Database Migrations
- On paid plans, `preDeployCommand: alembic upgrade head` runs automatically before each backend start.
- Inspect `careerlens-backend` -> **Logs** (or **Shell**) to confirm `Running upgrade ... -> 0003_learning_recommendations` succeeded.

### Step 6: Verify Health & Database Connectivity
1. Open `https://<your-backend>.onrender.com/health` -> expect HTTP `200` with `{"status": "ok", ...}`.
2. Open `https://<your-backend>.onrender.com/api/v1/health/db` -> expect HTTP `200` with `{"status": "ok", "database": "connected"}`.

### Step 7: Check Service Logs
- In Render Dashboard -> `careerlens-backend` -> **Logs**, confirm clean startup on `0.0.0.0:$PORT` and verify zero sensitive resume text, passwords, or API keys appear in request logs.

### Step 8: Run Live Production Smoke Tests
1. Visit `https://<your-frontend>.onrender.com` and verify the Landing Page shows `Backend Connected`.
2. Register a new account and refresh the browser (`F5`) to confirm `HttpOnly` refresh-cookie session restoration works across the separate frontend/backend domains.
3. Upload a `.pdf` and a `.docx` resume on `/analyze`, review/edit extracted fields, save, and compute Resume Quality Score + ATS Report.
4. Run Job Matching (`/jobs`), Skill Gap Analyzer (`/skill-gaps`), Career Roadmap + What-If Simulator (`/roadmap`), and AI Assistant (`/assistant`).
5. Download a PDF report (`/history` or `/analyze`), verify it opens cleanly, and confirm saved data persists across a backend service restart.
