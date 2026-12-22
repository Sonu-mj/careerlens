"""Deterministic skill synonym normalization and 9-category classification."""

import re

from app.schemas.extraction import (
    ExtractedResumeProfileDTO,
    ExtractedSkillDTO,
    SkillCategory,
)

# Canonical synonym map: normalized lowercase alias -> (canonical_name, default_category)
SKILL_TAXONOMY: dict[str, tuple[str, SkillCategory]] = {
    # Programming languages
    "python": ("python", "programming_language"),
    "python3": ("python", "programming_language"),
    "py": ("python", "programming_language"),
    "javascript": ("javascript", "programming_language"),
    "js": ("javascript", "programming_language"),
    "ecmascript": ("javascript", "programming_language"),
    "es6": ("javascript", "programming_language"),
    "typescript": ("typescript", "programming_language"),
    "ts": ("typescript", "programming_language"),
    "java": ("java", "programming_language"),
    "c++": ("c++", "programming_language"),
    "cpp": ("c++", "programming_language"),
    "c#": ("c#", "programming_language"),
    "csharp": ("c#", "programming_language"),
    "go": ("go", "programming_language"),
    "golang": ("go", "programming_language"),
    "rust": ("rust", "programming_language"),
    "sql": ("sql", "programming_language"),
    # Frameworks
    "fastapi": ("fastapi", "framework"),
    "django": ("django", "framework"),
    "flask": ("flask", "framework"),
    "react": ("react", "framework"),
    "reactjs": ("react", "framework"),
    "react.js": ("react", "framework"),
    "nextjs": ("nextjs", "framework"),
    "next.js": ("nextjs", "framework"),
    "nodejs": ("nodejs", "framework"),
    "node.js": ("nodejs", "framework"),
    "node": ("nodejs", "framework"),
    "express": ("express", "framework"),
    "expressjs": ("express", "framework"),
    "spring boot": ("spring-boot", "framework"),
    "springboot": ("spring-boot", "framework"),
    "tailwindcss": ("tailwind-css", "framework"),
    "tailwind css": ("tailwind-css", "framework"),
    "tailwind": ("tailwind-css", "framework"),
    # Databases
    "postgresql": ("postgresql", "database"),
    "postgres": ("postgresql", "database"),
    "psql": ("postgresql", "database"),
    "mysql": ("mysql", "database"),
    "sqlite": ("sqlite", "database"),
    "mongodb": ("mongodb", "database"),
    "mongo": ("mongodb", "database"),
    "redis": ("redis", "database"),
    "sqlalchemy": ("sqlalchemy", "database"),
    # AI & Machine Learning
    "scikit-learn": ("scikit-learn", "ai_ml"),
    "scikitlearn": ("scikit-learn", "ai_ml"),
    "sklearn": ("scikit-learn", "ai_ml"),
    "tensorflow": ("tensorflow", "ai_ml"),
    "tf": ("tensorflow", "ai_ml"),
    "pytorch": ("pytorch", "ai_ml"),
    "torch": ("pytorch", "ai_ml"),
    "keras": ("keras", "ai_ml"),
    "langchain": ("langchain", "ai_ml"),
    "huggingface": ("huggingface", "ai_ml"),
    "hugging face": ("huggingface", "ai_ml"),
    "nlp": ("nlp", "ai_ml"),
    "natural language processing": ("nlp", "ai_ml"),
    "computer vision": ("computer-vision", "ai_ml"),
    "machine learning": ("machine-learning", "ai_ml"),
    "deep learning": ("deep-learning", "ai_ml"),
    # Data Science
    "pandas": ("pandas", "data_science"),
    "numpy": ("numpy", "data_science"),
    "scipy": ("scipy", "data_science"),
    "matplotlib": ("matplotlib", "data_science"),
    "seaborn": ("seaborn", "data_science"),
    "power bi": ("power-bi", "data_science"),
    "powerbi": ("power-bi", "data_science"),
    "tableau": ("tableau", "data_science"),
    "jupyter": ("jupyter", "data_science"),
    # Cloud Platforms
    "aws": ("aws", "cloud_platform"),
    "amazon web services": ("aws", "cloud_platform"),
    "gcp": ("gcp", "cloud_platform"),
    "google cloud": ("gcp", "cloud_platform"),
    "google cloud platform": ("gcp", "cloud_platform"),
    "azure": ("azure", "cloud_platform"),
    "microsoft azure": ("azure", "cloud_platform"),
    "render": ("render", "cloud_platform"),
    "vercel": ("vercel", "cloud_platform"),
    # DevOps
    "docker": ("docker", "devops"),
    "kubernetes": ("kubernetes", "devops"),
    "k8s": ("kubernetes", "devops"),
    "ci/cd": ("ci-cd", "devops"),
    "cicd": ("ci-cd", "devops"),
    "github actions": ("github-actions", "devops"),
    "terraform": ("terraform", "devops"),
    "linux": ("linux", "devops"),
    "nginx": ("nginx", "devops"),
    # Tools
    "git": ("git", "tool"),
    "github": ("github", "tool"),
    "pytest": ("pytest", "tool"),
    "vitest": ("vitest", "tool"),
    "postman": ("postman", "tool"),
    "figma": ("figma", "tool"),
    "jira": ("jira", "tool"),
    "alembic": ("alembic", "tool"),
    # Soft Skills
    "communication": ("communication", "soft_skill"),
    "leadership": ("leadership", "soft_skill"),
    "teamwork": ("teamwork", "soft_skill"),
    "collaboration": ("collaboration", "soft_skill"),
    "problem solving": ("problem-solving", "soft_skill"),
    "problem-solving": ("problem-solving", "soft_skill"),
    "time management": ("time-management", "soft_skill"),
}

