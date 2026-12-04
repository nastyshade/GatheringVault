import logging
from hashlib import sha256
from os import getenv
from time import perf_counter

from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session

DATABASE_URL=getenv("DATABASE_URL","postgresql+psycopg://gatheringvault:gatheringvault@db:5432/gatheringvault")
engine=create_engine(DATABASE_URL,pool_pre_ping=True)


def observe_slow_queries(engine):
    try:
        threshold = float(getenv("DATABASE_SLOW_QUERY_MS", "0"))
    except ValueError:
        logging.getLogger("uvicorn.error").warning("DATABASE_SLOW_QUERY_MS doit être un nombre.")
        return
    if threshold <= 0:
        return
    logger = logging.getLogger("uvicorn.error")

    @event.listens_for(engine, "before_cursor_execute")
    def start(conn, cursor, statement, parameters, context, executemany):
        context.gv_query_started = perf_counter()

    @event.listens_for(engine, "after_cursor_execute")
    def finish(conn, cursor, statement, parameters, context, executemany):
        elapsed = (perf_counter() - context.gv_query_started) * 1000
        if elapsed >= threshold:
            operation = statement.lstrip().split(maxsplit=1)[0].upper() if statement.strip() else ""
            fingerprint = sha256(statement.encode("utf-8")).hexdigest()[:12]
            logger.warning("Requête lente %.1f ms · %s · %s", elapsed, operation, fingerprint)


observe_slow_queries(engine)


class VaultSession(Session):
    def get(self, entity, ident, **kwargs):
        # Session.get normally bypasses SQL for cached objects: do not bypass ownership.
        from .models import StorageSpace, Deck, InventoryLine, DeckCard
        if self.info.get("tenant_required") and entity in (StorageSpace, Deck, InventoryLine, DeckCard):
            return self.scalar(select(entity).where(entity.id == ident))
        return super().get(entity, ident, **kwargs)

SessionLocal=sessionmaker(bind=engine,class_=VaultSession,autoflush=False,autocommit=False)
class Base(DeclarativeBase): pass
def get_db():
    db=SessionLocal()
    db.info["tenant_required"] = True
    try: yield db
    finally: db.close()

