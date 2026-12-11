import re
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import String, and_, cast, func, or_, select
from sqlalchemy.orm import aliased

from .models import CardPrinting, Deck, DeckCard, InventoryLine
from .search_type_names import english_type

FILTER = re.compile(r'(?:^|\s)(type|color|set|price|lang|deck|text|absent):(?:"([^"]+)"|(\S+))', re.I)
CARD_TYPES = {
    "créature": "creature", "rituel": "sorcery", "éphémère": "instant",
    "enchantement": "enchantment", "artefact": "artifact", "terrain": "land",
    "bataille": "battle",
}
COLORS = {
    "w": "W", "white": "W", "blanc": "W", "u": "U", "blue": "U", "bleu": "U",
    "b": "B", "black": "B", "noir": "B", "r": "R", "red": "R", "rouge": "R",
    "g": "G", "green": "G", "vert": "G",
}
OPERATORS = {"<": "__lt__", "<=": "__le__", "=": "__eq__", ">=": "__ge__", ">": "__gt__"}


def contains(column, value):
    return func.lower(column).contains(value.lower(), autoescape=True)


def card_name_condition(name):
    translated = aliased(CardPrinting)
    translated_match = select(translated.scryfall_id).where(
        translated.oracle_id == CardPrinting.oracle_id,
        contains(translated.printed_name, name),
    ).correlate(CardPrinting).exists()
    return or_(contains(CardPrinting.name, name), contains(CardPrinting.printed_name, name),
               translated_match)


def search_conditions(query, scope):
    terms = []
    for match in FILTER.finditer(query):
        key, value = match[1].lower(), (match[2] or match[3]).strip().lower()
        if key == "type":
            terms.append(and_(*(contains(CardPrinting.type_line, word) for word in english_type(value).split())))
        elif key == "color":
            colors = cast(CardPrinting.colors, String)
            if value in {"colorless", "incolore", "c"}:
                terms.append(colors == "[]")
            elif value in {"multicolor", "multicolore", "multi"}:
                terms.append(colors.contains(","))
            elif value in COLORS:
                terms.append(colors.contains(f'"{COLORS[value]}"'))
            else:
                raise HTTPException(422, "Couleur de recherche inconnue.")
        elif key == "set":
            terms.append(func.lower(CardPrinting.set_code) == value)
        elif key == "lang":
            language = InventoryLine.lang if scope == "collections" else (
                func.coalesce(DeckCard.physical_lang, CardPrinting.lang) if scope == "decks" else CardPrinting.lang
            )
            terms.append(func.lower(language) == value)
        elif key == "text":
            terms.append(contains(CardPrinting.oracle_text, value))
        elif key == "price":
            price = re.fullmatch(r"(<=|>=|[<=>])?(\d{1,10}(?:[.,]\d{1,2})?)", value)
            if not price:
                raise HTTPException(422, "Indiquez un prix comme price:>10 ou price:<=2,50.")
            operator = OPERATORS[price[1] or "="]
            terms.append(getattr(CardPrinting.price_eur, operator)(Decimal(price[2].replace(",", "."))))
        elif key == "deck":
            if scope == "decks":
                terms.append(contains(Deck.name, value))
            else:
                terms.append(
                    select(DeckCard.id).join(Deck, Deck.id == DeckCard.deck_id)
                    .where(DeckCard.printing_id == CardPrinting.scryfall_id, contains(Deck.name, value))
                    .correlate(CardPrinting).exists()
                )
        elif key == "absent":
            if scope != "scryfall" or value not in {"true", "false", "oui", "non"}:
                raise HTTPException(422, "Utilisez absent:oui ou absent:non dans le catalogue Scryfall.")
            owned = aliased(CardPrinting)
            has_copy = (
                select(InventoryLine.id).join(owned, owned.scryfall_id == InventoryLine.printing_id)
                .where(func.coalesce(owned.oracle_id, owned.scryfall_id) ==
                       func.coalesce(CardPrinting.oracle_id, CardPrinting.scryfall_id))
                .correlate(CardPrinting).exists()
            )
            terms.append(~has_copy if value in {"true", "oui"} else has_copy)
    name = FILTER.sub(" ", query).strip()
    if name:
        terms.append(card_name_condition(name))
    return terms
