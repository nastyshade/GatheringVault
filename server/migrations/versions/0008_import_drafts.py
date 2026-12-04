"""Private, resumable import drafts."""

from alembic import op
import sqlalchemy as sa

revision = "0008_import_drafts"
down_revision = "0007_accounts"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "import_drafts",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("owner_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("contents", sa.LargeBinary()),
        sa.Column("result", sa.JSON()),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("owner_id", "kind", name="uq_import_draft_owner_kind"),
    )


def downgrade():
    op.drop_table("import_drafts")
