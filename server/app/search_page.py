"""Dedicated search with bounded result pages and tenant-scoped ownership."""
from collections import OrderedDict
from threading import Lock
from time import monotonic
from uuid import UUID
import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, cast, String, case
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert
from .auth import require_user
from .aggregate_cache import cached
from .db import get_db
from .models import CardPrinting, InventoryLine, DeckCard, Deck, StorageSpace
from .card_display import localized_names, localized_images, display_name, display_image
from .search_expression import expression
from .search_type_names import translate_type_filters

router = APIRouter(dependencies=[Depends(require_user)])
_cache = OrderedDict()
_lock = Lock()
HEADERS = {"User-Agent":"GatheringVault/1.11 (self-hosted collection manager)", "Accept":"application/json"}
PAGE_SIZE = 24


async def scryfall_page(q, page, order="name", direction="asc"):
    q = translate_type_filters(q)
    key = (q, page, order, direction)
    with _lock:
        item = _cache.get(key)
        if item and item[0] > monotonic():
            _cache.move_to_end(key)
            return item[1]
    try:
        async with httpx.AsyncClient(timeout=12, headers=HEADERS) as client:
            response = await client.get("https://api.scryfall.com/cards/search",
                params={"q":q, "page":page, "unique":"prints", "order":order, "dir":direction})
        payload = response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "Scryfall ne répond pas. Réessayez dans quelques instants.")
    if response.status_code == 404:
        payload = {"data":[], "has_more":False, "total_cards":0}
    elif response.status_code != 200:
        raise HTTPException(422 if response.status_code == 400 else 502,
                            payload.get("details", "Recherche Scryfall indisponible."))
    with _lock:
        _cache[key] = (monotonic()+120, payload)
        _cache.move_to_end(key)
        while len(_cache)>64:
            _cache.popitem(last=False)
    return payload


async def ensure_catalog_printing(db, printing_id):
    existing = db.get(CardPrinting, printing_id)
    if existing:
        return existing
    from .card_colors import colors_from_card
    try:
        async with httpx.AsyncClient(timeout=12, headers=HEADERS) as client:
            response = await client.get(f"https://api.scryfall.com/cards/{printing_id}")
        response.raise_for_status()
        card = response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "Impossible de récupérer cette impression auprès de Scryfall.")
    if card.get("id") != str(printing_id) or "paper" not in card.get("games", []):
        raise HTTPException(422, "Cette impression n’est pas une carte physique.")
    image = card.get("image_uris") or next(iter(card.get("card_faces") or []), {}).get("image_uris") or {}
    db.execute(insert(CardPrinting).values(
        scryfall_id=printing_id,
        oracle_id=UUID(card["oracle_id"]) if card.get("oracle_id") else None,
        name=card["name"], printed_name=card.get("printed_name"), set_code=card["set"],
        collector_number=card["collector_number"], lang=card["lang"], image_uri=image.get("normal"),
        set_name=card.get("set_name"), type_line=card.get("type_line"), cmc=card.get("cmc"),
        rarity=card.get("rarity"), colors=colors_from_card(card), oracle_text=card.get("oracle_text"),
        price_eur=(card.get("prices") or {}).get("eur"), price_eur_foil=(card.get("prices") or {}).get("eur_foil"),
    ).on_conflict_do_nothing(index_elements=["scryfall_id"]))
    return db.get(CardPrinting, printing_id)


