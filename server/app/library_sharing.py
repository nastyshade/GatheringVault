"""Opt-in public library. Only explicitly scoped, read-only rows leave this API."""
import json
import secrets
from uuid import UUID
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, func, case, cast, Text, or_
from sqlalchemy.orm import Session
from .auth import require_user
from .aggregate_cache import cached
from .db import get_db
from .models import LibraryShare, CollectionShare, StorageSpace, Deck, InventoryLine, DeckCard, CardPrinting, UserPreference, User
from .pricing import uses_manual_prices
from .sharing import digest, private, now

router = APIRouter()

class LibraryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(default="Bibliothèque partagée", min_length=1, max_length=120)
    theme: Literal["black-red", "black-green", "black-white", "black-blue", "red-white", "red-blue", "red-green", "blue-green", "blue-white", "green-white", "multicolor", "artifact"] = "black-red"
    enabled: bool = False
    all_collections: bool = False
    collection_ids: list[UUID] = Field(default_factory=list, max_length=500)
    deck_ids: list[UUID] = Field(default_factory=list, max_length=500)
    show_counts: bool = True
    show_value: bool = False

def settings(row):
    return {"title": row.title if row else "Bibliothèque partagée", "theme": row.theme if row else "black-red",
            "enabled": bool(row and row.enabled), "all_collections": bool(row and row.all_collections),
            "collection_ids": row.collection_ids if row else [], "deck_ids": row.deck_ids if row else [],
            "show_counts": row.show_counts if row else True, "show_value": bool(row and row.show_value),
            "token": row.token if row and row.enabled else None}

@router.get("/sharing")
def get_settings(response: Response, user: str = Depends(require_user), db: Session = Depends(get_db)):
    private(response)
    spaces = db.scalars(select(StorageSpace).order_by(StorageSpace.name)).all()
    decks = db.scalars(select(Deck).order_by(Deck.name)).all()
    legacy = db.execute(select(CollectionShare, StorageSpace.name).join(StorageSpace, StorageSpace.id == CollectionShare.space_id)).all()
    row = db.get(LibraryShare, UUID(user))
    value = settings(row)
    # Deleted selections should not prevent a later save.
    value["collection_ids"] = [s for s in value["collection_ids"] if s in {str(x.id) for x in spaces}]
    value["deck_ids"] = [s for s in value["deck_ids"] if s in {str(x.id) for x in decks}]
    return {**value, "collections": [{"id": str(s.id), "name": s.name, "cover_image": s.cover_image} for s in spaces],
            "decks": [{"id": str(d.id), "name": d.name, "cover_image": d.cover_image} for d in decks],
            "legacy": [{"id": str(s.space_id), "name": name} for s, name in legacy]}

@router.put("/sharing")
def save_settings(body: LibraryIn, response: Response, user: str = Depends(require_user), db: Session = Depends(get_db)):
    private(response)
    # One owner lock serializes initial creation, updates and token changes.
    db.scalar(select(User).where(User.id == UUID(user)).with_for_update())
    for model, ids in ((StorageSpace, body.collection_ids), (Deck, body.deck_ids)):
        owned = set(db.scalars(select(model.id).where(model.id.in_(ids))).all())
        if owned != set(ids):
            raise HTTPException(404, "Une collection ou un deck est introuvable dans votre compte.")
    if body.enabled and not (body.all_collections or body.collection_ids or body.deck_ids):
        raise HTTPException(400, "Sélectionnez au moins une collection ou un deck avant d’activer le partage.")
    row = db.get(LibraryShare, UUID(user))
    if row is None:
        row = LibraryShare(owner_id=UUID(user))
        db.add(row)
    for field in ("enabled", "all_collections", "show_counts", "show_value", "title", "theme"):
        setattr(row, field, getattr(body, field))
    row.collection_ids = list(dict.fromkeys(str(i) for i in body.collection_ids))
    row.deck_ids = list(dict.fromkeys(str(i) for i in body.deck_ids))
    if body.enabled and not row.token:
        row.token = secrets.token_urlsafe(32)
        row.token_hash = digest(row.token)
    if not body.enabled:
        row.token = row.token_hash = None  # Re-enabling creates a new link.
    row.updated_at = now()
    db.commit()
    return settings(row)

