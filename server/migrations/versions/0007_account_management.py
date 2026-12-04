"""Account status, last login and administrative actions."""

from alembic import op
import sqlalchemy as sa

revision = "0007_accounts"
down_revision = "0006_card_rules"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("disabled", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("users", sa.Column("last_login_at", sa.DateTime()))
    op.create_table(
        "account_actions",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("actor_id", sa.UUID(), nullable=False),
        sa.Column("target_id", sa.UUID(), nullable=False),
        sa.Column("target_name", sa.String(80), nullable=False),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_account_actions_created_at", "account_actions", ["created_at"])


def downgrade():
    op.drop_table("account_actions")
    op.drop_column("users", "last_login_at")
    op.drop_column("users", "disabled")
