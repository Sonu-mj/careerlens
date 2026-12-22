"""Deterministic, versioned Resume Quality Scorer (standard_v1 and fresher_v1)."""

from typing import Literal

from app.schemas.extraction import ExtractedResumeProfileDTO
from app.schemas.parser import LayoutSignalsOut
from app.schemas.scoring import CategoryScoreOut, ResumeScoreReportOut

SCORING_VERSION = "v1.0.0"


def resolve_rubric(
    profile: ExtractedResumeProfileDTO,
    rubric_mode: Literal["auto", "fresher_v1", "standard_v1"] = "auto",
    profile_experience_level: str = "fresher",
) -> Literal["fresher_v1", "standard_v1"]:
    """Deterministically select standard_v1 or fresher_v1 rubric."""
    if rubric_mode in ("fresher_v1", "standard_v1"):
        return rubric_mode

    total_exp_months = sum(
        max(0, exp.duration_months) for exp in [*profile.experience, *profile.internships]
    )
    if total_exp_months == 0 or (profile_experience_level == "fresher" and not profile.experience):
        return "fresher_v1"
    return "standard_v1"


def _score_technical_skills(
    profile: ExtractedResumeProfileDTO,
    rubric: Literal["fresher_v1", "standard_v1"],
) -> CategoryScoreOut:
    is_fresher = rubric == "fresher_v1"
    max_pts = 30.0 if is_fresher else 25.0
    rule_id = "FRS_TECH_SKILLS_V1" if is_fresher else "STD_TECH_SKILLS_V1"

    tech_skills = [s for s in profile.skills if s.category != "soft_skill"]
    total_count = len(tech_skills)
    verified = [s for s in tech_skills if s.has_evidence]
    verified_count = len(verified)
    distinct_cats = len({s.category for s in tech_skills})

    if is_fresher:
        verified_pts = min(18.0, verified_count * 2.25)
        ratio_pts = 7.0 * (verified_count / total_count) if total_count > 0 else 0.0
        div_pts = min(5.0, distinct_cats * 1.25)
    else:
        verified_pts = min(15.0, verified_count * 2.0)
        ratio_pts = 6.0 * (verified_count / total_count) if total_count > 0 else 0.0
        div_pts = min(4.0, distinct_cats * 1.0)

    awarded = round(min(max_pts, verified_pts + ratio_pts + div_pts), 2)

    positives: list[str] = []
    improvements: list[str] = []
    evidence = [
        f"{s.canonical_name}: {s.evidence_snippet}"
        for s in verified[:5]
        if s.evidence_snippet
    ]

    if verified_count >= 5:
        positives.append(f"{verified_count} technical skills backed by concrete project/work evidence.")
    elif verified_count > 0:
        positives.append(f"{verified_count} technical skills have supporting evidence.")
    else:
        improvements.append("Link your listed technical skills directly to projects or experience bullets.")

    if total_count > verified_count:
        unverified_count = total_count - verified_count
        improvements.append(
            f"{unverified_count} listed skill(s) lack supporting project or experience evidence."
        )
    if distinct_cats < 3:
        improvements.append("Broaden demonstrated stack diversity across languages, frameworks, databases, and tools.")

    return CategoryScoreOut(
        rule_id=rule_id,
        key="technical_skills",
        label="Technical Skills & Supporting Evidence",
        awarded_points=awarded,
        max_points=max_pts,
        explanation=(
            f"Evaluates evidenced technical skills ({verified_count}/{total_count}), "
            f"evidence ratio, and category diversity ({distinct_cats} categories)."
        ),
        positive_findings=positives,
        improvement_opportunities=improvements,
        supporting_evidence=evidence,
    )


