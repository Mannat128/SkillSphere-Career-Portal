
"""Add proctoring violation history.

Revision ID: b7c92d4e1f60
Revises: e8b41c6d903f
"""

from alembic import op
import sqlalchemy as sa


revision = "b7c92d4e1f60"
down_revision = "e8b41c6d903f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "proctoring_violations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("proctoring_session_id", sa.Integer(), nullable=False),
        sa.Column("assignment_id", sa.Integer(), nullable=False),
        sa.Column("candidate_id", sa.Integer(), nullable=False),
        sa.Column("violation_type", sa.String(length=100), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("detected_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["proctoring_session_id"],
            ["proctoring_sessions.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["assignment_id"],
            ["assessment_assignments.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"],
            ["candidates.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    # Keep index names aligned with SQLAlchemy model metadata.
    op.create_index(
        "ix_proctoring_violations_id",
        "proctoring_violations",
        ["id"],
        unique=False,
    )

    op.create_index(
        "ix_proctoring_violations_proctoring_session_id",
        "proctoring_violations",
        ["proctoring_session_id"],
        unique=False,
    )

    op.create_index(
        "ix_proctoring_violations_assignment_id",
        "proctoring_violations",
        ["assignment_id"],
        unique=False,
    )

    op.create_index(
        "ix_proctoring_violations_candidate_id",
        "proctoring_violations",
        ["candidate_id"],
        unique=False,
    )

    op.create_index(
        "ix_proctoring_violations_violation_type",
        "proctoring_violations",
        ["violation_type"],
        unique=False,
    )

    op.create_index(
        "ix_proctoring_violations_detected_at",
        "proctoring_violations",
        ["detected_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("proctoring_violations")
