"""add clarification fields to requirement gaps

Revision ID: 8502f6edb9e1
Revises: 5f7f2da42240
Create Date: 2026-12-10 22:59:55.842883

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "8502f6edb9e1"
down_revision: Union[str, Sequence[str], None] = "5f7f2da42240"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "requirement_gaps",
        sa.Column(
            "impact",
            sa.Text(),
            nullable=False,
            server_default="",
        ),
    )
    op.add_column(
        "requirement_gaps",
        sa.Column(
            "question",
            sa.Text(),
            nullable=False,
            server_default="",
        ),
    )
    op.add_column(
        "requirement_gaps",
        sa.Column(
            "suggested_answers",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
    )

    op.alter_column("requirement_gaps", "impact", server_default=None)
    op.alter_column("requirement_gaps", "question", server_default=None)
    op.alter_column(
        "requirement_gaps",
        "suggested_answers",
        server_default=None,
    )


def downgrade() -> None:
    op.drop_column("requirement_gaps", "suggested_answers")
    op.drop_column("requirement_gaps", "question")
    op.drop_column("requirement_gaps", "impact")
