"""Private wishlists."""

from alembic import op
import sqlalchemy as sa

revision = "0003_wishlist"
down_revision = "0002_deck_notes"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "wishlist_entries",
        sa.Column("owner_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("printing_id", sa.UUID(), sa.ForeignKey("card_printings.scryfall_id"), primary_key=True),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.CheckConstraint("quantity BETWEEN 1 AND 1000", name="ck_wishlist_quantity"),
    )
    op.create_index("ix_inventory_lines_space_id", "inventory_lines", ["space_id"])


def downgrade():
    op.drop_index("ix_inventory_lines_space_id", table_name="inventory_lines")
    op.drop_table("wishlist_entries")
