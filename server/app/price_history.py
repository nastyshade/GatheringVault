from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, delete, func, literal, or_, select
from sqlalchemy.orm import Session

from .auth import require_user
from .db import get_db
from .models import (
    CardPrinting, InventoryLine, MarketPriceHistory, StorageSpace,
    User, UserPreference, ValuationHistory, WishlistEntry,
)

router = APIRouter(dependencies=[Depends(require_user)])
ALL_COLLECTIONS = UUID(int=0)


def save_price_history(db: Session, day: date):
    """Record the last complete catalog refresh for the UTC day."""
    market = MarketPriceHistory.__table__
    history = ValuationHistory.__table__
    printings = CardPrinting.__table__
    lines = InventoryLine.__table__
    spaces = StorageSpace.__table__
    prefs = UserPreference.__table__
    wishes = WishlistEntry.__table__
    users = User.__table__

    watched = select(lines.c.printing_id).union(select(wishes.c.printing_id))
    db.execute(delete(market).where(market.c.day == day))
    db.execute(market.insert().from_select(
        ["printing_id", "day", "normal", "foil"],
        select(printings.c.scryfall_id, literal(day), printings.c.price_eur, printings.c.price_eur_foil)
        .where(printings.c.scryfall_id.in_(watched),
               or_(printings.c.price_eur.is_not(None), printings.c.price_eur_foil.is_not(None))),
    ))
    foil = lines.c.finish.in_(("foil", "etched"))
    use_manual = lines.c.manual_price.is_not(None) & (
        func.coalesce(prefs.c.valuation_method, "manual_priority") != "scryfall"
    )
    normal_price = case((~foil & ~use_manual, printings.c.price_eur * lines.c.quantity), else_=0)
    foil_price = case((foil & ~use_manual, printings.c.price_eur_foil * lines.c.quantity), else_=0)
    manual_price = case((use_manual, lines.c.manual_price * lines.c.quantity), else_=0)
    unavailable = case((
        ~use_manual & case((foil, printings.c.price_eur_foil), else_=printings.c.price_eur).is_(None),
        lines.c.quantity,
    ), else_=0)
    by_collection = (
        select(
            spaces.c.owner_id, spaces.c.id.label("scope_id"),
            func.coalesce(func.sum(normal_price), 0).label("normal"),
            func.coalesce(func.sum(foil_price), 0).label("foil"),
            func.coalesce(func.sum(manual_price), 0).label("manual"),
            func.coalesce(func.sum(unavailable), 0).label("unpriced"),
        )
        .select_from(spaces.outerjoin(lines, spaces.c.id == lines.c.space_id)
                     .outerjoin(printings, lines.c.printing_id == printings.c.scryfall_id)
                     .outerjoin(prefs, spaces.c.owner_id == prefs.c.user_id))
        .group_by(spaces.c.owner_id, spaces.c.id)
        .cte("collection_values")
    )
    db.execute(delete(history).where(history.c.day == day))
    columns = ["owner_id", "scope_id", "day", "normal", "foil", "manual", "total", "unpriced"]
    collection_values = select(
        by_collection.c.owner_id, by_collection.c.scope_id, literal(day),
        by_collection.c.normal, by_collection.c.foil, by_collection.c.manual,
        by_collection.c.normal + by_collection.c.foil + by_collection.c.manual,
        by_collection.c.unpriced,
    )
    normal, foil, manual, unpriced = (
        func.coalesce(func.sum(by_collection.c[key]), 0)
        for key in ("normal", "foil", "manual", "unpriced")
    )
    vault_values = (
        select(users.c.id, literal(ALL_COLLECTIONS), literal(day),
               normal, foil, manual, normal + foil + manual, unpriced)
        .select_from(users.outerjoin(by_collection, users.c.id == by_collection.c.owner_id))
        .group_by(users.c.id)
    )
    db.execute(history.insert().from_select(
        columns, collection_values.union_all(vault_values),
    ))
    db.commit()


def history_start(days: int):
    return datetime.now(timezone.utc).date() - timedelta(days=days - 1)


@router.get("/history/value")
def value_history(
    space_id: UUID | None = None,
    days: int = Query(90, ge=7, le=366),
    user_id: str = Depends(require_user), db: Session = Depends(get_db),
):
    if space_id is not None and not db.get(StorageSpace, space_id):
        raise HTTPException(404, "Collection introuvable")
    rows = db.scalars(
        select(ValuationHistory)
        .where(
            ValuationHistory.owner_id == UUID(user_id),
            ValuationHistory.scope_id == (space_id or ALL_COLLECTIONS),
            ValuationHistory.day >= history_start(days),
        )
        .order_by(ValuationHistory.day)
    )
    return [
        {"day": row.day, "total": str(row.total), "normal": str(row.normal),
         "foil": str(row.foil), "manual": str(row.manual), "unpriced": row.unpriced}
        for row in rows
    ]


@router.get("/history/price/{printing_id}")
def printing_price_history(
    printing_id: UUID, days: int = Query(90, ge=7, le=366),
    user_id: str = Depends(require_user), db: Session = Depends(get_db),
):
    owned = db.scalar(select(InventoryLine.id).where(InventoryLine.printing_id == printing_id).limit(1))
    if owned is None and db.get(WishlistEntry, (UUID(user_id), printing_id)) is None:
        return []
    rows = db.scalars(
        select(MarketPriceHistory)
        .where(MarketPriceHistory.printing_id == printing_id, MarketPriceHistory.day >= history_start(days))
        .order_by(MarketPriceHistory.day)
    )
    return [
        {"day": row.day, "normal": str(row.normal) if row.normal is not None else None,
         "foil": str(row.foil) if row.foil is not None else None}
        for row in rows
    ]
