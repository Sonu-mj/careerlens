"""Independent deterministic ATS compatibility checker."""

from collections import Counter
import re

from app.ai.skill_normalizer import SKILL_TAXONOMY
from app.schemas.extraction import ExtractedResumeProfileDTO
from app.schemas.parser import LayoutSignalsOut
from app.schemas.scoring import ATSCompatibilityReportOut, ATSIssueOut

ATS_LIMITATION_NOTICE = (
    "This score evaluates deterministic parseability and content heuristics only. "
    "It does not reproduce any proprietary commercial ATS algorithm, and plain-text/layout "
    "extraction cannot reliably detect every visual formatting issue (such as custom fonts, "
    "embedded graphics, or complex CSS/column rendering)."
)


def _extract_jd_terms(jd_text: str) -> list[str]:
    """Deterministically identify known technical terms mentioned in an optional JD."""
    lowered = jd_text.lower()
    found: list[str] = []
    seen_canonical: set[str] = set()
    for alias, (canonical, _cat) in SKILL_TAXONOMY.items():
        if len(alias) <= 2:
            pattern = rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])"
            matched = re.search(pattern, lowered) is not None
        else:
            pattern = rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])"
            matched = re.search(pattern, lowered) is not None
        if matched and canonical not in seen_canonical:
            seen_canonical.add(canonical)
            found.append(canonical)
    return found