_VERSION_SUFFIX_RE = re.compile(r"\s+\d+(?:\.\d+)*$")


def normalize_skill_entry(
    raw_name: str,
    suggested_category: SkillCategory | None = None,
) -> tuple[str, SkillCategory]:
    """Normalize a skill name and resolve its canonical name and category."""
    cleaned = " ".join(raw_name.strip().split())
    lowered = cleaned.lower()
    lowered_no_ver = _VERSION_SUFFIX_RE.sub("", lowered).strip()

    if lowered in SKILL_TAXONOMY:
        return SKILL_TAXONOMY[lowered]
    if lowered_no_ver in SKILL_TAXONOMY:
        return SKILL_TAXONOMY[lowered_no_ver]

    canonical = re.sub(r"[^a-z0-9+#.\-]+", "-", lowered_no_ver).strip("-") or lowered
    return canonical, (suggested_category or "tool")


def normalize_extracted_profile(profile: ExtractedResumeProfileDTO) -> ExtractedResumeProfileDTO:
    """Apply deterministic synonym normalization, deduplication, and evidence hygiene."""
    deduped: dict[str, ExtractedSkillDTO] = {}
    for skill in profile.skills:
        canonical, category = normalize_skill_entry(skill.raw_name, skill.category)
        snippet = (skill.evidence_snippet or "").strip() or None
        has_evidence = bool(
            skill.has_evidence and snippet and skill.evidence_source != "skills_only"
        )
        normalized = skill.model_copy(
            update={
                "raw_name": skill.raw_name.strip(),
                "canonical_name": canonical,
                "category": category,
                "has_evidence": has_evidence,
                "evidence_snippet": snippet,
            }
        )

        existing = deduped.get(canonical)
        if existing is None or (normalized.has_evidence and not existing.has_evidence):
            deduped[canonical] = normalized

    # Normalize project technology tags as well
    normalized_projects = []
    for proj in profile.projects:
        seen_tech: list[str] = []
        for tech in proj.technologies_used:
            canon_tech, _ = normalize_skill_entry(tech)
            if canon_tech not in seen_tech:
                seen_tech.append(canon_tech)
        normalized_projects.append(proj.model_copy(update={"technologies_used": seen_tech}))

    return profile.model_copy(
        update={
            "skills": list(deduped.values()),
            "projects": normalized_projects,
        }
    )
