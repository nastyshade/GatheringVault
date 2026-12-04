import gzip, json, os, shutil, sys, urllib.error, urllib.request, uuid
from datetime import datetime, timezone
from time import sleep

import ijson
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from app.db import engine, SessionLocal
from app.models import CardPrinting, CardSet
from app.migrations import upgrade_database
from app.card_colors import colors_from_card
from app.price_backfill import backfill_localized_prices, backfill_owned_prices
from app.price_history import save_price_history

BULK = "https://api.scryfall.com/bulk-data"
SETS = "https://api.scryfall.com/sets"
MTGJSON_SET_LIST = "https://mtgjson.com/api/v5/SetList.json.gz"
LOCAL_SET_NAMES_FR = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "data", "set_names_fr.json"
)
BATCH_SIZE = 1000
HEADERS = {
    "User-Agent": "GatheringVault/0.1 (+private self-hosted collection manager)",
    "Accept": "application/json;q=0.9,*/*;q=0.8",
}


def open_request(url: str, timeout: int):
    request = urllib.request.Request(url, headers=HEADERS)
    return urllib.request.urlopen(request, timeout=timeout)


def fetch_owned_prices(ids):
    request = urllib.request.Request(
        "https://api.scryfall.com/cards/collection",
        data=json.dumps({"identifiers": [{"id": card_id} for card_id in ids]}).encode(),
        headers={**HEADERS, "Content-Type": "application/json"},
    )
    sleep(0.15)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)["data"]


def iter_cards(path: str, jsonl_gzip: bool):
    if jsonl_gzip:
        with gzip.open(path, "rt", encoding="utf-8") as source:
            for line in source:
                if line.strip():
                    yield json.loads(line)
    else:
        with open(path, "rb") as source:
            yield from ijson.items(source, "item")


def save_batch(db, batch):
    statement = insert(CardPrinting).values(batch)
    db.execute(
        statement.on_conflict_do_update(
            index_elements=["scryfall_id"],
            set_={
                "name": statement.excluded.name,
                "printed_name": statement.excluded.printed_name,
                "set_name": statement.excluded.set_name,
                "set_type": statement.excluded.set_type,
                "released_at": statement.excluded.released_at,
                "image_uri": statement.excluded.image_uri,
                "price_eur": func.coalesce(func.nullif(statement.excluded.price_eur, 0), CardPrinting.price_eur),
                "price_eur_foil": func.coalesce(func.nullif(statement.excluded.price_eur_foil, 0), CardPrinting.price_eur_foil),
                "updated_at": statement.excluded.updated_at,
                "type_line": statement.excluded.type_line,
                "rarity": statement.excluded.rarity,
                "cmc": statement.excluded.cmc,
                "creature_types": statement.excluded.creature_types,
                "colors": statement.excluded.colors,
                "oracle_text": statement.excluded.oracle_text,
                "produced_mana": statement.excluded.produced_mana,
                "mtgo_id": statement.excluded.mtgo_id,
                "mtgo_foil_id": statement.excluded.mtgo_foil_id,
            },
        )
    )
    db.commit()


def save_sets(db, rows):
    statement = insert(CardSet).values(rows)
    db.execute(statement.on_conflict_do_update(
        index_elements=["code"],
        set_={
            "name": statement.excluded.name,
            "name_fr": statement.excluded.name_fr,
            "set_type": statement.excluded.set_type,
            "released_at": statement.excluded.released_at,
            "icon_uri": statement.excluded.icon_uri,
        },
    ))
    db.commit()


