"""Store catalogue rarity for collection statistics."""

import sqlalchemy as sa
from alembic import op

revision = '0019_printing_rarity'
down_revision = '0018_tag_color'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('card_printings', sa.Column('rarity', sa.String(16)))


def downgrade():
    op.drop_column('card_printings', 'rarity')
