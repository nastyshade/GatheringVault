"""Build a deck from an external list using only available owned copies."""
import csv
import re
from hashlib import sha256
from io import StringIO
from pathlib import PurePosixPath
from typing import Literal
from unicodedata import normalize
from xml.etree import ElementTree
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict, StrictInt, ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .auth import require_user
from .db import get_db
from .deck_stock import FOIL, add_from_inventory, stock_map
from .import_drafts import draft_file, finish_draft, require_draft, require_file, save_draft
from .models import CardPrinting, Deck, InventoryImport, InventoryLine, StorageSpace
from .quotas import check_quota

router = APIRouter(prefix="/import/decklist", dependencies=[Depends(require_user)])
MAX_SIZE = 1024 * 1024
QUANTITY_NAME = re.compile(r"^(\d{1,4})x?\s+(.+)$", re.I)
PRINTING = re.compile(r"^(.+?)\s+\(([a-z0-9]{2,12})\)(?:\s+(\S{1,32}))?$", re.I)
SET_PREFIX = re.compile(r"^\[([a-z0-9]{2,12})(?:#([^\]\s]{1,32}))?\]\s+(.+)$", re.I)
TEXT_CATEGORY = re.compile(r"\s+(?:\[([^\[\]]+)\]|`([^`]+)`)$")
HEADINGS = {
    "deck": "Principal", "main": "Principal", "mainboard": "Principal", "maindeck": "Principal", "main deck": "Principal",
    "sideboard": "Réserve", "commander": "Commandant", "commanders": "Commandant",
    "companion": "Compagnon", "maybeboard": "Suggestions", "considering": "Suggestions", "tokens": "Suggestions",
}
CSV_COLUMNS = {
    "name": ("cardname", "name", "card", "nom"), "quantity": ("quantity", "count", "amount", "qty", "quantite"),
    "edition": ("setcode", "editioncode", "set", "edition", "setname", "setedition", "extension"),
    "collector_number": ("collectornumber", "cardnumber", "cn", "numero"),
    "finish": ("finish", "foiling", "foil", "isfoil", "foilvariant", "finition"),
    "lang": ("language", "lang", "langue"), "section": ("board", "section", "category", "categories", "zone"),
}
CSV_FINISHES = {
    "normal": "normal", "nonfoil": "normal", "regular": "normal", "false": "normal", "0": "normal",
    "foil": "foil", "true": "foil", "1": "foil", "etched": "etched", "etchedfoil": "etched", "foiletched": "etched",
}


class ColumnMapping(BaseModel):
    model_config = ConfigDict(extra="forbid")
    delimiter: Literal[",", ";", "\t"]
    columns: dict[str, StrictInt | None]


def load_column_mapping(draft, raw):
    try:
        if draft is not None:
            return ColumnMapping.model_validate(draft.options) if draft.options else None
        return ColumnMapping.model_validate_json(raw) if raw is not None else None
    except ValidationError as error:
        raise HTTPException(422, "La correspondance des colonnes est invalide.") from error


def decode(raw: bytes):
    encodings = ("utf-16",) if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else ("utf-8-sig", "cp1252")
    for encoding in encodings:
        try:
            value = raw.decode(encoding)
        except UnicodeDecodeError:
            continue
        if "\x00" not in value:
            return value
        break
    raise HTTPException(422, "Le fichier doit être au format UTF-8, UTF-16 avec BOM ou Windows-1252.")


def category_section(value, default):
    groups = value.lower().split(",")
    names = [item.split("{", 1)[0].strip() for item in groups]
    for name in names:
        if name in HEADINGS:
            return HEADINGS[name]
    return "Suggestions" if all("{nodeck}" in item for item in groups) else default


def face_names(name):
    return re.sub(r"\s+/{1,2}\s+", " // ", name).lower()


