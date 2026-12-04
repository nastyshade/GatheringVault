from collections import defaultdict
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .auth import require_user
from .aggregate_cache import cached
from .db import get_db
from .inventory_sort import collector_sort_key
from .models import CardPrinting, CardSet, InventoryLine, StorageSpace, UserPreference

router = APIRouter(prefix="/sets", tags=["sets"])
EXCLUDED_SET_TYPES = {"token", "memorabilia", "minigame"}


def _key(card: CardPrinting):
    return (card.set_code.lower(), card.collector_number.lower())


def _language(user_id: str, db: Session):
    pref = db.get(UserPreference, UUID(user_id))
    value = (pref.card_language if pref else "original") or "original"
    return "fr" if value in {"fr", "french"} else "en"


def _pick(cards: list[CardPrinting], language: str):
    return sorted(cards, key=lambda c: (c.lang != language, c.lang != "en", not bool(c.image_uri), str(c.scryfall_id)))[0]


def _catalog(db: Session, set_code: str | None = None):
    query = select(CardPrinting)
    if set_code:
        query = query.where(func.lower(CardPrinting.set_code) == set_code.lower())
    cards = list(db.scalars(query))
    return [card for card in cards if (card.set_type or "").lower() not in EXCLUDED_SET_TYPES]


def _owned(db: Session, set_code: str | None = None):
    query = (
        select(CardPrinting.set_code, CardPrinting.collector_number, func.sum(InventoryLine.quantity))
        .join(InventoryLine, InventoryLine.printing_id == CardPrinting.scryfall_id)
        .join(StorageSpace, StorageSpace.id == InventoryLine.space_id)
        .where(StorageSpace.archived.is_(False))
        .group_by(CardPrinting.set_code, CardPrinting.collector_number)
    )
    if set_code:
        query = query.where(func.lower(CardPrinting.set_code) == set_code.lower())
    return {(code.lower(), number.lower()): int(qty or 0) for code, number, qty in db.execute(query)}


def catalog_overview(db):
    catalog = (
        select(
            func.lower(CardPrinting.set_code).label("code"),
            func.count(func.distinct(CardPrinting.collector_number)).label("total_cards"),
            func.max(CardPrinting.set_name).label("fallback_name"),
            func.max(CardPrinting.set_type).label("fallback_type"),
            func.max(CardPrinting.released_at).label("fallback_date"),
            func.max(CardPrinting.image_uri).label("cover_image"),
        )
        .where(CardPrinting.lang == "en")
        .where(func.coalesce(CardPrinting.set_type, "").not_in(EXCLUDED_SET_TYPES))
        .group_by(func.lower(CardPrinting.set_code))
        .subquery()
    )
    return db.execute(
        select(
            catalog,
            CardSet.name.label("metadata_name"),
            CardSet.name_fr.label("metadata_name_fr"),
            CardSet.set_type.label("metadata_type"),
            CardSet.released_at.label("metadata_date"),
            CardSet.icon_uri,
        )
        .outerjoin(CardSet, func.lower(CardSet.code) == catalog.c.code)
    ).all()


def owned_set_counts(db):
    return dict(db.execute(
        select(func.lower(CardPrinting.set_code), func.count(func.distinct(CardPrinting.collector_number)))
        .select_from(CardPrinting)
        .join(InventoryLine, InventoryLine.printing_id == CardPrinting.scryfall_id)
        .join(StorageSpace, StorageSpace.id == InventoryLine.space_id)
        .where(StorageSpace.archived.is_(False))
        .group_by(func.lower(CardPrinting.set_code))
    ).all())


@router.get("")
def list_sets(user_id: str = Depends(require_user), db: Session = Depends(get_db)):
    language = _language(user_id, db)
    owned = cached(db, user_id, "set_ownership", lambda: owned_set_counts(db))
    rows = cached(db, None, "sets_catalog", lambda: catalog_overview(db))
    result = []
    for row in rows:
        code = row.code
        total = int(row.total_cards or 0)
        owned_count = int(owned.get(code, 0))
        released = row.metadata_date or row.fallback_date
        result.append({
            "code": code,
            "name": (row.metadata_name_fr if language == "fr" else row.metadata_name) or row.metadata_name or row.fallback_name or code.upper(),
            "set_type": row.metadata_type or row.fallback_type,
            "released_at": released.date().isoformat() if released else None,
            "total_cards": total,
            "owned_cards": owned_count,
            "progress": round(owned_count * 100 / total, 1) if total else 0,
            "cover_image": row.cover_image,
            "icon_uri": row.icon_uri,
        })
    return sorted(result, key=lambda item: (item["released_at"] or "", item["name"]), reverse=True)


