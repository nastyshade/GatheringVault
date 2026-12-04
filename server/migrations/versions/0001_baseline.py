"""Initial versioned schema and adoption of pre-Alembic PostgreSQL databases."""
from os import getenv

from alembic import op
import sqlalchemy as sa

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None

# Frozen compatibility changes previously applied at API startup.
LEGACY_COLUMNS = {
    "users": {"is_admin": "BOOLEAN NOT NULL DEFAULT FALSE", "session_version": "INTEGER NOT NULL DEFAULT 0"},
    "user_preferences": {
        "avatar_data": "TEXT", "text_size": "VARCHAR(12) NOT NULL DEFAULT 'normal'",
        "default_view": "VARCHAR(12) NOT NULL DEFAULT 'list'", "binder_columns": "INTEGER NOT NULL DEFAULT 5",
        "valuation_method": "VARCHAR(24) NOT NULL DEFAULT 'manual_priority'",
        "card_language": "VARCHAR(12) NOT NULL DEFAULT 'original'",
    },
    "decks": {"cover_image": "TEXT", "owner_id": "UUID REFERENCES users(id)"},
    "storage_spaces": {"cover_image": "TEXT", "owner_id": "UUID REFERENCES users(id)"},
    "deck_cards": {
        "foil_quantity": "INTEGER NOT NULL DEFAULT 0", "physical_lang": "VARCHAR(8)",
        "finish": "VARCHAR(8) NOT NULL DEFAULT 'normal'", "condition": "VARCHAR(24) NOT NULL DEFAULT 'near_mint'",
        "misprint": "BOOLEAN NOT NULL DEFAULT FALSE", "altered": "BOOLEAN NOT NULL DEFAULT FALSE",
        "inventory_missing": "BOOLEAN NOT NULL DEFAULT FALSE",
    },
    "card_printings": {
        "type_line": "TEXT", "cmc": "NUMERIC", "creature_types": "JSON", "colors": "JSON",
        "set_name": "VARCHAR(160)", "set_type": "VARCHAR(40)", "released_at": "TIMESTAMP",
    },
    "card_sets": {"name_fr": "VARCHAR(160)"},
    "inventory_lines": {
        "condition": "VARCHAR(24) NOT NULL DEFAULT 'near_mint'", "misprint": "BOOLEAN NOT NULL DEFAULT FALSE",
        "altered": "BOOLEAN NOT NULL DEFAULT FALSE", "purchase_currency": "VARCHAR(8)",
        "source": "VARCHAR(32)", "source_id": "VARCHAR(64)", "source_added_at": "TIMESTAMP", "source_data": "JSON",
    },
}


