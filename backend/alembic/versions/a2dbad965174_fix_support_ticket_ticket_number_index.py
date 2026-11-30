
"""fix support ticket ticket number index

Revision ID: a2dbad965174
Revises: 27870384dbc2
Create Date: 2026-11-30 11:01:08.875033
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a2dbad965174"
down_revision: Union[str, Sequence[str], None] = "27870384dbc2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Replace duplicate ticket number indexes with one unique index."""

    # Remove the automatically named unique constraint/index.
    op.drop_constraint(
        "ticket_number",
        "support_tickets",
        type_="unique",
    )

    # Remove the old non-unique index.
    op.drop_index(
        "ix_support_tickets_ticket_number",
        table_name="support_tickets",
    )

    # Create the single unique index expected by the ORM.
    op.create_index(
        "ix_support_tickets_ticket_number",
        "support_tickets",
        ["ticket_number"],
        unique=True,
    )


def downgrade() -> None:
    """Restore the previous index structure."""

    op.drop_index(
        "ix_support_tickets_ticket_number",
        table_name="support_tickets",
    )

    op.create_unique_constraint(
        "ticket_number",
        "support_tickets",
        ["ticket_number"],
    )

    op.create_index(
        "ix_support_tickets_ticket_number",
        "support_tickets",
        ["ticket_number"],
        unique=False,
    )
