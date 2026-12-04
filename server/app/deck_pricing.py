"""Deck estimates use catalogue prices only; no collection inventory is implied."""
from decimal import Decimal

def line_value(line, card):
    quantity = max(0, line.quantity or 0)
    foil = max(0, min(line.foil_quantity or 0, quantity))
    normal = quantity - foil
    value = Decimal("0")
    missing = 0
    for count, price in ((normal, card.price_eur), (foil, card.price_eur_foil)):
        if price is None:
            missing += count
        else:
            value += Decimal(str(price)) * count
    return {"price_eur": str(card.price_eur) if card.price_eur is not None else None,
            "price_eur_foil": str(card.price_eur_foil) if card.price_eur_foil is not None else None,
            "estimated_value": str(value.quantize(Decimal("0.01"))),
            "unpriced_quantity": missing}

def total_value(rows):
    values = [line_value(line, card) for line, card in rows]
    return {"estimated_value": str(sum((Decimal(v["estimated_value"]) for v in values), Decimal("0.00"))),
            "unpriced_quantity": sum(v["unpriced_quantity"] for v in values)}
