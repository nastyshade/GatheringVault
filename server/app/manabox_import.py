"""ManaBox parsing, preview and atomic collection import."""
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from io import StringIO
from pathlib import PurePosixPath
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .auth import require_user
from .db import get_db
from .import_drafts import draft_file, finish_draft, require_draft, require_file, save_draft
from .models import CardPrinting, InventoryImport, InventoryLine, StorageSpace
from .pricing import imported_manual_price
from .quotas import check_quota

router = APIRouter(prefix="/import", dependencies=[Depends(require_user)])
REQUIRED = {"Name", "Set code", "Collector number", "Foil", "Quantity", "Scryfall ID", "Condition", "Language"}
MAX_FILE = 20 * 1024 * 1024
FIELD_LENGTHS = {"Language": 8, "Foil": 8, "Condition": 24, "Purchase price currency": 8, "ManaBox ID": 64}


@dataclass
class Entry:
    line: int
    end_line: int
    fields: dict[str, str]


@dataclass
class Parsed:
    filename: str
    name: str
    fingerprint: str
    entries: list[Entry]
    issues: list[dict]


def read_header(content, encoding):
    detected = []
    for separator in (",", ";", "\t"):
        reader = csv.reader(StringIO(content, newline=""), delimiter=separator, strict=True)
        try:
            headers = [header.strip().lstrip("\ufeff") for header in next(reader, [])]
        except csv.Error:
            continue
        if len(headers) > len(detected):
            detected = headers
        if REQUIRED <= set(headers):
            if len(set(headers)) != len(headers):
                raise HTTPException(422, "L’export ManaBox contient des en-têtes en double.")
            return reader, headers
    missing = ", ".join(sorted(REQUIRED.difference(detected)))
    found = ", ".join(detected[:30]) or "aucune"
    raise HTTPException(422, f"Export ManaBox non reconnu. Colonnes obligatoires manquantes : {missing}. "
                             f"Colonnes détectées ({encoding}) : {found}.")


def validate_fields(fields):
    missing = [name for name in ("Name", "Set code", "Collector number", "Quantity") if not fields[name]]
    if missing:
        return f"Champ(s) vide(s) : {', '.join(missing)}."
    try:
        if not 1 <= int(fields["Quantity"]) <= 1_000_000:
            raise ValueError
    except ValueError:
        return f"Quantité invalide « {fields['Quantity'][:80]} »."
    for field, limit in FIELD_LENGTHS.items():
        if len(fields.get(field, "")) > limit:
            return f"Le champ « {field} » dépasse {limit} caractères."
    return None


async def parse_manabox_csv(file):
    filename = PurePosixPath((file.filename or "fichier sans nom").replace("\\", "/")).name
    path = PurePosixPath(filename)
    if path.suffix.lower() != ".csv":
        raise HTTPException(422, f"« {filename} » n’est pas un fichier CSV (.csv attendu).")
    raw = await file.read(MAX_FILE + 1)
    if not raw:
        raise HTTPException(422, f"« {filename} » est vide (0 octet).")
    if len(raw) > MAX_FILE:
        raise HTTPException(413, f"« {filename} » dépasse la limite de 20 Mo.")
    try:
        content, encoding = raw.decode("utf-8-sig"), "UTF-8"
    except UnicodeDecodeError:
        try:
            content, encoding = raw.decode("cp1252"), "Windows-1252"
        except UnicodeDecodeError as error:
            raise HTTPException(422, f"Encodage illisible dans « {filename} ». Réexportez-le en UTF-8.") from error
    if "\x00" in content:
        raise HTTPException(422, f"« {filename} » contient des caractères nuls. Réexportez-le en UTF-8.")
    reader, headers = read_header(content, encoding)
    entries, issues = [], []
    while True:
        line = reader.line_num + 1
        try:
            cells = next(reader, None)
        except csv.Error as error:
            issues.append({"line": line, "end_line": max(line, reader.line_num),
                           "reason": f"Guillemets ou séparateurs mal formés. {error}."})
            break
        if cells is None:
            break
        if not any(cell.strip() for cell in cells):
            continue
        if len(cells) != len(headers):
            reason = "Le nombre de valeurs ne correspond pas aux colonnes."
        else:
            fields = {header: cell.strip() for header, cell in zip(headers, cells)}
            reason = validate_fields(fields)
            if reason is None:
                entries.append(Entry(line, reader.line_num, fields))
                continue
        issues.append({"line": line, "end_line": reader.line_num, "reason": reason})
    if not entries and not issues:
        raise HTTPException(422, f"« {filename} » ne contient aucune carte exploitable.")
    return Parsed(filename, path.stem.strip() or "Collection ManaBox", sha256(raw).hexdigest(), entries, issues)


def require_valid(parsed):
    if parsed.issues:
        first = parsed.issues[0]
        raise HTTPException(422, f"{len(parsed.issues)} ligne(s) ManaBox invalide(s). Ligne {first['line']} : {first['reason']}")


def card_id(value):
    try:
        return UUID(value)
    except ValueError:
        return None


