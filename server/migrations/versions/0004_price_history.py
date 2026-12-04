"""Daily catalog prices and private inventory values."""

from alembic import op
import sqlalchemy as sa

revision = "0004_price_history"
down_revision = "0003_wishlist"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "market_price_history",
        sa.Column("printing_id", sa.UUID(), sa.ForeignKey("card_printings.scryfall_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("normal", sa.Numeric(12, 2)),
        sa.Column("foil", sa.Numeric(12, 2)),
    )
    op.create_table(
        "valuation_history",
        sa.Column("owner_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("scope_id", sa.UUID(), primary_key=True),
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("normal", sa.Numeric(20, 2), nullable=False),
        sa.Column("foil", sa.Numeric(20, 2), nullable=False),
        sa.Column("manual", sa.Numeric(20, 2), nullable=False),
        sa.Column("total", sa.Numeric(20, 2), nullable=False),
        sa.Column("unpriced", sa.BigInteger(), nullable=False),
    )


def downgrade():
    op.drop_table("valuation_history")
    op.drop_table("market_price_history")
