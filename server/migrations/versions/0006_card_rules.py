"""Store rule text and mana production from the Scryfall catalog."""

from alembic import op
import sqlalchemy as sa

revision = "0006_card_rules"
down_revision = "0005_import_history"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("card_printings", sa.Column("oracle_text", sa.Text()))
    op.add_column("card_printings", sa.Column("produced_mana", sa.JSON()))


def downgrade():
    op.drop_column("card_printings", "produced_mana")
    op.drop_column("card_printings", "oracle_text")
