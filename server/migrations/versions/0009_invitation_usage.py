"""Configurable invitation usage with legacy single-use links preserved."""

from alembic import op
import sqlalchemy as sa

revision = "0009_invitation_usage"
down_revision = "0008_import_drafts"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("invitations") as batch:
        batch.add_column(sa.Column("max_uses", sa.Integer(), nullable=False, server_default="1"))
        batch.add_column(sa.Column("use_count", sa.Integer(), nullable=False, server_default="0"))
        batch.create_check_constraint("ck_invitation_uses", "max_uses >= 1 AND use_count BETWEEN 0 AND max_uses")
    invitations = sa.table("invitations", sa.column("used_at"), sa.column("use_count"))
    op.execute(invitations.update().where(invitations.c.used_at.is_not(None)).values(use_count=1))


def downgrade():
    with op.batch_alter_table("invitations") as batch:
        batch.drop_constraint("ck_invitation_uses", type_="check")
        batch.drop_column("use_count")
        batch.drop_column("max_uses")
