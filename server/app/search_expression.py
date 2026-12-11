"""Scryfall-style expression parsing for the indexed local catalogue."""
import re
from decimal import Decimal
from fastapi import HTTPException
from sqlalchemy import and_, or_, not_, func, cast, String, case, select
from .models import CardPrinting, InventoryLine, DeckCard
from .search_filters import card_name_condition, contains, search_conditions, CARD_TYPES, COLORS, OPERATORS

TOKEN = re.compile(r'\s*(\(|\)|\bOR\b|\bAND\b|\bNOT\b|-?(?:[^\s()"]+|"[^"]*")+)\s*', re.I)
ALIASES = {"t": "type", "c": "color", "e": "set", "s": "set", "o": "text",
           "oracle": "text", "r": "rarity", "mv": "cmc", "eur": "price"}


def expression(query, scope):
    if len(query) > 500:
        raise HTTPException(422, "La recherche est limitée à 500 caractères.")
    tokens = []
    position = 0
    while position < len(query):
        match = TOKEN.match(query, position)
        if not match:
            raise HTTPException(422, "Vérifiez les guillemets de la recherche.")
        tokens.append(match[1])
        position = match.end()
    if not tokens:
        raise HTTPException(422, "Saisissez un nom ou un filtre.")
    if len(tokens) > 100:
        raise HTTPException(422, "La recherche contient trop de termes.")
    index = 0

    def atom():
        nonlocal index
        if index >= len(tokens):
            raise HTTPException(422, "Expression de recherche incomplète.")
        token = tokens[index]
        index += 1
        if token.upper() == "NOT" or token == "-":
            return not_(atom())
        if token == "(":
            result = disjunction()
            if index >= len(tokens) or tokens[index] != ")":
                raise HTTPException(422, "Une parenthèse fermante manque.")
            index += 1
            return result
        if token.upper() in (")", "OR", "AND"):
            raise HTTPException(422, "Vérifiez les opérateurs de recherche.")
        return term(token, scope)

    def conjunction():
        nonlocal index
        conditions = [atom()]
        while index < len(tokens) and tokens[index].upper() not in ("OR", ")"):
            if tokens[index].upper() == "AND":
                index += 1
            conditions.append(atom())
        return and_(*conditions)

    def disjunction():
        nonlocal index
        conditions = [conjunction()]
        while index < len(tokens) and tokens[index].upper() == "OR":
            index += 1
            conditions.append(conjunction())
        return or_(*conditions)

    result = disjunction()
    if index != len(tokens):
        raise HTTPException(422, "Parenthèse inattendue.")
    return result


def term(token, scope):
    if token.startswith("-"):
        return not_(term(token[1:], scope))
    if token.startswith('!"') and token.endswith('"'):
        return or_(func.lower(CardPrinting.name) == token[2:-1].lower(), func.lower(CardPrinting.printed_name) == token[2:-1].lower())
    match = re.fullmatch(r'([a-z]+)(:|<=|>=|=|<|>)(.+)', token, re.I)
    if not match:
        return card_name_condition(token.strip('"'))
    key, op, value = match.groups()
    key = ALIASES.get(key.lower(), key.lower())
    value = value.strip('"').lower()
    if key in ("cmc", "price"):
        number = re.fullmatch(r'(<=|>=|=|<|>)?(\d{1,10}(?:[.,]\d{1,2})?)', value)
        if not number:
            raise HTTPException(422, "Valeur numérique incorrecte.")
        operator = number[1] or ("=" if op == ":" else op)
        column = CardPrinting.cmc if key == "cmc" else CardPrinting.price_eur
        return getattr(column, OPERATORS[operator])(Decimal(number[2].replace(",", ".")))
    if key == "rarity":
        values = {"c":"common", "u":"uncommon", "r":"rare", "m":"mythic",
                  "commune":"common", "unco":"uncommon", "mythique":"mythic"}
        value = values.get(value, value)
        order = ["common", "uncommon", "rare", "mythic"]
        if value not in order:
            raise HTTPException(422, "Rareté inconnue.")
        n = order.index(value)
        allowed = {"<":order[:n], "<=":order[:n+1], ">":order[n+1:], ">=":order[n:]}.get(op, [value])
        return CardPrinting.rarity.in_(allowed)
    if key == "color":
        if value in {"c", "colorless", "incolore"}:
            empty = cast(CardPrinting.colors, String) == "[]"
            if op == ">":
                return not_(empty)
            if op == ">=":
                return CardPrinting.colors.is_not(None)
            if op == "<":
                return CardPrinting.scryfall_id.is_(None)
            return empty
        if value == "m":
            value = "multicolor"
        if value in COLORS or value in {"multi","multicolor","multicolore"}:
            if op == ":":
                return and_(*search_conditions(f"color:{value}", scope))
        colors = COLORS.get(value, value.upper())
        if not set(colors) <= set("WUBRG") or not colors:
            raise HTTPException(422, "Couleur inconnue.")
        column = cast(CardPrinting.colors, String)
        has = {color: column.contains(f'"{color}"') for color in "WUBRG"}
        conditions = [has[c] for c in colors]
        if op in ("=", "<=", "<"):
            conditions += [not_(has[c]) for c in "WUBRG" if c not in colors]
        if op in ("<", "<="):
            conditions = [not_(has[c]) for c in "WUBRG" if c not in colors]
        if op in ("<", ">"):
            count = sum(case((has[c], 1), else_=0) for c in "WUBRG")
            conditions.append(count < len(colors) if op == "<" else count > len(colors))
        return and_(*conditions)
    if op != ":":
        raise HTTPException(422, "Cet opérateur nécessite deux-points.")
    if key == "lang" and scope == "library":
        inventory_match = select(InventoryLine.id).where(
            InventoryLine.printing_id == CardPrinting.scryfall_id,
            func.lower(InventoryLine.lang) == value,
        ).correlate(CardPrinting).exists()
        deck_match = select(DeckCard.id).where(
            DeckCard.printing_id == CardPrinting.scryfall_id,
            func.lower(func.coalesce(DeckCard.physical_lang, CardPrinting.lang)) == value,
        ).correlate(CardPrinting).exists()
        return or_(inventory_match, deck_match)
    if key in {"type", "text", "set", "lang", "deck", "absent"}:
        return and_(*search_conditions(f'{key}:"{value}"', scope))
    if key == "name":
        return card_name_condition(value)
    if key in {"number", "cn"}:
        return func.lower(CardPrinting.collector_number) == value
    if key == "is" and value in {"legendary", "legend", "token"}:
        return contains(CardPrinting.type_line, "token" if value == "token" else "legendary")
    raise HTTPException(422, f"Filtre local non pris en charge : {key}. Utilisez le mode Scryfall pour la syntaxe complète.")
