"""Recover localized Scryfall prices from a matching printing."""
from decimal import Decimal, InvalidOperation
from uuid import UUID

from sqlalchemy import or_, select, text, update

from .models import CardPrinting, InventoryLine


def backfill_localized_prices(engine) -> int:
    """Fill only missing EUR fields for the same oracle/set/collector number."""
    if engine.dialect.name != "postgresql":
        return 0
    statement = text("""
        WITH matching_prices AS (
            SELECT oracle_id, set_code, collector_number,
                   COALESCE(MAX(NULLIF(price_eur, 0)) FILTER (WHERE lang = 'en'),
                            MAX(NULLIF(price_eur, 0))) AS price_eur,
                   COALESCE(MAX(NULLIF(price_eur_foil, 0)) FILTER (WHERE lang = 'en'),
                            MAX(NULLIF(price_eur_foil, 0))) AS price_eur_foil
            FROM card_printings
            WHERE oracle_id IS NOT NULL
              AND (price_eur IS NOT NULL OR price_eur_foil IS NOT NULL)
            GROUP BY oracle_id, set_code, collector_number
        ), updated AS (
            UPDATE card_printings AS local
               SET price_eur = COALESCE(NULLIF(local.price_eur, 0), source.price_eur, local.price_eur),
                   price_eur_foil = COALESCE(NULLIF(local.price_eur_foil, 0), source.price_eur_foil, local.price_eur_foil)
              FROM matching_prices AS source
             WHERE local.oracle_id = source.oracle_id
               AND local.set_code = source.set_code
               AND local.collector_number = source.collector_number
               AND ((NULLIF(local.price_eur, 0) IS NULL AND source.price_eur IS NOT NULL)
                 OR (NULLIF(local.price_eur_foil, 0) IS NULL AND source.price_eur_foil IS NOT NULL))
            RETURNING local.scryfall_id
        ) SELECT COUNT(*) FROM updated
    """)
    with engine.begin() as connection:
        return int(connection.scalar(statement) or 0)

SCRYFALL_BATCH_SIZE = 75


def backfill_owned_prices(db, fetch_prices) -> int:
    """Ask Scryfall only for owned printings whose held finish has no EUR quote."""
    fields = ("price_eur", "price_eur_foil")
    foil = InventoryLine.finish.in_(("foil", "etched"))
    ids = [
        str(printing_id)
        for printing_id in db.scalars(
            select(CardPrinting.scryfall_id)
            .join(InventoryLine, InventoryLine.printing_id == CardPrinting.scryfall_id)
            .where(or_(
                ~foil & or_(CardPrinting.price_eur.is_(None), CardPrinting.price_eur == 0),
                foil & or_(CardPrinting.price_eur_foil.is_(None), CardPrinting.price_eur_foil == 0),
            ))
            .distinct().order_by(CardPrinting.scryfall_id)
        )
    ]
    # Close the read transaction before making network requests.
    db.rollback()
    recovered = set()
    for start in range(0, len(ids), SCRYFALL_BATCH_SIZE):
        batch = set(ids[start:start + SCRYFALL_BATCH_SIZE])
        for card in fetch_prices(sorted(batch)):
            if card.get("id") not in batch:
                continue
            prices = card.get("prices") or {}
            for field, key in zip(fields, ("eur", "eur_foil")):
                try:
                    value = Decimal(str(prices.get(key)))
                except InvalidOperation:
                    continue
                if not value.is_finite() or not Decimal("0.005") <= value < Decimal("9999999999.995"):
                    continue
                column = getattr(CardPrinting, field)
                result = db.execute(update(CardPrinting).where(
                    CardPrinting.scryfall_id == UUID(card["id"]),
                    or_(column.is_(None), column == 0),
                ).values({field: value}))
                if result.rowcount:
                    recovered.add(card["id"])
        db.commit()
    return len(recovered)