def analyze_ats_compatibility(
    profile: ExtractedResumeProfileDTO,
    *,
    layout_signals: LayoutSignalsOut | None = None,
    optional_jd_text: str | None = None,
) -> ATSCompatibilityReportOut:
    """Run independent ATS compatibility heuristics and return itemized diagnostics."""
    issues: list[ATSIssueOut] = []
    score = 100

    # 1. Missing resume sections
    missing_sections: list[str] = []
    if not profile.skills:
        missing_sections.append("Skills")
    if not profile.education:
        missing_sections.append("Education")
    if not (profile.projects or profile.experience or profile.internships):
        missing_sections.append("Projects or Experience")

    if missing_sections:
        penalty = min(25, len(missing_sections) * 9)
        score -= penalty
        issues.append(
            ATSIssueOut(
                key="missing_sections",
                title="Missing Core Resume Sections",
                passed=False,
                severity="critical",
                message=f"Missing core section(s): {', '.join(missing_sections)}.",
                suggested_correction=f"Add clearly labeled section(s) for: {', '.join(missing_sections)}.",
                supporting_evidence=[f"Missing: {', '.join(missing_sections)}"],
            )
        )
    else:
        issues.append(
            ATSIssueOut(
                key="missing_sections",
                title="Core Resume Sections Present",
                passed=True,
                severity="info",
                message="All core sections (Skills, Education, Projects/Experience) are present.",
                supporting_evidence=["Skills, Education, and Practical/Work sections detected."],
            )
        )

    # 2. Contact information completeness
    has_identity = bool(profile.candidate_name and profile.candidate_name.strip())
    if not has_identity:
        score -= 10
        issues.append(
            ATSIssueOut(
                key="contact_completeness",
                title="Candidate Name / Header Completeness",
                passed=False,
                severity="warning",
                message="Candidate name was not clearly extracted from the document header.",
                suggested_correction="Place your full name, email, phone, and GitHub/LinkedIn at the top in plain text (avoid headers/footers images).",
            )
        )
    else:
        issues.append(
            ATSIssueOut(
                key="contact_completeness",
                title="Candidate Identity Clear",
                passed=True,
                severity="info",
                message=f"Candidate name '{profile.candidate_name}' was cleanly extracted.",
                supporting_evidence=[profile.candidate_name or ""],
            )
        )

    # 3. Section heading clarity
    has_summary = bool(profile.professional_summary)
    if not has_summary:
        score -= 5
        issues.append(
            ATSIssueOut(
                key="heading_clarity",
                title="Professional Summary / Objective Missing",
                passed=False,
                severity="info",
                message="No professional summary or career objective section was detected.",
                suggested_correction="Add a concise 2–3 line summary stating your target role and core stack.",
            )
        )
    else:
        issues.append(
            ATSIssueOut(
                key="heading_clarity",
                title="Section Structure & Summary Clear",
                passed=True,
                severity="info",
                message="Standard section hierarchy including a summary is present.",
            )
        )

    # 4. Repeated keywords / unsubstantiated stuffing
    canonical_counts = Counter(s.canonical_name for s in profile.skills)
    duplicates = [name for name, cnt in canonical_counts.items() if cnt > 1]
    unverified_skills = [s.raw_name for s in profile.skills if not s.has_evidence]
    if duplicates or (len(profile.skills) >= 8 and len(unverified_skills) / max(1, len(profile.skills)) > 0.7):
        score -= 10
        issues.append(
            ATSIssueOut(
                key="repeated_keywords",
                title="Keyword Repetition or Unsubstantiated Skill List",
                passed=False,
                severity="warning",
                message=(
                    f"Detected {len(duplicates)} duplicate skill(s) and {len(unverified_skills)} skill(s) "
                    "without supporting project/experience evidence."
                ),
                suggested_correction="Deduplicate skill tags and demonstrate listed skills inside project or experience bullets.",
                supporting_evidence=duplicates[:5] or unverified_skills[:5],
            )
        )
    else:
        issues.append(
            ATSIssueOut(
                key="repeated_keywords",
                title="Balanced Keyword Usage",
                passed=True,
                severity="info",
                message="No excessive keyword repetition or unsubstantiated stuffing detected.",
            )
        )

    # 5. Excessive or sparse content
    if layout_signals is not None:
        if layout_signals.word_count < 120:
            score -= 12
            issues.append(
                ATSIssueOut(
                    key="content_density",
                    title="Insufficient Resume Detail",
                    passed=False,
                    severity="warning",
                    message=f"Extracted word count ({layout_signals.word_count}) is very sparse.",
                    suggested_correction="Expand project contributions, technical stack details, and outcomes (target 250–700 words).",
                    supporting_evidence=[f"Word count: {layout_signals.word_count}"],
                )
            )
        elif layout_signals.page_count > 2 or layout_signals.word_count > 1100:
            score -= 10
            issues.append(
                ATSIssueOut(
                    key="content_density",
                    title="Excessive Resume Length",
                    passed=False,
                    severity="warning",
                    message=(
                        f"Resume spans {layout_signals.page_count} page(s) and "
                        f"{layout_signals.word_count} words, which may dilute key signals."
                    ),
                    suggested_correction="Trim irrelevant or older details to fit cleanly within 1–2 pages.",
                    supporting_evidence=[f"Pages: {layout_signals.page_count}, Words: {layout_signals.word_count}"],
                )
            )
        else:
            issues.append(
                ATSIssueOut(
                    key="content_density",
                    title="Optimal Resume Length",
                    passed=True,
                    severity="info",
                    message=f"Length is concise ({layout_signals.page_count} page(s), {layout_signals.word_count} words).",
                )
            )

    # 6. Weak project descriptions
    weak_projects = [
        p.title
        for p in profile.projects
        if not p.problem_solved.strip() or len(p.technologies_used) < 2
    ]
    if profile.projects and weak_projects:
        score -= 10
        issues.append(
            ATSIssueOut(
                key="weak_project_descriptions",
                title="Weak Project Descriptions",
                passed=False,
                severity="warning",
                message=f"{len(weak_projects)} project(s) lack clear problem context or at least 2 listed technologies.",
                suggested_correction="State the problem solved, your specific contribution, stack used, and measurable outcome.",
                supporting_evidence=weak_projects[:4],
            )
        )
    elif profile.projects:
        issues.append(
            ATSIssueOut(
                key="weak_project_descriptions",
                title="Clear Project Descriptions",
                passed=True,
                severity="info",
                message="Projects clearly articulate problem statements and technology stacks.",
            )
        )

    # 7. Formatting risks identifiable from extracted layout
    if layout_signals is not None:
        risks: list[str] = []
        if layout_signals.has_tables:
            risks.append("tables detected")
        if layout_signals.multi_column_suspected:
            risks.append("multi-column layout suspected")
        if layout_signals.bullet_count < 3:
            risks.append("fewer than 3 bullet points")

        if risks:
            score -= min(15, len(risks) * 6)
            issues.append(
                ATSIssueOut(
                    key="formatting_risks",
                    title="ATS Formatting & Parseability Risks",
                    passed=False,
                    severity="warning",
                    message=f"Potential ATS parsing risks detected: {', '.join(risks)}.",
                    suggested_correction="Prefer a clean single-column layout without complex tables, and use standard bullet points.",
                    supporting_evidence=risks,
                )
            )
        else:
            issues.append(
                ATSIssueOut(
                    key="formatting_risks",
                    title="Clean Single-Column Parseability",
                    passed=True,
                    severity="info",
                    message="No table or multi-column layout risks detected.",
                )
            )

    # 8. Optional job-specific terminology check (when JD text is provided)
    if optional_jd_text and optional_jd_text.strip():
        jd_terms = _extract_jd_terms(optional_jd_text)
        candidate_terms = {s.canonical_name for s in profile.skills}
        missing_terms = [term for term in jd_terms if term not in candidate_terms]
        if jd_terms and missing_terms:
            penalty = min(15, round((len(missing_terms) / len(jd_terms)) * 15))
            score -= penalty
            issues.append(
                ATSIssueOut(
                    key="jd_terminology",
                    title="Missing Job-Specific Terminology",
                    passed=False,
                    severity="warning",
                    message=(
                        f"Missing {len(missing_terms)} of {len(jd_terms)} technical terms "
                        "identified in the provided job description."
                    ),
                    suggested_correction=(
                        "If you genuinely have experience with these tools, include their standard names: "
                        + ", ".join(missing_terms[:8])
                    ),
                    supporting_evidence=missing_terms[:8],
                )
            )
        elif jd_terms:
            issues.append(
                ATSIssueOut(
                    key="jd_terminology",
                    title="Job Terminology Coverage Strong",
                    passed=True,
                    severity="info",
                    message=f"All {len(jd_terms)} detected JD technical terms appear in your resume.",
                )
            )

    clamped_score = max(0, min(100, int(round(score))))
    overall_status = (
        "good" if clamped_score >= 80 else ("fair" if clamped_score >= 60 else "needs_work")
    )

    return ATSCompatibilityReportOut(
        ats_score=clamped_score,
        overall_status=overall_status,
        issues=issues,
        limitation_notice=ATS_LIMITATION_NOTICE,
    )
