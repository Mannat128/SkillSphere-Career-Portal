"""add_recruiter_assessment_tables

Revision ID: a71c1323a765
Revises: 40e7375a51d4
Create Date: 2026-11-11 15:56:14.212425
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a71c1323a765"
down_revision: Union[str, Sequence[str], None] = "40e7375a51d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "question_bank_questions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("recruiter_id", sa.Integer(), nullable=True),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.Column("is_shared", sa.Boolean(), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=False),
        sa.Column("difficulty", sa.String(length=50), nullable=False),
        sa.Column("option_a", sa.String(length=500), nullable=False),
        sa.Column("option_b", sa.String(length=500), nullable=False),
        sa.Column("option_c", sa.String(length=500), nullable=False),
        sa.Column("option_d", sa.String(length=500), nullable=False),
        sa.Column("correct_answer", sa.String(length=10), nullable=False),
        sa.Column("marks", sa.Float(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["recruiter_id"], ["recruiters.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_question_bank_questions_category"),
        "question_bank_questions",
        ["category"],
        unique=False,
    )
    op.create_index(
        op.f("ix_question_bank_questions_difficulty"),
        "question_bank_questions",
        ["difficulty"],
        unique=False,
    )
    op.create_index(
        op.f("ix_question_bank_questions_id"),
        "question_bank_questions",
        ["id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_question_bank_questions_is_shared"),
        "question_bank_questions",
        ["is_shared"],
        unique=False,
    )
    op.create_index(
        op.f("ix_question_bank_questions_recruiter_id"),
        "question_bank_questions",
        ["recruiter_id"],
        unique=False,
    )

    op.create_table(
        "job_assessments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("total_questions", sa.Integer(), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("total_marks", sa.Float(), nullable=False),
        sa.Column("passing_marks", sa.Float(), nullable=False),
        sa.Column("qualification_rule", sa.String(length=10), nullable=False),
        sa.Column("negative_marking", sa.Boolean(), nullable=False),
        sa.Column("negative_marks", sa.Float(), nullable=False),
        sa.Column("categories", sa.JSON(), nullable=True),
        sa.Column("difficulty_distribution", sa.JSON(), nullable=True),
        sa.Column("selection_mode", sa.String(length=50), nullable=False),
        sa.Column("selected_question_ids", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_job_assessments_id"), "job_assessments", ["id"], unique=False
    )
    op.create_index(
        op.f("ix_job_assessments_job_id"), "job_assessments", ["job_id"], unique=True
    )

    op.create_table(
        "assessment_assignments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("application_id", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("candidate_id", sa.Integer(), nullable=False),
        sa.Column("job_assessment_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("config_snapshot", sa.JSON(), nullable=False),
        sa.Column("assigned_questions", sa.JSON(), nullable=False),
        sa.Column("private_answer_key", sa.JSON(), nullable=False),
        sa.Column("assigned_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["candidate_id"], ["candidates.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_assessment_id"], ["job_assessments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_assessment_assignments_application_id"),
        "assessment_assignments",
        ["application_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_assessment_assignments_candidate_id"),
        "assessment_assignments",
        ["candidate_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_assessment_assignments_id"),
        "assessment_assignments",
        ["id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_assessment_assignments_job_assessment_id"),
        "assessment_assignments",
        ["job_assessment_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_assessment_assignments_job_id"),
        "assessment_assignments",
        ["job_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_assessment_assignments_status"),
        "assessment_assignments",
        ["status"],
        unique=False,
    )

    op.create_table(
        "candidate_assessment_attempts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("assignment_id", sa.Integer(), nullable=False),
        sa.Column("candidate_id", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(), nullable=True),
        sa.Column("time_taken_seconds", sa.Integer(), nullable=True),
        sa.Column("is_submitted", sa.Boolean(), nullable=False),
        sa.Column("saved_answers", sa.JSON(), nullable=False),
        sa.Column("marked_for_review", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["assignment_id"], ["assessment_assignments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["candidate_id"], ["candidates.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_candidate_assessment_attempts_assignment_id"),
        "candidate_assessment_attempts",
        ["assignment_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_candidate_assessment_attempts_candidate_id"),
        "candidate_assessment_attempts",
        ["candidate_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_candidate_assessment_attempts_id"),
        "candidate_assessment_attempts",
        ["id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_candidate_assessment_attempts_is_submitted"),
        "candidate_assessment_attempts",
        ["is_submitted"],
        unique=False,
    )

    op.create_table(
        "candidate_assessment_results",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("attempt_id", sa.Integer(), nullable=False),
        sa.Column("assignment_id", sa.Integer(), nullable=False),
        sa.Column("candidate_id", sa.Integer(), nullable=False),
        sa.Column("job_id", sa.Integer(), nullable=False),
        sa.Column("obtained_marks", sa.Float(), nullable=False),
        sa.Column("total_marks", sa.Float(), nullable=False),
        sa.Column("percentage", sa.Float(), nullable=False),
        sa.Column("correct_count", sa.Integer(), nullable=False),
        sa.Column("incorrect_count", sa.Integer(), nullable=False),
        sa.Column("unanswered_count", sa.Integer(), nullable=False),
        sa.Column("passing_marks", sa.Float(), nullable=False),
        sa.Column("qualification_rule", sa.String(length=10), nullable=False),
        sa.Column("is_qualified", sa.Boolean(), nullable=False),
        sa.Column("qualification_message", sa.String(length=255), nullable=False),
        sa.Column("question_breakdown", sa.JSON(), nullable=True),
        sa.Column("evaluated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["assignment_id"], ["assessment_assignments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["attempt_id"], ["candidate_assessment_attempts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["candidate_id"], ["candidates.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_candidate_assessment_results_assignment_id"),
        "candidate_assessment_results",
        ["assignment_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_candidate_assessment_results_attempt_id"),
        "candidate_assessment_results",
        ["attempt_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_candidate_assessment_results_candidate_id"),
        "candidate_assessment_results",
        ["candidate_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_candidate_assessment_results_id"),
        "candidate_assessment_results",
        ["id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_candidate_assessment_results_is_qualified"),
        "candidate_assessment_results",
        ["is_qualified"],
        unique=False,
    )
    op.create_index(
        op.f("ix_candidate_assessment_results_job_id"),
        "candidate_assessment_results",
        ["job_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        op.f("ix_candidate_assessment_results_job_id"),
        table_name="candidate_assessment_results",
    )
    op.drop_index(
        op.f("ix_candidate_assessment_results_is_qualified"),
        table_name="candidate_assessment_results",
    )
    op.drop_index(
        op.f("ix_candidate_assessment_results_id"),
        table_name="candidate_assessment_results",
    )
    op.drop_index(
        op.f("ix_candidate_assessment_results_candidate_id"),
        table_name="candidate_assessment_results",
    )
    op.drop_index(
        op.f("ix_candidate_assessment_results_attempt_id"),
        table_name="candidate_assessment_results",
    )
    op.drop_index(
        op.f("ix_candidate_assessment_results_assignment_id"),
        table_name="candidate_assessment_results",
    )
    op.drop_table("candidate_assessment_results")

    op.drop_index(
        op.f("ix_candidate_assessment_attempts_is_submitted"),
        table_name="candidate_assessment_attempts",
    )
    op.drop_index(
        op.f("ix_candidate_assessment_attempts_id"),
        table_name="candidate_assessment_attempts",
    )
    op.drop_index(
        op.f("ix_candidate_assessment_attempts_candidate_id"),
        table_name="candidate_assessment_attempts",
    )
    op.drop_index(
        op.f("ix_candidate_assessment_attempts_assignment_id"),
        table_name="candidate_assessment_attempts",
    )
    op.drop_table("candidate_assessment_attempts")

    op.drop_index(
        op.f("ix_assessment_assignments_status"),
        table_name="assessment_assignments",
    )
    op.drop_index(
        op.f("ix_assessment_assignments_job_id"),
        table_name="assessment_assignments",
    )
    op.drop_index(
        op.f("ix_assessment_assignments_job_assessment_id"),
        table_name="assessment_assignments",
    )
    op.drop_index(
        op.f("ix_assessment_assignments_id"),
        table_name="assessment_assignments",
    )
    op.drop_index(
        op.f("ix_assessment_assignments_candidate_id"),
        table_name="assessment_assignments",
    )
    op.drop_index(
        op.f("ix_assessment_assignments_application_id"),
        table_name="assessment_assignments",
    )
    op.drop_table("assessment_assignments")

    op.drop_index(op.f("ix_job_assessments_job_id"), table_name="job_assessments")
    op.drop_index(op.f("ix_job_assessments_id"), table_name="job_assessments")
    op.drop_table("job_assessments")

    op.drop_index(
        op.f("ix_question_bank_questions_recruiter_id"),
        table_name="question_bank_questions",
    )
    op.drop_index(
        op.f("ix_question_bank_questions_is_shared"),
        table_name="question_bank_questions",
    )
    op.drop_index(
        op.f("ix_question_bank_questions_id"),
        table_name="question_bank_questions",
    )
    op.drop_index(
        op.f("ix_question_bank_questions_difficulty"),
        table_name="question_bank_questions",
    )
    op.drop_index(
        op.f("ix_question_bank_questions_category"),
        table_name="question_bank_questions",
    )
    op.drop_table("question_bank_questions")
