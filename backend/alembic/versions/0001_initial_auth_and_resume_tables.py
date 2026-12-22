"""Initial auth, candidate profile, and resume analysis foundation tables.

Revision ID: 0001_initial_foundation
Revises:
Create Date: 2026-12-10 22:45:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001_initial_foundation"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_VARIANT = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    op.create_table(
        "candidate_profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("target_role", sa.String(length=120), nullable=True),
        sa.Column("experience_level", sa.String(length=32), nullable=False),
        sa.Column("preferred_rubric", sa.String(length=32), nullable=False),
        sa.Column("graduation_year", sa.Integer(), nullable=True),
        sa.Column("current_status", sa.String(length=64), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_candidate_profiles_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_candidate_profiles")),
        sa.UniqueConstraint("user_id", name=op.f("uq_candidate_profiles_user_id")),
    )

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_refresh_tokens_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_refresh_tokens")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_refresh_tokens_token_hash")),
    )
    op.create_index(op.f("ix_refresh_tokens_user_id"), "refresh_tokens", ["user_id"], unique=False)

    op.create_table(
        "resume_analyses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("source_filename", sa.String(length=255), nullable=False),
        sa.Column("file_type", sa.String(length=10), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("analysis_status", sa.String(length=32), nullable=False),
        sa.Column("rubric_used", sa.String(length=32), nullable=False),
        sa.Column("scoring_version", sa.String(length=20), nullable=False),
        sa.Column("total_score", sa.Float(), nullable=True),
        sa.Column("ats_score", sa.Float(), nullable=True),
        sa.Column("score_breakdown", JSON_VARIANT, nullable=False),
        sa.Column("ats_diagnostics", JSON_VARIANT, nullable=False),
        sa.Column("structured_summary", JSON_VARIANT, nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_resume_analyses_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_resume_analyses")),
    )
    op.create_index(
        op.f("ix_resume_analyses_created_at"), "resume_analyses", ["created_at"], unique=False
    )
    op.create_index(op.f("ix_resume_analyses_user_id"), "resume_analyses", ["user_id"], unique=False)

    op.create_table(
        "extracted_skills",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("analysis_id", sa.Uuid(), nullable=False),
        sa.Column("raw_name", sa.String(length=100), nullable=False),
        sa.Column("canonical_name", sa.String(length=100), nullable=False),
        sa.Column("category", sa.String(length=48), nullable=False),
        sa.Column("has_evidence", sa.Boolean(), nullable=False),
        sa.Column("evidence_source", sa.String(length=32), nullable=True),
        sa.Column("evidence_snippet", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["analysis_id"],
            ["resume_analyses.id"],
            name=op.f("fk_extracted_skills_analysis_id_resume_analyses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_extracted_skills")),
    )
    op.create_index(
        op.f("ix_extracted_skills_analysis_id"), "extracted_skills", ["analysis_id"], unique=False
    )
    op.create_index(
        op.f("ix_extracted_skills_canonical_name"),
        "extracted_skills",
        ["canonical_name"],
        unique=False,
    )

    op.create_table(
        "education_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("analysis_id", sa.Uuid(), nullable=False),
        sa.Column("degree", sa.String(length=160), nullable=False),
        sa.Column("field_of_study", sa.String(length=160), nullable=True),
        sa.Column("institution", sa.String(length=200), nullable=True),
        sa.Column("start_year", sa.Integer(), nullable=True),
        sa.Column("end_year", sa.Integer(), nullable=True),
        sa.Column("grade_or_gpa", sa.String(length=48), nullable=True),
        sa.Column("relevant_coursework", JSON_VARIANT, nullable=False),
        sa.ForeignKeyConstraint(
            ["analysis_id"],
            ["resume_analyses.id"],
            name=op.f("fk_education_entries_analysis_id_resume_analyses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_education_entries")),
    )
    op.create_index(
        op.f("ix_education_entries_analysis_id"),
        "education_entries",
        ["analysis_id"],
        unique=False,
    )

    op.create_table(
        "project_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("analysis_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("tech_stack", JSON_VARIANT, nullable=False),
        sa.Column("has_quantified_impact", sa.Boolean(), nullable=False),
        sa.Column("has_deployment_or_repo", sa.Boolean(), nullable=False),
        sa.Column("complexity_tier", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["analysis_id"],
            ["resume_analyses.id"],
            name=op.f("fk_project_entries_analysis_id_resume_analyses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project_entries")),
    )
    op.create_index(
        op.f("ix_project_entries_analysis_id"), "project_entries", ["analysis_id"], unique=False
    )

    op.create_table(
        "work_experience_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("analysis_id", sa.Uuid(), nullable=False),
        sa.Column("job_title", sa.String(length=160), nullable=False),
        sa.Column("organization", sa.String(length=200), nullable=True),
        sa.Column("employment_type", sa.String(length=32), nullable=False),
        sa.Column("duration_months", sa.Integer(), nullable=False),
        sa.Column("is_current", sa.Boolean(), nullable=False),
        sa.Column("has_quantified_impact", sa.Boolean(), nullable=False),
        sa.Column("extracted_responsibilities", JSON_VARIANT, nullable=False),
        sa.ForeignKeyConstraint(
            ["analysis_id"],
            ["resume_analyses.id"],
            name=op.f("fk_work_experience_entries_analysis_id_resume_analyses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_work_experience_entries")),
    )
    op.create_index(
        op.f("ix_work_experience_entries_analysis_id"),
        "work_experience_entries",
        ["analysis_id"],
        unique=False,
    )

    op.create_table(
        "certification_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("analysis_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("issuer", sa.String(length=160), nullable=True),
        sa.Column("issue_year", sa.Integer(), nullable=True),
        sa.Column("entry_type", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(
            ["analysis_id"],
            ["resume_analyses.id"],
            name=op.f("fk_certification_entries_analysis_id_resume_analyses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_certification_entries")),
    )
    op.create_index(
        op.f("ix_certification_entries_analysis_id"),
        "certification_entries",
        ["analysis_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_certification_entries_analysis_id"), table_name="certification_entries")
    op.drop_table("certification_entries")
    op.drop_index(
        op.f("ix_work_experience_entries_analysis_id"), table_name="work_experience_entries"
    )
    op.drop_table("work_experience_entries")
    op.drop_index(op.f("ix_project_entries_analysis_id"), table_name="project_entries")
    op.drop_table("project_entries")
    op.drop_index(op.f("ix_education_entries_analysis_id"), table_name="education_entries")
    op.drop_table("education_entries")
    op.drop_index(op.f("ix_extracted_skills_canonical_name"), table_name="extracted_skills")
    op.drop_index(op.f("ix_extracted_skills_analysis_id"), table_name="extracted_skills")
    op.drop_table("extracted_skills")
    op.drop_index(op.f("ix_resume_analyses_user_id"), table_name="resume_analyses")
    op.drop_index(op.f("ix_resume_analyses_created_at"), table_name="resume_analyses")
    op.drop_table("resume_analyses")
    op.drop_index(op.f("ix_refresh_tokens_user_id"), table_name="refresh_tokens")
    op.drop_table("refresh_tokens")
    op.drop_table("candidate_profiles")
    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")