def _score_projects(
    profile: ExtractedResumeProfileDTO,
    rubric: Literal["fresher_v1", "standard_v1"],
) -> CategoryScoreOut:
    is_fresher = rubric == "fresher_v1"
    max_pts = 35.0 if is_fresher else 25.0
    rule_id = "FRS_PROJECTS_V1" if is_fresher else "STD_PROJECTS_V1"

    # Under fresher_v1, practical experience also recognizes internships, research, freelance, or open-source
    practical_entries = list(profile.projects)
    sorted_projects = sorted(practical_entries, key=lambda p: p.complexity_tier, reverse=True)[:3]

    tier_map = (
        {1: 3.5, 2: 5.5, 3: 7.0}
        if is_fresher
        else {1: 2.5, 2: 4.0, 3: 5.0}
    )
    depth_pts = sum(tier_map.get(p.complexity_tier, tier_map[1]) for p in sorted_projects)

    with_stack = sum(1 for p in sorted_projects if len(p.technologies_used) >= 2)
    with_impact = sum(1 for p in sorted_projects if p.has_quantified_impact)
    with_repo = sum(1 for p in sorted_projects if p.has_deployment_or_repo)

    if is_fresher:
        stack_pts = min(6.0, with_stack * 2.0)
        impact_pts = min(4.0, with_impact * 2.0)
        repo_pts = min(4.0, with_repo * 2.0)
        # Recognize internships / freelance / open-source when present under fresher_v1
        practical_bonus = min(4.0, len(profile.internships) * 2.0)
        awarded = round(min(max_pts, depth_pts + stack_pts + impact_pts + repo_pts + practical_bonus), 2)
    else:
        stack_pts = min(4.0, with_stack * 1.5)
        impact_pts = min(3.0, with_impact * 1.5)
        repo_pts = min(3.0, with_repo * 1.5)
        awarded = round(min(max_pts, depth_pts + stack_pts + impact_pts + repo_pts), 2)

    positives: list[str] = []
    improvements: list[str] = []
    evidence = [
        f"{p.title} (tier {p.complexity_tier}, stack: {', '.join(p.technologies_used[:4]) or 'unspecified'})"
        for p in sorted_projects
    ]
    if is_fresher and profile.internships:
        positives.append(
            f"Recognized {len(profile.internships)} internship/practical experience entry(ies) in Fresher Track."
        )
        evidence.extend(f"Internship: {i.job_title} ({i.organization or 'Org'})" for i in profile.internships[:2])

    if len(sorted_projects) >= 2:
        positives.append(f"{len(sorted_projects)} substantial projects evaluated for technical depth.")
    elif len(sorted_projects) == 1:
        improvements.append("Add 1–2 more substantial projects with clear problem statements and outcomes.")
    else:
        improvements.append("Add at least 2 hands-on projects (or open-source/research builds) with tech stacks.")

    if with_impact == 0 and sorted_projects:
        improvements.append("Include measurable outcomes (latency, accuracy, users, or speedups) in project descriptions.")
    if with_repo == 0 and sorted_projects:
        improvements.append("Include GitHub repository or live deployment links for your projects.")

    return CategoryScoreOut(
        rule_id=rule_id,
        key="projects",
        label="Projects & Practical Experience",
        awarded_points=awarded,
        max_points=max_pts,
        explanation=(
            f"Evaluates top {len(sorted_projects)} project(s) by complexity tier, tech stack clarity, "
            "quantified outcomes, and verifiable repository/demo links."
        ),
        positive_findings=positives,
        improvement_opportunities=improvements,
        supporting_evidence=evidence,
    )


