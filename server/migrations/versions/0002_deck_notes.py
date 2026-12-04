"""Private deck notes."""

from alembic import op
import sqlalchemy as sa

revision = "0002_deck_notes"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("decks", sa.Column("note", sa.Text(), nullable=True))


def downgrade():
    op.drop_column("decks", "note")
