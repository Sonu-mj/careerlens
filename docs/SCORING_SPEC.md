# CareerLens AI — Deterministic Scoring & Matching Specification

**Document Status:** Phase 00 Blueprint (Versioned Formula Contract)  
**Resume Scoring Version:** `v1.0.0`  
**Job Matching Version:** `v1.0.0`  

---

## 1. Fundamental Design Rule

**AI extracts structured facts; deterministic Python code calculates all scores.**  
Google Gemini never outputs a numerical score or percentage. Every point awarded or deducted is computed from explicit, inspectable, versioned rules in `backend/app/scoring/` and `backend/app/matching/`.

---

## 2. Skill Normalization & Evidence Rules

Before scoring or matching, every extracted skill string is normalized using `scoring/taxonomy.py`:
- Lowercased, trimmed, punctuation-normalized.
- Mapped through a deterministic alias dictionary (e.g., `"Postgres"` / `"PostgreSQL 15"` -> `"postgresql"`, `"React.js"` / `"ReactJS"` -> `"react"`, `"Node.js"` -> `"nodejs"`, `"Scikit-Learn"` -> `"scikit-learn"`).
- Each skill is flagged with `has_evidence: bool`:
  - `true` if supported by at least one `project_entries`, `work_experience_entries`, `certification_entries`, or `relevant_coursework` snippet.
  - `false` if listed only in a standalone "Skills" section with zero supporting evidence elsewhere.

---

## 3. Score A: Resume Quality Score (0–100)

Two explicit rubrics exist under `v1.0.0`:
1. **`standard_v1`**: Default when candidate has formal work/internship experience (`total_experience_months > 0`) or `preferred_rubric == "standard_v1"`.
2. **`fresher_v1`**: Applied automatically when `total_experience_months == 0` (and candidate profile is `fresher` or `preferred_rubric == "auto"`), or when explicitly selected (`preferred_rubric == "fresher_v1"`).

### 3.1 Category Weight Comparison

| Category | `standard_v1` Max | `fresher_v1` Max | Rationale |
| :--- | :---: | :---: | :--- |
| Technical skills & supporting evidence | **25** | **30** | Freshers demonstrate capability through verified technical breadth & evidence |
| Projects & practical experience | **25** | **35** | Reallocates formal employment weight to hands-on builds, repos, & capstones |
| Education (& relevant coursework) | **15** | **15** | Equal academic grounding |
| Experience & internships | **15** | **0** *(waived/reallocated)* | Prevents automatic 15-point penalty for students without prior jobs |
| Resume structure & readability | **10** | **10** | Equal formatting & clarity expectation |
| Certifications & achievements | **10** | **10** | Captures hackathons, awards, and verified credentials |
| **Total** | **100** | **100** | Both tracks span a fair 0–100 scale |

*(Note: If a student has an internship, `standard_v1` or `fresher_v1` ensures internships are still credited—specifically, when `total_experience_months > 0`, `auto` selects `standard_v1` and scores internships inside Experience & Internships; when `total_experience_months == 0`, `auto` selects `fresher_v1` so a zero-experience student can still achieve up to 100/100 via strong projects, skills, education, readability, and certifications/hackathons.)*

---

### 3.2 `standard_v1` Deterministic Sub-Formulas

1. **Technical Skills & Supporting Evidence (25 pts):**
   - Verified skills (`has_evidence == true`): `min(15.0, verified_count * 2.0)` (full 15 pts at $\ge 8$ evidenced skills).
   - Evidence ratio bonus: `6.0 * (verified_count / max(1, total_skills_count))` (rewards resumes where listed skills are actually used in projects/jobs rather than keyword-stuffed).
   - Category diversity (languages, frameworks, databases, tools/cloud): `min(4.0, distinct_categories * 1.0)` (up to 4 categories).

2. **Projects & Practical Experience (25 pts):**
   - Project count & depth: up to 3 top projects evaluated, max `5.0` pts each = `15.0` pts (`complexity_tier == 1`: 2.5 pts; `tier == 2`: 4.0 pts; `tier == 3`: 5.0 pts).
   - Tech stack clarity (`>= 2` tools listed per project): `min(4.0, projects_with_stack * 1.5)` (capped at 4.0).
   - Quantified impact (`has_quantified_impact == true` on $\ge 1$ project): `3.0` pts (1.5 per project, max 3.0).
   - Verifiable artifact (`has_deployment_or_repo == true`, e.g., GitHub/live demo link mentioned): `3.0` pts (1.5 per project, max 3.0).

