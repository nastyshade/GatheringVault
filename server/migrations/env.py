from alembic import context
from sqlalchemy import text

from app.db import Base, engine
from app import models, tags  # registers the application metadata for autogenerate


def migrate(connection):
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        if connection.dialect.name == "postgresql":
            connection.execute(text("SET LOCAL lock_timeout = '30s'"))
            connection.execute(text("SELECT pg_advisory_xact_lock(718392041)"))
        context.run_migrations()


if context.is_offline_mode():
    raise RuntimeError("Run migrations with a live database connection.")

connection = context.config.attributes.get("connection")
if connection is not None:
    migrate(connection)
else:
    with engine.connect() as connection:
        migrate(connection)
