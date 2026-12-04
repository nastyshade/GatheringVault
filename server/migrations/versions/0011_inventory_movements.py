"""Dates of inventory moves shown in the dashboard."""

from alembic import op
import sqlalchemy as sa

revision = "0011_inventory_movements"
down_revision = "0010_account_quotas"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("inventory_lines", sa.Column("moved_at", sa.DateTime()))


def downgrade():
    op.drop_column("inventory_lines", "moved_at")