def text_card(value: str, section: str):
    name, *comments = re.split(r"\s+#\s*", value, maxsplit=1)
    comment = comments[0] if comments else ""
    foil = bool(re.search(r"(?:^|\s)!foil\b", comment, re.I))
    if re.search(r"(?:^|\s)!commander\b", comment, re.I) and section != "Suggestions":
        section = "Commandant"
    name = re.sub(r"(?:\s+<[^<>]+>)+\s*$", "", name)
    name = re.sub(r"\s+\^[^\^]*\^\s*$", "", name)
    category = TEXT_CATEGORY.search(name)
    if category:
        section = category_section(category[1] or category[2], section)
        name = name[:category.start()]
    name = name.strip()
    finish = None
    if name.upper().endswith(("*F*", "*E*")):
        finish = "foil" if name[-2].lower() == "f" else "etched"
        name = name[:-3].rstrip()

    prefix = SET_PREFIX.fullmatch(name)
    if prefix:
        return prefix[3], section, prefix[1].lower(), (prefix[2] or "").lower() or None, foil, finish
    edition = PRINTING.fullmatch(name)
    if edition:
        return edition[1], section, edition[2].lower(), (edition[3] or "").lower() or None, foil, finish
    return name, section, None, None, foil, finish


def csv_header(content, preferred=None):
    widest = None
    for delimiter in (preferred,) if preferred else (",", ";", "\t"):
        reader = csv.reader(StringIO(content, newline=""), delimiter=delimiter, strict=True)
        try:
            header = next(reader, [])
        except csv.Error:
            continue
        normalized = [re.sub(r"[^a-z0-9]", "", normalize("NFKD", value.lower())) for value in header]
        columns = {
            field: next((normalized.index(alias) for alias in aliases if alias in normalized), None)
            for field, aliases in CSV_COLUMNS.items()
        }
        option = (reader, header, delimiter, columns)
        if widest is None or len(header) > len(widest[1]):
            widest = option
        if columns["name"] is not None and columns["quantity"] is not None:
            return option
    if widest is None or len(widest[1]) < 2:
        raise HTTPException(422, "Le CSV doit contenir un en-tête avec au moins deux colonnes.")
    return widest


def parse_csv(content, mapping=None):
    reader, header, _, detected = csv_header(content, mapping.delimiter if mapping else None)
    if mapping:
        columns = {field: mapping.columns.get(field) for field in CSV_COLUMNS}
        selected = [index for index in columns.values() if index is not None]
        if set(mapping.columns) - set(CSV_COLUMNS) or any(not 0 <= index < len(header) for index in selected):
            raise HTTPException(422, "La correspondance ne correspond pas aux colonnes de ce CSV.")
        if len(selected) != len(set(selected)):
            raise HTTPException(422, "Chaque champ doit utiliser une colonne distincte.")
    else:
        columns = detected
    if columns["name"] is None or columns["quantity"] is None:
        raise HTTPException(422, "Associez une colonne au nom et une autre à la quantité.")

    rows, errors = [], []
    while True:
        number = reader.line_num + 1
        values = next(reader, None)
        if values is None:
            break
        if not any(value.strip() for value in values):
            continue
        if len(rows) + len(errors) >= 2000:
            raise HTTPException(422, "Maximum 2 000 lignes par liste.")
        if len(values) != len(header):
            errors.append({"line": number, "reason": "Le nombre de colonnes diffère de l’en-tête."})
            continue
        data = {key: values[index].strip() if index is not None else "" for key, index in columns.items()}
        name, quantity = data["name"], data["quantity"]
        if not name or len(name) > 255 or not re.fullmatch(r"[0-9]{1,4}", quantity) or not 1 <= int(quantity) <= 1000:
            errors.append({"line": number, "reason": "Nom ou quantité absent ou invalide."})
            continue
        finish = re.sub(r"[^a-z0-9]", "", data["finish"].lower())
        if data["finish"] and finish not in CSV_FINISHES:
            errors.append({"line": number, "reason": f"Finition inconnue : {data['finish'][:80]}."})
            continue
        rows.append({"line": number, "name": name, "quantity": int(quantity),
                     "section": category_section(data["section"], "Principal"), "edition": data["edition"].lower() or None,
                     "collector_number": data["collector_number"].lower() or None, "lang": data["lang"].lower() or None,
                     "finish": CSV_FINISHES.get(finish)})
    return rows, errors


