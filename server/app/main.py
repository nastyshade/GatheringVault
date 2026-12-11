from contextlib import asynccontextmanager
from datetime import datetime
from typing import Literal
from .inventory_sort import collector_sort_key, inventory_order
from .inventory_facets import InventoryFacet, inventory_facet_conditions
from uuid import UUID, uuid5

from fastapi import FastAPI, Depends, File, HTTPException, Query, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import case, delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
import httpx

from .auth import require_user, token, verify_password
from .tags import router as tags_router
from .aggregate_cache import cached
from .inventory_edit import router as inventory_edit_router
from .settings import router as settings_router
from .scoped_exports import router as scoped_exports_router
from .migrations import upgrade_database
from .sharing import router as sharing_router
from .library_sharing import router as library_sharing_router
from .avatar import router as avatar_router
from .deck_pricing import line_value, total_value
from .deck_stock import router as deck_stock_router, stock_map, reserved, resize, add_from_inventory, ensure_all_deck_cards_allocated
from .library_search import router as library_search_router
from .search_page import router as search_page_router
from .locations import router as locations_router
from .collection_cover import router as collection_cover_router
from .collection_tools import router as collection_tools_router
from .price_history import router as price_history_router
from .search_filters import card_name_condition, search_conditions
from .card_display import display_image, localized_images, localized_names, display_name
from .account_management import router as account_management_router
from .decklist_import import router as decklist_import_router
from .import_drafts import router as import_drafts_router
from .manabox_import import router as manabox_import_router
from .sets import router as sets_router
from .pricing import effective_unit_price, uses_manual_prices, inventory_unit_price
from .quotas import check_quota
from .version import APP_VERSION
from decimal import Decimal, InvalidOperation
from .db import engine, get_db
from .models import CardPrinting, Deck, DeckAllocation, DeckCard, InventoryLine, ScanOperation, StorageSpace, User, UserPreference, utc_now_naive
from .schemas import BulkDeckCardIn, DeckCardIn, DeckCommander, DeckIn, DeckUpdate, InventoryAdd, LoginIn, ProfileIn, QuantityIn, SpaceIn, SpaceOut, SpaceUpdate


@asynccontextmanager
async def life(app: FastAPI):
    upgrade_database(engine)
    ensure_all_deck_cards_allocated(engine)
    yield


app = FastAPI(title="GatheringVault API", version=APP_VERSION, lifespan=life)
app.include_router(inventory_edit_router)
app.include_router(tags_router)
app.include_router(settings_router)
app.include_router(scoped_exports_router)
app.include_router(sharing_router)
app.include_router(library_sharing_router)
app.include_router(avatar_router)
app.include_router(deck_stock_router)
app.include_router(library_search_router)
app.include_router(search_page_router)
app.include_router(locations_router)
app.include_router(collection_cover_router)
app.include_router(collection_tools_router)
app.include_router(price_history_router)
app.include_router(account_management_router)
app.include_router(decklist_import_router)
app.include_router(import_drafts_router)
app.include_router(manabox_import_router)
app.include_router(sets_router)

@app.middleware("http")
async def no_private_cache(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/auth/login")
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(func.lower(User.username) == body.username.lower()))
    if not user or user.disabled or not verify_password(user.password_hash, body.password):
        raise HTTPException(401, "Identifiants incorrects")
    user.last_login_at = utc_now_naive()
    session = token(str(user.id), user.session_version or 0)
    db.commit()
    response.set_cookie(
        "gv_session",
        session,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=86400,
    )
    return {"ok": True, "username": user.username}


@app.get("/auth/me")
def me(user_id: str = Depends(require_user), db: Session = Depends(get_db)):
    user = db.get(User, UUID(user_id))
    if not user:
        raise HTTPException(401, "Utilisateur introuvable")
    return {"id": str(user.id), "username": user.username}


@app.post("/auth/logout")
def logout(response: Response):
    response.delete_cookie("gv_session")
    return {"ok": True}


@app.get(
    "/spaces",
    response_model=list[SpaceOut],
    dependencies=[Depends(require_user)],
)
def list_spaces(db: Session = Depends(get_db), user_id: str = Depends(require_user)):
    manual = uses_manual_prices(db, user_id)
    summaries = (
        select(
            InventoryLine.space_id.label("space_id"),
            func.count(func.distinct(func.coalesce(CardPrinting.oracle_id, CardPrinting.scryfall_id))).label("unique_cards"),
            func.sum(InventoryLine.quantity).label("quantity"),
            func.sum(InventoryLine.quantity * inventory_unit_price(manual)).label("value"),
            func.min(CardPrinting.image_uri).label("automatic_cover"),
            func.max(InventoryLine.updated_at).label("inventory_updated_at"),
        )
        .select_from(InventoryLine)
        .join(CardPrinting, InventoryLine.printing_id == CardPrinting.scryfall_id)
        .group_by(InventoryLine.space_id)
        .subquery()
    )
    rows = db.execute(
        select(StorageSpace, summaries.c.unique_cards, summaries.c.quantity, summaries.c.value, summaries.c.automatic_cover, summaries.c.inventory_updated_at)
        .outerjoin(summaries, summaries.c.space_id == StorageSpace.id)
        .order_by(StorageSpace.position, StorageSpace.id)
    )
    result = []
    for space, unique_cards, total_cards, total_value, automatic_cover, inventory_updated_at in rows:
        result.append(
            {
                "id": space.id,
                "name": space.name,
                "color": space.color,
                "note": space.note,
                "cover_image": space.cover_image or automatic_cover,
                "custom_cover_image": space.cover_image,
                "position": space.position,
                "archived": space.archived,
                "created_at": space.created_at,
                "updated_at": max(space.created_at, space.updated_at or space.created_at, inventory_updated_at or space.created_at),
                "unique_cards": unique_cards or 0,
                "total_cards": total_cards or 0,
                "total_value": float(round(total_value or 0, 2)),
            }
        )
    return result


