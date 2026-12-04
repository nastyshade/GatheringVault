"""Bound repeated aggregate reads without caching authorization decisions."""

from collections import OrderedDict
from threading import Lock
from time import monotonic
from weakref import WeakKeyDictionary

from sqlalchemy import event
from sqlalchemy.orm import Session

TTL_SECONDS = 30
MAX_ENTRIES = 128
_engines = WeakKeyDictionary()
_lock = Lock()


class Cache:
    def __init__(self):
        self.entries = OrderedDict()
        self.revision = 0


def cached(db, owner, key, load):
    if not db.info.get("tenant_required"):
        return load()
    engine = db.get_bind()
    cache_key = (str(owner) if owner is not None else None, key)
    with _lock:
        cache = _engines.get(engine)
        if cache is None:
            cache = Cache()
            _engines[engine] = cache
        entry = cache.entries.get(cache_key)
        if entry is not None and monotonic() < entry[0]:
            cache.entries.move_to_end(cache_key)
            return entry[1]
        revision = cache.revision

    value = load()
    with _lock:
        if revision == cache.revision:
            cache.entries[cache_key] = (monotonic() + TTL_SECONDS, value)
            cache.entries.move_to_end(cache_key)
            if len(cache.entries) > MAX_ENTRIES:
                cache.entries.popitem(last=False)
    return value


@event.listens_for(Session, "after_commit")
def invalidate_after_commit(db):
    owner = db.info.get("user_id")
    if owner is None:
        return
    with _lock:
        cache = _engines.get(db.get_bind())
        if cache is not None:
            cache.revision += 1
            for key in tuple(cache.entries):
                if key[0] == str(owner):
                    del cache.entries[key]