def parse_list(raw: bytes, extension: str, mapping=None):
    if len(raw) > MAX_SIZE:
        raise HTTPException(413, "La liste dépasse la limite de 1 Mo.")
    if mapping and extension != ".csv":
        raise HTTPException(422, "La correspondance des colonnes s’applique aux fichiers CSV.")
    content = decode(raw)
    rows, errors = [], []
    if extension == ".dek":
        if re.search(r"<!\s*(DOCTYPE|ENTITY)", content, re.I):
            raise HTTPException(422, "Le fichier DEK contient une déclaration XML non prise en charge.")
        try:
            root = ElementTree.fromstring(content)
        except ElementTree.ParseError as error:
            raise HTTPException(422, "Le fichier DEK n’est pas un document XML valide.") from error
        if root.tag.split("}")[-1] != "Deck":
            raise HTTPException(422, "Ce document XML ne contient pas de deck MTGO.")
        entries = [item for item in root if item.tag.split("}")[-1] == "Cards"]
        if len(entries) > 2000:
            raise HTTPException(422, "Maximum 2 000 lignes par liste.")
        for number, item in enumerate(entries, 1):
            name, quantity = item.get("Name", "").strip(), item.get("Quantity", "")
            section = "Réserve" if item.get("Sideboard", "").lower() == "true" else "Principal"
            raw_id = item.get("CatID", "")
            mtgo_id = int(raw_id) if re.fullmatch(r"[1-9][0-9]{0,8}", raw_id) else None
            if (not name and mtgo_id is None) or len(name) > 255 or not quantity.isdecimal() or len(quantity) > 4 or not 1 <= int(quantity) <= 1000:
                errors.append({"line": number, "reason": "Nom ou quantité absent ou invalide."})
                continue
            rows.append({"line": number, "name": name or f"Carte MTGO #{mtgo_id}", "quantity": int(quantity),
                         "section": section, **({"mtgo_id": mtgo_id} if not name else {})})
    elif extension in {".txt", ".dec"}:
        lines = content.splitlines()
        if len(lines) > 2000:
            raise HTTPException(422, "Maximum 2 000 lignes par liste.")
        section = "Principal"
        about = False
        for number, value in enumerate(lines, 1):
            value = value.strip()
            if not value:
                continue
            label = value.removeprefix("//").strip().rstrip(":").strip().lower()
            if label == "about":
                about = True
                continue
            if label in HEADINGS:
                section = HEADINGS[label]
                about = False
                continue
            if about and value.lower().startswith(("name ", "description ")):
                continue
            if value.startswith("//"):
                section = value[2:].strip()[:80] or "Principal"
                continue
            line_section = section
            if value.upper().startswith("SB:"):
                line_section = "Réserve"
                value = value[3:].strip()
            match = QUANTITY_NAME.fullmatch(value)
            if not match or not 1 <= int(match[1]) <= 1000:
                errors.append({"line": number, "reason": "Format attendu : quantité suivie du nom de la carte."})
                continue
            name, line_section, set_code, collector_number, foil, finish = text_card(match[2], line_section)
            if not name or len(name) > 255:
                errors.append({"line": number, "reason": "Nom absent ou trop long."})
                continue
            rows.append({
                "line": number, "name": name, "quantity": int(match[1]), "section": line_section,
                "set_code": set_code, "collector_number": collector_number,
                "foil": foil or finish == "foil", "finish": finish,
            })
    elif extension == ".csv":
        try:
            rows, errors = parse_csv(content, mapping)
        except csv.Error as error:
            raise HTTPException(422, "Le CSV contient des guillemets ou séparateurs mal formés.") from error
    else:
        raise HTTPException(422, "Choisissez une liste TXT ou DEC, un CSV de deck ou un fichier MTGO DEK.")
    if not rows and not errors:
        raise HTTPException(422, "Cette liste ne contient aucune carte.")
    return rows, errors


async def read_upload(file: UploadFile):
    filename = PurePosixPath((file.filename or "Deck.txt").replace("\\", "/"))
    raw = await file.read(MAX_SIZE + 1)
    if len(raw) > MAX_SIZE:
        raise HTTPException(413, "La liste dépasse la limite de 1 Mo.")
    return filename, raw


async def read_list(file, mapping):
    filename, raw = await read_upload(file)
    rows, errors = parse_list(raw, filename.suffix.lower(), mapping)
    return filename, sha256(raw).hexdigest(), rows, errors


