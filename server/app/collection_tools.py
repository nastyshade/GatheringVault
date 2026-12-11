from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from .auth import require_user
from .card_display import display_image, display_name, localized_images, localized_names
from .aggregate_cache import cached
from .db import get_db
from .inventory_facets import TOP_EDITION_COUNT, color_facet, legendary_facet, rarity_facet, type_facet
from .models import CardPrinting, Deck, DeckAllocation, DeckCard, InventoryLine, StorageSpace, User, WishlistEntry
from .pricing import uses_manual_prices, inventory_unit_price
from .schemas import QuantityIn

router = APIRouter()


@router.get('/wishlist/search')
def wishlist_search(q: str = Query(min_length=2, max_length=120), _: str = Depends(require_user), db: Session = Depends(get_db)):
    term = q.strip()
    if len(term) < 2:
        return []
    card = CardPrinting
    name = func.lower(card.name)
    printed_name = func.lower(card.printed_name)
    rows = db.execute(select(card.scryfall_id, card.name, card.printed_name, card.set_code,
                             card.collector_number, card.lang, card.image_uri, card.set_name)
                      .where(or_(name.contains(term.lower(), autoescape=True), printed_name.contains(term.lower(), autoescape=True)))
                      .order_by(case((or_(name == term.lower(), printed_name == term.lower()), 0), else_=1),
                                card.name, card.set_code, card.lang, card.collector_number, card.scryfall_id).limit(30))
    return [{'id': row.scryfall_id, 'name': row.printed_name or row.name, 'set_code': row.set_code.upper(),
             'set_name': row.set_name, 'collector_number': row.collector_number, 'lang': row.lang, 'image_uri': row.image_uri}
            for row in rows]


