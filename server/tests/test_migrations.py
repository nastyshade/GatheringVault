import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.schema import CreateSchema, DropSchema

from app.migrations import upgrade_database
from app.db import VaultSession
from app.models import CardPrinting, InventoryLine, StorageSpace, User, ValuationHistory
from app.price_history import ALL_COLLECTIONS, save_price_history


def test_fresh_migration_and_restart():
    engine = create_engine("sqlite://")
    try:
        upgrade_database(engine)
        upgrade_database(engine)
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT version_num FROM alembic_version")) == "0019_printing_rarity"
            assert {"note", "owner_id", "box_colors"} <= {col["name"] for col in inspect(conn).get_columns("decks")}
            assert "updated_at" in {col["name"] for col in inspect(conn).get_columns("storage_spaces")}
    finally:
        engine.dispose()


@pytest.fixture
def postgresql_schema():
    url = os.getenv("GV_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("GV_TEST_POSTGRES_URL must point to a disposable PostgreSQL test database")
    server = create_engine(url)
    schema = "gvtest_" + uuid4().hex
    with server.begin() as conn:
        conn.execute(CreateSchema(schema))
    engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
    try:
        yield engine
    finally:
        engine.dispose()
        with server.begin() as conn:
            conn.execute(DropSchema(schema, cascade=True))
        server.dispose()


@pytest.mark.parametrize("legacy", [False, True])
def test_postgresql_fresh_and_legacy_upgrade(postgresql_schema, legacy, monkeypatch):
    engine = postgresql_schema
    admin, deck = uuid4(), uuid4()
    if legacy:
        monkeypatch.setenv("ADMIN_USERNAME", "former-owner")
        with engine.begin() as conn:
            conn.exec_driver_sql("""
                CREATE TABLE users (
                    id UUID PRIMARY KEY, username VARCHAR(80) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL, created_at TIMESTAMP NOT NULL
                )
            """)
            conn.exec_driver_sql("""
                CREATE TABLE decks (
                    id UUID PRIMARY KEY, name VARCHAR(120) UNIQUE NOT NULL, format VARCHAR(40),
                    description TEXT, created_at TIMESTAMP NOT NULL
                )
            """)
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            conn.execute(text("INSERT INTO users VALUES (:id, 'former-owner', 'test', :now)"), {"id": admin, "now": now})
            conn.execute(text("INSERT INTO decks VALUES (:id, 'Old deck', NULL, 'Keep me', :now)"), {"id": deck, "now": now})

    upgrade_database(engine)
    upgrade_database(engine)
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT version_num FROM alembic_version")) == "0019_printing_rarity"
        if legacy:
            assert conn.execute(text("SELECT owner_id, description, note FROM decks WHERE id = :id"), {"id": deck}).one() == (admin, "Keep me", None)
            assert conn.scalar(text("SELECT is_admin FROM users WHERE id = :id"), {"id": admin})


def test_postgresql_records_consistent_collection_and_vault_snapshot(postgresql_schema):
    upgrade_database(postgresql_schema)
    day = datetime.now(timezone.utc).date()
    owner_id, space_id, printing_id = uuid4(), uuid4(), uuid4()
    with VaultSession(postgresql_schema) as db:
        db.add(User(id=owner_id, username="collector", password_hash="unused"))
        db.add(CardPrinting(scryfall_id=printing_id, name="Forest", set_code="m21",
                            collector_number="273", lang="en", price_eur=2, price_eur_foil=5))
        db.flush()
        db.add(StorageSpace(id=space_id, owner_id=owner_id, name="Lands"))
        db.flush()
        db.add_all([
            InventoryLine(space_id=space_id, printing_id=printing_id, lang="en", finish="normal", quantity=3),
            InventoryLine(space_id=space_id, printing_id=printing_id, lang="en", finish="foil", quantity=2),
            InventoryLine(space_id=space_id, printing_id=printing_id, lang="fr", finish="normal", quantity=1, manual_price=7),
        ])
        db.commit()
        save_price_history(db, day)
        for key in (space_id, ALL_COLLECTIONS):
            snapshot = db.get(ValuationHistory, (owner_id, key, day))
            assert (snapshot.normal, snapshot.foil, snapshot.manual, snapshot.total) == (6, 10, 7, 23)


def test_postgresql_adopts_existing_single_use_invitations(postgresql_schema):
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    owner, active, used = uuid4(), uuid4(), uuid4()
    with postgresql_schema.connect() as conn:
        config.attributes["connection"] = conn
        command.upgrade(config, "0007_accounts")
    with postgresql_schema.begin() as conn:
        conn.execute(text("""
            INSERT INTO users (id, username, password_hash, created_at, is_admin, session_version)
            VALUES (:id, 'admin', 'test', now(), true, 0)
        """), {"id": owner})
        conn.execute(text("""
            INSERT INTO invitations (id, token_hash, created_by, created_at, expires_at, used_at)
            VALUES (:active, 'active', :owner, now(), now() + interval '1 day', NULL),
                   (:used, 'used', :owner, now(), now() + interval '1 day', now())
        """), {"active": active, "used": used, "owner": owner})
    upgrade_database(postgresql_schema)
    with postgresql_schema.connect() as conn:
        rows = conn.execute(text("SELECT token_hash, max_uses, use_count FROM invitations ORDER BY token_hash")).all()
        assert rows == [("active", 1, 0), ("used", 1, 1)]
        config.attributes["connection"] = conn
        command.check(config)
