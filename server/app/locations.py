"""Read-only stock location estimates, grouped by Scryfall card identity."""
from collections import defaultdict
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .auth import require_user
from .db import get_db
from .models import CardPrinting, Deck, DeckAllocation, DeckCard, InventoryLine


router = APIRouter(prefix="/locations", dependencies=[Depends(require_user)])


def card_key(card: CardPrinting) -> str:
    return str(card.oracle_id or card.scryfall_id)


def estimate_numbers(total: int, deck_copies: int, deck_count: int) -> dict:
    outside_decks = max(total - deck_copies, 0)
    return {
        "binder": 1 if outside_decks > 0 else 0,
        "duplicates": max(outside_decks - 1, 0),
        "deck_count": deck_count,
        "deck_copies": deck_copies,
        "total": total,
        "inconsistent": deck_copies > total,
    }


def _identity_filter(cards: list[CardPrinting]):
    oracle_ids = {card.oracle_id for card in cards if card.oracle_id}
    printing_ids = {card.scryfall_id for card in cards if not card.oracle_id}
    conditions = []
    if oracle_ids:
        conditions.append(CardPrinting.oracle_id.in_(oracle_ids))
    if printing_ids:
        conditions.append(CardPrinting.scryfall_id.in_(printing_ids))
    return or_(*conditions) if conditions else None


def _french_names(db: Session, cards: list[CardPrinting]) -> dict[str, str]:
    oracle_ids = {card.oracle_id for card in cards if card.oracle_id}
    if not oracle_ids:
        return {}
    translations = db.scalars(
        select(CardPrinting)
        .where(CardPrinting.oracle_id.in_(oracle_ids), CardPrinting.lang == "fr")
        .order_by(CardPrinting.name, CardPrinting.set_code, CardPrinting.collector_number)
    ).all()
    names = {}
    for card in translations:
        names.setdefault(str(card.oracle_id), card.printed_name or card.name)
    return names


def estimates(db: Session, cards: list[CardPrinting]) -> dict[str, dict]:
    """Return physical stock and real deck allocations without mutating either."""
    unique = {}
    for card in cards:
        unique.setdefault(card_key(card), card)
    representatives = list(unique.values())
    condition = _identity_filter(representatives)
    totals = defaultdict(int)
    deck_copies = defaultdict(int)
    deck_names: dict[str, dict[str, dict]] = defaultdict(dict)
    if condition is not None:
        inventory = db.execute(
            select(InventoryLine.quantity, CardPrinting.oracle_id, CardPrinting.scryfall_id)
            .join(CardPrinting, InventoryLine.printing_id == CardPrinting.scryfall_id)
            .where(condition)
        ).all()
        for quantity, oracle_id, printing_id in inventory:
            totals[str(oracle_id or printing_id)] += quantity

        allocations = db.execute(
            select(
                DeckAllocation.quantity,
                CardPrinting.oracle_id,
                CardPrinting.scryfall_id,
                Deck.id,
                Deck.name,
            )
            .join(InventoryLine, InventoryLine.id == DeckAllocation.inventory_line_id)
            .join(CardPrinting, CardPrinting.scryfall_id == InventoryLine.printing_id)
            .join(DeckCard, DeckCard.id == DeckAllocation.deck_card_id)
            .join(Deck, Deck.id == DeckCard.deck_id)
            .where(condition)
        ).all()
        for quantity, oracle_id, printing_id, deck_id, deck_name in allocations:
            key = str(oracle_id or printing_id)
            deck_copies[key] += quantity
            entry = deck_names[key].setdefault(
                str(deck_id), {"id": str(deck_id), "name": deck_name, "quantity": 0}
            )
            entry["quantity"] += quantity

    french = _french_names(db, representatives)
    result = {}
    for key, card in unique.items():
        decks = sorted(deck_names[key].values(), key=lambda item: item["name"].casefold())
        result[key] = {
            "key": key,
            "recognized": True,
            "status": "owned" if totals[key] else "not_owned",
            "name": french.get(key) or card.printed_name or card.name,
            "english_name": card.name,
            "image_uri": card.image_uri,
            "oracle_id": str(card.oracle_id) if card.oracle_id else None,
            "printing_id": str(card.scryfall_id),
            "decks": decks,
            **estimate_numbers(totals[key], deck_copies[key], len(decks)),
        }
    return result


def _one_identity(candidates: list[CardPrinting]):
    identities = {card_key(card) for card in candidates}
    return candidates[0] if len(identities) == 1 else None


