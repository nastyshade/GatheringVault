"""Authenticated exports scoped to the owner of the library."""
import csv
import io
import re
from uuid import UUID
from urllib.parse import quote
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session
from .auth import require_user
from .db import get_db
from .models import (
    CardPrinting, Deck, DeckAllocation, DeckCard, InventoryImport, InventoryLine,
    LibraryShare, StorageSpace, User, UserPreference, ValuationHistory, WishlistEntry,
)

router = APIRouter(prefix="/export", dependencies=[Depends(require_user)])

def csv_response(name, headers, rows):
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(["'" + value if isinstance(value,str) and value.lstrip().startswith(("=","+","-","@")) else value for value in row])
    filename = re.sub(r'[\x00-\x1f\x7f/\\"]', "_", name)[:120] + ".csv"
    return Response("\ufeff" + output.getvalue(), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=\"gatheringvault-export.csv\"; filename*=UTF-8''" + quote(filename), "Cache-Control":"no-store"})

def export_added_at(line):
    added_at = line.source_added_at or line.created_at
    return added_at.isoformat() if added_at else ""


@router.get("/collections/{space_id}.csv")
def collection_export(space_id: UUID, db: Session = Depends(get_db)):
    space = db.get(StorageSpace, space_id)
    if not space: raise HTTPException(404, "Collection introuvable")
    rows = db.execute(select(InventoryLine,CardPrinting).join(CardPrinting,InventoryLine.printing_id==CardPrinting.scryfall_id)
        .where(InventoryLine.space_id==space_id).order_by(CardPrinting.name,InventoryLine.id)).all()
    return csv_response("collection-"+space.name,
        ["scryfall_id","nom","nom_anglais","extension","numero","langue","finition","etat","quantite","collection","prix_manuel_eur","misprint","alteree","rarete","date_ajout"],
        ([card.scryfall_id,card.printed_name or card.name,card.name,card.set_code,card.collector_number,
          line.lang,line.finish,line.condition,line.quantity,space.name,line.manual_price,line.misprint,line.altered,card.rarity,export_added_at(line)] for line,card in rows))

@router.get("/decks/{deck_id}.csv")
def deck_export(deck_id: UUID, db: Session = Depends(get_db)):
    deck = db.get(Deck, deck_id)
    if not deck: raise HTTPException(404, "Deck introuvable")
    rows = db.execute(select(DeckCard,CardPrinting).join(CardPrinting,DeckCard.printing_id==CardPrinting.scryfall_id)
        .where(DeckCard.deck_id==deck_id).order_by(CardPrinting.name,DeckCard.id)).all()
    return csv_response("deck-"+deck.name,
        ["scryfall_id","nom","nom_anglais","extension","numero","langue","quantite","deck","format","type","valeur_mana","quantite_foil"],
        ([card.scryfall_id,card.printed_name or card.name,card.name,card.set_code,card.collector_number,card.lang,line.quantity,
          deck.name,deck.format,card.type_line,card.cmc,line.foil_quantity] for line,card in rows))


@router.get("/account.json")
def account_export(user_id: str = Depends(require_user), db: Session = Depends(get_db)):
    owner = UUID(user_id)

    def record(row, excluded=()):
        if row is None:
            return None
        return {
            column.name: getattr(row, column.name)
            for column in row.__table__.columns
            if column.name not in excluded
        }

    def records(statement, excluded=()):
        return [record(row, excluded) for row in db.scalars(statement)]

    user = db.get(User, owner)
    content = {
        "account": record(user, {"password_hash", "session_version"}),
        "preferences": record(db.get(UserPreference, owner)),
        "collections": records(select(StorageSpace).where(StorageSpace.owner_id == owner)),
        "inventory": records(select(InventoryLine)),
        "decks": records(select(Deck).where(Deck.owner_id == owner)),
        "deck_cards": records(select(DeckCard)),
        "allocations": records(select(DeckAllocation)),
        "wishlist": records(select(WishlistEntry).where(WishlistEntry.owner_id == owner)),
        "valuation_history": records(select(ValuationHistory).where(ValuationHistory.owner_id == owner)),
        "imports": records(select(InventoryImport).where(InventoryImport.owner_id == owner), {"fingerprint"}),
        "sharing": record(db.get(LibraryShare, owner), {"token", "token_hash"}),
    }
    return JSONResponse(
        jsonable_encoder(content),
        headers={"Content-Disposition": 'attachment; filename="gatheringvault-compte.json"', "Cache-Control": "no-store"},
    )
