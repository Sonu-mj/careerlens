"""Add learning_recommendations table.

Revision ID: 0003_learning_recommendations
Revises: 0002_jobs_and_matches
Create Date: 2026-12-18 14:35:00+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003_learning_recommendations"
down_revision: Union[str, Sequence[str], None] = "0002_jobs_and_matches"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_VARIANT = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "learning_recommendations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("match_result_id", sa.Uuid(), nullable=False),
        sa.Column("skill_gap_id", sa.Uuid(), nullable=True),
        sa.Column("phase_label", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("action_steps", sa.Text(), nullable=False),
        sa.Column("project_idea", sa.String(length=255), nullable=True),
        sa.Column("estimated_hours", sa.Integer(), nullable=True),
        sa.Column("source_type", sa.String(length=24), nullable=False),
        sa.Column("is_completed", sa.Boolean(), nullable=False),
        sa.Column("details", JSON_VARIANT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["match_result_id"],
            ["job_match_results.id"],
            name=op.f("fk_learning_recommendations_match_result_id_job_match_results"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["skill_gap_id"],
            ["skill_gaps.id"],
            name=op.f("fk_learning_recommendations_skill_gap_id_skill_gaps"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_learning_recommendations")),
    )
    op.create_index(
        op.f("ix_learning_recommendations_match_result_id"),
        "learning_recommendations",
        ["match_result_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_learning_recommendations_match_result_id"),
        table_name="learning_recommendations",
    )
    op.drop_table("learning_recommendations")