@router.get("/wishlist")
def wishlist(user_id: str = Depends(require_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(WishlistEntry, CardPrinting)
        .join(CardPrinting, CardPrinting.scryfall_id == WishlistEntry.printing_id)
        .where(WishlistEntry.owner_id == UUID(user_id))
        .order_by(CardPrinting.name, CardPrinting.set_code, CardPrinting.collector_number)
    )
    return [
        {
            "id": str(card.scryfall_id),
            "name": card.printed_name or card.name,
            "set_code": card.set_code.upper(),
            "set_name": card.set_name,
            "collector_number": card.collector_number,
            "lang": card.lang,
            "image_uri": card.image_uri,
            "quantity": entry.quantity,
        }
        for entry, card in rows
    ]


@router.put("/wishlist/{printing_id}")
async def save_wish(
    printing_id: UUID, body: QuantityIn,
    user_id: str = Depends(require_user), db: Session = Depends(get_db),
):
    owner = UUID(user_id)
    from .search_page import ensure_catalog_printing
    await ensure_catalog_printing(db, printing_id)
    db.scalar(select(User.id).where(User.id == owner).with_for_update())
    entry = db.get(WishlistEntry, (owner, printing_id))
    if entry:
        entry.quantity = body.quantity
    else:
        db.add(WishlistEntry(owner_id=owner, printing_id=printing_id, quantity=body.quantity))
    db.commit()
    return {"quantity": body.quantity}


@router.delete("/wishlist/{printing_id}")
def remove_wish(
    printing_id: UUID, user_id: str = Depends(require_user), db: Session = Depends(get_db),
):
    owner = UUID(user_id)
    db.scalar(select(User.id).where(User.id == owner).with_for_update())
    entry = db.get(WishlistEntry, (owner, printing_id))
    if entry:
        db.delete(entry)
        db.commit()
    return {"ok": True}


@router.get("/inventory/surplus")
def inventory_surplus(
    target: int = Query(4, ge=0, le=1000),
    offset: int = Query(0, ge=0), limit: int = Query(40, ge=1, le=100),
    user_id: str = Depends(require_user), db: Session = Depends(get_db),
):
    identity = func.coalesce(CardPrinting.oracle_id, CardPrinting.scryfall_id)
    reserved = (
        select(func.sum(DeckAllocation.quantity))
        .where(DeckAllocation.inventory_line_id == InventoryLine.id)
        .correlate(InventoryLine).scalar_subquery()
    )
    total = func.sum(InventoryLine.quantity)
    available = func.sum(InventoryLine.quantity - func.coalesce(reserved, 0))
    name = func.min(CardPrinting.name)
    rows = db.execute(
        select(identity, name, total, available)
        .select_from(InventoryLine)
        .join(StorageSpace, StorageSpace.id == InventoryLine.space_id)
        .join(CardPrinting, CardPrinting.scryfall_id == InventoryLine.printing_id)
        .where(StorageSpace.owner_id == UUID(user_id))
        .group_by(identity)
        .having(total > target)
        .order_by(total.desc(), name, identity)
        .offset(offset).limit(limit + 1)
    ).all()
    return {
        "items": [
            {
                "id": str(card_id), "name": name, "quantity": total,
                "surplus": total - target, "available_surplus": max(0, min(total - target, available)),
            }
            for card_id, name, total, available in rows[:limit]
        ],
        "has_more": len(rows) > limit,
    }


@router.get("/dashboard/insights")
def dashboard_insights(
    values: bool = True, user_id: str = Depends(require_user), db: Session = Depends(get_db),
    display_lang: str | None = Query(default=None, pattern='^(fr|en)$'),
):
    return cached(db, user_id, ("dashboard_insights", values, display_lang), lambda: library_insights(db, user_id, values, display_lang))


def library_insights(db, user_id, values, display_lang=None):
    base = select(func.sum(InventoryLine.quantity)).select_from(InventoryLine).join(
        CardPrinting, CardPrinting.scryfall_id == InventoryLine.printing_id,
    )

    def groups(column, limit=10, condition=None):
        query = base if condition is None else base.where(condition)
        result = db.execute(query.add_columns(column).group_by(column).order_by(func.sum(InventoryLine.quantity).desc(), column).limit(limit))
        return [{"label": name, "quantity": quantity} for quantity, name in result if quantity]

    finish_prices = []
    if values:
        unit = inventory_unit_price(uses_manual_prices(db, user_id))
        identity = func.coalesce(CardPrinting.oracle_id, CardPrinting.scryfall_id)
        ranked = (
            select(
                InventoryLine.printing_id, InventoryLine.lang, InventoryLine.finish,
                unit.label("price"),
                func.sum(InventoryLine.quantity).over(partition_by=identity).label("quantity"),
                func.row_number().over(
                    partition_by=identity,
                    order_by=(unit.desc().nulls_last(), InventoryLine.id),
                ).label("rank"),
            )
            .join(CardPrinting, InventoryLine.printing_id == CardPrinting.scryfall_id)
            .subquery()
        )
        rows = db.execute(
            select(CardPrinting, ranked.c.lang, ranked.c.finish, ranked.c.price, ranked.c.quantity)
            .join(ranked, ranked.c.printing_id == CardPrinting.scryfall_id)
            .where(ranked.c.rank == 1, ranked.c.price.is_not(None))
            .order_by(ranked.c.price.desc(), CardPrinting.name, CardPrinting.scryfall_id)
            .limit(10)
        ).all()
        cards = [card for card, _, _, _, _ in rows]
        names = localized_names(db, cards, display_lang)
        images = localized_images(db, cards, display_lang)
        finish_prices = [
            {"id": str(card.scryfall_id), "name": display_name(card, display_lang, names), "image_uri": display_image(card, images),
             "set_code": card.set_code.upper(), "lang": lang, "finish": finish, "price": str(price), "quantity": quantity}
            for card, lang, finish, price, quantity in rows
        ]

    # A deck is complete against its own list only when all planned copies are assigned.
    allocation = (
        select(DeckAllocation.deck_card_id.label("entry_id"), func.sum(DeckAllocation.quantity).label("allocated"))
        .group_by(DeckAllocation.deck_card_id).subquery()
    )
    count = func.sum(DeckCard.quantity)
    missing = func.sum(DeckCard.quantity - func.coalesce(allocation.c.allocated, 0))
    deck_rows = db.execute(
        select(Deck.id, Deck.name, count, missing)
        .select_from(Deck)
        .join(DeckCard, DeckCard.deck_id == Deck.id)
        .outerjoin(allocation, allocation.c.entry_id == DeckCard.id)
        .group_by(Deck.id, Deck.name)
        .having(missing > 0)
        .order_by(missing, Deck.name).limit(5)
    )
    color_scope, color_group = color_facet()
    sets = groups(CardPrinting.set_code, limit=None)
    top_sets = sets[:TOP_EDITION_COUNT]
    if len(sets) > TOP_EDITION_COUNT:
        top_sets.append({"label": "Autres éditions", "quantity": sum(row["quantity"] for row in sets[TOP_EDITION_COUNT:])})

    return {
        "languages": groups(InventoryLine.lang, limit=None),
        "sets": top_sets,
        "types": groups(type_facet()),
        "finishes": groups(InventoryLine.finish, limit=None),
        "conditions": groups(InventoryLine.condition, limit=None),
        "rarities": groups(rarity_facet()),
        "legendary": groups(legendary_facet()),
        "colors": groups(color_group, condition=color_scope),
        "highest_prices": finish_prices,
        "decks": [{"id": str(deck_id), "name": name, "quantity": quantity, "missing": gap}
                  for deck_id, name, quantity, gap in deck_rows],
    }

@router.get("/dashboard/recent-additions", dependencies=[Depends(require_user)])
def recent_additions(db: Session = Depends(get_db)):
    rows = db.execute(
        select(InventoryLine, CardPrinting, StorageSpace)
        .join(CardPrinting, CardPrinting.scryfall_id == InventoryLine.printing_id)
        .join(StorageSpace, StorageSpace.id == InventoryLine.space_id)
        .order_by(func.coalesce(InventoryLine.moved_at, InventoryLine.created_at).desc(), InventoryLine.id).limit(5)
    )
    return [
        {"id": str(line.id), "name": card.printed_name or card.name, "set_code": card.set_code.upper(),
         "collector_number": card.collector_number, "quantity": line.quantity, "space_name": space.name,
         "space_id": str(space.id), "image_uri": card.image_uri, "activity": "moved" if line.moved_at else "added"}
        for line, card, space in rows
    ]