def _type_match(type_line: str, card_type: str):
    value = type_line.lower()
    choices = {
        "creature": ("creature", "créature"),
        "sorcery": ("sorcery", "rituel"),
        "instant": ("instant", "éphémère", "ephemere"),
        "enchantment": ("enchantment", "enchantement"),
    }
    return not card_type or any(word in value for word in choices.get(card_type, (card_type,)))


@router.get("/{set_code}/filters")
def set_filters(set_code: str, user_id: str = Depends(require_user), db: Session = Depends(get_db)):
    cards = _catalog(db, set_code)
    if not cards:
        raise HTTPException(404, "Extension introuvable")
    return {
        "creature_types": sorted({item for card in cards for item in (card.creature_types or [])}, key=str.casefold),
        "mana_values": sorted({int(card.cmc or 0) for card in cards}),
    }


@router.get("/{set_code}/cards")
def set_cards(
    set_code: str,
    q: str = "",
    ownership: str = Query("all", pattern="^(all|owned|missing)$"),
    card_type: str = "",
    creature_type: str = "",
    cmc: int | None = None,
    sort_by: str = Query("collector", pattern="^(default|collector|mana|color|type|quantity|price)$"),
    sort_direction: str = Query("asc", pattern="^(asc|desc)$"),
    limit: int = Query(40, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user_id: str = Depends(require_user),
    db: Session = Depends(get_db),
):
    cards = _catalog(db, set_code)
    if not cards:
        raise HTTPException(404, "Extension introuvable")
    language = _language(user_id, db)
    grouped: dict[tuple[str, str], list[CardPrinting]] = defaultdict(list)
    for card in cards:
        grouped[_key(card)].append(card)
    quantities = _owned(db, set_code)
    items = []
    needle = q.strip().casefold()
    for key, variants in grouped.items():
        card = _pick(variants, language)
        quantity = quantities.get(key, 0)
        names = " ".join(f"{variant.name} {variant.printed_name or ''}" for variant in variants).casefold()
        if needle and needle not in names and needle not in card.collector_number.casefold():
            continue
        if ownership == "owned" and not quantity:
            continue
        if ownership == "missing" and quantity:
            continue
        if not _type_match(card.type_line or "", card_type):
            continue
        if creature_type and creature_type.casefold() not in {str(x).casefold() for x in (card.creature_types or [])}:
            continue
        if cmc is not None and int(card.cmc or 0) != cmc:
            continue
        items.append({
            "id": str(card.scryfall_id), "name": card.printed_name or card.name,
            "english_name": card.name, "set_code": card.set_code,
            "collector_number": card.collector_number, "lang": card.lang,
            "image_uri": card.image_uri, "type_line": card.type_line,
            "cmc": float(card.cmc or 0), "colors": card.colors or [],
            "price_eur": str(card.price_eur) if card.price_eur is not None else None,
            "quantity": quantity, "owned": quantity > 0,
        })
    def rank(item):
        if sort_by in {"default", "collector"}: return collector_sort_key(item["collector_number"])
        if sort_by == "mana": return (item["cmc"], item["name"].casefold())
        if sort_by == "color": return ("".join(item["colors"]), item["name"].casefold())
        if sort_by == "type": return ((item["type_line"] or "").casefold(), item["name"].casefold())
        if sort_by == "quantity": return (item["quantity"], item["name"].casefold())
        return (Decimal(item["price_eur"] or "-1"), item["name"].casefold())
    items.sort(key=rank, reverse=sort_direction == "desc")
    return {"items": items[offset:offset + limit], "total": len(items), "offset": offset, "limit": limit}