@app.post(
    "/spaces",
    response_model=SpaceOut,
    dependencies=[Depends(require_user)],
)
def create_space(body: SpaceIn, db: Session = Depends(get_db)):
    check_quota(db, "max_collections")
    item = StorageSpace(
        **body.model_dump(),
        position=db.query(StorageSpace).count(),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@app.put(
    "/spaces/{space_id}",
    response_model=SpaceOut,
    dependencies=[Depends(require_user)],
)
def update_space(space_id: UUID, body: SpaceUpdate, db: Session = Depends(get_db)):
    space = db.get(StorageSpace, space_id)
    if not space:
        raise HTTPException(404, "Collection introuvable")
    duplicate = db.scalar(
        select(StorageSpace.id).where(
            func.lower(StorageSpace.name) == body.name.strip().lower(),
            StorageSpace.id != space_id,
        )
    )
    if duplicate:
        raise HTTPException(409, "Une autre collection porte déjà ce nom.")
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(space, key, value)
    space.name = space.name.strip()
    db.commit()
    db.refresh(space)
    return space


@app.get("/catalog/search", dependencies=[Depends(require_user)])
def search_catalog(
    q: str = Query(min_length=2, max_length=120),
    limit: int = Query(default=24, ge=1, le=100),
    set_code: str | None = Query(default=None, max_length=12),
    collector_number: str | None = Query(default=None, max_length=32),
    lang: str | None = Query(default=None, max_length=8),
    display_lang: str | None = Query(default=None, pattern="^(fr|en)$"),
    db: Session = Depends(get_db),
):
    statement = select(CardPrinting).where(*search_conditions(q, "scryfall"))
    if set_code:
        statement = statement.where(CardPrinting.set_code.ilike(set_code.strip()))
    if collector_number:
        statement = statement.where(
            CardPrinting.collector_number.ilike(collector_number.strip())
        )
    if lang:
        statement = statement.where(CardPrinting.lang.ilike(lang.strip()))

    rows = db.scalars(
        statement.order_by(CardPrinting.name, CardPrinting.set_code).limit(limit)
    ).all()

    images = localized_images(db, rows, display_lang)
    names = localized_names(db, rows, display_lang)
    return [
        {
            "id": str(card.scryfall_id),
            "name": display_name(card, display_lang, names),
            "english_name": card.name,
            "set_code": card.set_code.upper(),
            "collector_number": card.collector_number,
            "lang": card.lang,
            "image_uri": display_image(card, images),
            "price_eur": str(card.price_eur) if card.price_eur is not None else None,
            "price_eur_foil": (
                str(card.price_eur_foil) if card.price_eur_foil is not None else None
            ),
        }
        for card in rows
    ]


@app.get("/dashboard", dependencies=[Depends(require_user)])
def dashboard(db: Session = Depends(get_db), user_id: str = Depends(require_user)):
    return cached(db, user_id, "dashboard", lambda: dashboard_snapshot(db, user_id))


def dashboard_snapshot(db, user_id):
    unit_price = inventory_unit_price(uses_manual_prices(db, user_id))
    total, distinct, estimated_value = db.execute(
        select(
            func.coalesce(func.sum(InventoryLine.quantity), 0),
            func.count(func.distinct(func.coalesce(CardPrinting.oracle_id, CardPrinting.scryfall_id))),
            func.coalesce(func.sum(InventoryLine.quantity * unit_price), 0),
        )
        .select_from(InventoryLine)
        .join(CardPrinting, InventoryLine.printing_id == CardPrinting.scryfall_id)
    ).one()
    return {
        "total_cards": int(total or 0),
        "estimated_value": round(float(estimated_value or 0), 2),
        "distinct_printings": int(distinct or 0),
        "spaces": db.scalar(select(func.count(StorageSpace.id))) or 0,
        "catalog_printings": cached(db, None, "catalog_printings", lambda: db.scalar(
            select(func.count(CardPrinting.scryfall_id)),
        ) or 0),
    }


@app.post("/inventory/add", dependencies=[Depends(require_user)])
async def add_inventory(body: InventoryAdd, db: Session = Depends(get_db)):
    if not db.get(StorageSpace, body.space_id):
        raise HTTPException(404, "Collection introuvable")
    from .search_page import ensure_catalog_printing
    await ensure_catalog_printing(db, body.printing_id)
    accepted = db.execute(
        insert(ScanOperation)
        .values(id=uuid5(db.info["user_id"], str(body.operation_id)))
        .on_conflict_do_nothing()
        .returning(ScanOperation.id)
    ).scalar_one_or_none()
    if accepted is None:
        db.rollback()
        return {
            "ok": True,
            "operation_id": body.operation_id,
            "duplicate": True,
        }

    check_quota(db, "max_cards", body.quantity)
    db.execute(
        insert(InventoryLine)
        .values(
            printing_id=body.printing_id,
            space_id=body.space_id,
            lang=body.lang,
            finish=body.finish,
            quantity=body.quantity,
        )
        .on_conflict_do_update(
            constraint="uq_inventory_exact",
            set_={"quantity": InventoryLine.quantity + body.quantity},
        )
    )
    db.commit()
    return {
        "ok": True,
        "operation_id": body.operation_id,
        "duplicate": False,
    }

def _creature_types_from_scryfall(card: dict) -> list[str]:
    type_lines = [card.get("type_line") or ""]
    type_lines.extend(face.get("type_line") or "" for face in card.get("card_faces") or [])
    result = set()
    for type_line in type_lines:
        for face_line in type_line.split(" // "):
            if "Creature" not in face_line or " — " not in face_line:
                continue
            subtypes = face_line.split(" — ", 1)[1]
            result.update(part.strip() for part in subtypes.split() if part.strip())
    return sorted(result)


@app.get("/spaces/{space_id}/card-filters", dependencies=[Depends(require_user)])
async def collection_card_filters(space_id: UUID, db: Session = Depends(get_db)):
    cards = db.scalars(
        select(CardPrinting)
        .join(InventoryLine, InventoryLine.printing_id == CardPrinting.scryfall_id)
        .where(InventoryLine.space_id == space_id if space_id is not None else True)
        .distinct()
    ).all()
    missing = [card for card in cards if card.type_line is None or card.cmc is None]
    if missing and space_id is not None:
        import asyncio
        by_id = {str(card.scryfall_id): card for card in missing}
        headers = {
            "User-Agent": "GatheringVault/1.0 (private collection manager)",
            "Accept": "application/json;q=0.9,*/*;q=0.8",
        }
        try:
            async with httpx.AsyncClient(timeout=15.0, headers=headers) as client:
                for start in range(0, len(missing), 75):
                    batch = missing[start:start + 75]
                    response = await client.post(
                        "https://api.scryfall.com/cards/collection",
                        json={"identifiers": [{"id": str(card.scryfall_id)} for card in batch]},
                    )
                    if response.status_code != 200:
                        break
                    for payload in response.json().get("data", []):
                        card = by_id.get(payload.get("id", ""))
                        if not card:
                            continue
                        card.type_line = payload.get("type_line")
                        card.cmc = payload.get("cmc")
                        card.creature_types = _creature_types_from_scryfall(payload)
                    if start + 75 < len(missing):
                        await asyncio.sleep(0.12)
            db.commit()
        except (httpx.HTTPError, ValueError):
            db.rollback()
    creature_types = sorted({subtype for card in cards for subtype in (card.creature_types or [])})
    mana_values = sorted({int(card.cmc) for card in cards if card.cmc is not None and float(card.cmc).is_integer()})
    variants = db.execute(select(InventoryLine.lang, InventoryLine.finish, InventoryLine.condition)
                          .where(InventoryLine.space_id == space_id if space_id is not None else True).distinct()).all()
    return {"creature_types": creature_types, "mana_values": mana_values,
            "languages": sorted({lang for lang, _, _ in variants}),
            "finishes": sorted({finish for _, finish, _ in variants}),
            "conditions": sorted({condition for _, _, condition in variants})}

@app.get("/inventory/card-filters", dependencies=[Depends(require_user)])
async def all_collection_card_filters(db: Session = Depends(get_db)):
    return await collection_card_filters(None, db)

@app.get("/inventory", dependencies=[Depends(require_user)])
def inventory(
    space_id: UUID | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    display_lang: str | None = Query(default=None, pattern="^(fr|en)$"),
    q: str | None = Query(default=None, max_length=120),
    card_type: str | None = Query(default=None, pattern="^(creature|sorcery|instant|enchantment)$"),
    creature_type: str | None = Query(default=None, max_length=80),
    cmc: int | None = Query(default=None, ge=0, le=30),
    sort_by: Literal["default", "mana", "color", "type", "quantity", "price", "collector", "rarity"] = "default",
    sort_direction: Literal["asc", "desc"] = "asc",
    db: Session = Depends(get_db),
    user_id: str = Depends(require_user),
):
    manual = uses_manual_prices(db, user_id)
    query = inventory_query(space_id, q, card_type, creature_type, cmc)
    query = query.order_by(*inventory_order(sort_by, sort_direction, manual)).offset(offset).limit(limit)
    return inventory_rows(db, query, display_lang, manual)


def inventory_query(space_id, q, card_type, creature_type, cmc):
    query = (
        select(InventoryLine, CardPrinting, StorageSpace)
        .join(CardPrinting, InventoryLine.printing_id == CardPrinting.scryfall_id)
        .join(StorageSpace, InventoryLine.space_id == StorageSpace.id)
    )
    if space_id:
        query = query.where(InventoryLine.space_id == space_id)
    if q and q.strip():
        query = query.where(card_name_condition(q.strip()))
    type_names = {
        "creature": "Creature", "sorcery": "Sorcery",
        "instant": "Instant", "enchantment": "Enchantment",
    }
    if card_type:
        query = query.where(CardPrinting.type_line.ilike(f"%{type_names[card_type]}%"))
    if creature_type:
        query = query.where(CardPrinting.type_line.ilike(f"%{creature_type.strip()}%"))
    if cmc is not None:
        query = query.where(CardPrinting.cmc == cmc)
    return query


def inventory_rows(db, query, display_lang, manual):
    rows = db.execute(query).all()
    allocations = stock_map(db, [line.id for line, _, _ in rows])
    images = localized_images(db, (card for _, card, _ in rows), display_lang)
    display_names = {}
    if display_lang == "fr":
        oracle_ids = {card.oracle_id for _, card, _ in rows if card.oracle_id}
        if oracle_ids:
            translations = db.scalars(
                select(CardPrinting).where(
                    CardPrinting.oracle_id.in_(oracle_ids),
                    CardPrinting.lang == "fr",
                )
            ).all()
            for translated in translations:
                translated_name = translated.printed_name or translated.name
                display_names.setdefault(translated.oracle_id, translated_name)
                display_names[(translated.oracle_id, translated.set_code.lower(), translated.collector_number)] = translated_name
    return [
        {
            "id": str(line.id),
            "printing_id": str(card.scryfall_id),
            "oracle_id": str(card.oracle_id) if card.oracle_id else None,
            "name": (card.name if display_lang == "en" else display_names.get((card.oracle_id, card.set_code.lower(), card.collector_number)) or display_names.get(card.oracle_id) or card.printed_name or card.name),
            "english_name": card.name,
            "set_code": card.set_code.upper(),
            "collector_number": card.collector_number,
            "lang": line.lang,
            "finish": line.finish,
            "condition": line.condition,
            "misprint": line.misprint,
            "altered": line.altered,
            "source_added_at": line.source_added_at.isoformat() if line.source_added_at else None,
            "source_data": line.source_data,
            "quantity": line.quantity,
            "reserved_quantity": allocations.get(line.id, 0),
            "available_quantity": line.quantity - allocations.get(line.id, 0),
            "space_id": str(space.id),
            "space_name": space.name,
            "image_uri": display_image(card, images),
            "original_image_uri": card.image_uri,
            "manual_price": str(line.manual_price) if line.manual_price is not None else None,
            "unit_price": str(price) if price is not None else None,
        }
        for line, card, space in rows
        for price in (effective_unit_price(line, card, manual),)
    ]


@app.get("/inventory/grouped", dependencies=[Depends(require_user)])
def grouped_inventory(
    space_id: UUID | None = None,
    limit: int = Query(default=40, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    display_lang: str | None = Query(default=None, pattern="^(fr|en)$"),
    q: str | None = Query(default=None, max_length=120),
    card_type: str | None = Query(default=None, pattern="^(creature|sorcery|instant|enchantment)$"),
    creature_type: str | None = Query(default=None, max_length=80),
    cmc: int | None = Query(default=None, ge=0, le=30),
    sort_by: Literal["default", "mana", "color", "type", "quantity", "price", "collector", "rarity"] = "default",
    sort_direction: Literal["asc", "desc"] = "asc",
    db: Session = Depends(get_db), user_id: str = Depends(require_user),
    paging: Literal["offset", "cursor"] = "offset",
    cursor: str | None = Query(default=None, max_length=80),
    facet: InventoryFacet | None = None,
    facet_value: str | None = Query(default=None, min_length=1, max_length=100),
    physical_lang: str | None = Query(default=None, max_length=8),
    finish: str | None = Query(default=None, max_length=16),
    condition: str | None = Query(default=None, max_length=24),
    available_only: bool = False,
):
    query = inventory_query(space_id, q, card_type, creature_type, cmc)
    if facet and facet_value:
        query = query.where(*inventory_facet_conditions(facet, facet_value))
    for field, value in ((InventoryLine.lang, physical_lang), (InventoryLine.finish, finish), (InventoryLine.condition, condition)):
        if value:
            query = query.where(field == value)
    if available_only:
        allocated = (select(func.coalesce(func.sum(DeckAllocation.quantity), 0))
                     .where(DeckAllocation.inventory_line_id == InventoryLine.id)
                     .correlate(InventoryLine).scalar_subquery())
        identity = func.coalesce(CardPrinting.oracle_id, CardPrinting.scryfall_id)
        available = query.with_only_columns(identity).where(InventoryLine.quantity > allocated).correlate(None)
        query = query.where(identity.in_(available))
    manual = uses_manual_prices(db, user_id)
    if paging == "cursor":
        if sort_by != "default" or offset:
            raise HTTPException(422, "La pagination par curseur utilise l’ordre par défaut.")
        exact, next_cursor = latest_inventory_page(db, query, display_lang, manual, cursor, limit)
    else:
        sorted_query = query.order_by(*inventory_order(sort_by, sort_direction, manual))
        exact = []
        while True:
            batch = inventory_rows(db, sorted_query.offset(len(exact)).limit(1000), display_lang, manual)
            exact.extend(batch)
            if len(batch) < 1000:
                break
    groups={}
    for line in exact:
        key=line.get("oracle_id") or line["printing_id"]
        group=groups.get(key)
        if not group:
            group={**line,"id":key,"variants":[],"quantity":0,"reserved_quantity":0,"available_quantity":0,"variant_count":0,"total_value":0.0,"priced_quantity":0}
            groups[key]=group
        group["variants"].append(line);group["variant_count"]+=1
        group["quantity"]+=line["quantity"]
        group["reserved_quantity"]+=line.get("reserved_quantity",0)
        group["available_quantity"]+=line.get("available_quantity",line["quantity"])
        if line["unit_price"] is not None:
            group["priced_quantity"] += line["quantity"]
            group["total_value"] += float(line["unit_price"]) * line["quantity"]
    result=list(groups.values())
    for group in result:
        group["unit_price"]=str(round(group["total_value"]/group["quantity"],2) if group["quantity"] else 0)
        spaces={variant["space_name"] for variant in group["variants"]}
        group["space_name"]=next(iter(spaces)) if len(spaces)==1 else f"{len(spaces)} collections"
    if sort_by == "quantity":
        result.sort(key=lambda item: item["quantity"], reverse=sort_direction == "desc")
    elif sort_by == "price":
        result.sort(key=lambda item: float(item["unit_price"]), reverse=sort_direction == "desc")
    elif sort_by == "collector":
        for group in result:
            representative = min(
                group["variants"],
                key=lambda item: (collector_sort_key(item["collector_number"]), item["set_code"], item["id"]),
            )
            for key in (
                "printing_id", "name", "english_name", "set_code", "collector_number",
                "lang", "finish", "condition", "misprint", "altered", "image_uri",
                "manual_price", "source_added_at", "source_data",
            ):
                group[key] = representative.get(key)
        result.sort(
            key=lambda item: (collector_sort_key(item["collector_number"]), item["set_code"], item["name"]),
            reverse=sort_direction == "desc",
        )
    if paging == "cursor":
        return {"items": result, "next_cursor": next_cursor}
    return result[offset:offset+limit]


def latest_inventory_page(db, query, display_lang, manual, cursor, limit):
    key = func.coalesce(CardPrinting.oracle_id, CardPrinting.scryfall_id)
    order = inventory_order()
    ranked = query.with_only_columns(
        key.label("group_id"), InventoryLine.id.label("line_id"), InventoryLine.updated_at,
        func.row_number().over(partition_by=key, order_by=order).label("rank"),
    ).subquery()
    page = select(ranked.c.group_id, ranked.c.line_id, ranked.c.updated_at).where(ranked.c.rank == 1)
    if cursor is not None:
        try:
            stamp, identifier = cursor.split("|", 1)
            time = datetime.fromisoformat(stamp)
            if time.tzinfo is not None:
                raise ValueError
            identifier = UUID(identifier)
        except ValueError:
            raise HTTPException(422, "Le curseur de cet inventaire est invalide.") from None
        page = page.where(or_(ranked.c.updated_at < time, (ranked.c.updated_at == time) & (ranked.c.line_id > identifier)))
    rows = db.execute(page.order_by(ranked.c.updated_at.desc(), ranked.c.line_id).limit(limit + 1)).all()
    if not rows:
        return [], None
    last = rows[min(len(rows), limit) - 1]
    next_cursor = f"{last.updated_at.isoformat()}|{last.line_id}" if len(rows) > limit else None
    exact = inventory_rows(db, query.where(key.in_([row.group_id for row in rows[:limit]])).order_by(*order), display_lang, manual)
    return exact, next_cursor


@app.get("/export/inventory.csv", dependencies=[Depends(require_user)])
def export_inventory(db: Session = Depends(get_db)):
    from .scoped_exports import export_added_at
    import csv
    import io
    from fastapi.responses import StreamingResponse

    rows = db.execute(
        select(InventoryLine, CardPrinting, StorageSpace)
        .join(CardPrinting, InventoryLine.printing_id == CardPrinting.scryfall_id)
        .join(StorageSpace, InventoryLine.space_id == StorageSpace.id)
        .order_by(StorageSpace.name, CardPrinting.name)
    ).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["scryfall_id", "nom", "extension", "numero", "langue",
         "finition", "quantite", "espace", "rarete", "date_ajout"]
    )
    for line, card, space in rows:
        writer.writerow(
            [card.scryfall_id, card.printed_name or card.name, card.set_code,
             card.collector_number, line.lang, line.finish,
             line.quantity, space.name, card.rarity, export_added_at(line)]
        )
    response = StreamingResponse(
        iter([output.getvalue()]), media_type="text/csv; charset=utf-8"
    )
    response.headers["Content-Disposition"] = (
        'attachment; filename="gatheringvault-inventaire.csv"'
    )
    return response


@app.get("/decks", dependencies=[Depends(require_user)])
def list_decks(db: Session = Depends(get_db), display_lang: str | None = Query(default=None, pattern="^(fr|en)$")):
    result = []
    automatic_covers = []
    for deck in db.scalars(select(Deck).order_by(Deck.name)).all():
        rows = db.execute(
            select(DeckCard, CardPrinting)
            .join(CardPrinting, DeckCard.printing_id == CardPrinting.scryfall_id)
            .where(DeckCard.deck_id == deck.id)
        ).all()
        cover_card = next((card for _, card in rows if card.image_uri), None) if not deck.cover_image else None
        automatic_covers.append(cover_card)
        result.append({
            "id": str(deck.id),
            "name": deck.name,
            "format": deck.format,
            "description": deck.description,
            "note": deck.note,
            "cover_image": deck.cover_image,
            "custom_cover_image": deck.cover_image,
            "box_colors": deck.box_colors,
            "total_cards": sum(line.quantity for line, _ in rows),
            **total_value(rows),
        })
    images = localized_images(db, (card for card in automatic_covers if card is not None), display_lang)
    for entry, card in zip(result, automatic_covers):
        if card is not None:
            entry['cover_image'] = display_image(card, images)
    return result


@app.post("/decks", dependencies=[Depends(require_user)])
def create_deck(body: DeckIn, db: Session = Depends(get_db)):
    check_quota(db, "max_decks")
    deck = Deck(**body.model_dump())
    db.add(deck)
    db.commit()
    db.refresh(deck)
    return {
        "id": str(deck.id),
        "name": deck.name,
        "format": deck.format,
        "description": deck.description, "cover_image": deck.cover_image,
        "box_colors": deck.box_colors,
        "note": deck.note,
    }

@app.delete("/spaces/{space_id}", dependencies=[Depends(require_user)])
def delete_space(space_id: UUID, confirmation: str | None = Query(default=None), db: Session = Depends(get_db)):
    space = db.get(StorageSpace, space_id)
    if not space:
        raise HTTPException(404, "Collection introuvable")
    if confirmation != space.name:
        raise HTTPException(400, "Saisissez exactement le nom de la collection pour confirmer sa suppression.")
    line_ids = list(db.scalars(select(InventoryLine.id).where(InventoryLine.space_id == space_id)))
    if line_ids:
        affected_cards = set(db.scalars(
            select(DeckAllocation.deck_card_id).where(DeckAllocation.inventory_line_id.in_(line_ids))
        ))
        db.execute(delete(DeckAllocation).where(DeckAllocation.inventory_line_id.in_(line_ids)))
        db.flush()
        db.execute(delete(InventoryLine).where(InventoryLine.id.in_(line_ids)))
        if affected_cards:
            db.execute(
                DeckCard.__table__.update()
                .where(DeckCard.id.in_(affected_cards))
                .values(inventory_missing=True)
            )
    db.delete(space); db.commit()
    return {"ok": True, "deleted_cards": len(line_ids)}


_SCRYFALL_DETAIL_CACHE: dict[str, dict] = {}


@app.get("/catalog/{printing_id}")
async def card_detail(printing_id: UUID, display_lang: str | None = Query(default=None, pattern="^(fr|en)$"), db: Session = Depends(get_db), user_id: str = Depends(require_user)):
    card = db.get(CardPrinting, printing_id)
    if not card:
        from .search_page import ensure_catalog_printing
        card = await ensure_catalog_printing(db, printing_id)
        db.commit()
    detail_card = card
    if display_lang == "fr" and card.lang != "fr" and card.oracle_id:
        translated = db.scalar(
            select(CardPrinting)
            .where(CardPrinting.oracle_id == card.oracle_id, CardPrinting.lang == "fr")
            .order_by(
                (CardPrinting.set_code == card.set_code).desc(),
                (CardPrinting.collector_number == card.collector_number).desc(),
            )
            .limit(1)
        )
        if translated:
            detail_card = translated
    owned_query=(select(InventoryLine, StorageSpace, CardPrinting)
        .join(StorageSpace, InventoryLine.space_id == StorageSpace.id)
        .join(CardPrinting,InventoryLine.printing_id==CardPrinting.scryfall_id))
    owned_query=owned_query.where(CardPrinting.oracle_id==card.oracle_id) if card.oracle_id else owned_query.where(InventoryLine.printing_id==printing_id)
    owned = db.execute(owned_query.order_by(CardPrinting.set_code,CardPrinting.collector_number,InventoryLine.finish)).all()
    owned_allocations=stock_map(db,[line.id for line,_,_ in owned])
    remote = _SCRYFALL_DETAIL_CACHE.get(str(detail_card.scryfall_id), {})
    if not remote:
        try:
            async with httpx.AsyncClient(
                timeout=5.0,
                headers={
                    "User-Agent": "GatheringVault/1.0 (private collection manager)",
                    "Accept": "application/json;q=0.9,*/*;q=0.8",
                },
            ) as client:
                response = await client.get(f"https://api.scryfall.com/cards/{detail_card.scryfall_id}")
                if response.status_code == 200:
                    payload = response.json()
                    remote = {
                        key: payload.get(key)
                        for key in (
                            "set_name", "mana_cost", "type_line", "oracle_text",
                            "flavor_text", "power", "toughness", "loyalty", "defense",
                            "colors", "color_identity", "rarity", "artist", "released_at",
                            "legalities", "scryfall_uri", "card_faces",
                        )
                        if payload.get(key) is not None
                    }
                    if payload.get("lang") != "en":
                        remote["type_line"] = payload.get("printed_type_line") or remote.get("type_line")
                        remote["oracle_text"] = payload.get("printed_text") or remote.get("oracle_text")
                    prices = payload.get("prices") or {}
                    remote["price_eur"] = prices.get("eur")
                    remote["price_eur_foil"] = prices.get("eur_foil")
                    _SCRYFALL_DETAIL_CACHE[str(detail_card.scryfall_id)] = remote
        except (httpx.HTTPError, ValueError):
            remote = {}
    deck_query = select(DeckCard, Deck, CardPrinting).join(
        Deck, DeckCard.deck_id == Deck.id
    ).join(CardPrinting, DeckCard.printing_id == CardPrinting.scryfall_id)
    deck_query = deck_query.where(CardPrinting.oracle_id == card.oracle_id) if card.oracle_id else deck_query.where(DeckCard.printing_id == printing_id)
    deck_locations = [{
        "id": str(deck.id), "name": deck.name, "quantity": entry.quantity,
        "set_code": printing.set_code.upper(), "collector_number": printing.collector_number,
    } for entry, deck, printing in db.execute(deck_query.order_by(Deck.name, DeckCard.id))]
    manual = uses_manual_prices(db, user_id)
    same_printing = (
        detail_card.set_code == card.set_code
        and detail_card.collector_number == card.collector_number
    )
    remote_prices = remote if same_printing else {}
    price_recovered = False
    if same_printing:
        missing_prices = {}
        for field in ("price_eur", "price_eur_foil"):
            if getattr(card, field) or not remote_prices.get(field):
                continue
            try:
                price = Decimal(remote_prices[field])
            except (InvalidOperation, TypeError):
                continue
            if price.is_finite() and Decimal("0.005") <= price < Decimal("9999999999.995"):
                missing_prices[field] = price
        if missing_prices:
            # Do not replace a price written by a concurrent catalogue import.
            values = {}
            missing = []
            for field, price in missing_prices.items():
                column = getattr(CardPrinting, field)
                absent = or_(column.is_(None), column == 0)
                missing.append(absent)
                values[field] = case((absent, price), else_=column)
            result = db.execute(update(CardPrinting).where(
                CardPrinting.scryfall_id == printing_id, or_(*missing),
            ).values(values))
            db.commit()
            price_recovered = result.rowcount > 0
    return {
        "price_recovered": price_recovered,
        "decks": deck_locations,
        "id": str(card.scryfall_id), "name": (card.name if display_lang == "en" else detail_card.printed_name or detail_card.name),
        "english_name": card.name, "set_code": card.set_code.upper(),
        "collector_number": card.collector_number, "lang": card.lang,
        "image_uri": display_image(card, localized_images(db, [card], display_lang)),
        "rarity": card.rarity, "type_line": card.type_line, "oracle_text": card.oracle_text,
        "price_eur": remote_prices.get("price_eur") or (str(card.price_eur) if card.price_eur is not None else None),
        "price_eur_foil": remote_prices.get("price_eur_foil") or (str(card.price_eur_foil) if card.price_eur_foil is not None else None),
        "owned": [{
            "id":str(line.id),"printing_id":str(owned_card.scryfall_id),
            "space": space.name,"space_id":str(space.id), "quantity": line.quantity,
            "reserved_quantity":int(owned_allocations.get(line.id,0)),
            "available_quantity":line.quantity-int(owned_allocations.get(line.id,0)),
            "set_code":owned_card.set_code.upper(),"collector_number":owned_card.collector_number,
            "image_uri":owned_card.image_uri,
            "finish": line.finish, "lang": line.lang,
            "condition": line.condition, "misprint": line.misprint, "altered": line.altered,
            "unit_price": str(price) if price is not None else None,
        } for line, space, owned_card in owned
          for price in (effective_unit_price(line, owned_card, manual),)],
        **{key: value for key, value in remote.items() if key not in {"price_eur", "price_eur_foil"}},
    }

@app.put("/decks/{deck_id}", dependencies=[Depends(require_user)])
def update_deck(deck_id: UUID, body: DeckUpdate, db: Session = Depends(get_db)):
    deck = db.scalar(select(Deck).where(Deck.id == deck_id).with_for_update())
    if not deck: raise HTTPException(404, "Deck introuvable")
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(deck, key, value)
    if (deck.format or '').strip().casefold() != 'commander':
        for card in db.scalars(select(DeckCard).where(DeckCard.deck_id == deck_id, DeckCard.is_commander)):
            card.is_commander = False
    db.commit(); db.refresh(deck)
    return {"id": str(deck.id), "name": deck.name, "format": deck.format,
            "description": deck.description, "cover_image": deck.cover_image, "note": deck.note,
            "box_colors": deck.box_colors}


@app.put("/decks/{deck_id}/commander", dependencies=[Depends(require_user)])
def set_deck_commander(deck_id: UUID, body: DeckCommander, db: Session = Depends(get_db)):
    deck = db.scalar(select(Deck).where(Deck.id == deck_id).with_for_update())
    if deck is None:
        raise HTTPException(404, "Deck introuvable")
    if (deck.format or '').strip().casefold() != 'commander':
        raise HTTPException(422, "Ce deck doit être au format Commander.")
    cards = list(db.scalars(select(DeckCard).where(
        DeckCard.deck_id == deck_id,
        or_(DeckCard.is_commander, DeckCard.printing_id == body.printing_id),
    ).with_for_update()))
    if body.printing_id is not None and not any(card.printing_id == body.printing_id for card in cards):
        raise HTTPException(404, "Cette carte ne fait pas partie du deck.")
    for card in cards:
        card.is_commander = card.printing_id == body.printing_id
    db.commit()
    return {"commander_id": body.printing_id}


@app.delete("/decks/{deck_id}", dependencies=[Depends(require_user)])
def delete_deck(deck_id: UUID, db: Session = Depends(get_db)):
    deck = db.get(Deck, deck_id)
    if not deck: raise HTTPException(404, "Deck introuvable")
    db.query(DeckCard).filter(DeckCard.deck_id == deck_id).delete()
    db.delete(deck); db.commit()
    return {"ok": True}


@app.post("/decks/{deck_id}/cards", dependencies=[Depends(require_user)])
def add_deck_card(deck_id: UUID, body: DeckCardIn, db: Session = Depends(get_db)):
    line=db.get(InventoryLine,body.inventory_line_id)
    if not line: raise HTTPException(404,"Exemplaire de collection introuvable")
    add_from_inventory(db,line,deck_id,body.quantity)
    db.commit()
    return {"ok": True}


@app.post("/decks/{deck_id}/cards/bulk", dependencies=[Depends(require_user)])
def add_deck_cards_bulk(deck_id: UUID, body: BulkDeckCardIn, db: Session = Depends(get_db)):
    deck = db.get(Deck, deck_id)
    if not deck:
        raise HTTPException(404, "Deck introuvable")
    line_ids = [item.inventory_line_id for item in body.items]
    if len(set(line_ids)) != len(line_ids):
        raise HTTPException(422, "Une même carte ne peut être sélectionnée qu’une fois.")
    lines = list(db.scalars(
        select(InventoryLine).where(InventoryLine.id.in_(line_ids))
    ))
    if len(lines) != len(line_ids):
        raise HTTPException(404, "Une ou plusieurs cartes de collection sont introuvables.")
    by_id = {line.id: line for line in lines}
    for item in body.items:
        add_from_inventory(db, by_id[item.inventory_line_id], deck_id, item.quantity)
    db.commit()
    return {
        "ok": True,
        "cards_added": len(lines),
        "copies_added": sum(item.quantity for item in body.items),
    }


@app.post("/spaces/{space_id}/decks/{deck_id}", dependencies=[Depends(require_user)])
def add_collection_to_deck(space_id: UUID, deck_id: UUID, db: Session = Depends(get_db)):
    space = db.get(StorageSpace, space_id)
    deck = db.get(Deck, deck_id)
    if not space:
        raise HTTPException(404, "Collection introuvable")
    if not deck:
        raise HTTPException(404, "Deck introuvable")
    lines = list(db.scalars(
        select(InventoryLine)
        .where(InventoryLine.space_id == space_id)
        .order_by(InventoryLine.created_at, InventoryLine.id)
    ))
    items = [
        (line, max(0, line.quantity - reserved(db, line.id)))
        for line in lines
    ]
    items = [(line, quantity) for line, quantity in items if quantity > 0]
    if not items:
        raise HTTPException(409, "Cette collection ne contient aucun exemplaire disponible.")
    for line, quantity in items:
        add_from_inventory(db, line, deck_id, quantity)
    db.commit()
    return {
        "ok": True,
        "variants_added": len(items),
        "copies_added": sum(quantity for _, quantity in items),
    }


@app.get("/profile", dependencies=[Depends(require_user)])
def get_profile(user_id: str = Depends(require_user), db: Session = Depends(get_db)):
    user = db.get(User, UUID(user_id))
    pref = db.get(UserPreference, UUID(user_id))
    return {"username": user.username, "is_admin": user.is_admin, "avatar_data": pref.avatar_data if pref else None, "display_name": pref.display_name if pref else None,
            "theme": (pref.theme if pref and pref.theme not in ("dark", "light") else "black-red"),
            "card_language": (pref.card_language if pref else "original"),
            "text_size": pref.text_size if pref else "normal",
            "default_view": pref.default_view if pref else "list",
            "binder_columns": pref.binder_columns if pref else 5,
            "valuation_method": pref.valuation_method if pref else "manual_priority"}


@app.put("/profile", dependencies=[Depends(require_user)])
def update_profile(body: ProfileIn, user_id: str = Depends(require_user),
                   db: Session = Depends(get_db)):
    uid = UUID(user_id)
    pref = db.get(UserPreference, uid)
    if not pref:
        pref = UserPreference(user_id=uid)
        db.add(pref)
    pref.display_name = body.display_name
    pref.theme = body.theme
    pref.card_language = body.card_language
    for field in ("text_size", "default_view", "binder_columns", "valuation_method"):
        if field in body.model_fields_set:
            setattr(pref, field, getattr(body, field))
    db.commit()
    return get_profile(user_id, db)


@app.get("/decks/{deck_id}", dependencies=[Depends(require_user)])
def get_deck(deck_id: UUID, db: Session = Depends(get_db), display_lang: str | None = Query(default=None, pattern="^(fr|en)$")):
    deck = db.get(Deck, deck_id)
    if not deck:
        raise HTTPException(404, "Deck introuvable")
    rows = db.execute(
        select(DeckCard, CardPrinting)
        .join(CardPrinting, DeckCard.printing_id == CardPrinting.scryfall_id)
        .where(DeckCard.deck_id == deck_id)
        .order_by(CardPrinting.name)
    ).all()
    translated_names = {}
    images = localized_images(db, (card for _, card in rows), display_lang)
    if display_lang == "fr":
        oracle_ids = {card.oracle_id for _, card in rows if card.oracle_id}
        translations = db.scalars(select(CardPrinting).where(
            CardPrinting.oracle_id.in_(oracle_ids), CardPrinting.lang == "fr"
        ).order_by(CardPrinting.scryfall_id)).all() if oracle_ids else []
        for card in translations:
            translated_names.setdefault(card.oracle_id, card.printed_name or card.name)
    allocated = dict(db.execute(
        select(DeckAllocation.deck_card_id, func.coalesce(func.sum(DeckAllocation.quantity), 0))
        .join(DeckCard, DeckCard.id == DeckAllocation.deck_card_id)
        .where(DeckCard.deck_id == deck_id)
        .group_by(DeckAllocation.deck_card_id)
    ).all())
    allocation_variants: dict[UUID, list[dict]] = {}
    for allocation, inventory, space in db.execute(
        select(DeckAllocation, InventoryLine, StorageSpace)
        .join(DeckCard, DeckCard.id == DeckAllocation.deck_card_id)
        .join(InventoryLine, InventoryLine.id == DeckAllocation.inventory_line_id)
        .join(StorageSpace, StorageSpace.id == InventoryLine.space_id)
        .where(DeckCard.deck_id == deck_id)
        .order_by(StorageSpace.name, InventoryLine.lang, InventoryLine.finish)
    ).all():
        allocation_variants.setdefault(allocation.deck_card_id, []).append({
            "inventory_line_id": str(inventory.id),
            "space_id": str(space.id),
            "space_name": space.name,
            "lang": inventory.lang,
            "finish": inventory.finish,
            "condition": inventory.condition,
            "misprint": inventory.misprint,
            "altered": inventory.altered,
            "quantity": allocation.quantity,
        })
    return {
        "id": str(deck.id), "name": deck.name, "format": deck.format,
        "description": deck.description, "cover_image": deck.cover_image,
        "box_colors": deck.box_colors,
        "note": deck.note,
        "commander_id": next((str(line.printing_id) for line, _ in rows if line.is_commander), None),
        "cards": [{
            **line_value(line, card),
            "id": str(card.scryfall_id), "name": (card.name if display_lang == "en" else translated_names.get(card.oracle_id, card.name) if display_lang == "fr" else card.printed_name or card.name),
            "english_name": card.name,
            "type_line": card.type_line,
            "colors": card.colors,
            "oracle_text": card.oracle_text,
            "produced_mana": card.produced_mana,
            "cmc": float(card.cmc) if card.cmc is not None else None,
            "rarity": card.rarity,
            "creature_types": card.creature_types or [],
            "set_code": card.set_code.upper(), "collector_number": card.collector_number,
            "lang": line.physical_lang or card.lang, "catalog_lang": card.lang,
            "finish": ("mixed" if 0 < line.foil_quantity < line.quantity else "foil" if line.foil_quantity == line.quantity else line.finish),
            "condition": line.condition, "misprint": line.misprint, "altered": line.altered,
            "allocated_quantity": int(allocated.get(line.id, 0)),
            "missing_quantity": max(0, line.quantity - int(allocated.get(line.id, 0))),
            "inventory_missing": bool(line.inventory_missing or int(allocated.get(line.id, 0)) < line.quantity),
            "stock_variants": allocation_variants.get(line.id, []),
            "image_uri": display_image(card, images), "quantity": line.quantity, "foil_quantity": line.foil_quantity,
        } for line, card in rows],
        **total_value(rows),
    }


@app.patch("/inventory/{line_id}", dependencies=[Depends(require_user)])
def update_inventory_line(line_id: UUID, body: QuantityIn, db: Session = Depends(get_db)):
    line = db.get(InventoryLine, line_id)
    if not line:
        raise HTTPException(404, "Ligne d'inventaire introuvable")
    if body.quantity > line.quantity:
        check_quota(db, "max_cards", body.quantity - line.quantity)
    line.quantity = body.quantity
    db.commit()
    return {"ok": True, "quantity": line.quantity}


@app.delete("/inventory/{line_id}", dependencies=[Depends(require_user)])
def delete_inventory_line(line_id: UUID, db: Session = Depends(get_db)):
    line = db.get(InventoryLine, line_id)
    if not line:
        raise HTTPException(404, "Ligne d'inventaire introuvable")
    space = db.get(StorageSpace, line.space_id)
    if space is not None:
        space.updated_at = utc_now_naive()
    db.delete(line)
    db.commit()
    return {"ok": True}


@app.patch("/decks/{deck_id}/cards/{printing_id}", dependencies=[Depends(require_user)])
def update_deck_card(deck_id: UUID, printing_id: UUID, body: QuantityIn,
                     db: Session = Depends(get_db)):
    line = db.scalar(select(DeckCard).where(
        DeckCard.deck_id == deck_id, DeckCard.printing_id == printing_id
    ))
    if not line:
        raise HTTPException(404, "Carte absente du deck")
    resize(db, line, body.quantity)
    db.commit()
    return {"ok": True, "quantity": line.quantity}


@app.delete("/decks/{deck_id}/cards/{printing_id}", dependencies=[Depends(require_user)])
def delete_deck_card(deck_id: UUID, printing_id: UUID, db: Session = Depends(get_db)):
    line = db.scalar(select(DeckCard).where(
        DeckCard.deck_id == deck_id, DeckCard.printing_id == printing_id
    ))
    if not line:
        raise HTTPException(404, "Carte absente du deck")
    db.delete(line)
    db.commit()
    return {"ok": True}


@app.post("/scanner/recognize", dependencies=[Depends(require_user)])
async def recognize_card(image: UploadFile = File(...)):
    content = await image.read()
    try:
        async with httpx.AsyncClient(timeout=35) as client:
            response = await client.post(
                "http://scanner:8100/recognize",
                files={"image": (image.filename or "capture.jpg", content,
                                  image.content_type or "image/jpeg")},
            )
        if response.status_code >= 400:
            try:
                reason = response.json().get("detail")
            except (ValueError, AttributeError):
                reason = None
            raise HTTPException(502, reason or "Le moteur OCR n'a pas pu analyser l'image")
        return response.json()
    except httpx.RequestError as error:
        raise HTTPException(503, "Le service scanner est indisponible") from error




























