# CareerLens AI — REST API Contract

**Document Status:** Phase 00 Blueprint (Frozen Contract Target from Phase 01 onward)  
**Base Prefix:** `/api/v1`  
**Content Types:** `application/json`, `multipart/form-data` (uploads), `application/pdf` (report downloads)  

---

## 1. Global Conventions

### 1.1 Authentication
Protected endpoints require:
```http
Authorization: Bearer <access_token>
```
Refresh tokens are opaque secrets sent explicitly to `/api/v1/auth/refresh` and `/api/v1/auth/logout`.

### 1.2 Standard Error Response
All `4xx` and `5xx` errors return a uniform JSON envelope:
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Human-readable explanation of what went wrong.",
    "request_id": "req_01J...",
    "details": [
      { "field": "file", "issue": "Only .pdf and .docx files up to 5 MB are supported." }
    ]
  }
}
```

### 1.3 Standard Pagination Wrapper
List endpoints accept `?limit=20&offset=0` (`limit` 1..100, default 20) and return:
```json
{
  "items": [],
  "total": 0,
  "limit": 20,
  "offset": 0
}
```

### 1.4 Rate-Limit Headers
Rate-limited endpoints include:
- `X-RateLimit-Limit`
- `X-RateLimit-Remaining`
- `X-RateLimit-Reset`
- On breach: `429 Too Many Requests` with `Retry-After`.

---

## 2. API Endpoint Inventory

| Group | Method & Path | Auth | Rate Limit | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **Health** | `GET /api/v1/health` | Public | Standard | Liveness check |
| **Health** | `GET /api/v1/health/db` | Public | Standard | Database connectivity check |
| **Auth** | `POST /api/v1/auth/register` | Public | Strict | Create user account + initial profile |
| **Auth** | `POST /api/v1/auth/login` | Public | Strict | Authenticate and issue access + refresh tokens |
| **Auth** | `POST /api/v1/auth/refresh` | Public | Standard | Rotate refresh token & issue new access token |
| **Auth** | `POST /api/v1/auth/logout` | Bearer | Standard | Revoke provided refresh token |
| **Auth** | `GET /api/v1/auth/me` | Bearer | Standard | Fetch current user identity |
| **Auth** | `DELETE /api/v1/auth/me` | Bearer | Strict | Permanently delete user account & all data |
| **Profile** | `GET /api/v1/profile` | Bearer | Standard | Get candidate profile settings |
| **Profile** | `PUT /api/v1/profile` | Bearer | Standard | Update target role, experience level, rubric preference |
| **Resumes** | `POST /api/v1/resumes/analyze` | Bearer | AI-Limited | Upload PDF/DOCX, extract via Gemini, score deterministically |
| **Resumes** | `GET /api/v1/resumes/analyses` | Bearer | Standard | List user's saved resume analyses |
| **Resumes** | `GET /api/v1/resumes/analyses/{analysis_id}` | Bearer | Standard | Get full structured analysis, score breakdown & ATS diagnostics |
| **Resumes** | `DELETE /api/v1/resumes/analyses/{analysis_id}` | Bearer | Standard | Delete a resume analysis and cascaded records |
| **Resumes** | `POST /api/v1/resumes/analyses/{analysis_id}/retry` | Bearer | AI-Limited | Re-run failed extraction if transient AI error occurred |
| **Resumes** | `GET /api/v1/resumes/analyses/{analysis_id}/report` | Bearer | Standard | Download PDF analysis report (`application/pdf`) |
| **Jobs** | `GET /api/v1/jobs/templates` | Bearer | Standard | List curated sample job-role templates (filterable) |
| **Jobs** | `GET /api/v1/jobs/templates/{template_id}` | Bearer | Standard | Get details of a sample job-role template |
| **Jobs** | `POST /api/v1/jobs/descriptions` | Bearer | AI-Limited | Submit & parse a user-provided custom job description |
| **Jobs** | `GET /api/v1/jobs/descriptions` | Bearer | Standard | List user's saved custom job descriptions |
| **Jobs** | `GET /api/v1/jobs/descriptions/{jd_id}` | Bearer | Standard | Get parsed custom job description |
| **Jobs** | `DELETE /api/v1/jobs/descriptions/{jd_id}` | Bearer | Standard | Delete custom job description |
| **Matches** | `POST /api/v1/matches/evaluate` | Bearer | Standard | Run deterministic job match & skill-gap analysis |
| **Matches** | `GET /api/v1/matches` | Bearer | Standard | List user's job match results |
| **Matches** | `GET /api/v1/matches/{match_id}` | Bearer | Standard | Get full match breakdown, weights & skill gaps |
| **Matches** | `DELETE /api/v1/matches/{match_id}` | Bearer | Standard | Delete a match result |
| **Career AI** | `POST /api/v1/career/roadmap` | Bearer | AI-Limited | Generate personalized improvement roadmap for a match |
| **Career AI** | `POST /api/v1/career/resume-suggestions` | Bearer | AI-Limited | Generate grounded bullet/section improvement suggestions |
| **Career AI** | `POST /api/v1/career/interview-questions` | Bearer | AI-Limited | Generate tailored interview questions from resume & target role |
| **Simulator** | `POST /api/v1/simulator/run` | Bearer | Standard | Run deterministic What-If score & match simulation |
| **Dashboard** | `GET /api/v1/dashboard/summary` | Bearer | Standard | Aggregate KPIs, latest scores, trend series for charts |
| **Dashboard** | `GET /api/v1/history` | Bearer | Standard | Paginated chronological activity & score history |

---

## 3. Detailed Endpoint Contracts

### 3.1 Health Endpoints
- **`GET /api/v1/health`** -> `200 OK`
  ```json
  { "status": "ok", "service": "careerlens-api", "version": "1.0.0" }
  ```
- **`GET /api/v1/health/db`** -> `200 OK` (or `503 Service Unavailable`)
  ```json
  { "status": "ok", "database": "connected" }
  ```

### 3.2 Authentication & Profile

#### `POST /api/v1/auth/register` -> `201 Created`
- **Request:** `{ "email": "student@example.edu", "password": "StrongPassword123!", "full_name": "Aarav Sharma" }`
- **Validation:** Valid email, password $\ge 8$ chars (max 128), `full_name` 2..120 chars.
- **Response:** `{ "user": { "id": "uuid", "email": "...", "full_name": "..." }, "tokens": { "access_token": "...", "refresh_token": "...", "token_type": "bearer", "expires_in": 1800 } }`

#### `POST /api/v1/auth/login` -> `200 OK`
- **Request:** `{ "email": "student@example.edu", "password": "StrongPassword123!" }`
- **Response:** Same `user` + `tokens` payload. Returns `401 Unauthorized` with generic `"Invalid email or password"` on mismatch.

#### `POST /api/v1/auth/refresh` -> `200 OK`
- **Request:** `{ "refresh_token": "..." }`
- **Response:** New rotated `{ "access_token": "...", "refresh_token": "...", "token_type": "bearer", "expires_in": 1800 }`.

#### `POST /api/v1/auth/logout` -> `204 No Content`
- **Request:** `{ "refresh_token": "..." }`

#### `GET /api/v1/auth/me` -> `200 OK`
- **Response:** `{ "id": "uuid", "email": "...", "full_name": "...", "created_at": "..." }`

#### `DELETE /api/v1/auth/me` -> `204 No Content`
- **Request:** `{ "confirm_password": "..." }` (requires current password confirmation to prevent CSRF/accidental wipe).

#### `GET /api/v1/profile` & `PUT /api/v1/profile` -> `200 OK`
- **Payload:**
  ```json
  {
    "target_role": "Backend Python Developer",
    "experience_level": "fresher",
    "preferred_rubric": "auto",
    "graduation_year": 2026,
    "current_status": "student"
  }
  ```

### 3.3 Resume Upload & Analysis

#### `POST /api/v1/resumes/analyze` -> `201 Created`
- **Content-Type:** `multipart/form-data`
- **Form Fields:**
  - `file`: Required binary file (`.pdf` or `.docx`, max `5242880` bytes / 5 MB).
  - `rubric_mode`: Optional string (`auto` | `fresher_v1` | `standard_v1`, default `auto`).
- **Response (`201 Created`):**
  ```json
  {
    "id": "uuid",
    "source_filename": "aarav_resume.pdf",
    "file_type": "pdf",
    "file_size_bytes": 184320,
    "analysis_status": "completed",
    "rubric_used": "fresher_v1",
    "scoring_version": "v1.0.0",
    "total_score": 78.5,
    "ats_score": 84.0,
    "score_breakdown": {
      "categories": [
        {
          "key": "technical_skills",
          "label": "Technical Skills & Evidence",
          "score": 24.0,
          "max_score": 30.0,
          "reasons": ["8 verified skills; 6 backed by project descriptions"]
        }
      ],
      "penalties": [],
      "highlights": ["Strong project stack alignment"]
    },
    "ats_diagnostics": {
      "overall_status": "good",
      "checks": [
        { "key": "extractable_text", "passed": true, "severity": "critical", "message": "Text extracted cleanly across 1 page." },
        { "key": "table_layout", "passed": true, "severity": "warning", "message": "No complex multi-column tables detected." }
      ]
    },
    "extracted_data": {
      "skills": [
        { "raw_name": "FastAPI", "canonical_name": "fastapi", "category": "framework", "has_evidence": true, "evidence_source": "project", "evidence_snippet": "Built REST APIs using FastAPI and PostgreSQL" }
      ],
      "education": [],
      "projects": [],
      "work_experience": [],
      "certifications": []
    },
    "created_at": "2026-12-10T17:00:00Z"
  }
  ```
- **Failure Behavior:**
  - Invalid extension / magic bytes / size > 5 MB -> `400` or `413` (`UNSUPPORTED_FILE_TYPE` / `FILE_TOO_LARGE`).
  - Image-only scanned PDF with zero extractable text -> `422 Unprocessable Entity` (`EMPTY_OR_SCANNED_DOCUMENT`).
  - Gemini failure / timeout / invalid structured output -> `502 Bad Gateway` or `503 Service Unavailable` (`AI_EXTRACTION_FAILED`), never fabricated data.

#### `GET /api/v1/resumes/analyses/{analysis_id}/report` -> `200 OK`
- **Headers:** `Content-Type: application/pdf`, `Content-Disposition: attachment; filename="careerlens-report-{id}.pdf"`

### 3.4 Jobs (Sample Templates & User JDs)

#### `GET /api/v1/jobs/templates` -> `200 OK`
- **Query Params:** `?category=Backend&seniority=fresher&search=python`
- **Item Shape:**
  ```json
  {
    "id": "uuid",
    "slug": "junior-backend-python-sample",
    "title": "Junior Backend Developer (Python / FastAPI)",
    "category": "Backend",
    "seniority_level": "fresher",
    "is_sample_template": true,
    "notice": "Sample job-role template for benchmarking — not a live vacancy.",
    "required_skills": ["python", "fastapi", "sql", "postgresql", "git"],
    "preferred_skills": ["docker", "pytest", "redis"],
    "project_keywords": ["rest api", "authentication", "database"],
    "min_experience_months": 0,
    "required_education_level": "bachelors"
  }
  ```

#### `POST /api/v1/jobs/descriptions` -> `201 Created`
- **Request:**
  ```json
  {
    "title": "Software Engineer Intern",
    "company_label": "Target Company A",
    "raw_jd_text": "Full job description text pasted by user..."
  }
  ```
- **Validation:** `raw_jd_text` 50..15,000 chars. Parsed via Gemini into structured `required_skills`, `preferred_skills`, `project_keywords`, `min_experience_months`, `required_education_level`.

### 3.5 Job Matching & Skill Gaps

#### `POST /api/v1/matches/evaluate` -> `201 Created`
- **Request:**
  ```json
  {
    "analysis_id": "uuid",
    "job_template_id": "uuid",
    "user_jd_id": null
  }
  ```
  *(Exactly one of `job_template_id` or `user_jd_id` must be provided.)*
- **Response (`201 Created`):**
  ```json
  {
    "id": "uuid",
    "analysis_id": "uuid",
    "target_title": "Junior Backend Developer (Python / FastAPI)",
    "target_source": "sample_template",
    "matching_version": "v1.0.0",
    "match_score": 74.2,
    "applied_weights": {
      "mandatory_skills": 50.0,
      "preferred_skills": 20.0,
      "project_relevance": 15.0,
      "experience_alignment": 10.0,
      "education_alignment": 5.0
    },
    "component_scores": {
      "mandatory_skills": { "score": 40.0, "max": 50.0, "matched": ["python", "fastapi", "sql", "git"], "missing": ["postgresql"] },
      "preferred_skills": { "score": 13.3, "max": 20.0, "matched": ["pytest", "docker"], "missing": ["redis"] },
      "project_relevance": { "score": 10.9, "max": 15.0 },
      "experience_alignment": { "score": 5.0, "max": 10.0 },
      "education_alignment": { "score": 5.0, "max": 5.0 }
    },
    "skill_gaps": [
      {
        "id": "uuid",
        "skill_name": "PostgreSQL",
        "canonical_name": "postgresql",
        "requirement_type": "required",
        "priority_level": "high",
        "potential_score_gain": 10.0,
        "rationale": "Mandatory skill missing from verified resume evidence."
      }
    ],
    "created_at": "2026-12-10T17:05:00Z"
  }
  ```

### 3.6 AI Career Guidance

- **`POST /api/v1/career/roadmap`**
  - Request: `{ "match_id": "uuid", "weekly_hours": 10 }`
  - Response: `{ "match_id": "uuid", "phases": [{ "phase_label": "Weeks 1-2", "title": "...", "action_steps": "...", "project_idea": "...", "estimated_hours": 16, "target_skill": "postgresql" }] }`
- **`POST /api/v1/career/resume-suggestions`**
  - Request: `{ "analysis_id": "uuid", "target_match_id": "uuid | null" }`
  - Response: Grounded bullet rewrites referencing original bullet text (`original_text`, `improved_text`, `rationale`, `missing_metric_prompt`), strictly prohibiting fabricated numbers.
- **`POST /api/v1/career/interview-questions`**
  - Request: `{ "analysis_id": "uuid", "match_id": "uuid | null", "difficulty": "fresher" }`
  - Response: `{ "technical_questions": [...], "project_questions": [...], "behavioral_questions": [...] }` each anchored to a specific project or skill gap.

### 3.7 What-If Career Simulator

#### `POST /api/v1/simulator/run` -> `200 OK`
- **Request:**
  ```json
  {
    "analysis_id": "uuid",
    "match_id": "uuid | null",
    "add_skills": ["postgresql", "docker"],
    "add_projects": [
      { "title": "Distributed Task Queue", "tech_stack": ["python", "postgresql", "docker"], "has_quantified_impact": true, "has_deployment_or_repo": true }
    ],
    "add_certifications": 1,
    "add_experience_months": 3
  }
  ```
- **Response:**
  ```json
  {
    "baseline_resume_score": 78.5,
    "simulated_resume_score": 87.0,
    "resume_score_delta": 8.5,
    "baseline_match_score": 74.2,
    "simulated_match_score": 89.5,
    "match_score_delta": 15.3,
    "category_deltas": [
      { "category": "technical_skills", "before": 24.0, "after": 28.0, "delta": 4.0 }
    ]
  }
  ```

### 3.8 Dashboard & History

- **`GET /api/v1/dashboard/summary`** -> `200 OK`
  Returns total analyses count, latest resume score, latest ATS score, highest match score, top missing skills across matches, and chronological score trend points for Recharts.
- **`GET /api/v1/history`** -> `200 OK`
  Paginated timeline of `analysis_history_events`.