def _score_education(profile: ExtractedResumeProfileDTO) -> CategoryScoreOut:
    max_pts = 15.0
    entries = profile.education
    if not entries:
        return CategoryScoreOut(
            rule_id="EDU_V1",
            key="education",
            label="Education",
            awarded_points=0.0,
            max_points=max_pts,
            explanation="No education entries were found in the extracted resume.",
            positive_findings=[],
            improvement_opportunities=["Add your degree, institution, field of study, and graduation timeline."],
            supporting_evidence=[],
        )

    primary = entries[0]
    degree_inst = 7.0 if (primary.degree and primary.institution) else 3.5
    field_time = 4.0 if (primary.field_of_study and (primary.end_year or primary.start_year)) else (
        2.0 if (primary.field_of_study or primary.end_year) else 0.0
    )
    gpa_pts = 2.0 if primary.grade_or_gpa else 0.0
    coursework_pts = 2.0 if len(primary.relevant_coursework) >= 2 else 0.0
    awarded = round(min(max_pts, degree_inst + field_time + gpa_pts + coursework_pts), 2)

    positives = [f"Education listed: {primary.degree} ({primary.institution or 'institution unspecified'})."]
    improvements: list[str] = []
    if not primary.grade_or_gpa:
        improvements.append("Consider including your GPA/percentage if competitive.")
    if len(primary.relevant_coursework) < 2:
        improvements.append("List 2–4 relevant coursework subjects (e.g., Data Structures, DBMS, OS).")

    return CategoryScoreOut(
        rule_id="EDU_V1",
        key="education",
        label="Education",
        awarded_points=awarded,
        max_points=max_pts,
        explanation="Scores degree & institution completeness (7), field & timeline (4), GPA (2), and coursework (2).",
        positive_findings=positives,
        improvement_opportunities=improvements,
        supporting_evidence=[f"{e.degree} — {e.institution or 'N/A'} ({e.end_year or 'N/A'})" for e in entries[:2]],
    )


def _score_experience(
    profile: ExtractedResumeProfileDTO,
    rubric: Literal["fresher_v1", "standard_v1"],
) -> CategoryScoreOut:
    if rubric == "fresher_v1":
        return CategoryScoreOut(
            rule_id="FRS_EXP_REALLOCATED_V1",
            key="experience",
            label="Experience & Internships (Fresher Track)",
            awarded_points=0.0,
            max_points=0.0,
            explanation=(
                "Under fresher_v1, formal employment weight (15 pts) is reallocated to Projects & "
                "Practical Experience (+10) and Technical Skills (+5) so students without prior jobs are not penalized."
            ),
            positive_findings=["Fresher rubric active: zero penalty for lacking formal employment."],
            improvement_opportunities=[],
            supporting_evidence=[],
        )

    max_pts = 15.0
    entries = [*profile.experience, *profile.internships]
    if not entries:
        return CategoryScoreOut(
            rule_id="STD_EXP_V1",
            key="experience",
            label="Experience & Internships",
            awarded_points=0.0,
            max_points=max_pts,
            explanation="No formal work or internship entries found under standard_v1.",
            positive_findings=[],
            improvement_opportunities=[
                "Add internships, freelance work, or research assistantships, or switch to the fresher_v1 rubric."
            ],
            supporting_evidence=[],
        )

    total_months = sum(max(0, e.duration_months) for e in entries)
    base_pts = 4.0
    duration_pts = min(5.0, total_months * 0.5)
    resp_pts = 3.0 if any(len(e.responsibilities) >= 2 for e in entries) else 1.5
    impact_pts = 3.0 if any(e.has_quantified_impact for e in entries) else 0.0
    awarded = round(min(max_pts, base_pts + duration_pts + resp_pts + impact_pts), 2)

    positives = [f"{len(entries)} experience/internship entry(ies) totaling {total_months} months."]
    improvements: list[str] = []
    if impact_pts == 0.0:
        improvements.append("Add quantified impact metrics to your experience bullet points.")

    return CategoryScoreOut(
        rule_id="STD_EXP_V1",
        key="experience",
        label="Experience & Internships",
        awarded_points=awarded,
        max_points=max_pts,
        explanation="Scores verified role presence (4), duration up to 10+ months (5), bullet clarity (3), and quantified impact (3).",
        positive_findings=positives,
        improvement_opportunities=improvements,
        supporting_evidence=[f"{e.job_title} at {e.organization or 'Org'} ({e.duration_months} mo)" for e in entries[:3]],
    )