def run():
    upgrade_database(engine)

    print("Récupération des informations Scryfall…", flush=True)
    translated_sets = {}
    try:
        with open_request(MTGJSON_SET_LIST, timeout=120) as response:
            payload = json.loads(gzip.decompress(response.read()))
        translated_sets = {
            item["code"].lower(): (item.get("translations") or {}).get("French")
            for item in payload.get("data", [])
        }
    except (OSError, ValueError, urllib.error.URLError) as error:
        print(f"Noms français MTGJSON indisponibles, conservation des noms anglais : {error}", flush=True)
    try:
        with open(LOCAL_SET_NAMES_FR, "r", encoding="utf-8") as source:
            local_names = json.load(source)
        translated_sets.update({code.lower(): name for code, name in local_names.items()})
        print(f"Noms français locaux chargés : {len(local_names)} corrections.", flush=True)
    except (OSError, ValueError) as error:
        print(f"Catalogue français local indisponible : {error}", flush=True)
    with open_request(SETS, timeout=60) as response:
        sets_payload = json.load(response)
    with open_request(BULK, timeout=60) as response:
        metadata = json.load(response)

    bulk_item = next(
        (
            item
            for item in metadata.get("data", [])
            if item.get("type") == "all_cards"
        ),
        None,
    )
    if bulk_item is None:
        raise RuntimeError("Scryfall ne fournit pas l'entrée all_cards.")

    download_uri = bulk_item.get("jsonl_download_uri")
    jsonl_gzip = bool(download_uri)

    if not download_uri:
        download_uri = bulk_item.get("download_uri")

    if not download_uri and bulk_item.get("uri"):
        with open_request(bulk_item["uri"], timeout=60) as response:
            bulk_item = json.load(response)

        download_uri = bulk_item.get("jsonl_download_uri")
        jsonl_gzip = bool(download_uri)

        if not download_uri:
            download_uri = bulk_item.get("download_uri")

    if not download_uri:
        raise RuntimeError(
            "Scryfall n'a fourni aucune URL de téléchargement pour all_cards."
        )

    filename = "all-cards.jsonl.gz" if jsonl_gzip else "all-cards.json"
    target = os.path.join("/data/scryfall", filename)
    os.makedirs(os.path.dirname(target), exist_ok=True)

    size = bulk_item.get("compressed_size")
    size_note = f" ({size / 1024 / 1024:.0f} Mio)" if size else ""
    print(f"Téléchargement du catalogue all_cards{size_note}…", flush=True)

    with open_request(download_uri, timeout=1200) as source:
        with open(target + ".partial", "wb") as destination:
            shutil.copyfileobj(source, destination)
    os.replace(target + ".partial", target)

    print("Import progressif dans PostgreSQL…", flush=True)
    db = SessionLocal()
    batch = []
    imported = 0

    try:
        save_sets(db, [{
            "code": item["code"].lower(),
            "name": item["name"],
            "name_fr": translated_sets.get(item["code"].lower()),
            "set_type": item.get("set_type"),
            "released_at": datetime.fromisoformat(item["released_at"]) if item.get("released_at") else None,
            "icon_uri": item.get("icon_svg_uri"),
        } for item in sets_payload.get("data", [])])
        for card in iter_cards(target, jsonl_gzip):
            prices = card.get("prices", {})
            faces = card.get("card_faces") or []
            images = card.get("image_uris") or (faces[0].get("image_uris", {}) if faces else {})
            type_line = card.get("type_line") or ""
            subtypes = type_line.split("—", 1)[1].strip().split() if "Creature" in type_line and "—" in type_line else []

            batch.append(
                {
                    "scryfall_id": uuid.UUID(card["id"]),
                    "oracle_id": (
                        uuid.UUID(card["oracle_id"])
                        if card.get("oracle_id")
                        else None
                    ),
                    "name": card["name"],
                    "printed_name": card.get("printed_name"),
                    "set_code": card["set"],
                    "set_name": card.get("set_name"),
                    "set_type": card.get("set_type"),
                    "released_at": datetime.fromisoformat(card["released_at"]) if card.get("released_at") else None,
                    "collector_number": card["collector_number"],
                    "mtgo_id": card.get("mtgo_id"),
                    "mtgo_foil_id": card.get("mtgo_foil_id"),
                    "lang": card["lang"],
                    "type_line": type_line,
                    "rarity": card.get("rarity"),
                    "colors": colors_from_card(card),
                    "oracle_text": card.get("oracle_text") or "\n//\n".join(face.get("oracle_text") or "" for face in faces) or None,
                    "produced_mana": card.get("produced_mana"),
                    "cmc": card.get("cmc"),
                    "creature_types": subtypes,
                    "image_uri": images.get("normal"),
                    "price_eur": prices.get("eur"),
                    "price_eur_foil": prices.get("eur_foil"),
                    "updated_at": datetime.now(timezone.utc).replace(tzinfo=None),
                }
            )

            if len(batch) >= BATCH_SIZE:
                save_batch(db, batch)
                imported += len(batch)
                batch = []

                if imported % 10000 == 0:
                    print(f"{imported:,} impressions importées", flush=True)

        if batch:
            save_batch(db, batch)
            imported += len(batch)

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    print("Rattrapage des prix des impressions localisées…", flush=True)
    backfilled = backfill_localized_prices(engine)
    print("Vérification des cotes manquantes parmi les cartes possédées…", flush=True)
    with SessionLocal() as db:
        try:
            recovered = backfill_owned_prices(db, fetch_owned_prices)
            print(f"{recovered:,} impressions possédées complétées via Scryfall.", flush=True)
        except (OSError, ValueError, KeyError) as error:
            print(f"Rattrapage des cotes interrompu : {error}", flush=True)
        save_price_history(db, datetime.now(timezone.utc).date())

    print(
        f"Catalogue Scryfall actualisé : {imported:,} impressions, "
        f"{backfilled:,} impressions localisées complétées.",
        flush=True,
    )


if __name__ == "__main__":
    import fcntl
    os.makedirs("/data/scryfall", exist_ok=True)
    with open("/data/scryfall/import.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        run()

