from uuid import UUID
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .auth import require_user
from .db import get_db
from .models import CardPrinting, DeckAllocation, InventoryLine, StorageSpace, utc_now_naive
from .deck_stock import reserved
from .schemas import InventoryEdit
from .quotas import check_quota
from pydantic import BaseModel, Field, ValidationError

router = APIRouter()


PriceChoice = Literal['source', 'destination']
IDENTITY = ('printing_id', 'space_id', 'lang', 'finish', 'condition', 'misprint', 'altered')


def merge_move(db, line, target, values, price_choice):
    used = reserved(db, line.id)
    if used and (values['quantity'] < used or any(values[key] != getattr(line, key) for key in ('printing_id', 'lang', 'finish'))):
        raise HTTPException(409, "Retirez les exemplaires concernés des decks avant de réduire leur quantité ou de changer leur langue ou finition.")
    if target.manual_price != values['manual_price'] and price_choice is None:
        card = db.get(CardPrinting, target.printing_id)
        moving_price = 'Scryfall' if values['manual_price'] is None else f"{values['manual_price']:.2f} €"
        target_price = 'Scryfall' if target.manual_price is None else f"{target.manual_price:.2f} €"
        raise HTTPException(409, f"Prix différents pour {card.printed_name or card.name} (exemplaires déplacés : {moving_price}, destination : {target_price}). Choisissez quel prix conserver, puis validez de nouveau.")

    allocations = db.scalars(select(DeckAllocation).where(
        DeckAllocation.inventory_line_id.in_([line.id, target.id]),
    ).with_for_update()).all()
    by_deck_card = {item.deck_card_id: item for item in allocations if item.inventory_line_id == target.id}
    for item in allocations:
        if item.inventory_line_id == line.id:
            existing = by_deck_card.get(item.deck_card_id)
            if existing is None:
                item.inventory_line_id = target.id
            else:
                existing.quantity += item.quantity
                db.delete(item)
    target.quantity += values['quantity']
    target.moved_at = utc_now_naive()
    if price_choice == 'source':
        target.manual_price = values['manual_price']
    db.flush()
    db.delete(line)
    db.flush()
    return target


def apply_edit(line, body, db, price_choice=None):
    destination = db.get(StorageSpace, body.space_id)
    if destination is None or destination.archived:
        raise HTTPException(400, "Choisissez une collection active")
    printing_id = line.printing_id
    if body.lang != line.lang:
        card = db.get(CardPrinting, printing_id)
        translated = db.scalar(select(CardPrinting).where(
            CardPrinting.set_code == card.set_code,
            CardPrinting.collector_number == card.collector_number,
            CardPrinting.oracle_id == card.oracle_id,
            CardPrinting.lang == body.lang,
        ))
        if translated is None:
            raise HTTPException(422, "Cette édition n'est pas disponible dans cette langue dans le catalogue")
        printing_id = translated.scryfall_id
    values = body.model_dump()
    values["printing_id"] = printing_id
    values["condition"] = body.condition.strip().lower()
    if not values["condition"]:
        raise HTTPException(422, "L'état est obligatoire")
    if line.space_id != destination.id:
        moved_at = utc_now_naive()
        source = db.get(StorageSpace, line.space_id)
        if source is not None:
            source.updated_at = moved_at
        target = db.scalar(select(InventoryLine).where(
            *(getattr(InventoryLine, key) == values[key] for key in IDENTITY),
        ).with_for_update())
        if target is not None:
            return merge_move(db, line, target, values, price_choice)
        line.moved_at = moved_at
    for key, value in values.items():
        setattr(line, key, value)
    return line


@router.put("/inventory/{line_id}", dependencies=[Depends(require_user)])
def edit_inventory(line_id: UUID, body: InventoryEdit, price_choice: PriceChoice | None = None, db: Session = Depends(get_db)):
    line = db.scalar(select(InventoryLine).where(InventoryLine.id == line_id).with_for_update())
    if line is None:
        raise HTTPException(404, "Exemplaire introuvable")
    if body.quantity > line.quantity:
        check_quota(db, "max_cards", body.quantity - line.quantity)
    try:
        result = apply_edit(line, body, db, price_choice)
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Une ligne identique existe déjà dans cette collection. Aucune modification effectuée ; ajustez ses quantités séparément.")
    return {"ok": True, "id": str(result.id)}


class BulkEdit(BaseModel):
    line_ids: list[UUID] = Field(min_length=1, max_length=500)
    changes: dict = Field(min_length=1)
    price_choice: PriceChoice | None = None


@router.post("/inventory/bulk-edit", dependencies=[Depends(require_user)])
def bulk_edit(body: BulkEdit, db: Session = Depends(get_db)):
    allowed = {"space_id", "lang", "finish", "condition", "manual_price", "misprint", "altered"}
    if set(body.changes) - allowed:
        raise HTTPException(422, "Champ non modifiable en groupe")
    ids = set(body.line_ids)
    lines = db.scalars(select(InventoryLine).where(InventoryLine.id.in_(ids)).order_by(InventoryLine.id).with_for_update()).all()
    try:
        if len(lines) != len(ids):
            raise HTTPException(409, "La sélection a changé. Rechargez la collection ; aucune carte modifiée.")
        for line in lines:
            values = {key: getattr(line, key) for key in allowed}
            values.update(body.changes)
            apply_edit(line, InventoryEdit(quantity=line.quantity, **values), db, body.price_choice)
        db.commit()
    except ValidationError:
        db.rollback()
        raise HTTPException(422, "Informations invalides ; aucune carte modifiée.")
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Une ligne identique existe déjà ou serait créée par cette opération. Aucune carte modifiée : ajustez la sélection.")
    return {"ok": True, "updated": len(lines)}
