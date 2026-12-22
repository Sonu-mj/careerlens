"""Deterministic Job Matching & Skill-Gap Engine aligned with SCORING_SPEC.md v1.0.0."""

from dataclasses import dataclass, field
import re
from typing import Literal

from app.ai.skill_normalizer import normalize_skill_entry
from app.schemas.extraction import ExtractedResumeProfileDTO
from app.schemas.matching import SkillGapOut

MATCHING_VERSION = "v1.0.0"

BASE_WEIGHTS = {
    "mandatory_skills": 50.0,
    "preferred_skills": 20.0,
    "project_relevance": 15.0,
    "experience_alignment": 10.0,
    "education_alignment": 5.0,
}

_EDUCATION_ORDINAL = {
    "diploma": 1,
    "bachelors": 2,
    "masters": 3,
    "phd": 4,
}


@dataclass(frozen=True)
class JobTargetSpec:
    """Normalized job target parameters for deterministic matching."""

    title: str
    seniority_level: str = "fresher"
    required_skills: list[str] = field(default_factory=list)
    preferred_skills: list[str] = field(default_factory=list)
    project_keywords: list[str] = field(default_factory=list)
    min_experience_months: int | None = None
    required_education_level: str | None = None


@dataclass
class DeterministicMatchEvaluation:
    """Pure deterministic output of the Job Matching Engine."""

    match_score: float
    applied_weights: dict[str, float]
    component_scores: dict[str, dict]
    matched_required_skills: list[str]
    matched_preferred_skills: list[str]
    demonstrated_skills: list[str]
    partially_demonstrated_skills: list[str]
    missing_required_skills: list[str]
    missing_preferred_skills: list[str]
    relevant_projects: list[str]
    strong_alignment_areas: list[str]
    recommended_next_actions: list[str]
    skill_gaps: list[SkillGapOut]


def _normalize_list(items: list[str]) -> list[str]:
    out: list[str] = []
    for raw in items:
        if not raw.strip():
            continue
        canon, _ = normalize_skill_entry(raw)
        if canon not in out:
            out.append(canon)
    return out


def _infer_education_tier(profile: ExtractedResumeProfileDTO) -> int:
    highest = 0
    for edu in profile.education:
        deg = (edu.degree or "").lower()
        if any(tok in deg for tok in ("ph.d", "phd", "doctorate")):
            highest = max(highest, 4)
        elif any(tok in deg for tok in ("master", "m.tech", "mtech", "m.sc", "msc", "mca", "mba", "m.e")):
            highest = max(highest, 3)
        elif any(tok in deg for tok in ("bachelor", "b.tech", "btech", "b.e", "b.sc", "bsc", "bca", "b.a")):
            highest = max(highest, 2)
        elif "diploma" in deg or "associate" in deg:
            highest = max(highest, 1)
    return highest


def compute_dynamic_weights(target: JobTargetSpec) -> dict[str, float]:
    """Proportionally re-normalize active criteria weights to 100.0 when optional criteria are omitted."""
    active_raw: dict[str, float] = {
        "mandatory_skills": BASE_WEIGHTS["mandatory_skills"],
    }
    if target.preferred_skills:
        active_raw["preferred_skills"] = BASE_WEIGHTS["preferred_skills"]
    if target.project_keywords or target.required_skills:
        active_raw["project_relevance"] = BASE_WEIGHTS["project_relevance"]
    if target.min_experience_months is not None and target.min_experience_months > 0:
        active_raw["experience_alignment"] = BASE_WEIGHTS["experience_alignment"]
    if target.required_education_level and target.required_education_level.lower() not in ("any", "none", ""):
        active_raw["education_alignment"] = BASE_WEIGHTS["education_alignment"]

    total_active = sum(active_raw.values())
    return {
        key: round((weight / total_active) * 100.0, 2)
        for key, weight in active_raw.items()
    }


