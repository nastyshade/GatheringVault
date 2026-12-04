"""Request-level ownership guard. Catalogue records remain shared, inventory does not.

Core INSERTs must validate their destination explicitly; ORM writes are checked here.
Never enable an unscoped HTTP session, including for public sharing.
"""
from uuid import UUID
from fastapi import HTTPException
from sqlalchemy import event, select, false
from sqlalchemy.orm import Session, with_loader_criteria
from .models import StorageSpace, Deck, InventoryLine, DeckCard, DeckAllocation


def predicates(db):
    uid = db.info.get("user_id")
    public = db.info.get("public_space_id")
    spaces = StorageSpace.owner_id == uid if uid else false()
    decks = Deck.owner_id == uid if uid else false()
    if public:
        spaces = StorageSpace.id == public
        decks = false()
    if db.info.get("public_owner_id"):
        owner = db.info["public_owner_id"]
        spaces = StorageSpace.owner_id == owner
        if not db.info.get("public_all_collections"):
            spaces = spaces & StorageSpace.id.in_(db.info.get("public_space_ids", []))
        decks = (Deck.owner_id == owner) & Deck.id.in_(db.info.get("public_deck_ids", []))
    return {
        StorageSpace: spaces,
        Deck: decks,
        InventoryLine: InventoryLine.space_id.in_(select(StorageSpace.id).where(spaces)),
        DeckCard: DeckCard.deck_id.in_(select(Deck.id).where(decks)),
        DeckAllocation: (DeckAllocation.inventory_line_id.in_(select(InventoryLine.id).where(InventoryLine.space_id.in_(select(StorageSpace.id).where(spaces))))) & (DeckAllocation.deck_card_id.in_(select(DeckCard.id).where(DeckCard.deck_id.in_(select(Deck.id).where(decks))))) if uid and not public and not db.info.get("public_owner_id") else false(),
    }


@event.listens_for(Session, "do_orm_execute")
def scope(execute_state):
    db = execute_state.session
    if not db.info.get("tenant_required"):
        return
    for model, condition in predicates(db).items():
        execute_state.statement = execute_state.statement.options(
            with_loader_criteria(model, condition, include_aliases=True)
        )


@event.listens_for(Session, "before_flush")
def guard_writes(db, context, instances):
    if not db.info.get("tenant_required"):
        return
    uid = db.info.get("user_id")
    for obj in list(db.new) + list(db.dirty) + list(db.deleted):
        if not isinstance(obj, (StorageSpace, Deck, InventoryLine, DeckCard, DeckAllocation)):
            continue
        if not uid or db.info.get("public_space_id") or db.info.get("public_owner_id"):
            raise HTTPException(403, "Accès en lecture seule")
        if isinstance(obj, DeckAllocation):
            line = db.get(InventoryLine, obj.inventory_line_id)
            card = db.get(DeckCard, obj.deck_card_id)
            if not line or not card or line.printing_id != card.printing_id or obj.quantity < 1:
                raise HTTPException(404, "Affectation de stock invalide")
        elif isinstance(obj, (StorageSpace, Deck)):
            if obj in db.new and obj.owner_id is None:
                obj.owner_id = uid
            if obj.owner_id != uid:
                raise HTTPException(404, "Élément introuvable")
        else:
            if isinstance(obj, InventoryLine):
                from .deck_stock import guard_inventory
                guard_inventory(db, obj)
            parent, parent_id = (StorageSpace, obj.space_id) if isinstance(obj, InventoryLine) else (Deck, obj.deck_id)
            if not db.scalar(select(parent.id).where(parent.id == parent_id, parent.owner_id == uid)):
                raise HTTPException(404, "Destination introuvable")
