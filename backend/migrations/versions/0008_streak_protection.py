"""missed days, closing grace period and streak freezes

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-30 12:00:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("grace_hours", sa.Integer(), server_default="12", nullable=False)
        )
    with op.batch_alter_table("habit_schedules", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("freeze_every", sa.Integer(), server_default="0", nullable=False)
        )
        batch_op.add_column(
            sa.Column("freeze_max", sa.Integer(), server_default="0", nullable=False)
        )
    with op.batch_alter_table("logs", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("missed", sa.Boolean(), server_default=sa.false(), nullable=False)
        )


def downgrade() -> None:
    with op.batch_alter_table("logs", schema=None) as batch_op:
        batch_op.drop_column("missed")
    with op.batch_alter_table("habit_schedules", schema=None) as batch_op:
        batch_op.drop_column("freeze_max")
        batch_op.drop_column("freeze_every")
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_column("grace_hours")
