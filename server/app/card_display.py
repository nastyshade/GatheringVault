from sqlalchemy import select, tuple_

from .models import CardPrinting


def printing_key(card):
    return card.set_code, card.collector_number, card.oracle_id


def localized_images(db, cards, language):
    if language not in ('fr', 'en'):
        return {}
    numbers = list({(card.set_code, card.collector_number) for card in cards if card.lang != language})
    images = {}
    for start in range(0, len(numbers), 400):
        rows = db.scalars(select(CardPrinting).where(
            CardPrinting.lang == language,
            CardPrinting.image_uri.is_not(None),
            tuple_(CardPrinting.set_code, CardPrinting.collector_number).in_(numbers[start:start + 400]),
        ).order_by(CardPrinting.scryfall_id))
        for card in rows:
            images.setdefault(printing_key(card), card.image_uri)
    return images


def display_image(card, images):
    return images.get(printing_key(card), card.image_uri)


def localized_names(db, cards, language):
    if language != 'fr':
        return {}
    ids = {card.oracle_id for card in cards if card.oracle_id}
    if not ids:
        return {}
    names = {}
    rows = db.scalars(select(CardPrinting).where(
        CardPrinting.oracle_id.in_(ids), CardPrinting.lang == language,
        CardPrinting.printed_name.is_not(None),
    ).order_by(CardPrinting.scryfall_id))
    for card in rows:
        names.setdefault(card.oracle_id, card.printed_name)
        names.setdefault(printing_key(card), card.printed_name)
    return names


def display_name(card, language, names):
    if language == 'en':
        return card.name
    if language == 'fr' and card.lang == 'fr' and card.printed_name:
        return card.printed_name
    return names.get(printing_key(card)) or names.get(card.oracle_id) or card.printed_name or card.name


