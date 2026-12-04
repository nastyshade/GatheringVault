"""Digital catalogue IDs for legacy DEK exports missing card names."""

from alembic import op
import sqlalchemy as sa

revision = "0013_mtgo_printing_ids"
down_revision = "0012_import_options"
branch_labels = None
depends_on = None


def upgrade():
    for column in ("mtgo_id", "mtgo_foil_id"):
        op.add_column("card_printings", sa.Column(column, sa.Integer()))
        op.create_index(f"ix_card_printings_{column}", "card_printings", [column])


def downgrade():
    for column in ("mtgo_foil_id", "mtgo_id"):
        op.drop_index(f"ix_card_printings_{column}", table_name="card_printings")
        op.drop_column("card_printings", column)