def adopt_legacy_schema(connection):
    for table, columns in LEGACY_COLUMNS.items():
        for column, definition in columns.items():
            connection.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {definition}")

    users = connection.execute(sa.text("SELECT id, username, is_admin FROM users")).mappings().all()
    admin = next((user for user in users if user["username"] == getenv("ADMIN_USERNAME", "admin")), None)
    if not admin and len(users) == 1:
        admin = users[0]
    owned_tables = (("storage_spaces", "uq_space_owner_name"), ("decks", "uq_deck_owner_name"))
    has_unowned = any(connection.scalar(sa.text(
        f"SELECT EXISTS (SELECT 1 FROM {table} WHERE owner_id IS NULL)"
    )) for table, _ in owned_tables)
    if (has_unowned or (users and not any(user["is_admin"] for user in users))) and not admin:
        raise RuntimeError("ADMIN_USERNAME doit identifier le propriétaire des données existantes.")
    if admin and (has_unowned or not any(user["is_admin"] for user in users)):
        connection.execute(sa.text("UPDATE users SET is_admin = TRUE WHERE id = :id"), {"id": admin["id"]})
    for table, constraint in owned_tables:
        if has_unowned:
            connection.execute(sa.text(f"UPDATE {table} SET owner_id = :id WHERE owner_id IS NULL"), {"id": admin["id"]})
        connection.exec_driver_sql(f"ALTER TABLE {table} ALTER COLUMN owner_id SET NOT NULL")
        connection.exec_driver_sql(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {table}_name_key")
        connection.exec_driver_sql(f"CREATE UNIQUE INDEX IF NOT EXISTS {constraint} ON {table}(owner_id, name)")

    inspector = sa.inspect(connection)
    exact = ["printing_id", "space_id", "lang", "finish", "condition", "misprint", "altered"]
    actual = next((item["column_names"] for item in inspector.get_unique_constraints("inventory_lines")
                   if item["name"] == "uq_inventory_exact"), None)
    if actual != exact:
        connection.exec_driver_sql("ALTER TABLE inventory_lines DROP CONSTRAINT IF EXISTS uq_inventory_exact")
        op.create_unique_constraint("uq_inventory_exact", "inventory_lines", exact)

    for table, names in (("card_printings", {"cmc", "price_eur", "price_eur_foil"}), ("inventory_lines", {"manual_price"})):
        for column in inspector.get_columns(table):
            name, current = column["name"], column["type"]
            if name not in names:
                continue
            if name == "cmc" and current.precision is not None:
                op.alter_column(table, name, type_=sa.Numeric())
            elif name != "cmc" and (current.precision, current.scale) != (12, 2):
                op.alter_column(table, name, type_=sa.Numeric(12, 2))


def upgrade():
    connection = op.get_bind()
    legacy = sa.inspect(connection).has_table("users")
    op.create_table('card_printings',
        sa.Column('colors', sa.JSON(), nullable=True),
        sa.Column('scryfall_id', sa.UUID(), nullable=False),
        sa.Column('oracle_id', sa.UUID(), nullable=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('printed_name', sa.String(length=255), nullable=True),
        sa.Column('set_code', sa.String(length=12), nullable=False),
        sa.Column('set_name', sa.String(length=160), nullable=True),
        sa.Column('set_type', sa.String(length=40), nullable=True),
        sa.Column('released_at', sa.DateTime(), nullable=True),
        sa.Column('collector_number', sa.String(length=32), nullable=False),
        sa.Column('lang', sa.String(length=8), nullable=False),
        sa.Column('image_uri', sa.Text(), nullable=True),
        sa.Column('price_eur', sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column('price_eur_foil', sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column('type_line', sa.Text(), nullable=True),
        sa.Column('cmc', sa.Numeric(), nullable=True),
        sa.Column('creature_types', sa.JSON(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('scryfall_id'),
        if_not_exists=True,
    )

    op.create_table('card_sets',
        sa.Column('code', sa.String(length=12), nullable=False),
        sa.Column('name', sa.String(length=160), nullable=False),
        sa.Column('name_fr', sa.String(length=160), nullable=True),
        sa.Column('set_type', sa.String(length=40), nullable=True),
        sa.Column('released_at', sa.DateTime(), nullable=True),
        sa.Column('icon_uri', sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint('code'),
        if_not_exists=True,
    )

    op.create_table('scan_operations',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True,
    )

    op.create_table('users',
        sa.Column('is_admin', sa.Boolean(), nullable=False),
        sa.Column('session_version', sa.Integer(), nullable=False),
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('username', sa.String(length=80), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('username'),
        if_not_exists=True,
    )

    op.create_table('decks',
        sa.Column('owner_id', sa.UUID(), nullable=False),
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('format', sa.String(length=40), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('cover_image', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['owner_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('owner_id', 'name', name='uq_deck_owner_name'),
        if_not_exists=True,
    )

    op.create_table('invitations',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('created_by', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('used_at', sa.DateTime(), nullable=True),
        sa.Column('revoked_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['created_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('token_hash'),
        if_not_exists=True,
    )

    op.create_table('library_shares',
        sa.Column('title', sa.String(length=120), nullable=False),
        sa.Column('theme', sa.String(length=20), nullable=False),
        sa.Column('owner_id', sa.UUID(), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False),
        sa.Column('token', sa.String(length=64), nullable=True),
        sa.Column('token_hash', sa.String(length=64), nullable=True),
        sa.Column('all_collections', sa.Boolean(), nullable=False),
        sa.Column('collection_ids', sa.JSON(), nullable=False),
        sa.Column('deck_ids', sa.JSON(), nullable=False),
        sa.Column('show_counts', sa.Boolean(), nullable=False),
        sa.Column('show_value', sa.Boolean(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('owner_id'),
        sa.UniqueConstraint('token_hash'),
        if_not_exists=True,
    )

    op.create_table('storage_spaces',
        sa.Column('owner_id', sa.UUID(), nullable=False),
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(length=120), nullable=False),
        sa.Column('color', sa.String(length=7), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('note', sa.Text(), nullable=True),
        sa.Column('cover_image', sa.Text(), nullable=True),
        sa.Column('archived', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['owner_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('owner_id', 'name', name='uq_space_owner_name'),
        if_not_exists=True,
    )

    op.create_table('user_preferences',
        sa.Column('avatar_data', sa.Text(), nullable=True),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('display_name', sa.String(length=120), nullable=True),
        sa.Column('theme', sa.String(length=20), nullable=False),
        sa.Column('card_language', sa.String(length=12), nullable=False),
        sa.Column('text_size', sa.String(length=12), nullable=False),
        sa.Column('default_view', sa.String(length=12), nullable=False),
        sa.Column('binder_columns', sa.Integer(), nullable=False),
        sa.Column('valuation_method', sa.String(length=24), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('user_id'),
        if_not_exists=True,
    )

    op.create_table('collection_shares',
        sa.Column('space_id', sa.UUID(), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('show_prices', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['space_id'], ['storage_spaces.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('space_id'),
        sa.UniqueConstraint('token_hash'),
        if_not_exists=True,
    )

    op.create_table('deck_cards',
        sa.Column('foil_quantity', sa.Integer(), nullable=False),
        sa.Column('physical_lang', sa.String(length=8), nullable=True),
        sa.Column('finish', sa.String(length=8), nullable=False),
        sa.Column('condition', sa.String(length=24), nullable=False),
        sa.Column('misprint', sa.Boolean(), nullable=False),
        sa.Column('altered', sa.Boolean(), nullable=False),
        sa.Column('inventory_missing', sa.Boolean(), nullable=False),
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('deck_id', sa.UUID(), nullable=False),
        sa.Column('printing_id', sa.UUID(), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['deck_id'], ['decks.id']),
        sa.ForeignKeyConstraint(['printing_id'], ['card_printings.scryfall_id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('deck_id', 'printing_id', name='uq_deck_printing'),
        if_not_exists=True,
    )

    op.create_table('inventory_lines',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('printing_id', sa.UUID(), nullable=False),
        sa.Column('space_id', sa.UUID(), nullable=False),
        sa.Column('lang', sa.String(length=8), nullable=False),
        sa.Column('finish', sa.String(length=8), nullable=False),
        sa.Column('condition', sa.String(length=24), nullable=False),
        sa.Column('misprint', sa.Boolean(), nullable=False),
        sa.Column('altered', sa.Boolean(), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('manual_price', sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column('purchase_currency', sa.String(length=8), nullable=True),
        sa.Column('source', sa.String(length=32), nullable=True),
        sa.Column('source_id', sa.String(length=64), nullable=True),
        sa.Column('source_added_at', sa.DateTime(), nullable=True),
        sa.Column('source_data', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['printing_id'], ['card_printings.scryfall_id']),
        sa.ForeignKeyConstraint(['space_id'], ['storage_spaces.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('printing_id', 'space_id', 'lang', 'finish', 'condition', 'misprint', 'altered', name='uq_inventory_exact'),
        if_not_exists=True,
    )

    op.create_table('deck_allocations',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('deck_card_id', sa.UUID(), nullable=False),
        sa.Column('inventory_line_id', sa.UUID(), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['deck_card_id'], ['deck_cards.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['inventory_line_id'], ['inventory_lines.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('deck_card_id', 'inventory_line_id', name='uq_deck_allocation'),
        if_not_exists=True,
    )

    if legacy and connection.dialect.name == "postgresql":
        adopt_legacy_schema(connection)
    op.create_index(op.f('ix_card_printings_lang'), 'card_printings', ['lang'], if_not_exists=True)
    op.create_index(op.f('ix_card_printings_name'), 'card_printings', ['name'], if_not_exists=True)
    op.create_index(op.f('ix_card_printings_oracle_id'), 'card_printings', ['oracle_id'], if_not_exists=True)
    op.create_index(op.f('ix_card_printings_printed_name'), 'card_printings', ['printed_name'], if_not_exists=True)
    op.create_index(op.f('ix_card_printings_released_at'), 'card_printings', ['released_at'], if_not_exists=True)
    op.create_index(op.f('ix_card_printings_set_code'), 'card_printings', ['set_code'], if_not_exists=True)
    op.create_index(op.f('ix_card_printings_set_name'), 'card_printings', ['set_name'], if_not_exists=True)
    op.create_index(op.f('ix_card_printings_set_type'), 'card_printings', ['set_type'], if_not_exists=True)
    op.create_index(op.f('ix_card_sets_name'), 'card_sets', ['name'], if_not_exists=True)
    op.create_index(op.f('ix_card_sets_name_fr'), 'card_sets', ['name_fr'], if_not_exists=True)
    op.create_index(op.f('ix_card_sets_released_at'), 'card_sets', ['released_at'], if_not_exists=True)
    op.create_index(op.f('ix_card_sets_set_type'), 'card_sets', ['set_type'], if_not_exists=True)
    op.create_index(op.f('ix_decks_owner_id'), 'decks', ['owner_id'], if_not_exists=True)
    op.create_index(op.f('ix_storage_spaces_owner_id'), 'storage_spaces', ['owner_id'], if_not_exists=True)
    op.create_index(op.f('ix_deck_allocations_deck_card_id'), 'deck_allocations', ['deck_card_id'], if_not_exists=True)
    op.create_index(op.f('ix_deck_allocations_inventory_line_id'), 'deck_allocations', ['inventory_line_id'], if_not_exists=True)
    op.create_index("ix_card_printings_set_index", "card_printings", ["lang", "set_code", "collector_number"], if_not_exists=True)


def downgrade():
    raise RuntimeError("The baseline can adopt existing data. Restore a backup to revert it.")