3. **Education (15 pts):**
   - Degree & institution present: `7.0` pts (3.5 if only partial info).
   - Field of study & timeline (`end_year` or ongoing status): `4.0` pts.
   - Academic grade/GPA disclosed OR $\ge 2$ relevant coursework items: `4.0` pts (2.0 for GPA, 2.0 for coursework).

4. **Experience & Internships (15 pts):**
   - Base verified role presence: `4.0` pts if $\ge 1$ entry.
   - Duration scaling: `min(5.0, total_experience_months * 0.5)` (full 5 pts at $\ge 10$ months; 1 internship of 3 months = 1.5 pts; 6 months = 3.0 pts).
   - Responsibility clarity (action-oriented extracted bullets $\ge 2$ per role): `3.0` pts.
   - Quantified achievements (`has_quantified_impact == true`): `3.0` pts.

5. **Resume Structure & Readability (10 pts):**
   - Core sections detected (Skills, Education, Projects/Experience): `4.0` pts (proportional to sections found).
   - Optimal length (1–2 pages for early career; $\le 3$ pages overall, 200–900 words): `3.0` pts (1.5 if slightly under/over).
   - Contact essentials present (email, phone or LinkedIn/GitHub link detected via deterministic regex): `3.0` pts.

6. **Certifications & Achievements (10 pts):**
   - `min(10.0, entries_count * 3.5)` for up to 3 verified certifications, hackathon placements, or competitive awards (with issuer/year adding +0.5 bonus capped at 10.0).

---

### 3.3 `fresher_v1` Deterministic Sub-Formulas (Total = 100 pts)

1. **Technical Skills & Supporting Evidence (30 pts):**
   - Verified skills (`has_evidence == true`): `min(18.0, verified_count * 2.25)` (full 18 pts at $\ge 8$ evidenced skills).
   - Evidence ratio: `7.0 * (verified_count / max(1, total_skills_count))`.
   - Category diversity: `min(5.0, distinct_categories * 1.25)`.

2. **Projects & Practical Experience (35 pts):**
   - Top 3 projects depth: up to `7.0` pts each (`tier 1`: 3.5, `tier 2`: 5.5, `tier 3`: 7.0) -> max `21.0` pts.
   - Clear tech stack across projects: `min(6.0, projects_with_stack * 2.0)`.
   - Quantified results / benchmarks in projects: `min(4.0, projects_with_impact * 2.0)`.
   - Repository / live demo references: `min(4.0, projects_with_repo * 2.0)`.

3. **Education & Coursework (15 pts):** Identical to `standard_v1` (15 pts).
4. **Experience & Internships (0 pts):** Not scored as a separate penalty bucket.
5. **Resume Structure & Readability (10 pts):** Identical to `standard_v1` (10 pts).
6. **Certifications, Hackathons & Achievements (10 pts):** Identical to `standard_v1` (10 pts).

---

## 4. ATS Compatibility Score (0–100, Separate Diagnostic)

Computed deterministically from document parser signals + section checks:
- Extractable text density (not scanned image-only): **25 pts**
- Standard section headings present (Education, Skills, Projects/Experience): **20 pts**
- Contact metadata discoverable (email + professional profile/phone): **15 pts**
- Layout parseability (no multi-column/complex table text scrambling, single-column clean flow): **15 pts**
- Concise length & bullet structure ($\ge 3$ action bullets, 1–2 pages): **15 pts**
- Consistent skill naming (canonical skills match standard industry terms): **10 pts**

Outputs pass/warn/fail checks with concrete remediation tips.

---

## 5. Score B: Job Match Score (0–100)

### 5.1 Base Weights (`matching_version = "v1.0.0"`)

| Criterion | Base Weight $W_i$ | Active Condition |
| :--- | :---: | :--- |
| Mandatory skill coverage | **50** | Always active (`len(required_skills) >= 1`) |
| Preferred skill coverage | **20** | Active if `len(preferred_skills) >= 1` |
| Project relevance | **15** | Active if `len(project_keywords) >= 1` (or fallback from required skills) |
| Experience alignment | **10** | Active if `min_experience_months is not None` and `> 0` |
| Education & qualification alignment | **5** | Active if `required_education_level not in (None, "any")` |
| **Total** | **100** | |

### 5.2 Dynamic Weight Recalculation for Omitted Criteria

