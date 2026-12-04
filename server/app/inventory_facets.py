from typing import Literal

from sqlalchemy import String, case, cast, func, or_, select

from .models import CardPrinting, InventoryLine

InventoryFacet = Literal['color', 'set', 'type', 'rarity', 'legendary', 'lang', 'finish', 'condition']
TOP_EDITION_COUNT = 9


def color_facet():
    words = ' ' + func.coalesce(CardPrinting.type_line, '') + ' '
    encoded = cast(CardPrinting.colors, String)
    scope = ~or_(words.contains(' Land '), words.contains(' Token '))
    names = {'W': 'Blanc', 'U': 'Bleu', 'B': 'Noir', 'R': 'Rouge', 'G': 'Vert'}
    group = case(
        (encoded == '[]', 'Incolore'),
        (encoded.contains(','), 'Multicolore'),
        *((encoded.contains(f'"{code}"'), label) for code, label in names.items()),
        else_='Non renseigné',
    )
    return scope, group


def type_facet():
    types = {
        'Creature': 'Créatures', 'Instant': 'Éphémères', 'Sorcery': 'Rituels',
        'Enchantment': 'Enchantements', 'Artifact': 'Artefacts', 'Land': 'Terrains',
        'Planeswalker': 'Planeswalkers', 'Battle': 'Batailles',
    }
    return case(*((CardPrinting.type_line.contains(code), label) for code, label in types.items()),
                (CardPrinting.type_line.is_(None), 'Non renseigné'), else_='Autres')


def rarity_facet():
    return case(
        (CardPrinting.rarity == 'common', 'Communes'), (CardPrinting.rarity == 'uncommon', 'Peu communes'),
        (CardPrinting.rarity == 'rare', 'Rares'), (CardPrinting.rarity == 'mythic', 'Mythiques'),
        (CardPrinting.rarity.is_(None), 'Rareté non renseignée'), else_='Autres raretés',
    )


def legendary_facet():
    return case(
        (CardPrinting.type_line.contains('Legendary '), 'Légendaires'),
        (or_(CardPrinting.type_line.is_(None), CardPrinting.type_line == ''), 'Type non renseigné'),
        else_='Non légendaires',
    )


def inventory_facet_conditions(facet: InventoryFacet, value: str):
    if facet == 'color':
        scope, column = color_facet()
        return scope, column == value
    if facet == 'set' and value == 'Autres éditions':
        printing = CardPrinting.__table__.alias('edition_printing')
        top = (select(printing.c.set_code).select_from(InventoryLine)
               .join(printing, printing.c.scryfall_id == InventoryLine.printing_id)
               .group_by(printing.c.set_code)
               .order_by(func.sum(InventoryLine.quantity).desc(), printing.c.set_code).limit(TOP_EDITION_COUNT)
               .correlate(None))
        return (CardPrinting.set_code.not_in(top),)
    if facet == 'lang' and value == 'Autres langues':
        return (InventoryLine.lang.not_in(('fr', 'en')),)
    columns = {'set': CardPrinting.set_code, 'type': type_facet(), 'rarity': rarity_facet(),
               'legendary': legendary_facet(), 'lang': InventoryLine.lang,
               'finish': InventoryLine.finish, 'condition': InventoryLine.condition}
    return (columns[facet] == value,)