def resolve_mtgo_ids(db, rows):
    missing_names = {row["mtgo_id"] for row in rows if row.get("mtgo_id")}
    if not missing_names:
        return rows
    matches = db.scalars(select(CardPrinting).where(or_(
        CardPrinting.mtgo_id.in_(missing_names), CardPrinting.mtgo_foil_id.in_(missing_names),
    )).order_by((CardPrinting.lang == "en").desc(), CardPrinting.scryfall_id))
    by_id = {}
    for printing in matches:
        for identifier, finish in ((printing.mtgo_id, "normal"), (printing.mtgo_foil_id, "foil")):
            if identifier in missing_names:
                by_id.setdefault(identifier, {
                    "name": printing.name, "set_code": printing.set_code.lower(),
                    "collector_number": printing.collector_number.lower(), "finish": finish,
                })
    return [{**row, **by_id[row["mtgo_id"]]} if row.get("mtgo_id") in by_id else row for row in rows]


def prepare(db, rows):
    rows = resolve_mtgo_ids(db, rows)
    names = {face_names(row["name"]) for row in rows if row["section"] != "Suggestions"}
    stock = {}
    if names:
        name_columns = [func.lower(column) for column in (CardPrinting.name, CardPrinting.printed_name)]
        if db.get_bind().dialect.name == "postgresql":
            front = [func.split_part(column, " // ", 1) for column in name_columns]
        else:
            front = [func.substr(column, 1, func.instr(column, " // ") - 1) for column in name_columns]
        matches = db.execute(
            select(InventoryLine, CardPrinting, StorageSpace)
            .join(CardPrinting, CardPrinting.scryfall_id == InventoryLine.printing_id)
            .join(StorageSpace, StorageSpace.id == InventoryLine.space_id)
            .where(or_(*(column.in_(names) for column in name_columns + front)))
            .order_by(InventoryLine.created_at, InventoryLine.id)
        ).all()
        for line, printing, space in matches:
            localized = {face_names(printing.name), face_names(printing.printed_name or printing.name)}
            for name in localized | {name.split(" // ", 1)[0] for name in localized}:
                stock.setdefault(name, []).append((line, printing, space))
        reserved = stock_map(db, [row[0].id for row in matches])
        remaining = {line.id: max(0, line.quantity - reserved.get(line.id, 0)) for line, _, _ in matches}
    else:
        remaining = {}

    allocation, report = {}, []
    # Reserve copies for constrained requests before filling generic lines.
    ordered_rows = sorted(rows, key=lambda row: sum(bool(row.get(field)) for field in (
        "set_code", "edition", "collector_number", "foil", "finish", "lang",
    )), reverse=True)
    for row in ordered_rows:
        if row["section"] == "Suggestions":
            report.append({**row, "assignments": [], "available": 0, "missing": 0, "ignored": True})
            continue
        need = row["quantity"]
        assignments = []
        candidates = sorted(stock.get(face_names(row["name"]), []), key=lambda item: item[0].finish in FOIL)
        for line, printing, space in candidates:
            if row.get("set_code") and printing.set_code.lower() != row["set_code"]:
                continue
            if row.get("edition") and row["edition"] not in (printing.set_code.lower(), (printing.set_name or "").lower()):
                continue
            if row.get("collector_number") and printing.collector_number.lower() != row["collector_number"]:
                continue
            if row.get("lang") and line.lang.lower() != row["lang"]:
                continue
            if row.get("finish") and line.finish.lower() != row["finish"]:
                continue
            if row.get("foil") and line.finish not in FOIL:
                continue
            quantity = min(need, remaining[line.id])
            if not quantity:
                continue
            previous = allocation.get(line.id, (line, 0))[1]
            allocation[line.id] = (line, previous + quantity)
            remaining[line.id] -= quantity
            need -= quantity
            assignments.append({
                "set_code": printing.set_code.upper(), "collector_number": printing.collector_number,
                "space_name": space.name, "lang": line.lang, "finish": line.finish, "quantity": quantity,
            })
            if not need:
                break
        report.append({**row, "assignments": assignments, "available": row["quantity"] - need, "missing": need})
    return allocation, sorted(report, key=lambda row: row["line"])


def seen(db, owner, fingerprint):
    return db.scalar(select(InventoryImport.id).where(
        InventoryImport.owner_id == owner, InventoryImport.fingerprint == fingerprint,
    ).limit(1)) is not None