@router.get("/search/cards")
async def search_cards(q: str = Query(min_length=1, max_length=500),
    mode: str = Query(default="vault", pattern="^(vault|scryfall)$"),
    page: int = Query(default=1, ge=1, le=10000),
    sort_by: str = Query(default="default", pattern="^(default|collector|mana|color|type|rarity|quantity|price)$"),
    sort_direction: str = Query(default="asc", pattern="^(asc|desc)$"),
    display_lang: str | None = Query(default=None, pattern="^(fr|en)$"),
    db: Session = Depends(get_db)):
    if mode == "scryfall":
        remote_order = {"default":"name", "collector":"set", "mana":"cmc", "color":"color", "rarity":"rarity", "price":"eur"}
        if sort_by not in remote_order:
            raise HTTPException(422, "Le tri par type ou quantité est disponible dans le mode Collection.")
        if sort_by == "default" and sort_direction == "asc":
            payload = await scryfall_page(q.strip(), page)
        else:
            payload = await scryfall_page(q.strip(), page, remote_order[sort_by], sort_direction)
        raw = payload.get("data", [])
        identities = [UUID(c["oracle_id"]) for c in raw if c.get("oracle_id")]
        owned = dict(db.execute(select(CardPrinting.oracle_id, func.sum(InventoryLine.quantity))
            .join(InventoryLine, InventoryLine.printing_id==CardPrinting.scryfall_id)
            .where(CardPrinting.oracle_id.in_(identities)).group_by(CardPrinting.oracle_id)).all())
        deck_counts = dict(db.execute(select(CardPrinting.oracle_id, func.sum(DeckCard.quantity))
            .join(DeckCard, DeckCard.printing_id==CardPrinting.scryfall_id)
            .where(CardPrinting.oracle_id.in_(identities)).group_by(CardPrinting.oracle_id)).all())
        ids = [UUID(c["id"]) for c in raw]
        exact = dict(db.execute(select(InventoryLine.printing_id, func.sum(InventoryLine.quantity))
            .where(InventoryLine.printing_id.in_(ids)).group_by(InventoryLine.printing_id)).all())
        local_cards = list(db.scalars(select(CardPrinting).where(CardPrinting.scryfall_id.in_(ids))))
        local_by_id = {str(c.scryfall_id): c for c in local_cards}
        names = localized_names(db, local_cards, display_lang)
        images = localized_images(db, local_cards, display_lang)
        cards = []
        for c in raw:
            image = c.get("image_uris") or next(iter(c.get("card_faces") or []), {}).get("image_uris") or {}
            local = local_by_id.get(c["id"])
            cards.append({"id":c["id"], "name":display_name(local, display_lang, names) if local else c.get("printed_name") or c["name"],
                "english_name":c["name"], "set_code":c["set"].upper(), "collector_number":c["collector_number"],
                "lang":c["lang"], "image_uri":display_image(local, images) if local else image.get("normal"), "price_eur":(c.get("prices") or {}).get("eur"),
                "price_eur_foil":(c.get("prices") or {}).get("eur_foil"), "finishes":c.get("finishes", ["nonfoil"]),
                "owned_quantity":int(owned.get(UUID(c["oracle_id"]),0)) if c.get("oracle_id") else int(exact.get(UUID(c["id"]),0)),
                "deck_quantity":int(deck_counts.get(UUID(c["oracle_id"]),0)) if c.get("oracle_id") else 0,
                "exact_quantity":int(exact.get(UUID(c["id"]),0))})
        return {"cards":cards, "has_more":payload.get("has_more",False), "page":page,
                "total":payload.get("total_cards",0),
                "total_pages":(payload.get("total_cards",0)+174)//175, "warnings":payload.get("warnings",[])}

    owned_printing = select(InventoryLine.printing_id)
    deck_printing = select(DeckCard.printing_id)
    # Restrict the candidate set before evaluating translated names or filters.
    candidates = owned_printing.union(deck_printing)
    statement = select(CardPrinting).where(
        CardPrinting.scryfall_id.in_(candidates), expression(q, "library"))
    total = cached(db, db.info.get("user_id"), ("search_count", q),
        lambda: db.scalar(select(func.count()).select_from(statement.subquery())) or 0)
    from .inventory_sort import RARITY_ORDER, collector_sort_key
    quantity = select(func.sum(InventoryLine.quantity)).where(
        InventoryLine.printing_id == CardPrinting.scryfall_id).correlate(CardPrinting).scalar_subquery()
    color_text = cast(CardPrinting.colors, String)
    mask = sum(case((color_text.contains('"' + color + '"'), 2 ** index), else_=0)
               for index, color in enumerate(("W", "U", "B", "R", "G")))
    color_rank = case((mask.in_((0, 1, 2, 4, 8, 16)), mask), else_=32 + mask)
    value = {"default":CardPrinting.name, "collector":func.lower(CardPrinting.collector_number),
             "mana":CardPrinting.cmc, "color":color_rank, "type":CardPrinting.type_line,
             "rarity":case(RARITY_ORDER, value=CardPrinting.rarity),
             "quantity":func.coalesce(quantity, 0), "price":CardPrinting.price_eur}[sort_by]
    ordered = value.desc() if sort_direction == "desc" else value.asc()
    if sort_by == "collector":
        keys = list(db.execute(statement.with_only_columns(
            CardPrinting.scryfall_id, CardPrinting.collector_number, CardPrinting.name)))
        keys.sort(key=lambda row: (collector_sort_key(row[1]), row[2], str(row[0])),
                  reverse=sort_direction == "desc")
        page_ids = [row[0] for row in keys[(page-1)*PAGE_SIZE:page*PAGE_SIZE]]
        rank = {key:index for index,key in enumerate(page_ids)}
        rows = list(db.scalars(statement.where(CardPrinting.scryfall_id.in_(page_ids))))
        rows.sort(key=lambda card: rank[card.scryfall_id])
    else:
        rows = db.scalars(statement.order_by(ordered.nulls_last(), CardPrinting.name, CardPrinting.scryfall_id)
            .offset((page-1)*PAGE_SIZE).limit(PAGE_SIZE)).all()
    has_more = page*PAGE_SIZE < total
    ids = [c.scryfall_id for c in rows]
    locations = {}
    for card_id, space_id, name, quantity in db.execute(
        select(InventoryLine.printing_id, StorageSpace.id, StorageSpace.name, func.sum(InventoryLine.quantity))
        .join(StorageSpace, InventoryLine.space_id==StorageSpace.id)
        .where(InventoryLine.printing_id.in_(ids)).group_by(InventoryLine.printing_id,StorageSpace.id,StorageSpace.name)):
        locations.setdefault(card_id, []).append({"type":"collection","id":str(space_id),"name":name,"quantity":quantity})
    for card_id, deck_id, name, quantity in db.execute(
        select(DeckCard.printing_id, Deck.id, Deck.name, func.sum(DeckCard.quantity))
        .join(Deck, DeckCard.deck_id==Deck.id)
        .where(DeckCard.printing_id.in_(ids)).group_by(DeckCard.printing_id,Deck.id,Deck.name)):
        locations.setdefault(card_id, []).append({"type":"deck","id":str(deck_id),"name":name,"quantity":quantity})
    names, images = localized_names(db, rows, display_lang), localized_images(db, rows, display_lang)
    cards = [{"id":str(c.scryfall_id), "name":display_name(c,display_lang,names),"english_name":c.name,
        "set_code":c.set_code.upper(),"collector_number":c.collector_number,"lang":c.lang,
        "image_uri":display_image(c,images),"price_eur":str(c.price_eur) if c.price_eur is not None else None,
        "price_eur_foil":str(c.price_eur_foil) if c.price_eur_foil is not None else None,
        "locations":locations.get(c.scryfall_id,[]),
        "owned_quantity":sum(x["quantity"] for x in locations.get(c.scryfall_id,[]) if x["type"]=="collection")}
        for c in rows]
    return {"cards":cards, "has_more":has_more, "page":page, "total":total, "total_pages":(total+PAGE_SIZE-1)//PAGE_SIZE, "warnings":[]}
