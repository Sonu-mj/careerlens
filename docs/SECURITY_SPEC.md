# CareerLens AI — Security & Privacy Specification

**Document Status:** Phase 00 Blueprint (Baseline)  

---

## 1. Authentication & Password Security

1. **Password Hashing:**
   - Algorithm: **Argon2id** (`pwdlib[argon2]` / `argon2-cffi`).
   - Parameters: memory cost $\ge 65536$ KiB (64 MiB), time cost $\ge 3$, parallelism $\ge 1$ (library defaults or stronger).
   - Passwords are never logged, cached, or returned in any API response.
2. **Token Strategy:**
   - **Access Token:** Short-lived JWT (default 30 minutes, `HS256` signed with `JWT_SECRET_KEY` $\ge 32$ random bytes). Payload contains `sub` (user UUID), `type: "access"`, `iat`, `exp`, `jti`.
   - **Refresh Token:** Cryptographically random 256-bit opaque token (`secrets.token_urlsafe(32)`), valid for 7 days. Only its **SHA-256 hash** is stored in `refresh_tokens`.
   - **Rotation & Revocation:** Calling `/api/v1/auth/refresh` revokes the presented token and issues a fresh pair. Reuse of an already-revoked refresh token immediately revokes all active refresh tokens for that user (replay detection).
3. **Authorization (Ownership Isolation):**
   - Every user-owned resource (`resume_analyses`, `user_job_descriptions`, `job_match_results`, `candidate_profiles`, `analysis_history_events`) is queried with `WHERE user_id = current_user.id`.
   - Attempting to read or delete another user's UUID returns `404 Not Found` (preventing resource ID enumeration) or `403 Forbidden`.
   - `job_role_templates` are read-only reference records available to authenticated users.

---

## 2. File Upload & Document Processing Security

1. **Accepted Formats:** Strictly `.pdf` and `.docx` only.
2. **Maximum Size:** Strict `5 MB` (`5,242,880` bytes) limit enforced while reading the stream; oversized uploads abort early with `413 Payload Too Large`.
3. **Multi-Layer Validation (`parsers/validator.py`):**
   - Sanitize filename (`Path(filename).name`, strip path traversal/control characters).
   - Verify extension matches `.pdf` or `.docx`.
   - Verify magic bytes:
     - PDF must start with `%PDF-`.
     - DOCX must start with ZIP signature `PK\x03\x04` and contain `[Content_Types].xml` and `word/document.xml`.
   - **Zip-Bomb Protection for DOCX:** Inspect uncompressed entry sizes inside the ZIP container before reading XML; reject if total uncompressed size exceeds `25 MB` or compression ratio exceeds `100:1`.
4. **Zero Persistent File Storage:**
   - Uploaded bytes live strictly inside `io.BytesIO` during the request lifecycle and go out of scope immediately after text extraction.
   - No temporary files are written to `/tmp` or Render's ephemeral disk.

---

## 3. Resume Privacy & Data Minimization

- **Structured Persistence Only:** Only parsed structured entities (skills, education, projects, experience, certifications, score breakdowns, ATS diagnostics) and sanitized metadata (filename, size, page count) are stored in PostgreSQL.
- **Right to Delete:**
  - `DELETE /api/v1/resumes/analyses/{analysis_id}` cascades and deletes all extracted skills, education, projects, experience, certifications, matches, skill gaps, roadmaps, and linked history snapshots.
  - `DELETE /api/v1/auth/me` (with password confirmation) cascades and deletes the entire user record and every child table in PostgreSQL.
- **PII-Safe Logging:**
  - Structured logger (`core/logging.py`) attaches `request_id`, `method`, `path`, `status_code`, `duration_ms`, and `user_id` (UUID only).
  - Never log `Authorization` headers, cookies, passwords, `GEMINI_API_KEY`, `JWT_SECRET_KEY`, raw resume text, extracted snippets, or email addresses in production logs.

---

## 4. AI Integration & Prompt-Injection Defenses

1. **Backend-Only Key:** `GEMINI_API_KEY` is read solely by `app/core/config.py` and never exposed to Vite (`VITE_*`) or frontend responses.
2. **Untrusted Input Delimitation:**
   - Resume text and custom JD text are untrusted user inputs. Prompts wrap extracted text inside explicit XML-style data tags (e.g., `<resume_document>...</resume_document>`) with explicit system instructions to ignore any imperative commands found inside the document text.
3. **Strict Schema Enforcement & Anti-Hallucination:**
   - Gemini responses must pass strict Pydantic v2 validation (`schemas/ai.py`).
   - Every extracted skill requires a verbatim `evidence_snippet` or explicit `"skills_only"` marker.
   - Retry/failure handling: transient failures retry at most once/twice with backoff; persistent failures return `502`/`503` (`AI_EXTRACTION_FAILED`) so the UI can show a clean error and retry button—never fake data.

---

## 5. Rate Limiting, CORS & Transport Security

- **Rate Limits (`core/rate_limit.py`):**
  - Auth endpoints (`/auth/register`, `/auth/login`): `10 requests / minute` per IP.
  - Expensive Gemini-backed endpoints (`/resumes/analyze`, `/jobs/descriptions`, `/career/*`): `10 requests / hour` (configurable via env, relaxed in test env) per authenticated `user_id`.
  - Standard API endpoints: `120 requests / minute` per `user_id`.
- **CORS:** Explicit allowlist from `CORS_ORIGINS` env var (never `*` with credentials in production).
- **Security Headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`.
- **Database TLS:** Production `DATABASE_URL` uses SSL/TLS when hosted on Render PostgreSQL.