def plan_token(fingerprint, allocations):
    rows = sorted((str(line_id), quantity) for line_id, (_, quantity) in allocations.items())
    plan = fingerprint + ":" + ",".join(f"{line_id}:{quantity}" for line_id, quantity in rows)
    return sha256(plan.encode("ascii")).hexdigest()


@router.post("/csv-columns")
async def inspect_columns(file: UploadFile = File(...)):
    filename, raw = await read_upload(file)
    if filename.suffix.lower() != ".csv":
        raise HTTPException(422, "La correspondance des colonnes s’applique aux fichiers CSV.")
    _, headers, delimiter, columns = csv_header(decode(raw))
    return {"headers": headers, "delimiter": delimiter, "columns": columns}


@router.post("/preview")
async def preview(
    file: UploadFile | None = File(None), draft_id: UUID | None = Form(None), keep_draft: bool = Form(False),
    column_mapping: str | None = Form(None, max_length=2048),
    user_id: str = Depends(require_user), db: Session = Depends(get_db),
):
    owner = UUID(user_id)
    draft = require_draft(db, owner, "decklist", draft_id) if draft_id else None
    file = draft_file(draft) if draft is not None else require_file(file)
    mapping = load_column_mapping(draft, column_mapping)
    filename, fingerprint, rows, errors = await read_list(file, mapping)
    allocations, report = prepare(db, rows)
    already_imported = seen(db, owner, fingerprint)
    if keep_draft and draft_id is None:
        draft_id = await save_draft(db, owner, "decklist", file, mapping.model_dump() if mapping else None)
    return {"name": filename.stem.strip()[:120] or "Deck",
            "rows": report, "errors": errors, "already_imported": already_imported,
            "draft_id": str(draft_id) if draft_id else None,
            "column_mapping": mapping.model_dump() if mapping else None,
            "preview_token": plan_token(fingerprint, allocations)}


@router.post("")
async def import_decklist(
    file: UploadFile | None = File(None), draft_id: UUID | None = Form(None),
    name: str = Form(..., min_length=1, max_length=120),
    preview_token: str = Form(..., pattern=r"^[0-9a-f]{64}$"),
    column_mapping: str | None = Form(None, max_length=2048),
    allow_duplicate: bool = Form(False), user_id: str = Depends(require_user), db: Session = Depends(get_db),
):
    owner = UUID(user_id)
    draft = require_draft(db, owner, "decklist", draft_id) if draft_id else None
    if draft is not None and draft.result is not None:
        return draft.result
    file = draft_file(draft) if draft is not None else require_file(file)
    mapping = load_column_mapping(draft, column_mapping)
    filename, fingerprint, rows, errors = await read_list(file, mapping)
    if errors:
        raise HTTPException(422, "Certaines lignes sont illisibles. Corrigez le fichier avant l’import.")
    if not allow_duplicate and seen(db, owner, fingerprint):
        raise HTTPException(409, "Ce fichier a déjà été importé. Confirmez sa réutilisation dans l’aperçu.")
    name = name.strip()
    if not name:
        raise HTTPException(422, "Le nom du deck est obligatoire.")
    if db.scalar(select(Deck.id).where(func.lower(Deck.name) == name.lower()).limit(1)):
        raise HTTPException(409, "Un deck porte déjà ce nom.")
    allocations, report = prepare(db, rows)
    if preview_token != plan_token(fingerprint, allocations):
        raise HTTPException(409, "Le stock a changé. Relancez l’aperçu avant de confirmer.")
    if not allocations:
        raise HTTPException(409, "Aucun exemplaire disponible dans vos collections.")
    check_quota(db, "max_decks")
    deck = Deck(name=name)
    db.add(deck)
    db.flush()
    for line, quantity in allocations.values():
        add_from_inventory(db, line, deck.id, quantity)
    total = sum(row["available"] for row in report)
    missing = [row for row in report if row["missing"]]
    db.add(InventoryImport(owner_id=owner, fingerprint=fingerprint, filename=filename.name[:255],
                           destination=name, quantity=total, unmatched=len(missing)))
    result = {"deck_id": str(deck.id), "name": name, "quantity": total, "missing": missing}
    finish_draft(draft, result)
    db.commit()
    return result
