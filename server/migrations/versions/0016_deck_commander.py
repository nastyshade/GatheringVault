"""Allow a card to be designated as the commander of its deck."""

from alembic import op
import sqlalchemy as sa

revision = "0016_deck_commander"
down_revision = "0015_deckbox_colors"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("deck_cards", sa.Column("is_commander", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    op.drop_column("deck_cards", "is_commander")
