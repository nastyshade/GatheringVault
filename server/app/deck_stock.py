"""Physical copies stay in inventory; deck allocations reserve, never duplicate, stock."""
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func, inspect
from sqlalchemy.orm import Session
from .auth import require_user
from .db import get_db
from .models import DeckAllocation, InventoryLine, DeckCard, Deck, StorageSpace, CardPrinting

router = APIRouter(dependencies=[Depends(require_user)])
FOIL = {"foil", "etched"}

def reserved(db, line_id):
    return db.scalar(select(func.coalesce(func.sum(DeckAllocation.quantity),0)).where(DeckAllocation.inventory_line_id==line_id)) or 0

def stock_map(db, ids):
    if not ids: return {}
    return dict(db.execute(select(DeckAllocation.inventory_line_id,func.sum(DeckAllocation.quantity)).where(DeckAllocation.inventory_line_id.in_(ids)).group_by(DeckAllocation.inventory_line_id)).all())

def guard_inventory(db, line):
    if line in db.new: return
    used=reserved(db,line.id)
    if not used: return
    if line in db.deleted or line.quantity < used:
        raise HTTPException(409,f"{used} exemplaire(s) sont affectés à des decks. Retirez-les des decks avant de réduire ce stock.")
    if any(inspect(line).attrs[key].history.has_changes() for key in ("printing_id","lang","finish")):
        raise HTTPException(409,"Retirez les exemplaires des decks avant de changer leur langue ou finition.")

def assign(db, inventory, deck_card, quantity):
    if quantity<1 or quantity > inventory.quantity-reserved(db,inventory.id):
        raise HTTPException(409,"Stock disponible insuffisant. Aucun exemplaire affecté.")
    allocation=db.scalar(select(DeckAllocation).where(DeckAllocation.inventory_line_id==inventory.id,DeckAllocation.deck_card_id==deck_card.id))
    if allocation: allocation.quantity+=quantity
    else: db.add(DeckAllocation(inventory_line_id=inventory.id,deck_card_id=deck_card.id,quantity=quantity))
    db.flush()

def add_from_inventory(db, line, deck_id, quantity):
    deck=db.get(Deck,deck_id)
    if not deck: raise HTTPException(404,"Deck introuvable")
    if quantity > line.quantity-reserved(db,line.id):
        raise HTTPException(409,"Stock disponible insuffisant. Aucun exemplaire affecté.")
    card=db.scalar(select(DeckCard).where(DeckCard.deck_id==deck_id,DeckCard.printing_id==line.printing_id))
    if not card:
        card=DeckCard(
            deck_id=deck_id,printing_id=line.printing_id,quantity=0,foil_quantity=0,
            physical_lang=line.lang,finish=line.finish,condition=line.condition,
            misprint=line.misprint,altered=line.altered,
        )
        db.add(card)
    if card.quantity+quantity>1000: raise HTTPException(422,"Maximum 1 000 exemplaires par impression dans un deck.")
    card.quantity+=quantity
    if line.finish in FOIL: card.foil_quantity+=quantity
    db.flush()
    assign(db,line,card,quantity)
    linked=db.scalar(select(func.coalesce(func.sum(DeckAllocation.quantity),0)).where(DeckAllocation.deck_card_id==card.id)) or 0
    card.inventory_missing=linked < card.quantity
    return card

def resize(db, card, quantity):
    allocations=db.execute(select(DeckAllocation,InventoryLine).join(InventoryLine,InventoryLine.id==DeckAllocation.inventory_line_id).where(DeckAllocation.deck_card_id==card.id).order_by(DeckAllocation.id)).all()
    delta=quantity-card.quantity
    if delta>0:
        owner_lines=db.scalars(select(InventoryLine).join(StorageSpace,StorageSpace.id==InventoryLine.space_id).where(InventoryLine.printing_id==card.printing_id).order_by(InventoryLine.created_at,InventoryLine.id)).all()
        available=sum(max(0,line.quantity-reserved(db,line.id)) for line in owner_lines)
        if available<delta:
            raise HTTPException(409,"Stock disponible insuffisant dans vos collections.")
        for line in owner_lines:
            count=min(delta,max(0,line.quantity-reserved(db,line.id)))
            if count:
                card.quantity+=count
                if line.finish in FOIL: card.foil_quantity+=count
                assign(db,line,card,count)
                delta-=count
            if not delta: break
    elif delta<0:
        linked=sum(a.quantity for a,_ in allocations)
        remaining=max(0,linked-quantity)
        for a,line in sorted(allocations,key=lambda item:item[1].finish in FOIL):
            count=min(remaining,a.quantity)
            if not count: continue
            if line.finish in FOIL: card.foil_quantity-=count
            if count==a.quantity: db.delete(a)
            else: a.quantity-=count
            remaining-=count
        card.quantity=quantity
    db.flush()
    linked=db.scalar(select(func.coalesce(func.sum(DeckAllocation.quantity),0)).where(DeckAllocation.deck_card_id==card.id)) or 0
    card.inventory_missing=linked < card.quantity

