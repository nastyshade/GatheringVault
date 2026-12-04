"""Track changes to collection metadata."""

from alembic import op
import sqlalchemy as sa

revision = "0014_collection_updated_at"
down_revision = "0013_mtgo_printing_ids"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("storage_spaces", sa.Column("updated_at", sa.DateTime()))


def downgrade():
    op.drop_column("storage_spaces", "updated_at")
