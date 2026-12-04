"""Keep the CSV column mapping with the draft."""

from alembic import op
import sqlalchemy as sa

revision = "0012_import_options"
down_revision = "0011_inventory_movements"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("import_drafts", sa.Column("options", sa.JSON()))


def downgrade():
    op.drop_column("import_drafts", "options")