def ensure_all_deck_cards_allocated(engine):
    """One-time compatibility migration: preserve legacy deck-only copies as real stock."""
    from sqlalchemy.orm import Session
    with Session(engine) as db:
        rows=db.execute(select(DeckCard,Deck).join(Deck,Deck.id==DeckCard.deck_id)).all()
        for card,deck in rows:
            if card.inventory_missing:
                continue
            linked=db.scalar(select(func.coalesce(func.sum(DeckAllocation.quantity),0)).where(DeckAllocation.deck_card_id==card.id)) or 0
            missing=card.quantity-linked
            if missing<=0: continue
            candidates=db.scalars(select(InventoryLine).join(StorageSpace,StorageSpace.id==InventoryLine.space_id).where(StorageSpace.owner_id==deck.owner_id,InventoryLine.printing_id==card.printing_id).order_by(InventoryLine.created_at,InventoryLine.id)).all()
            for line in candidates:
                count=min(missing,max(0,line.quantity-reserved(db,line.id)))
                if count:
                    db.add(DeckAllocation(deck_card_id=card.id,inventory_line_id=line.id,quantity=count));missing-=count
                if not missing: break
            if not missing: continue
            space=db.scalar(select(StorageSpace).where(StorageSpace.owner_id==deck.owner_id,StorageSpace.name=="Cartes récupérées des decks"))
            if not space:
                space=StorageSpace(owner_id=deck.owner_id,name="Cartes récupérées des decks",color="#72778e",position=9999,note="Exemplaires auparavant enregistrés uniquement dans des decks.",archived=False)
                db.add(space);db.flush()
            finish=card.finish if card.finish in {"normal","foil","etched"} else "normal"
            line=db.scalar(select(InventoryLine).where(InventoryLine.space_id==space.id,InventoryLine.printing_id==card.printing_id,InventoryLine.lang==(card.physical_lang or "en"),InventoryLine.finish==finish,InventoryLine.condition==card.condition,InventoryLine.misprint==card.misprint,InventoryLine.altered==card.altered))
            if line: line.quantity+=missing
            else:
                line=InventoryLine(space_id=space.id,printing_id=card.printing_id,lang=card.physical_lang or "en",finish=finish,condition=card.condition,misprint=card.misprint,altered=card.altered,quantity=missing,source="deck_recovery")
                db.add(line);db.flush()
            db.add(DeckAllocation(deck_card_id=card.id,inventory_line_id=line.id,quantity=missing))
        db.commit()

class AddToDeck(BaseModel):
    deck_id: UUID
    quantity: int = Field(ge=1,le=1000)


class ReplacePrinting(BaseModel):
    inventory_line_id: UUID
    quantity: int = Field(ge=1, le=1000)


@router.get("/decks/{deck_id}/overlap")
def deck_overlap(deck_id: UUID, db: Session = Depends(get_db)):
    if not db.get(Deck, deck_id):
        raise HTTPException(404, "Deck introuvable")
    identity = func.coalesce(CardPrinting.oracle_id, CardPrinting.scryfall_id)
    current = db.execute(
        select(identity, CardPrinting.name, DeckCard.quantity, DeckCard.id)
        .join(CardPrinting, CardPrinting.scryfall_id == DeckCard.printing_id)
        .where(DeckCard.deck_id == deck_id)
    ).all()
    cards = {}
    entry_ids = [row[3] for row in current]
    if not entry_ids:
        return []
    allocated = dict(db.execute(
        select(DeckAllocation.deck_card_id, func.sum(DeckAllocation.quantity))
        .where(DeckAllocation.deck_card_id.in_(entry_ids))
        .group_by(DeckAllocation.deck_card_id)
    ).all())
    inconsistent_lines = (
        select(DeckAllocation.inventory_line_id)
        .join(InventoryLine, InventoryLine.id == DeckAllocation.inventory_line_id)
        .where(DeckAllocation.inventory_line_id.in_(
            select(DeckAllocation.inventory_line_id).where(DeckAllocation.deck_card_id.in_(entry_ids))
            .correlate(None)
        ))
        .group_by(DeckAllocation.inventory_line_id, InventoryLine.quantity)
        .having(func.sum(DeckAllocation.quantity) > InventoryLine.quantity)
        .correlate(None)
    )
    conflicts = set(db.scalars(
        select(DeckAllocation.deck_card_id)
        .where(DeckAllocation.deck_card_id.in_(entry_ids), DeckAllocation.inventory_line_id.in_(inconsistent_lines))
    ))
    for card_id, name, quantity, entry_id in current:
        card = cards.setdefault(card_id, {"name": name, "missing": 0, "decks": [], "stock_conflict": False})
        card["missing"] += max(0, quantity - allocated.get(entry_id, 0))
        card["stock_conflict"] |= entry_id in conflicts
    rows = db.execute(
        select(identity, Deck.id, Deck.name, func.sum(DeckCard.quantity))
        .select_from(DeckCard)
        .join(CardPrinting, CardPrinting.scryfall_id == DeckCard.printing_id)
        .join(Deck, Deck.id == DeckCard.deck_id)
        .where(Deck.id != deck_id, identity.in_(list(cards)))
        .group_by(identity, Deck.id, Deck.name)
        .order_by(Deck.name)
    )
    for card_id, other_id, name, quantity in rows:
        cards[card_id]["decks"].append({"id": str(other_id), "name": name, "quantity": quantity})
    return sorted(
        ({"id": str(card_id), **data} for card_id, data in cards.items() if data["decks"] or data["stock_conflict"]),
        key=lambda item: (-len(item["decks"]), item["name"].casefold(), item["id"]),
    )


