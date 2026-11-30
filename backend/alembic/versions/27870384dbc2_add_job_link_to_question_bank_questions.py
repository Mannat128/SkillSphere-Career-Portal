
"""add job link to question bank questions

Revision ID: 27870384dbc2
Revises: c6f0e1a2d934
Create Date: 2026-11-30 10:54:02.322067

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "27870384dbc2"
down_revision: Union[str, Sequence[str], None] = "c6f0e1a2d934"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add optional job association to question bank questions."""

    op.add_column(
        "question_bank_questions",
        sa.Column("job_id", sa.Integer(), nullable=True),
    )

    op.create_index(
        "ix_question_bank_questions_job_id",
        "question_bank_questions",
        ["job_id"],
        unique=False,
    )

    op.create_foreign_key(
        "fk_question_bank_questions_job_id_jobs",
        "question_bank_questions",
        "jobs",
        ["job_id"],
        ["id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    """Remove optional job association from question bank questions."""

    op.drop_constraint(
        "fk_question_bank_questions_job_id_jobs",
        "question_bank_questions",
        type_="foreignkey",
    )

    op.drop_index(
        "ix_question_bank_questions_job_id",
        table_name="question_bank_questions",
    )

    op.drop_column(
        "question_bank_questions",
        "job_id",
    )
