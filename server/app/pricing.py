"""One valuation policy for the dashboard, collections and inventory."""
from uuid import UUID
from decimal import Decimal, InvalidOperation
from sqlalchemy import case, func
from .models import CardPrinting, InventoryLine, UserPreference


def inventory_unit_price(manual: bool):
    market = case(
        (InventoryLine.finish.in_(("foil", "etched")), CardPrinting.price_eur_foil),
        else_=CardPrinting.price_eur,
    )
    return func.coalesce(InventoryLine.manual_price, market) if manual else market

def effective_unit_price(line, card, manual):
    if manual and line.manual_price is not None:
        return line.manual_price
    return card.price_eur_foil if line.finish in {"foil", "etched"} else card.price_eur


def uses_manual_prices(db, user_id):
    if not isinstance(user_id, str):
        return True  # direct internal calls retain the historical default
    preference = db.get(UserPreference, UUID(user_id))
    return not preference or preference.valuation_method != "scryfall"

def imported_manual_price(row, policy):
    if policy == "scryfall":
        return None
    try:
        price = Decimal(row["Purchase price"]) if row.get("Purchase price") else None
    except InvalidOperation:
        return None
    if price is None or not price.is_finite() or price.copy_abs() >= Decimal("9999999999.995"):
        return None
    return price
