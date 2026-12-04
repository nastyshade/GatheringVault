"""Optional limits on collections, decks and physical cards."""

from alembic import op
import sqlalchemy as sa

revision = "0010_account_quotas"
down_revision = "0009_invitation_usage"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("max_collections", sa.Integer()))
    op.add_column("users", sa.Column("max_decks", sa.Integer()))
    op.add_column("users", sa.Column("max_cards", sa.BigInteger()))


def downgrade():
    op.drop_column("users", "max_cards")
    op.drop_column("users", "max_decks")
    op.drop_column("users", "max_collections")