@router.post("/sharing/rotate")
def rotate(response: Response, user: str = Depends(require_user), db: Session = Depends(get_db)):
    private(response)
    db.scalar(select(User).where(User.id == UUID(user)).with_for_update())
    row = db.get(LibraryShare, UUID(user))
    if not row or not row.enabled:
        raise HTTPException(400, "Activez d’abord le partage.")
    row.token = secrets.token_urlsafe(32)
    row.token_hash, row.updated_at = digest(row.token), now()
    db.commit()
    return settings(row)

class LibraryQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=40, max_length=100)
    kind: Literal["collections", "decks"] = "collections"
    resource_id: UUID | None = None
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=40, ge=1, le=100)
    query: str = Field(default="", max_length=120)
    card_type: Literal["", "Creature", "Instant", "Sorcery", "Enchantment", "Artifact", "Land", "Planeswalker", "Battle"] = ""
    creature_type: str = Field(default="", max_length=100)
    color: Literal["", "W", "U", "B", "R", "G", "C"] = ""
    mana: float | None = Field(default=None, ge=0, le=1000000)

def card_query(kind, manual):
    if kind == "collections":
        line = InventoryLine
        market = case((line.finish.in_(["foil", "etched"]), CardPrinting.price_eur_foil), else_=CardPrinting.price_eur)
        price = func.coalesce(line.manual_price, market) if manual else market
        value = func.coalesce(price, 0) * line.quantity
        missing = case((price.is_(None), line.quantity), else_=0)
        resource, language, finish, foil = line.space_id, line.lang, line.finish, case((line.finish.in_(["foil", "etched"]), line.quantity), else_=0)
    else:
        line = DeckCard
        foil = func.coalesce(line.foil_quantity, 0)
        normal = line.quantity - foil
        value = normal * func.coalesce(CardPrinting.price_eur, 0) + foil * func.coalesce(CardPrinting.price_eur_foil, 0)
        missing = case((CardPrinting.price_eur.is_(None), normal), else_=0) + case((CardPrinting.price_eur_foil.is_(None), foil), else_=0)
        resource, language, finish = line.deck_id, CardPrinting.lang, case((foil == line.quantity, "foil"), (foil > 0, "mixed"), else_="normal")
    return select(line.id.label("id"), line.printing_id.label("printing_id"), resource.label("resource_id"),
                  line.quantity.label("quantity"), language.label("lang"), finish.label("finish"), foil.label("foil_quantity"),
                  CardPrinting.name, CardPrinting.printed_name, CardPrinting.image_uri, CardPrinting.set_code,
                  CardPrinting.collector_number, CardPrinting.type_line, CardPrinting.cmc, CardPrinting.colors,
                  CardPrinting.creature_types, value.label("value"), missing.label("missing")
                  ).join(CardPrinting, CardPrinting.scryfall_id == line.printing_id)

def totals(db, query, counts, prices):
    sub = query.subquery()
    row = db.execute(select(func.count(func.distinct(sub.c.printing_id)), func.coalesce(func.sum(sub.c.quantity), 0),
                            func.coalesce(func.sum(sub.c.value), 0), func.coalesce(func.sum(sub.c.missing), 0))).one()
    result = {}
    if counts:
        result.update(unique_cards=row[0], total_cards=row[1])
    if prices:
        result.update(total_value=str(round(row[2], 2)), unpriced_quantity=row[3])
    return result

def as_list(value):
    if isinstance(value, str):
        try: value = json.loads(value)
        except ValueError: return []
    return value if isinstance(value, list) else []


def filter_options(db, query):
    facet = query.subquery()
    options = db.execute(select(facet.c.cmc, cast(facet.c.creature_types, Text)).distinct()).all()
    return {
        "mana_values": sorted({float(mana) for mana, _ in options if mana is not None}),
        "creature_types": sorted({subtype for _, values in options for subtype in as_list(values)}),
    }

