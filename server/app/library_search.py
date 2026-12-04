from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from .auth import require_user
from .card_display import display_image, display_name, localized_images, localized_names
from .db import get_db
from .models import CardPrinting, Deck, DeckCard, InventoryLine, StorageSpace
from .deck_stock import stock_map
from .search_filters import search_conditions

router = APIRouter(dependencies=[Depends(require_user)])

@router.get("/search/library")
def search_library(
    q: str = Query(min_length=2, max_length=120),
    scope: str = Query(pattern="^(collections|decks)$"),
    limit: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_db),
    display_lang: str | None = Query(default=None, pattern="^(fr|en)$"),
):
    collections = scope == "collections"
    line_model, location_model = (InventoryLine, StorageSpace) if collections else (DeckCard, Deck)
    location_id = line_model.space_id if collections else line_model.deck_id
    rows = db.execute(
        select(line_model, CardPrinting, location_model)
        .join(CardPrinting, line_model.printing_id == CardPrinting.scryfall_id)
        .join(location_model, location_id == location_model.id)
        .where(*search_conditions(q, scope))
        .order_by(CardPrinting.name, location_model.name)
        .limit(limit)
    ).all()
    printings = [card for _, card, _ in rows]
    names = localized_names(db, printings, display_lang)
    images = localized_images(db, printings, display_lang)
    allocation = stock_map(db, [line.id for line, _, _ in rows]) if collections else {}
    result = []
    for line, card, location in rows:
        price = card.price_eur
        if collections:
            finish = line.finish
            lang = line.lang
            if finish in {"foil", "etched"}:
                price = card.price_eur_foil
        else:
            finish = "mixed" if 0 < line.foil_quantity < line.quantity else "foil" if line.foil_quantity == line.quantity else "normal"
            lang = line.physical_lang or card.lang

        item = {
            "id": str(card.scryfall_id),
            "name": display_name(card, display_lang, names),
            "english_name": card.name,
            "set_code": card.set_code.upper(),
            "collector_number": card.collector_number,
            "lang": lang,
            "image_uri": display_image(card, images),
            "price_eur": str(price) if price is not None else None,
            "price_eur_foil": str(card.price_eur_foil) if card.price_eur_foil is not None else None,
            "location_id": str(location.id),
            "location_name": location.name,
            "location_type": "collection" if collections else "deck",
            "quantity": line.quantity,
            "finish": finish,
        }
        if collections:
            reserved = int(allocation.get(line.id, 0))
            item.update(inventory_line_id=str(line.id), reserved_quantity=reserved,
                        available_quantity=line.quantity - reserved)
        result.append(item)
    return result
