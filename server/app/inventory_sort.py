import re
from sqlalchemy import String, case, cast, func
from .models import CardPrinting, InventoryLine
from .pricing import inventory_unit_price

RARITY_ORDER = {"common": 1, "uncommon": 2, "rare": 3, "mythic": 4, "special": 5, "bonus": 6}


def collector_sort_key(value):
    """Natural, case-insensitive key for numeric and suffixed collector numbers."""
    return tuple(
        (0, int(part)) if part.isdigit() else (1, part.casefold())
        for part in re.split(r"(\d+)", value or "")
        if part
    )


def inventory_order(sort_by="default", direction="asc", manual_prices=False):
    if sort_by == "default":
        return (InventoryLine.updated_at.desc(), InventoryLine.id)
    color_text = cast(CardPrinting.colors, String)
    mask = sum(case((color_text.contains('"' + color + '"'), 2 ** index), else_=0)
               for index, color in enumerate(("W", "U", "B", "R", "G")))
    color_rank = case((mask.in_((0, 1, 2, 4, 8, 16)), mask), else_=32 + mask)
    price = inventory_unit_price(manual_prices)
    value = {"mana": CardPrinting.cmc, "color": color_rank,
             "type": func.nullif(CardPrinting.type_line, ""),
             "quantity": InventoryLine.quantity, "price": price,
             "rarity": case(RARITY_ORDER, value=CardPrinting.rarity),
             "collector": func.lower(CardPrinting.collector_number)}[sort_by]
    ordered = value.desc() if direction == "desc" else value.asc()
    return (ordered.nulls_last(), CardPrinting.name, InventoryLine.id)
