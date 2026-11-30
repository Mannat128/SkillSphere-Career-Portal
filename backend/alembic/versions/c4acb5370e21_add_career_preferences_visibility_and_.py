
"""Add career preferences, visibility and notification preferences.

Revision ID: c4acb5370e21
Revises: a71c1323a765
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c4acb5370e21"
down_revision: Union[str, Sequence[str], None] = "a71c1323a765"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "notification_preferences",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("email_job_alerts", sa.Boolean(), nullable=False),
        sa.Column("email_application_updates", sa.Boolean(), nullable=False),
        sa.Column("email_interview_invites", sa.Boolean(), nullable=False),
        sa.Column("in_app_notifications", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_notification_preferences_id",
        "notification_preferences",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_notification_preferences_user_id",
        "notification_preferences",
        ["user_id"],
        unique=True,
    )

    # Candidate career preferences and visibility
    op.add_column(
        "candidates",
        sa.Column(
            "visibility",
            sa.String(50),
            nullable=False,
            server_default=sa.text("'PUBLIC_TO_RECRUITERS'"),
        ),
    )
    op.alter_column(
        "candidates",
        "visibility",
        existing_type=sa.String(50),
        existing_nullable=False,
        server_default=None,
    )

    op.add_column(
        "candidates",
        sa.Column(
            "is_open_to_work",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("1"),
        ),
    )
    op.alter_column(
        "candidates",
        "is_open_to_work",
        existing_type=sa.Boolean(),
        existing_nullable=False,
        server_default=None,
    )

    op.add_column(
        "candidates",
        sa.Column("preferred_job_titles", sa.JSON(), nullable=True),
    )
    op.add_column(
        "candidates",
        sa.Column("preferred_locations", sa.JSON(), nullable=True),
    )
    op.add_column(
        "candidates",
        sa.Column("work_modes", sa.JSON(), nullable=True),
    )
    op.add_column(
        "candidates",
        sa.Column("employment_types", sa.JSON(), nullable=True),
    )

    op.add_column(
        "candidates",
        sa.Column(
            "expected_salary_min",
            sa.Numeric(precision=12, scale=2),
            nullable=True,
        ),
    )
    op.add_column(
        "candidates",
        sa.Column(
            "expected_salary_max",
            sa.Numeric(precision=12, scale=2),
            nullable=True,
        ),
    )

    op.add_column(
        "candidates",
        sa.Column(
            "salary_currency",
            sa.String(10),
            nullable=False,
            server_default=sa.text("'USD'"),
        ),
    )
    op.alter_column(
        "candidates",
        "salary_currency",
        existing_type=sa.String(10),
        existing_nullable=False,
        server_default=None,
    )

    op.add_column(
        "candidates",
        sa.Column(
            "notice_period_days",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.alter_column(
        "candidates",
        "notice_period_days",
        existing_type=sa.Integer(),
        existing_nullable=False,
        server_default=None,
    )

    op.add_column(
        "candidates",
        sa.Column(
            "availability_status",
            sa.String(50),
            nullable=False,
            server_default=sa.text("'Immediately'"),
        ),
    )
    op.alter_column(
        "candidates",
        "availability_status",
        existing_type=sa.String(50),
        existing_nullable=False,
        server_default=None,
    )

    # Resume version tracking
    op.add_column(
        "resumes",
        sa.Column(
            "version_number",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
    )
    op.alter_column(
        "resumes",
        "version_number",
        existing_type=sa.Integer(),
        existing_nullable=False,
        server_default=None,
    )


def downgrade() -> None:
    op.drop_column("resumes", "version_number")

    op.drop_column("candidates", "availability_status")
    op.drop_column("candidates", "notice_period_days")
    op.drop_column("candidates", "salary_currency")
    op.drop_column("candidates", "expected_salary_max")
    op.drop_column("candidates", "expected_salary_min")
    op.drop_column("candidates", "employment_types")
    op.drop_column("candidates", "work_modes")
    op.drop_column("candidates", "preferred_locations")
    op.drop_column("candidates", "preferred_job_titles")
    op.drop_column("candidates", "is_open_to_work")
    op.drop_column("candidates", "visibility")

    op.drop_index(
        "ix_notification_preferences_user_id",
        table_name="notification_preferences",
    )
    op.drop_index(
        "ix_notification_preferences_id",
        table_name="notification_preferences",
    )
    op.drop_table("notification_preferences")
