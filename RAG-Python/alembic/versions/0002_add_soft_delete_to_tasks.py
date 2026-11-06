"""Add soft delete columns to tasks.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tasks",
        sa.Column("is_deleted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "tasks",
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_tasks_is_deleted", "tasks", ["is_deleted"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_tasks_is_deleted", table_name="tasks")
    op.drop_column("tasks", "deleted_at")
    op.drop_column("tasks", "is_deleted")
