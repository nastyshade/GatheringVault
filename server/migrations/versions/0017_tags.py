"""Add private tags for collections and decks."""

from alembic import op
import sqlalchemy as sa

revision = '0017_tags'
down_revision = '0016_deck_commander'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'tags',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('owner_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(60), nullable=False),
        sa.Column('name_key', sa.String(180), nullable=False),
        sa.UniqueConstraint('owner_id', 'name_key', name='uq_tag_owner_name'),
    )
    op.create_index('ix_tags_owner_id', 'tags', ['owner_id'])
    for name, resource in [('collection_tags', 'storage_spaces'), ('deck_tags', 'decks')]:
        op.create_table(
            name,
            sa.Column('tag_id', sa.Uuid(), sa.ForeignKey('tags.id', ondelete='CASCADE'), primary_key=True),
            sa.Column('resource_id', sa.Uuid(), sa.ForeignKey(f'{resource}.id', ondelete='CASCADE'), primary_key=True),
        )
        op.create_index(f'ix_{name}_resource_id', name, ['resource_id'])


def downgrade():
    for name in ['deck_tags', 'collection_tags', 'tags']:
        op.drop_table(name)