def evaluate_job_match(
    profile: ExtractedResumeProfileDTO,
    target: JobTargetSpec,
) -> DeterministicMatchEvaluation:
    """Compute deterministic Job Match Score (0–100) and prioritized skill gaps."""
    req_skills = _normalize_list(target.required_skills)
    if not req_skills:
        raise ValueError("Target job specification must contain at least one required skill.")

    pref_skills = [s for s in _normalize_list(target.preferred_skills) if s not in req_skills]
    applied_weights = compute_dynamic_weights(
        JobTargetSpec(
            title=target.title,
            seniority_level=target.seniority_level,
            required_skills=req_skills,
            preferred_skills=pref_skills,
            project_keywords=target.project_keywords,
            min_experience_months=target.min_experience_months,
            required_education_level=target.required_education_level,
        )
    )

    # Build candidate skill evidence index (normalized synonyms)
    evidenced_skills: set[str] = set()
    listed_only_skills: set[str] = set()
    for s in profile.skills:
        canon, _ = normalize_skill_entry(s.canonical_name or s.raw_name)
        if s.has_evidence:
            evidenced_skills.add(canon)
            listed_only_skills.discard(canon)
        elif canon not in evidenced_skills:
            listed_only_skills.add(canon)

    # Also treat project tech stacks as demonstrated evidence
    for proj in profile.projects:
        for tech in proj.technologies_used:
            canon_tech, _ = normalize_skill_entry(tech)
            evidenced_skills.add(canon_tech)
            listed_only_skills.discard(canon_tech)

    demonstrated: list[str] = []
    partially_demonstrated: list[str] = []
    matched_req: list[str] = []
    missing_req: list[str] = []
    matched_pref: list[str] = []
    missing_pref: list[str] = []

    def _score_skill_bucket(
        skills_list: list[str],
        matched_out: list[str],
        missing_out: list[str],
    ) -> float:
        if not skills_list:
            return 0.0
        credit_sum = 0.0
        for req in skills_list:
            if req in evidenced_skills:
                credit_sum += 1.0
                matched_out.append(req)
                if req not in demonstrated:
                    demonstrated.append(req)
            elif req in listed_only_skills:
                credit_sum += 0.75
                matched_out.append(req)
                if req not in partially_demonstrated:
                    partially_demonstrated.append(req)
            else:
                missing_out.append(req)
        return credit_sum / len(skills_list)

    s_req = _score_skill_bucket(req_skills, matched_req, missing_req)
    w_req = applied_weights["mandatory_skills"]
    req_pts = round(w_req * s_req, 2)

    component_scores: dict[str, dict] = {
        "mandatory_skills": {
            "score": req_pts,
            "max": w_req,
            "matched": matched_req,
            "missing": missing_req,
        }
    }

    total_score = req_pts

    # Preferred skills
    if "preferred_skills" in applied_weights:
        s_pref = _score_skill_bucket(pref_skills, matched_pref, missing_pref)
        w_pref = applied_weights["preferred_skills"]
        pref_pts = round(w_pref * s_pref, 2)
        total_score += pref_pts
        component_scores["preferred_skills"] = {
            "score": pref_pts,
            "max": w_pref,
            "matched": matched_pref,
            "missing": missing_pref,
        }

    # Project relevance (60% keyword/stack overlap + 40% >=1 tier-2+ project)
    relevant_projects: list[str] = []
    if "project_relevance" in applied_weights:
        w_proj = applied_weights["project_relevance"]
        search_terms = set(k.lower() for k in target.project_keywords) | set(req_skills)
        matched_terms: set[str] = set()
        has_substantial_project = False

        for proj in profile.projects:
            if proj.complexity_tier >= 2:
                has_substantial_project = True
            proj_blob = " ".join(
                [
                    proj.title,
                    proj.problem_solved,
                    proj.candidate_contribution,
                    proj.outcomes or "",
                    " ".join(proj.technologies_used),
                ]
            ).lower()
            proj_norm_techs = {normalize_skill_entry(t)[0] for t in proj.technologies_used}
            proj_hits = 0
            for term in search_terms:
                if term in proj_norm_techs or re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", proj_blob):
                    matched_terms.add(term)
                    proj_hits += 1
            if proj_hits > 0:
                relevant_projects.append(proj.title)

        overlap_ratio = len(matched_terms) / max(1, len(search_terms))
        s_proj = (0.6 * overlap_ratio) + (0.4 * (1.0 if has_substantial_project else 0.0))
        proj_pts = round(w_proj * min(1.0, s_proj), 2)
        total_score += proj_pts
        component_scores["project_relevance"] = {
            "score": proj_pts,
            "max": w_proj,
            "relevant_projects": relevant_projects,
        }

    # Experience alignment
    if "experience_alignment" in applied_weights:
        w_exp = applied_weights["experience_alignment"]
        req_months = max(1, target.min_experience_months or 1)
        full_time_months = sum(max(0, e.duration_months) for e in profile.experience)
        intern_months = sum(max(0, e.duration_months) for e in profile.internships)
        intern_factor = 1.0 if target.seniority_level in ("fresher", "junior") else 0.5
        cand_months = full_time_months + (intern_months * intern_factor)
        s_exp = 1.0 if cand_months >= req_months else max(0.0, cand_months / req_months)
        exp_pts = round(w_exp * s_exp, 2)
        total_score += exp_pts
        component_scores["experience_alignment"] = {
            "score": exp_pts,
            "max": w_exp,
            "candidate_months": round(cand_months, 1),
            "required_months": req_months,
        }

    # Education alignment
    if "education_alignment" in applied_weights:
        w_edu = applied_weights["education_alignment"]
        req_tier = _EDUCATION_ORDINAL.get((target.required_education_level or "").lower(), 0)
        cand_tier = _infer_education_tier(profile)
        if req_tier == 0 or cand_tier >= req_tier:
            s_edu = 1.0
        elif cand_tier == req_tier - 1 and cand_tier > 0:
            s_edu = 0.6
        else:
            s_edu = 0.0
        edu_pts = round(w_edu * s_edu, 2)
        total_score += edu_pts
        component_scores["education_alignment"] = {
            "score": edu_pts,
            "max": w_edu,
            "candidate_tier": cand_tier,
            "required_tier": req_tier,
        }

    # Build prioritized Skill Gaps (using non-judgmental phrasing)
    skill_gaps: list[SkillGapOut] = []
    req_gain = round(w_req / len(req_skills), 2)
    for skill in missing_req:
        skill_gaps.append(
            SkillGapOut(
                skill_name=skill,
                canonical_name=skill,
                requirement_type="required",
                priority_level="high",
                potential_score_gain=req_gain,
                rationale=(
                    f"Required skill '{skill}' is not demonstrated in your resume. "
                    "Adding a project or work example using it can raise your match score."
                ),
            )
        )

    if pref_skills and "preferred_skills" in applied_weights:
        w_pref = applied_weights["preferred_skills"]
        pref_gain = round(w_pref / len(pref_skills), 2)
        for skill in missing_pref:
            priority: Literal["high", "medium", "low"] = "medium" if pref_gain >= 3.0 else "low"
            skill_gaps.append(
                SkillGapOut(
                    skill_name=skill,
                    canonical_name=skill,
                    requirement_type="preferred",
                    priority_level=priority,
                    potential_score_gain=pref_gain,
                    rationale=(
                        f"Preferred skill '{skill}' is not demonstrated in your resume. "
                        "Demonstrating it strengthens competitiveness for this role."
                    ),
                )
            )

    # Alignment areas & next actions
    strong_areas: list[str] = []
    if demonstrated:
        strong_areas.append(f"Demonstrated {len(demonstrated)} target skill(s) with evidence: {', '.join(demonstrated[:5])}.")
    if relevant_projects:
        strong_areas.append(f"Relevant project alignment: {', '.join(relevant_projects[:3])}.")
    if "education_alignment" in component_scores and component_scores["education_alignment"]["score"] >= applied_weights.get("education_alignment", 0) * 0.8:
        strong_areas.append("Education qualifications align well with role expectations.")

    next_actions: list[str] = []
    if missing_req:
        next_actions.append(
            f"Build or highlight practical evidence for required skill(s) not yet demonstrated: {', '.join(missing_req[:4])}."
        )
    if partially_demonstrated:
        next_actions.append(
            f"Strengthen partially demonstrated skill(s) ({', '.join(partially_demonstrated[:3])}) by linking them to project or experience outcomes."
        )
    if missing_pref:
        next_actions.append(
            f"Consider exploring preferred skill(s): {', '.join(missing_pref[:3])}."
        )

    return DeterministicMatchEvaluation(
        match_score=round(min(100.0, max(0.0, total_score)), 1),
        applied_weights=applied_weights,
        component_scores=component_scores,
        matched_required_skills=matched_req,
        matched_preferred_skills=matched_pref,
        demonstrated_skills=demonstrated,
        partially_demonstrated_skills=partially_demonstrated,
        missing_required_skills=missing_req,
        missing_preferred_skills=missing_pref,
        relevant_projects=relevant_projects,
        strong_alignment_areas=strong_areas,
        recommended_next_actions=next_actions,
        skill_gaps=skill_gaps,
    )
