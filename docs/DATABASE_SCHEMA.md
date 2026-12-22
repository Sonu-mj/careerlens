# CareerLens AI — Database Schema Specification

**Document Status:** Phase 00 Blueprint (Baseline)  
**Database Engine:** PostgreSQL 15+  
**ORM / Migrations:** SQLAlchemy 2.x + Alembic  

---

## 1. Design Principles

1. **Privacy & Cascading Deletion:** Every user-owned personal record chains via `ON DELETE CASCADE` to `users.id` (and to `resume_analyses.id` where applicable). Deleting a single analysis or deleting a user account cleanly purges all derived personal data.
2. **No Raw File Storage:** Neither raw PDF/DOCX binaries nor full unredacted file blobs are stored. Only structured extracted fields and minimal ATS/parser metadata are persisted.
3. **UUID Primary Keys & UTC Timestamps:** All primary keys use `UUID` (`uuid4`); all timestamps use `TIMESTAMP WITH TIME ZONE` (`TIMESTAMPTZ`) in UTC.
4. **Curated Templates Clearly Marked:** `job_role_templates` carries `is_sample_template = TRUE` (enforced default) and is never presented as live job vacancy data.

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o| candidate_profiles : has
    users ||--o{ refresh_tokens : owns
    users ||--o{ resume_analyses : uploads
    users ||--o{ user_job_descriptions : creates
    users ||--o{ job_match_results : runs
    users ||--o{ analysis_history_events : tracks

    resume_analyses ||--o{ extracted_skills : contains
    resume_analyses ||--o{ education_entries : contains
    resume_analyses ||--o{ project_entries : contains
    resume_analyses ||--o{ work_experience_entries : contains
    resume_analyses ||--o{ certification_entries : contains
    resume_analyses ||--o{ job_match_results : evaluated_in
    resume_analyses ||--o{ analysis_history_events : recorded_for

    job_role_templates ||--o{ job_match_results : target_template
    user_job_descriptions ||--o{ job_match_results : target_custom_jd

    job_match_results ||--o{ skill_gaps : identifies
    job_match_results ||--o{ learning_recommendations : generates
    skill_gaps ||--o{ learning_recommendations : addresses

    users {
        uuid id PK
        string email UK
        string password_hash
        string full_name
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    candidate_profiles {
        uuid id PK
        uuid user_id FK_UK
        string target_role
        string experience_level
        string preferred_rubric
        int graduation_year
        string current_status
        timestamptz updated_at
    }

    refresh_tokens {
        uuid id PK
        uuid user_id FK
        string token_hash UK
        timestamptz expires_at
        timestamptz revoked_at
        timestamptz created_at
    }

    resume_analyses {
        uuid id PK
        uuid user_id FK
        string source_filename
        string file_type
        int file_size_bytes
        string analysis_status
        string rubric_used
        string scoring_version
        float total_score
        float ats_score
        jsonb score_breakdown
        jsonb ats_diagnostics
        jsonb structured_summary
        string error_code
        timestamptz created_at
    }

    extracted_skills {
        uuid id PK
        uuid analysis_id FK
        string raw_name
        string canonical_name
        string category
        boolean has_evidence
        string evidence_source
        text evidence_snippet
    }

    education_entries {
        uuid id PK
        uuid analysis_id FK
        string degree
        string field_of_study
        string institution
        int start_year
        int end_year
        string grade_or_gpa
        jsonb relevant_coursework
    }

    project_entries {
        uuid id PK
        uuid analysis_id FK
        string title
        text description
        jsonb tech_stack
        boolean has_quantified_impact
        boolean has_deployment_or_repo
        int complexity_tier
    }

    work_experience_entries {
        uuid id PK
        uuid analysis_id FK
        string job_title
        string organization
        string employment_type
        int duration_months
        boolean is_current
        boolean has_quantified_impact
        jsonb extracted_responsibilities
    }

    certification_entries {
        uuid id PK
        uuid analysis_id FK
        string name
        string issuer
        int issue_year
        string entry_type
    }

    job_role_templates {
        uuid id PK
        string slug UK
        string title
        string category
        string seniority_level
        boolean is_sample_template
        text summary
        jsonb required_skills
        jsonb preferred_skills
        jsonb project_keywords
        int min_experience_months
        string required_education_level
        timestamptz created_at
    }

    user_job_descriptions {
        uuid id PK
        uuid user_id FK
        string title
        string company_label
        text raw_jd_text
        jsonb required_skills
        jsonb preferred_skills
        jsonb project_keywords
        int min_experience_months
        string required_education_level
        string parse_status
        timestamptz created_at
    }

    job_match_results {
        uuid id PK
        uuid user_id FK
        uuid analysis_id FK
        uuid job_template_id FK
        uuid user_jd_id FK
        string target_title
        string matching_version
        float match_score
        jsonb applied_weights
        jsonb component_scores
        jsonb matched_required_skills
        jsonb matched_preferred_skills
        timestamptz created_at
    }

    skill_gaps {
        uuid id PK
        uuid match_result_id FK
        string skill_name
        string canonical_name
        string requirement_type
        string priority_level
        float potential_score_gain
        text rationale
    }

    learning_recommendations {
        uuid id PK
        uuid match_result_id FK
        uuid skill_gap_id FK
        string phase_label
        string title
        text action_steps
        string project_idea
        int estimated_hours
        string source_type
        timestamptz created_at
    }

    analysis_history_events {
        uuid id PK
        uuid user_id FK
        uuid analysis_id FK
        uuid match_result_id FK
        string event_type
        float resume_score_snapshot
        float ats_score_snapshot
        float match_score_snapshot
        jsonb metadata
        timestamptz created_at
    }
```

---

## 3. Detailed Table Specifications

### 3.1 `users`
Stores authenticated account identities.
- `id`: `UUID` PK
- `email`: `VARCHAR(255)` NOT NULL UNIQUE (stored lowercased)
- `password_hash`: `VARCHAR(255)` NOT NULL (Argon2id hash; never returned in API responses)
- `full_name`: `VARCHAR(120)` NOT NULL
- `is_active`: `BOOLEAN` NOT NULL DEFAULT `TRUE`
- `created_at`, `updated_at`: `TIMESTAMPTZ` NOT NULL

### 3.2 `candidate_profiles`
Optional user preferences influencing rubric selection and dashboard context.
- `id`: `UUID` PK
- `user_id`: `UUID` FK -> `users.id` (`ON DELETE CASCADE`) UNIQUE
- `target_role`: `VARCHAR(120)` NULL
- `experience_level`: `VARCHAR(32)` NOT NULL DEFAULT `'fresher'` (`fresher` | `junior` | `mid` | `senior`)
- `preferred_rubric`: `VARCHAR(32)` NOT NULL DEFAULT `'auto'` (`auto` | `fresher_v1` | `standard_v1`)
- `graduation_year`: `INTEGER` NULL
- `current_status`: `VARCHAR(64)` NULL (e.g., `'student'`, `'graduate'`, `'working'`)
- `updated_at`: `TIMESTAMPTZ` NOT NULL

### 3.3 `refresh_tokens`
Supports secure refresh-token rotation and revocation.
- `id`: `UUID` PK
- `user_id`: `UUID` FK -> `users.id` (`ON DELETE CASCADE`)
- `token_hash`: `VARCHAR(128)` NOT NULL UNIQUE (SHA-256 of opaque refresh token)
- `expires_at`: `TIMESTAMPTZ` NOT NULL
- `revoked_at`: `TIMESTAMPTZ` NULL
- `created_at`: `TIMESTAMPTZ` NOT NULL

### 3.4 `resume_analyses`
Top-level record for an analyzed resume.
- `id`: `UUID` PK
- `user_id`: `UUID` FK -> `users.id` (`ON DELETE CASCADE`), indexed
- `source_filename`: `VARCHAR(255)` NOT NULL (sanitized basename only)
- `file_type`: `VARCHAR(10)` NOT NULL (`pdf` | `docx`)
- `file_size_bytes`: `INTEGER` NOT NULL
- `analysis_status`: `VARCHAR(32)` NOT NULL (`completed` | `failed`)
- `rubric_used`: `VARCHAR(32)` NOT NULL (`fresher_v1` | `standard_v1`)
- `scoring_version`: `VARCHAR(20)` NOT NULL (e.g., `'v1.0.0'`)
- `total_score`: `DOUBLE PRECISION` NULL (0–100; NULL only if failed)
- `ats_score`: `DOUBLE PRECISION` NULL (0–100)
- `score_breakdown`: `JSONB` NOT NULL DEFAULT `'{}'` (category scores, maxes, justifications)
- `ats_diagnostics`: `JSONB` NOT NULL DEFAULT `'{}'` (checks, warnings, pass/fail flags)
- `structured_summary`: `JSONB` NOT NULL DEFAULT `'{}'` (section counts, detected headings, word count, page count, redaction-safe summary)
- `error_code`: `VARCHAR(64)` NULL
- `created_at`: `TIMESTAMPTZ` NOT NULL, indexed

### 3.5 `extracted_skills`
Normalized skills and supporting evidence extracted from the resume.
- `id`: `UUID` PK
- `analysis_id`: `UUID` FK -> `resume_analyses.id` (`ON DELETE CASCADE`), indexed
- `raw_name`: `VARCHAR(100)` NOT NULL
- `canonical_name`: `VARCHAR(100)` NOT NULL, indexed
- `category`: `VARCHAR(48)` NOT NULL (`programming_language` | `framework` | `database` | `cloud_devops` | `tool` | `domain` | `soft_skill`)
- `has_evidence`: `BOOLEAN` NOT NULL DEFAULT `FALSE`
- `evidence_source`: `VARCHAR(32)` NULL (`project` | `experience` | `certification` | `education` | `skills_only`)
- `evidence_snippet`: `TEXT` NULL (short verbatim excerpt from resume proving usage)

### 3.6 `education_entries`
- `id`: `UUID` PK
- `analysis_id`: `UUID` FK -> `resume_analyses.id` (`ON DELETE CASCADE`), indexed
- `degree`: `VARCHAR(160)` NOT NULL
- `field_of_study`: `VARCHAR(160)` NULL
- `institution`: `VARCHAR(200)` NULL
- `start_year`: `INTEGER` NULL
- `end_year`: `INTEGER` NULL
- `grade_or_gpa`: `VARCHAR(48)` NULL
- `relevant_coursework`: `JSONB` NOT NULL DEFAULT `'[]'`

### 3.7 `project_entries`
- `id`: `UUID` PK
- `analysis_id`: `UUID` FK -> `resume_analyses.id` (`ON DELETE CASCADE`), indexed
- `title`: `VARCHAR(200)` NOT NULL
- `description`: `TEXT` NOT NULL
- `tech_stack`: `JSONB` NOT NULL DEFAULT `'[]'`
- `has_quantified_impact`: `BOOLEAN` NOT NULL DEFAULT `FALSE`
- `has_deployment_or_repo`: `BOOLEAN` NOT NULL DEFAULT `FALSE`
- `complexity_tier`: `INTEGER` NOT NULL DEFAULT `1` (1 = basic, 2 = intermediate, 3 = full-stack/production-style)

### 3.8 `work_experience_entries`
- `id`: `UUID` PK
- `analysis_id`: `UUID` FK -> `resume_analyses.id` (`ON DELETE CASCADE`), indexed
- `job_title`: `VARCHAR(160)` NOT NULL
- `organization`: `VARCHAR(200)` NULL
- `employment_type`: `VARCHAR(32)` NOT NULL (`full_time` | `internship` | `part_time` | `freelance`)
- `duration_months`: `INTEGER` NOT NULL DEFAULT `0`
- `is_current`: `BOOLEAN` NOT NULL DEFAULT `FALSE`
- `has_quantified_impact`: `BOOLEAN` NOT NULL DEFAULT `FALSE`
- `extracted_responsibilities`: `JSONB` NOT NULL DEFAULT `'[]'`

### 3.9 `certification_entries`
- `id`: `UUID` PK
- `analysis_id`: `UUID` FK -> `resume_analyses.id` (`ON DELETE CASCADE`), indexed
- `name`: `VARCHAR(200)` NOT NULL
- `issuer`: `VARCHAR(160)` NULL
- `issue_year`: `INTEGER` NULL
- `entry_type`: `VARCHAR(32)` NOT NULL (`certification` | `achievement` | `hackathon` | `award`)

### 3.10 `job_role_templates`
Curated, seeded reference templates—explicitly **not** live job vacancies.
- `id`: `UUID` PK
- `slug`: `VARCHAR(100)` NOT NULL UNIQUE
- `title`: `VARCHAR(160)` NOT NULL
- `category`: `VARCHAR(64)` NOT NULL (e.g., `'Backend'`, `'Frontend'`, `'Data & AI'`, `'Cloud/DevOps'`)
- `seniority_level`: `VARCHAR(32)` NOT NULL (`fresher` | `junior` | `mid`)
- `is_sample_template`: `BOOLEAN` NOT NULL DEFAULT `TRUE` (always `TRUE`)
- `summary`: `TEXT` NOT NULL
- `required_skills`: `JSONB` NOT NULL (list of canonical skill strings)
- `preferred_skills`: `JSONB` NOT NULL DEFAULT `'[]'`
- `project_keywords`: `JSONB` NOT NULL DEFAULT `'[]'`
- `min_experience_months`: `INTEGER` NULL
- `required_education_level`: `VARCHAR(64)` NULL (`bachelors` | `masters` | `diploma` | `any` | NULL)
- `created_at`: `TIMESTAMPTZ` NOT NULL

### 3.11 `user_job_descriptions`
User-provided custom job descriptions parsed for matching.
- `id`: `UUID` PK
- `user_id`: `UUID` FK -> `users.id` (`ON DELETE CASCADE`), indexed
- `title`: `VARCHAR(160)` NOT NULL
- `company_label`: `VARCHAR(160)` NULL
- `raw_jd_text`: `TEXT` NOT NULL (max length enforced at API layer, e.g., 15,000 chars)
- `required_skills`: `JSONB` NOT NULL DEFAULT `'[]'`
- `preferred_skills`: `JSONB` NOT NULL DEFAULT `'[]'`
- `project_keywords`: `JSONB` NOT NULL DEFAULT `'[]'`
- `min_experience_months`: `INTEGER` NULL
- `required_education_level`: `VARCHAR(64)` NULL
- `parse_status`: `VARCHAR(32)` NOT NULL (`parsed` | `failed`)
- `created_at`: `TIMESTAMPTZ` NOT NULL

### 3.12 `job_match_results`
Stores deterministic evaluation of one `resume_analyses` record against either a `job_role_templates` record OR a `user_job_descriptions` record (`CHECK` constraint: exactly one of `job_template_id` or `user_jd_id` is non-null).
- `id`: `UUID` PK
- `user_id`: `UUID` FK -> `users.id` (`ON DELETE CASCADE`), indexed
- `analysis_id`: `UUID` FK -> `resume_analyses.id` (`ON DELETE CASCADE`), indexed
- `job_template_id`: `UUID` FK -> `job_role_templates.id` (`ON DELETE SET NULL`) NULL
- `user_jd_id`: `UUID` FK -> `user_job_descriptions.id` (`ON DELETE CASCADE`) NULL
- `target_title`: `VARCHAR(160)` NOT NULL (snapshot label for display stability)
- `matching_version`: `VARCHAR(20)` NOT NULL (e.g., `'v1.0.0'`)
- `match_score`: `DOUBLE PRECISION` NOT NULL (0–100)
- `applied_weights`: `JSONB` NOT NULL (exact effective weights after omitted-criterion normalization)
- `component_scores`: `JSONB` NOT NULL (score earned per criterion)
- `matched_required_skills`: `JSONB` NOT NULL DEFAULT `'[]'`
- `matched_preferred_skills`: `JSONB` NOT NULL DEFAULT `'[]'`
- `created_at`: `TIMESTAMPTZ` NOT NULL

### 3.13 `skill_gaps`
Detailed missing skills derived from a `job_match_results` evaluation.
- `id`: `UUID` PK
- `match_result_id`: `UUID` FK -> `job_match_results.id` (`ON DELETE CASCADE`), indexed
- `skill_name`: `VARCHAR(100)` NOT NULL
- `canonical_name`: `VARCHAR(100)` NOT NULL
- `requirement_type`: `VARCHAR(16)` NOT NULL (`required` | `preferred`)
- `priority_level`: `VARCHAR(16)` NOT NULL (`high` | `medium` | `low`)
- `potential_score_gain`: `DOUBLE PRECISION` NOT NULL (deterministic point gain if acquired)
- `rationale`: `TEXT` NOT NULL

### 3.14 `learning_recommendations`
Personalized career roadmap items linked to a match result and optional skill gap.
- `id`: `UUID` PK
- `match_result_id`: `UUID` FK -> `job_match_results.id` (`ON DELETE CASCADE`), indexed
- `skill_gap_id`: `UUID` FK -> `skill_gaps.id` (`ON DELETE CASCADE`) NULL
- `phase_label`: `VARCHAR(48)` NOT NULL (e.g., `'Weeks 1–2: Foundations'`)
- `title`: `VARCHAR(200)` NOT NULL
- `action_steps`: `TEXT` NOT NULL
- `project_idea`: `VARCHAR(255)` NULL
- `estimated_hours`: `INTEGER` NULL
- `source_type`: `VARCHAR(24)` NOT NULL (`ai_roadmap` | `deterministic_gap`)
- `created_at`: `TIMESTAMPTZ` NOT NULL

### 3.15 `analysis_history_events`
Immutable timeline/audit feed powering the user dashboard and score progression charts.
- `id`: `UUID` PK
- `user_id`: `UUID` FK -> `users.id` (`ON DELETE CASCADE`), indexed
- `analysis_id`: `UUID` FK -> `resume_analyses.id` (`ON DELETE CASCADE`) NULL
- `match_result_id`: `UUID` FK -> `job_match_results.id` (`ON DELETE CASCADE`) NULL
- `event_type`: `VARCHAR(32)` NOT NULL (`resume_analyzed` | `job_matched` | `roadmap_generated` | `report_exported`)
- `resume_score_snapshot`: `DOUBLE PRECISION` NULL
- `ats_score_snapshot`: `DOUBLE PRECISION` NULL
- `match_score_snapshot`: `DOUBLE PRECISION` NULL
- `metadata`: `JSONB` NOT NULL DEFAULT `'{}'`
- `created_at`: `TIMESTAMPTZ` NOT NULL, indexed