def _score_structure(
    profile: ExtractedResumeProfileDTO,
    layout: LayoutSignalsOut | None,
) -> CategoryScoreOut:
    max_pts = 10.0
    sections_present = sum(
        [
            1 if profile.skills else 0,
            1 if profile.education else 0,
            1 if (profile.projects or profile.experience or profile.internships) else 0,
            1 if (profile.candidate_name or profile.professional_summary) else 0,
        ]
    )
    section_pts = round((sections_present / 4.0) * 4.0, 2)

    if layout is not None:
        length_ok = 1 <= layout.page_count <= 2 and 150 <= layout.word_count <= 1000
        length_pts = 3.0 if length_ok else 1.5
        bullet_pts = 3.0 if layout.bullet_count >= 3 else (1.5 if layout.bullet_count >= 1 else 0.0)
    else:
        length_pts = 2.0
        bullet_pts = 2.0

    awarded = round(min(max_pts, section_pts + length_pts + bullet_pts), 2)
    positives = [f"{sections_present}/4 core resume sections populated."]
    improvements: list[str] = []
    if layout and layout.bullet_count < 3:
        improvements.append("Use concise action-oriented bullet points across projects and experience.")
    if layout and layout.page_count > 2:
        improvements.append("Keep early-career resumes concise (1–2 pages).")

    return CategoryScoreOut(
        rule_id="STRUCT_READ_V1",
        key="structure_readability",
        label="Resume Structure & Readability",
        awarded_points=awarded,
        max_points=max_pts,
        explanation="Scores core section completeness (4), optimal length (3), and bulleted readability (3).",
        positive_findings=positives,
        improvement_opportunities=improvements,
        supporting_evidence=[f"Core sections present: {sections_present}/4"],
    )


def _score_certifications(profile: ExtractedResumeProfileDTO) -> CategoryScoreOut:
    max_pts = 10.0
    entries = [*profile.certifications, *profile.achievements]
    if not entries:
        return CategoryScoreOut(
            rule_id="CERT_ACH_V1",
            key="certifications_achievements",
            label="Certifications & Achievements",
            awarded_points=0.0,
            max_points=max_pts,
            explanation="No certifications, hackathons, or awards extracted.",
            positive_findings=[],
            improvement_opportunities=[
                "Add relevant technical certifications, hackathon placements, or competitive awards."
            ],
            supporting_evidence=[],
        )

    base = min(9.0, len(entries) * 3.0)
    issuer_bonus = 1.0 if any(e.issuer or e.issue_year for e in entries) else 0.0
    awarded = round(min(max_pts, base + issuer_bonus), 2)

    return CategoryScoreOut(
        rule_id="CERT_ACH_V1",
        key="certifications_achievements",
        label="Certifications & Achievements",
        awarded_points=awarded,
        max_points=max_pts,
        explanation="Scores up to 3 certifications/achievements (3 pts each) plus issuer/year completeness (1 pt).",
        positive_findings=[f"{len(entries)} certification/achievement entry(ies) verified."],
        improvement_opportunities=[],
        supporting_evidence=[f"{e.name} ({e.issuer or 'Issuer N/A'})" for e in entries[:3]],
    )


def score_resume_profile(
    profile: ExtractedResumeProfileDTO,
    *,
    layout_signals: LayoutSignalsOut | None = None,
    rubric_mode: Literal["auto", "fresher_v1", "standard_v1"] = "auto",
    profile_experience_level: str = "fresher",
) -> ResumeScoreReportOut:
    """Compute deterministic 0–100 Resume Quality Score and itemized category explanations."""
    rubric = resolve_rubric(profile, rubric_mode=rubric_mode, profile_experience_level=profile_experience_level)

    categories = [
        _score_technical_skills(profile, rubric),
        _score_projects(profile, rubric),
        _score_education(profile),
        _score_experience(profile, rubric),
        _score_structure(profile, layout_signals),
        _score_certifications(profile),
    ]

    raw_total = sum(cat.awarded_points for cat in categories)
    total_score = max(0, min(100, int(round(raw_total))))

    strengths = [finding for cat in categories for finding in cat.positive_findings]
    weaknesses = [
        f"{cat.label}: {opp}"
        for cat in categories
        for opp in cat.improvement_opportunities
    ]
    checklist = [opp for cat in categories for opp in cat.improvement_opportunities][:6]

    return ResumeScoreReportOut(
        total_score=total_score,
        rubric_used=rubric,
        scoring_version=SCORING_VERSION,
        categories=categories,
        strengths=strengths,
        weaknesses=weaknesses,
        improvement_checklist=checklist,
    )