def resolve_manabox_rows(rows: list[dict[str, str]], db: Session):
    """Resolve a ManaBox export in batches, retaining ambiguous/unmatched rows."""
    requested_ids = set()
    set_codes = set()
    for row in rows:
        try:
            requested_ids.add(UUID(row.get("Scryfall ID", "")))
        except (ValueError, TypeError):
            pass
        if row.get("Set code"):
            set_codes.add(row["Set code"].casefold())

    by_id = {
        card.scryfall_id: card
        for card in db.scalars(
            select(CardPrinting).where(CardPrinting.scryfall_id.in_(requested_ids))
        ).all()
    } if requested_ids else {}
    candidates = db.scalars(
        select(CardPrinting).where(func.lower(CardPrinting.set_code).in_(set_codes))
    ).all() if set_codes else []
    by_printing = defaultdict(list)
    by_name = defaultdict(list)
    for card in candidates:
        by_printing[(card.set_code.casefold(), card.collector_number.casefold(), card.lang.casefold())].append(card)
        for name in {card.name, card.printed_name} - {None}:
            by_name[(card.set_code.casefold(), str(name).casefold())].append(card)

    resolved = []
    for row in rows:
        card = None
        try:
            card = by_id.get(UUID(row.get("Scryfall ID", "")))
        except (ValueError, TypeError):
            pass
        reason = None
        if not card:
            key = (
                row.get("Set code", "").casefold(),
                row.get("Collector number", "").casefold(),
                row.get("Language", "").casefold(),
            )
            exact = by_printing.get(key, [])
            card = _one_identity(exact)
            if exact and not card:
                reason = "Plusieurs cartes correspondent à cette édition et ce numéro."
        if not card and not reason:
            named = by_name.get(
                (row.get("Set code", "").casefold(), row.get("Name", "").casefold()), []
            )
            card = _one_identity(named)
            if named and not card:
                reason = "Plusieurs cartes portent ce nom dans cette édition."
        if not card and not reason:
            reason = "Aucune correspondance fiable dans le catalogue local."
        resolved.append((row, card, reason))
    return resolved


@router.get("/search")
def search_locations(
    q: str = Query(min_length=2, max_length=120),
    limit: int = Query(default=24, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    pattern = f"%{q.strip()}%"
    rows = db.scalars(
        select(CardPrinting)
        .where(or_(CardPrinting.name.ilike(pattern), CardPrinting.printed_name.ilike(pattern)))
        .order_by(CardPrinting.name, CardPrinting.set_code, CardPrinting.collector_number)
        .limit(1000)
    ).all()
    distinct = {}
    for card in rows:
        distinct.setdefault(card_key(card), card)
    selected = list(distinct.values())[offset:offset + limit]
    values = estimates(db, selected)
    return {
        "items": [values[card_key(card)] for card in selected],
        "total": len(distinct),
        "offset": offset,
        "limit": limit,
    }


@router.post("/manabox/analyze")
async def analyze_manabox_locations(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    from .manabox_import import parse_manabox_csv, require_valid

    parsed = await parse_manabox_csv(file)
    require_valid(parsed)
    rows = [entry.fields for entry in parsed.entries]
    resolved = resolve_manabox_rows(rows, db)
    recognized_cards = [card for _, card, _ in resolved if card]
    stock = estimates(db, recognized_cards)
    groups = {}
    order = []
    for row, card, reason in resolved:
        if card:
            key = card_key(card)
            if key not in groups:
                groups[key] = {**stock[key], "input_rows": 0, "input_quantity": 0}
                order.append(key)
        else:
            key = "unrecognized:" + "|".join(
                row.get(field, "").casefold()
                for field in ("Name", "Set code", "Collector number", "Language")
            )
            if key not in groups:
                groups[key] = {
                    "key": key,
                    "recognized": False,
                    "status": "unrecognized",
                    "name": row.get("Name") or "Carte non reconnue",
                    "english_name": row.get("Name") or "",
                    "image_uri": None,
                    "oracle_id": None,
                    "printing_id": None,
                    "binder": 0,
                    "duplicates": 0,
                    "deck_count": 0,
                    "deck_copies": 0,
                    "decks": [],
                    "total": 0,
                    "inconsistent": False,
                    "reason": reason,
                    "input_rows": 0,
                    "input_quantity": 0,
                }
                order.append(key)
        groups[key]["input_rows"] += 1
        groups[key]["input_quantity"] += int(row.get("Quantity") or 1)
    items = [groups[key] for key in order]
    return {
        "filename": parsed.name,
        "items": items,
        "recognized": sum(1 for item in items if item["recognized"]),
        "unrecognized": sum(1 for item in items if not item["recognized"]),
        "input_quantity": sum(int(row.get("Quantity") or 1) for row in rows),
        "mutated": False,
    }