def fallback_card(db, fields):
    edition = func.lower(CardPrinting.set_code) == fields["Set code"].lower()
    lang = fields["Language"].lower()
    statement = select(CardPrinting).where(
        edition, func.lower(CardPrinting.collector_number) == fields["Collector number"].lower(),
    )
    if lang:
        statement = statement.where(CardPrinting.lang == lang)
    card = db.scalar(statement.order_by(CardPrinting.scryfall_id).limit(1))
    if card:
        return card
    name = fields["Name"].lower()
    return db.scalar(select(CardPrinting).where(
        edition, or_(func.lower(CardPrinting.name) == name, func.lower(CardPrinting.printed_name) == name),
    ).order_by((CardPrinting.lang == lang).desc(), (CardPrinting.lang == "en").desc(), CardPrinting.scryfall_id).limit(1))


def match_entries(db, entries):
    ids = [card_id(entry.fields["Scryfall ID"]) for entry in entries]
    unique_ids = list({value for value in ids if value is not None})
    printings = {}
    for start in range(0, len(unique_ids), 1000):
        batch = db.scalars(select(CardPrinting).where(CardPrinting.scryfall_id.in_(unique_ids[start:start + 1000])))
        printings.update((card.scryfall_id, card) for card in batch)
    matched, unmatched = [], []
    fallback = {}
    for entry, identifier in zip(entries, ids):
        card = printings.get(identifier)
        if card is None:
            key = tuple(entry.fields[name].lower() for name in ("Set code", "Collector number", "Language", "Name"))
            if key not in fallback:
                fallback[key] = fallback_card(db, entry.fields)
            card = fallback[key]
        if card is None:
            unmatched.append({"line": entry.line, "end_line": entry.end_line, "name": entry.fields["Name"]})
        else:
            matched.append((entry, card))
    return matched, unmatched


def variant(entry, card):
    fields = entry.fields
    return (
        card.scryfall_id, (fields["Language"] or card.lang or "en").lower(),
        (fields["Foil"] or "normal").lower(), (fields["Condition"] or "near_mint").lower(),
        fields.get("Misprint", "").lower() == "true", fields.get("Altered", "").lower() == "true",
    )


def variants_in_collection(db, target, variants):
    if target is None or not variants:
        return set()
    ids = list({key[0] for key in variants})
    existing = set()
    for start in range(0, len(ids), 1000):
        existing.update(db.execute(select(
            InventoryLine.printing_id, InventoryLine.lang, InventoryLine.finish, InventoryLine.condition,
            InventoryLine.misprint, InventoryLine.altered,
        ).where(InventoryLine.space_id == target, InventoryLine.printing_id.in_(ids[start:start + 1000]))).all())
    return variants.intersection(existing)


def collection_by_name(db, name):
    return db.scalar(select(StorageSpace).where(func.lower(StorageSpace.name) == name.lower()).limit(1))


def distinct_name(name, names):
    candidate, suffix = name, 2
    while candidate.lower() in names:
        ending = f" ({suffix})"
        candidate = name[:120 - len(ending)] + ending
        suffix += 1
    return candidate


def already_imported(db, owner, fingerprint):
    return db.scalar(select(InventoryImport.id).where(
        InventoryImport.owner_id == owner, InventoryImport.fingerprint == fingerprint,
    ).limit(1)) is not None


@router.post("/manabox/preview")
async def preview_manabox(
    file: UploadFile | None = File(None), draft_id: UUID | None = Form(None),
    keep_draft: bool = Form(False), collection_id: UUID | None = Form(None),
    user_id: str = Depends(require_user), db: Session = Depends(get_db),
):
    owner = UUID(user_id)
    file = draft_file(require_draft(db, owner, "manabox", draft_id)) if draft_id else require_file(file)
    parsed = await parse_manabox_csv(file)
    name = parsed.name[:120]
    existing = collection_by_name(db, name)
    existing_id = existing.id if existing and not existing.archived else None
    target = collection_id or existing_id
    if collection_id:
        selected = db.get(StorageSpace, collection_id)
        if not selected or selected.archived:
            raise HTTPException(404, "Collection introuvable.")
    names = {value.lower() for value in db.scalars(select(StorageSpace.name))}
    matched, unmatched = match_entries(db, parsed.entries)
    variants = {variant(entry, card) for entry, card in matched}
    merges = variants_in_collection(db, target, variants)
    previous = already_imported(db, owner, parsed.fingerprint)
    if keep_draft and draft_id is None:
        draft_id = await save_draft(db, owner, "manabox", file)
    return {
        "format": "manabox", "collection_name": name, "collection_exists": existing_id is not None,
        "existing_collection_id": str(existing_id) if existing_id else None,
        "suggested_distinct_name": distinct_name(name, names),
        "rows": len(parsed.entries) + len(parsed.issues),
        "quantity": sum(int(entry.fields["Quantity"]) for entry in parsed.entries),
        "matched": len(matched), "matched_quantity": sum(int(entry.fields["Quantity"]) for entry, _ in matched),
        "unmatched": len(unmatched), "unmatched_names": [row["name"] for row in unmatched[:20]],
        "unmatched_rows": unmatched[:50], "issues": parsed.issues[:50], "issue_count": len(parsed.issues),
        "variant_count": len(variants), "merged_variants": len(merges),
        "duplicate_rows": len(matched) - len(variants), "target_id": str(target) if target else None,
        "already_imported": previous, "draft_id": str(draft_id) if draft_id else None,
    }


