from fastapi import HTTPException
from sqlalchemy import func, select

from .models import Deck, InventoryLine, StorageSpace

QUOTA_FIELDS = ("max_collections", "max_decks", "max_cards")


def check_quota(db, field, added=1):
    """Owner writes already hold the same user lock as quota updates."""
    limit = db.info.get("quota_limits", {}).get(field)
    if limit is None:
        return
    owner = db.info["user_id"]

    if field == "max_collections":
        statement = select(func.count(StorageSpace.id)).where(StorageSpace.owner_id == owner)
        label = "collections"
    elif field == "max_decks":
        statement = select(func.count(Deck.id)).where(Deck.owner_id == owner)
        label = "decks"
    else:
        statement = select(func.coalesce(func.sum(InventoryLine.quantity), 0)).where(
            InventoryLine.space_id.in_(select(StorageSpace.id).where(StorageSpace.owner_id == owner)),
        )
        label = "exemplaires physiques"
    if db.scalar(statement) + added > limit:
        raise HTTPException(409, f"Le quota du compte est de {limit} {label}.")
