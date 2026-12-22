"""SQLAlchemy ORM models registry."""

from app.models.job import (
    JobMatchResult,
    JobRoleTemplate,
    LearningRecommendation,
    SkillGap,
    UserJobDescription,
)
from app.models.resume import (
    CertificationEntry,
    EducationEntry,
    ExtractedSkill,
    ProjectEntry,
    ResumeAnalysis,
    WorkExperienceEntry,
)
from app.models.user import CandidateProfile, RefreshToken, User

__all__ = [
    "User",
    "CandidateProfile",
    "RefreshToken",
    "ResumeAnalysis",
    "ExtractedSkill",
    "EducationEntry",
    "ProjectEntry",
    "WorkExperienceEntry",
    "CertificationEntry",
    "JobRoleTemplate",
    "UserJobDescription",
    "JobMatchResult",
    "SkillGap",
    "LearningRecommendation",
]