@router.post("/public/library")
def public_library(body: LibraryQuery, response: Response, db: Session = Depends(get_db)):
    private(response)
    share = db.scalar(select(LibraryShare).where(LibraryShare.token_hash == digest(body.token), LibraryShare.enabled.is_(True)))
    legacy = None
    if not share:
        legacy = db.scalar(select(CollectionShare).where(CollectionShare.token_hash == digest(body.token)))
        if not legacy:
            raise HTTPException(404, "Ce partage est indisponible ou a été désactivé.")
        db.info.update(tenant_required=True, public_space_id=legacy.space_id)
        space = db.get(StorageSpace, legacy.space_id)
        if not space: raise HTTPException(404, "Ce partage est indisponible.")
        owner, counts, prices = space.owner_id, True, legacy.show_prices
    else:
        owner, counts, prices = share.owner_id, share.show_counts, share.show_value
        db.info.update(tenant_required=True, public_owner_id=owner,
                       public_all_collections=share.all_collections,
                       public_space_ids=[UUID(i) for i in share.collection_ids],
                       public_deck_ids=[UUID(i) for i in share.deck_ids])
    spaces = db.scalars(select(StorageSpace).order_by(StorageSpace.name)).all()
    decks = db.scalars(select(Deck).order_by(Deck.name)).all()
    resources = spaces if body.kind == "collections" else decks
    if body.resource_id and body.resource_id not in {r.id for r in resources}:
        raise HTTPException(404, "Cet élément n’est pas partagé.")
    pref = db.get(UserPreference, owner)
    manual = uses_manual_prices(db, str(owner)) if prices else False
    scope = (tuple(space.id for space in spaces), tuple(deck.id for deck in decks))
    # Use the authorized resource IDs to drive index scans by collection or deck.
    # The public session's ownership guards still apply to every query.
    queries = {
        "collections": card_query("collections", manual).where(InventoryLine.space_id.in_(scope[0])),
        "decks": card_query("decks", manual).where(DeckCard.deck_id.in_(scope[1])),
    }
    stats = cached(db, owner, ("shared_totals", scope, counts, prices, manual), lambda: {
        kind: totals(db, q, counts, prices) for kind, q in queries.items()
    }) if counts or prices else {kind: {} for kind in queries}
    query = queries[body.kind]
    resource_col = InventoryLine.space_id if body.kind == "collections" else DeckCard.deck_id
    if body.resource_id:
        query = query.where(resource_col == body.resource_id)
    # Facets come only from this authorized scope, before text/type filters.
    filters = cached(db, owner, ("shared_filters", scope, body.kind, body.resource_id), lambda: filter_options(db, query))
    if body.query.strip():
        term = body.query.strip()
        query = query.where(or_(CardPrinting.name.icontains(term, autoescape=True), CardPrinting.printed_name.icontains(term, autoescape=True)))
    if body.card_type:
        query = query.where(CardPrinting.type_line.icontains(body.card_type, autoescape=True))
    if body.creature_type:
        query = query.where(cast(CardPrinting.creature_types, Text).icontains(json.dumps(body.creature_type, ensure_ascii=False), autoescape=True))
    if body.color == "C":
        query = query.where(cast(CardPrinting.colors, Text) == "[]")
    elif body.color:
        query = query.where(cast(CardPrinting.colors, Text).contains('"' + body.color + '"', autoescape=True))
    if body.mana is not None:
        query = query.where(CardPrinting.cmc == body.mana)
    rows = db.execute(query.order_by(CardPrinting.name, query.selected_columns.id).offset(body.offset).limit(body.limit+1)).mappings().all()
    cards = []
    for row in rows[:body.limit]:
        card = {key: row[key] for key in ("name", "image_uri", "set_code", "collector_number", "quantity", "lang", "finish", "foil_quantity", "type_line", "colors")}
        card.update(id=str(row["id"]), resource_id=str(row["resource_id"]), cmc=float(row["cmc"]) if row["cmc"] is not None else None)
        if not pref or pref.card_language != "en":
            card["name"] = row["printed_name"] or row["name"]
        if prices:
            card.update(total_value=str(round(row["value"], 2)), unpriced_quantity=row["missing"])
        cards.append(card)
    return {"name": share.title if share else "Bibliothèque partagée",
            "theme": share.theme if share else "black-red",
            "show_counts": counts, "show_value": prices, "stats": stats,
            "collections": [{"id": str(s.id), "name": s.name, "cover_image": s.cover_image} for s in spaces],
            "decks": [{"id": str(d.id), "name": d.name, "cover_image": d.cover_image} for d in decks],
            "cards": cards, "has_more": len(rows) > body.limit,
            "filters": filters, "legacy": bool(legacy)}