@router.get("/history")
def import_history(user_id: str = Depends(require_user), db: Session = Depends(get_db)):
    entries = db.scalars(select(InventoryImport).where(InventoryImport.owner_id == UUID(user_id))
                        .order_by(InventoryImport.created_at.desc(), InventoryImport.id.desc()).limit(20))
    return [
        {"id": str(entry.id), "filename": entry.filename, "destination": entry.destination,
         "quantity": entry.quantity, "unmatched": entry.unmatched, "created_at": entry.created_at.isoformat() + "Z"}
        for entry in entries
    ]


def source_date(value):
    try:
        date = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return date.astimezone(timezone.utc).replace(tzinfo=None) if date.tzinfo else date


def write_inventory(db, space_id, entry, card, price_policy):
    printing_id, lang, finish, condition, misprint, altered = variant(entry, card)
    fields = entry.fields
    statement = insert(InventoryLine).values(
        printing_id=printing_id, space_id=space_id, lang=lang, finish=finish, condition=condition,
        misprint=misprint, altered=altered, quantity=int(fields["Quantity"]),
        manual_price=imported_manual_price(fields, price_policy),
        purchase_currency=fields.get("Purchase price currency") or None, source="manabox",
        source_id=fields.get("ManaBox ID") or None, source_added_at=source_date(fields.get("Added", "")),
        source_data=fields,
    )
    db.execute(statement.on_conflict_do_update(
        constraint="uq_inventory_exact",
        set_={
            "quantity": InventoryLine.quantity + statement.excluded.quantity,
            "manual_price": statement.excluded.manual_price,
            "purchase_currency": statement.excluded.purchase_currency,
            "source": statement.excluded.source,
            "source_id": statement.excluded.source_id,
            "source_added_at": statement.excluded.source_added_at,
            "source_data": statement.excluded.source_data,
        },
    ))


@router.post("/manabox")
async def import_manabox(
    file: UploadFile | None = File(None), draft_id: UUID | None = Form(None),
    mode: str = Form(...), collection_name: str | None = Form(None), collection_id: UUID | None = Form(None),
    price_policy: str = Form(default="manabox", pattern="^(manabox|scryfall)$"),
    allow_duplicate: bool = Form(False), user_id: str = Depends(require_user), db: Session = Depends(get_db),
):
    owner = UUID(user_id)
    draft = require_draft(db, owner, "manabox", draft_id) if draft_id else None
    if draft is not None and draft.result is not None:
        return draft.result
    parsed = await parse_manabox_csv(draft_file(draft) if draft is not None else require_file(file))
    require_valid(parsed)
    if not allow_duplicate and already_imported(db, owner, parsed.fingerprint):
        raise HTTPException(409, "Ce fichier a déjà été importé. Confirmez le réimport dans l’aperçu.")
    desired_name = ((collection_name or parsed.name).strip() or parsed.name)[:120]
    matched, unmatched = match_entries(db, parsed.entries)
    if not matched:
        raise HTTPException(422, "Aucune carte reconnue. Aucune donnée n’a été importée.")
    quantity = sum(int(entry.fields["Quantity"]) for entry, _ in matched)
    check_quota(db, "max_cards", quantity)
    if mode == "merge":
        space = db.get(StorageSpace, collection_id) if collection_id else collection_by_name(db, desired_name)
        if not space or space.archived:
            raise HTTPException(409, "La collection à fusionner n’est plus disponible.")
    elif mode in {"create", "distinct"}:
        names = {name.lower() for name in db.scalars(select(StorageSpace.name))}
        if mode == "create" and desired_name.lower() in names:
            raise HTTPException(409, "Une collection portant ce nom existe déjà.")
        check_quota(db, "max_collections")
        space = StorageSpace(name=distinct_name(desired_name, names), color="#d84b32",
                             note=f"Import ManaBox · {parsed.filename}", position=db.scalar(select(func.count(StorageSpace.id))))
        db.add(space)
        db.flush()
    else:
        raise HTTPException(422, "Mode d’import invalide.")

    for entry, card in matched:
        write_inventory(db, space.id, entry, card, price_policy)
    db.add(InventoryImport(
        owner_id=owner, fingerprint=parsed.fingerprint, filename=parsed.filename[:255],
        destination=space.name, quantity=quantity, unmatched=len(unmatched),
    ))
    result = {"ok": True, "collection_id": str(space.id), "collection_name": space.name,
              "rows": len(matched), "quantity": quantity, "unmatched": len(unmatched),
              "unmatched_names": [row["name"] for row in unmatched[:50]]}
    finish_draft(draft, result)
    db.commit()
    return result
