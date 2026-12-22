"""Deterministic What-If Career Simulator (non-mutating projections)."""

from dataclasses import dataclass

from app.ai.skill_normalizer import normalize_skill_entry
from app.matching.matcher import JobTargetSpec, evaluate_job_match
from app.schemas.extraction import ExtractedResumeProfileDTO, ExtractedSkillDTO


@dataclass
class WhatIfSimulationResult:
    """Result of simulating hypothetical skills against a target job."""

    current_match_score: float
    simulated_match_score: float
    match_score_delta: float
    added_skills: list[str]
    addressed_requirements: list[str]
    remaining_gaps: list[str]


def simulate_hypothetical_skills(
    profile: ExtractedResumeProfileDTO,
    target: JobTargetSpec,
    hypothetical_skills: list[str],
) -> WhatIfSimulationResult:
    """Clone profile in memory, add hypothetical skills, and compute deterministic score delta."""
    baseline = evaluate_job_match(profile, target)

    cloned_profile = profile.model_copy(deep=True)
    existing_canonical = {
        normalize_skill_entry(s.canonical_name or s.raw_name)[0]
        for s in cloned_profile.skills
    }

    added_canonical: list[str] = []
    for raw_skill in hypothetical_skills:
        canon, category = normalize_skill_entry(raw_skill)
        if canon not in added_canonical:
            added_canonical.append(canon)
        if canon in existing_canonical:
            for existing in cloned_profile.skills:
                if normalize_skill_entry(existing.canonical_name or existing.raw_name)[0] == canon:
                    existing.has_evidence = True
        else:
            cloned_profile.skills.append(
                ExtractedSkillDTO(
                    raw_name=raw_skill.strip(),
                    canonical_name=canon,
                    category=category,
                    has_evidence=True,
                    evidence_source="project",
                    evidence_snippet="Hypothetical simulated skill",
                    confidence="high",
                )
            )
            existing_canonical.add(canon)

    simulated = evaluate_job_match(cloned_profile, target)

    baseline_missing = set(baseline.missing_required_skills) | set(baseline.missing_preferred_skills)
    simulated_missing = set(simulated.missing_required_skills) | set(simulated.missing_preferred_skills)

    addressed = sorted(baseline_missing - simulated_missing)
    remaining = sorted(simulated_missing)

    return WhatIfSimulationResult(
        current_match_score=baseline.match_score,
        simulated_match_score=simulated.match_score,
        match_score_delta=round(simulated.match_score - baseline.match_score, 1),
        added_skills=added_canonical,
        addressed_requirements=addressed,
        remaining_gaps=remaining,
    )