def deck_printing(db, deck_id, printing_id):
    row = db.execute(
        select(DeckCard, CardPrinting)
        .join(CardPrinting, CardPrinting.scryfall_id == DeckCard.printing_id)
        .where(DeckCard.deck_id == deck_id, DeckCard.printing_id == printing_id)
    ).one_or_none()
    if not row:
        raise HTTPException(404, "Carte absente du deck")
    return row


@router.get("/decks/{deck_id}/cards/{printing_id}/replacements")
def printing_replacements(deck_id: UUID, printing_id: UUID, db: Session = Depends(get_db)):
    _, source = deck_printing(db, deck_id, printing_id)
    if source.oracle_id is None:
        return []
    rows = db.execute(
        select(InventoryLine, CardPrinting, StorageSpace)
        .join(CardPrinting, CardPrinting.scryfall_id == InventoryLine.printing_id)
        .join(StorageSpace, StorageSpace.id == InventoryLine.space_id)
        .where(CardPrinting.oracle_id == source.oracle_id, CardPrinting.scryfall_id != printing_id)
        .order_by(CardPrinting.set_code, CardPrinting.collector_number, StorageSpace.name, InventoryLine.lang)
    ).all()
    allocated = stock_map(db, [line.id for line, _, _ in rows])
    return [
        {
            "id": str(line.id), "set_code": card.set_code.upper(), "collector_number": card.collector_number,
            "space_name": space.name, "lang": line.lang, "finish": line.finish, "condition": line.condition,
            "available": line.quantity - allocated.get(line.id, 0),
        }
        for line, card, space in rows
        if line.quantity > allocated.get(line.id, 0)
    ]


@router.post("/decks/{deck_id}/cards/{printing_id}/replace")
def replace_printing(
    deck_id: UUID, printing_id: UUID, body: ReplacePrinting, db: Session = Depends(get_db),
):
    db.scalar(select(Deck).where(Deck.id == deck_id).with_for_update())
    entry, source = deck_printing(db, deck_id, printing_id)
    target = db.get(InventoryLine, body.inventory_line_id)
    if not target:
        raise HTTPException(404, "Exemplaire de collection introuvable")
    replacement = db.get(CardPrinting, target.printing_id)
    if replacement.scryfall_id == printing_id or not source.oracle_id or replacement.oracle_id != source.oracle_id:
        raise HTTPException(422, "Choisissez une autre impression de la même carte.")
    if body.quantity > entry.quantity:
        raise HTTPException(409, "Le deck ne contient plus assez d’exemplaires à remplacer.")
    new_entry = add_from_inventory(db, target, deck_id, body.quantity)
    remaining = entry.quantity - body.quantity
    if remaining:
        resize(db, entry, remaining)
        entry.foil_quantity = min(entry.foil_quantity, remaining)
    else:
        if entry.is_commander:
            new_entry.is_commander = True
        db.delete(entry)
    db.commit()
    return {"quantity": body.quantity}

@router.get("/inventory/{line_id}/decks")
def allocation_list(line_id:UUID,db:Session=Depends(get_db)):
    line=db.get(InventoryLine,line_id)
    if not line: raise HTTPException(404,"Exemplaire introuvable")
    rows=db.execute(select(DeckAllocation,Deck).join(DeckCard,DeckCard.id==DeckAllocation.deck_card_id).join(Deck,Deck.id==DeckCard.deck_id).where(DeckAllocation.inventory_line_id==line_id).order_by(Deck.name)).all()
    used=sum(a.quantity for a,_ in rows)
    return {"quantity":line.quantity,"reserved":used,"available":line.quantity-used,"decks":[{"id":str(d.id),"name":d.name,"quantity":a.quantity} for a,d in rows]}

@router.post("/inventory/{line_id}/decks")
def allocate(line_id:UUID,body:AddToDeck,db:Session=Depends(get_db)):
    line=db.get(InventoryLine,line_id)
    if not line: raise HTTPException(404,"Exemplaire introuvable")
    add_from_inventory(db,line,body.deck_id,body.quantity)
    db.commit()
    return {"ok":True}
