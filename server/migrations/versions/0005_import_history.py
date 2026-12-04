"""Private history of completed collection imports."""

from alembic import op
import sqlalchemy as sa

revision = "0005_import_history"
down_revision = "0004_price_history"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "inventory_imports",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("owner_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("destination", sa.String(120), nullable=False),
        sa.Column("quantity", sa.BigInteger(), nullable=False),
        sa.Column("unmatched", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_inventory_imports_fingerprint", "inventory_imports", ["owner_id", "fingerprint"])
    op.create_index("ix_inventory_imports_recent", "inventory_imports", ["owner_id", "created_at"])


def downgrade():
    op.drop_table("inventory_imports")
