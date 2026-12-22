"""Add job_role_templates, user_job_descriptions, job_match_results, and skill_gaps tables.

Revision ID: 0002_jobs_and_matches
Revises: 0001_initial_foundation
Create Date: 2026-12-11 09:20:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_jobs_and_matches"
down_revision: Union[str, Sequence[str], None] = "0001_initial_foundation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_VARIANT = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "job_role_templates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("seniority_level", sa.String(length=32), nullable=False),
        sa.Column("is_sample_template", sa.Boolean(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("required_skills", JSON_VARIANT, nullable=False),
        sa.Column("preferred_skills", JSON_VARIANT, nullable=False),
        sa.Column("project_keywords", JSON_VARIANT, nullable=False),
        sa.Column("min_experience_months", sa.Integer(), nullable=True),
        sa.Column("required_education_level", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_job_role_templates")),
        sa.UniqueConstraint("slug", name=op.f("uq_job_role_templates_slug")),
    )
    op.create_index(
        op.f("ix_job_role_templates_category"), "job_role_templates", ["category"], unique=False
    )

    op.create_table(
        "user_job_descriptions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("company_label", sa.String(length=160), nullable=True),
        sa.Column("raw_jd_text", sa.Text(), nullable=False),
        sa.Column("required_skills", JSON_VARIANT, nullable=False),
        sa.Column("preferred_skills", JSON_VARIANT, nullable=False),
        sa.Column("project_keywords", JSON_VARIANT, nullable=False),
        sa.Column("min_experience_months", sa.Integer(), nullable=True),
        sa.Column("required_education_level", sa.String(length=64), nullable=True),
        sa.Column("parse_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_job_descriptions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_job_descriptions")),
    )
    op.create_index(
        op.f("ix_user_job_descriptions_user_id"), "user_job_descriptions", ["user_id"], unique=False
    )

    op.create_table(
        "job_match_results",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("analysis_id", sa.Uuid(), nullable=False),
        sa.Column("job_template_id", sa.Uuid(), nullable=True),
        sa.Column("user_jd_id", sa.Uuid(), nullable=True),
        sa.Column("target_title", sa.String(length=160), nullable=False),
        sa.Column("matching_version", sa.String(length=20), nullable=False),
        sa.Column("match_score", sa.Float(), nullable=False),
        sa.Column("applied_weights", JSON_VARIANT, nullable=False),
        sa.Column("component_scores", JSON_VARIANT, nullable=False),
        sa.Column("matched_required_skills", JSON_VARIANT, nullable=False),
        sa.Column("matched_preferred_skills", JSON_VARIANT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(job_template_id IS NOT NULL AND user_jd_id IS NULL) OR "
            "(job_template_id IS NULL AND user_jd_id IS NOT NULL)",
            name=op.f("ck_job_match_results_exactly_one_job_target"),
        ),
        sa.ForeignKeyConstraint(
            ["analysis_id"],
            ["resume_analyses.id"],
            name=op.f("fk_job_match_results_analysis_id_resume_analyses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["job_template_id"],
            ["job_role_templates.id"],
            name=op.f("fk_job_match_results_job_template_id_job_role_templates"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_job_match_results_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_jd_id"],
            ["user_job_descriptions.id"],
            name=op.f("fk_job_match_results_user_jd_id_user_job_descriptions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_job_match_results")),
    )
    op.create_index(
        op.f("ix_job_match_results_analysis_id"), "job_match_results", ["analysis_id"], unique=False
    )
    op.create_index(
        op.f("ix_job_match_results_user_id"), "job_match_results", ["user_id"], unique=False
    )

    op.create_table(
        "skill_gaps",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("match_result_id", sa.Uuid(), nullable=False),
        sa.Column("skill_name", sa.String(length=100), nullable=False),
        sa.Column("canonical_name", sa.String(length=100), nullable=False),
        sa.Column("requirement_type", sa.String(length=16), nullable=False),
        sa.Column("priority_level", sa.String(length=16), nullable=False),
        sa.Column("potential_score_gain", sa.Float(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["match_result_id"],
            ["job_match_results.id"],
            name=op.f("fk_skill_gaps_match_result_id_job_match_results"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_skill_gaps")),
    )
    op.create_index(
        op.f("ix_skill_gaps_match_result_id"), "skill_gaps", ["match_result_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_skill_gaps_match_result_id"), table_name="skill_gaps")
    op.drop_table("skill_gaps")
    op.drop_index(op.f("ix_job_match_results_user_id"), table_name="job_match_results")
    op.drop_index(op.f("ix_job_match_results_analysis_id"), table_name="job_match_results")
    op.drop_table("job_match_results")
    op.drop_index(op.f("ix_user_job_descriptions_user_id"), table_name="user_job_descriptions")
    op.drop_table("user_job_descriptions")
    op.drop_index(op.f("ix_job_role_templates_category"), table_name="job_role_templates")
    op.drop_table("job_role_templates")
