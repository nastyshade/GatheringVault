"""Store optional deckbox palettes."""

from alembic import op
import sqlalchemy as sa

revision = "0015_deckbox_colors"
down_revision = "0014_collection_updated_at"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("decks", sa.Column("box_colors", sa.JSON()))


def downgrade():
    op.drop_column("decks", "box_colors")
