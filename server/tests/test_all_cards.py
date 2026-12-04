import unittest
from uuid import uuid4
from sqlalchemy import select
import test_sharing as fixtures
from app.db import VaultSession
from app.models import StorageSpace, InventoryLine, CardPrinting, DeckAllocation, DeckCard

class AllCardsTests(unittest.TestCase):
    setUp=fixtures.SharingTests.setUp
    tearDown=fixtures.SharingTests.tearDown
    login=fixtures.SharingTests.login

    def test_global_list_totals_and_filters_are_private(self):
        with VaultSession(self.engine) as db:
            space=StorageSpace(id=uuid4(),owner_id=self.member,name="Second")
            db.add(space)
            db.flush()
            db.add(InventoryLine(space_id=space.id,printing_id=self.card,lang="en",finish="normal",quantity=2))
            card=db.get(CardPrinting,self.card)
            card.creature_types=["Elf"]
            db.commit()
        items=self.client.get("/inventory").json()
        self.assertEqual(len(items),2)
        self.assertEqual(sum(x["quantity"] for x in items),5)
        self.assertEqual({x["space_name"] for x in items},{"Member collection","Second"})
        stats=self.client.get("/dashboard").json()
        self.assertEqual(stats["distinct_printings"],1)
        self.assertEqual(stats["total_cards"],5)
        self.assertEqual(self.client.get("/inventory/card-filters").json(), {
            "creature_types": ["Elf"], "mana_values": [0], "languages": ["en"],
            "finishes": ["normal"], "conditions": ["near_mint"],
        })
        self.assertEqual(len(self.client.get("/inventory?limit=1&offset=1").json()),1)
        self.assertEqual(self.client.get("/inventory?q=absent").json(),[])

    def test_statistics_filters_match_the_counts_and_scope(self):
        with VaultSession(self.engine) as db:
            for index in range(10):
                card = CardPrinting(scryfall_id=uuid4(), name=f'Card {index}', set_code=f't{index}',
                                    collector_number='1', lang='fr', type_line='Enchantment', rarity='rare', colors=['W'], price_eur_foil=index + 2)
                db.add(card)
                db.flush()
                db.add(InventoryLine(space_id=self.other, printing_id=card.scryfall_id, lang='fr', finish='foil', condition='played', quantity=4))
            db.commit()
        stats = self.client.get('/dashboard/insights').json()
        self.assertEqual(stats['sets'][-1], {'label': 'Autres éditions', 'quantity': 7})
        self.assertEqual(len(stats['sets']), 10)
        self.assertEqual(len(stats['highest_prices']), 10)
        for facet, value, quantity in [
            ('set', 'Autres éditions', 7), ('color', 'Blanc', 40), ('type', 'Enchantements', 40),
            ('rarity', 'Rares', 40), ('lang', 'fr', 40), ('finish', 'foil', 40), ('condition', 'played', 40),
        ]:
            response = self.client.get('/inventory/grouped', params={'facet': facet, 'facet_value': value, 'paging': 'cursor'})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(sum(item['quantity'] for item in response.json()['items']), quantity, facet)
        response = self.client.get('/inventory/grouped', params={'physical_lang': 'fr', 'finish': 'foil', 'condition': 'played'})
        self.assertEqual(sum(item['quantity'] for item in response.json()), 40)

    def test_available_filter_preserves_reserved_variants_of_matching_cards(self):
        with VaultSession(self.engine) as db:
            deck_card = db.scalar(select(DeckCard).where(DeckCard.deck_id == self.otherdeck))
            db.add(DeckAllocation(deck_card_id=deck_card.id, inventory_line_id=self.otherline, quantity=3))
            db.commit()
        params = {'available_only': 'true', 'paging': 'cursor'}
        self.assertEqual(self.client.get('/inventory/grouped', params=params).json()['items'], [])
        with VaultSession(self.engine) as db:
            db.add(InventoryLine(space_id=self.other, printing_id=self.card, lang='en', finish='foil', quantity=2))
            db.commit()
        item = self.client.get('/inventory/grouped', params=params).json()['items'][0]
        self.assertEqual((item['quantity'], item['available_quantity'], len(item['variants'])), (5, 2, 2))