When a job-role template or user-provided JD omits an optional criterion (for example, `preferred_skills` is empty, `min_experience_months` is `null` or `0` for an open fresher role where experience isn't gated, or `required_education_level` is `null` / `"any"`):

1. That criterion is marked `active = false` (omitted from denominator).
2. Active weights are proportionally re-normalized to sum to `100.0`:
   $$W'_i = \frac{W_i}{\sum_{j \in \text{Active}} W_j} \times 100$$
3. Both `applied_weights` and `component_scores` are stored and returned to the user so the weighting is 100% transparent.

#### Worked Example of Dynamic Recalculation
Suppose a user pastes a custom JD that lists:
- `required_skills`: `["python", "fastapi", "postgresql", "docker"]` (Active, $W=50$)
- `preferred_skills`: `[]` (Omitted!)
- `project_keywords`: `["rest api", "auth"]` (Active, $W=15$)
- `min_experience_months`: `null` (Omitted!)
- `required_education_level`: `null` (Omitted!)

Sum of active base weights $= 50 + 15 = 65$.  
Effective weights:
- Mandatory skills: $W'_{\text{req}} = \frac{50}{65} \times 100 = 76.92\%$
- Project relevance: $W'_{\text{proj}} = \frac{15}{65} \times 100 = 23.08\%$

The candidate is evaluated fairly on the criteria actually requested, rather than receiving artificial 0s or free 100s on unspecified criteria.

### 5.3 Component Score Sub-Formulas

1. **Mandatory Skill Coverage ($S_{\text{req}} \in [0, 1]$):**
   For each canonical required skill $r \in R$:
   - `1.0` if candidate has $r$ with `has_evidence == true`
   - `0.75` if candidate lists $r$ (`has_evidence == false`, skills-section only)
   - `0.0` if missing
   $$S_{\text{req}} = \frac{\sum_{r \in R} \text{credit}(r)}{|R|}$$
   Contribution $= W'_{\text{req}} \times S_{\text{req}}$.

2. **Preferred Skill Coverage ($S_{\text{pref}} \in [0, 1]$):**
   Same credit logic (`1.0` evidenced, `0.75` listed-only, `0.0` missing) across `preferred_skills`.
   Contribution $= W'_{\text{pref}} \times S_{\text{pref}}$.

3. **Project Relevance ($S_{\text{proj}} \in [0, 1]$):**
   Combines overlap of candidate project tech stacks & descriptions against target `project_keywords` + `required_skills` (60% keyword/stack overlap, 40% presence of at least one `complexity_tier >= 2` project).
   Contribution $= W'_{\text{proj}} \times S_{\text{proj}}$.

4. **Experience Alignment ($S_{\text{exp}} \in [0, 1]$):**
   Let $m_{\text{cand}}$ be candidate's total verified months (internships count at 1.0x for `fresher`/`junior` roles and 0.5x for `mid` roles) and $m_{\text{req}}$ be `min_experience_months`:
   - If $m_{\text{cand}} \ge m_{\text{req}}$: `1.0`
   - Else: `max(0.0, m_cand / m_req)`
   Contribution $= W'_{\text{exp}} \times S_{\text{exp}}$.

5. **Education & Qualification Alignment ($S_{\text{edu}} \in [0, 1]$):**
   Ordinal hierarchy: `diploma (1) < bachelors (2) < masters (3) < phd (4)`.
   - Candidate highest level $\ge$ required level: `1.0`
   - One tier below (e.g., diploma vs bachelors, or ongoing degree): `0.6`
   - Unspecified/missing education in resume: `0.0`
   Contribution $= W'_{\text{edu}} \times S_{\text{edu}}$.

---

## 6. Skill-Gap Prioritization Formula

For every missing required or preferred skill $k$:
- **Potential Score Gain:** Exact deterministic points gained on `match_score` if skill $k$ is acquired with supporting project evidence (e.g., for missing mandatory skill: $W'_{\text{req}} / |R|$).
- **Priority Level:**
  - `high`: Missing mandatory skill
  - `medium`: Missing preferred skill with potential gain $\ge 3.0$ pts (or core stack adjacency)
  - `low`: Remaining missing preferred skills

---

## 7. What-If Career Simulator Determinism

Given a saved `ResumeAnalysis` and hypothetical edits (`add_skills`, `add_projects`, `add_certifications`, `add_experience_months`):
1. Clone extracted structured DTOs in memory (never mutating database rows).
2. Add simulated skills (marked `has_evidence = true` if a simulated project references them, else `false`), simulated projects, certification count increment, and experience months increment.
3. Re-evaluate `resume_scorer` (note: if `add_experience_months > 0` pushes a `fresher_v1` user under `auto` mode into `standard_v1`, keep the baseline rubric locked during a What-If comparison OR return an explicit note if track changes—**rule: keep baseline rubric fixed during What-If delta comparison so category deltas remain apples-to-apples, unless experience was explicitly tested under `standard_v1`**).
4. Re-evaluate `matcher` if `match_id` is supplied, returning exact before/after scores and per-category deltas.
