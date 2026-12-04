"""Store a custom color on each tag."""

from alembic import op
import sqlalchemy as sa

revision = '0018_tag_color'
down_revision = '0017_tags'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('tags', sa.Column('color', sa.String(7)))


def downgrade():
    op.drop_column('tags', 'color')
