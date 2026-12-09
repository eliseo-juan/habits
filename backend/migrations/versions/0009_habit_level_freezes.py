"""streak freezes become a setting of the habit

They were stored on each schedule version, so enabling them only protected the days from that
version on. As a habit setting they cover its whole history. Each habit keeps the setting of its
latest schedule version.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-09 12:00:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("habits", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("freeze_every", sa.Integer(), server_default="0", nullable=False)
        )
        batch_op.add_column(
            sa.Column("freeze_max", sa.Integer(), server_default="0", nullable=False)
        )
    for column in ("freeze_every", "freeze_max"):
        op.execute(
            f"UPDATE habits SET {column} = COALESCE((SELECT s.{column} FROM habit_schedules s "
            "WHERE s.habit_id = habits.id ORDER BY s.effective_from DESC LIMIT 1), 0)"
        )
    with op.batch_alter_table("habit_schedules", schema=None) as batch_op:
        batch_op.drop_column("freeze_max")
        batch_op.drop_column("freeze_every")


def downgrade() -> None:
    with op.batch_alter_table("habit_schedules", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("freeze_every", sa.Integer(), server_default="0", nullable=False)
        )
        batch_op.add_column(
            sa.Column("freeze_max", sa.Integer(), server_default="0", nullable=False)
        )
    for column in ("freeze_every", "freeze_max"):
        op.execute(
            f"UPDATE habit_schedules SET {column} = "
            f"(SELECT h.{column} FROM habits h WHERE h.id = habit_schedules.habit_id)"
        )
    # Plain DROP COLUMN (SQLite 3.35+, PostgreSQL): a batch rebuild of `habits` would drop a table
    # that logs, schedules and reminders reference, which fails with foreign keys on.
    op.execute("ALTER TABLE habits DROP COLUMN freeze_max")
    op.execute("ALTER TABLE habits DROP COLUMN freeze_every")
