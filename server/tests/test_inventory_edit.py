"""Route regression tests on an isolated in-memory database, never production."""
import unittest
from uuid import uuid4
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from app.auth import require_user
from app.db import Base, get_db
from app.inventory_edit import router
from app.models import CardPrinting, Deck, DeckAllocation, DeckCard, InventoryLine, StorageSpace


class InventoryEditTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.a = StorageSpace(owner_id=uuid4(), name="A", color="#000000")
        self.b = StorageSpace(owner_id=uuid4(), name="B", color="#ffffff")
        oracle = uuid4()
        self.en = CardPrinting(scryfall_id=uuid4(), oracle_id=oracle, name="Forest", set_code="m21", collector_number="273", lang="en")
        self.fr = CardPrinting(scryfall_id=uuid4(), oracle_id=oracle, name="Forest", printed_name="Forêt", set_code="m21", collector_number="273", lang="fr")
        self.db.add_all([self.a, self.b, self.en, self.fr]); self.db.flush()
        self.line = InventoryLine(printing_id=self.en.scryfall_id, space_id=self.a.id, lang="en", finish="normal", quantity=2, source_data={"original": "preserved"})
        self.db.add(self.line); self.db.commit()
        app = FastAPI(); app.include_router(router)
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[require_user] = lambda: "test"
        self.client = TestClient(app)
        self.values = dict(quantity=2, space_id=str(self.a.id), lang="en", finish="normal", condition="near_mint")

    def tearDown(self):
        self.db.close(); self.engine.dispose()

    def put(self, **changes):
        return self.client.put(f"/inventory/{self.line.id}", json=self.values | changes)

    def test_move_and_edit_preserves_source(self):
        self.assertEqual(self.put(space_id=str(self.b.id), finish="foil", manual_price="0", quantity=3).status_code, 200)
        self.db.refresh(self.line)
        self.assertEqual(self.line.space_id, self.b.id)
        self.assertEqual(self.line.quantity, 3)
        self.assertEqual(self.line.manual_price, 0)
        self.assertEqual(self.line.source_data, {"original": "preserved"})

    def test_language_changes_printing(self):
        self.assertEqual(self.put(lang="fr").status_code, 200)
        self.db.refresh(self.line)
        self.assertEqual(self.line.printing_id, self.fr.scryfall_id)

    def test_unavailable_language_rejected(self):
        self.assertEqual(self.put(lang="ja").status_code, 422)
        self.assertEqual(self.line.lang, "en")

    def test_move_with_different_manual_prices_requires_a_choice(self):
        other = InventoryLine(printing_id=self.en.scryfall_id, space_id=self.b.id, lang="en", finish="normal", quantity=5, manual_price=3)
        self.db.add(other); self.db.commit()
        self.assertEqual(self.put(space_id=str(self.b.id), quantity=9).status_code, 409)
        self.db.refresh(self.line); self.db.refresh(other)
        self.assertEqual(self.line.space_id, self.a.id)
        self.assertEqual(self.line.quantity, 2)
        self.assertEqual(other.quantity, 5)
        response = self.client.put(f"/inventory/{self.line.id}?price_choice=destination", json=self.values | {"space_id": str(self.b.id)})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['id'], str(other.id))
        self.assertEqual((other.quantity, other.manual_price), (7, 3))

    def test_bulk_move_merges_stock_and_allocations_for_same_deck(self):
        self.b.owner_id = self.a.owner_id
        target = InventoryLine(printing_id=self.en.scryfall_id, space_id=self.b.id, lang="en", finish="normal", quantity=5)
        deck = Deck(owner_id=self.a.owner_id, name="Test deck")
        self.db.add_all([target, deck]); self.db.flush()
        card = DeckCard(deck_id=deck.id, printing_id=self.en.scryfall_id, quantity=3)
        self.db.add(card); self.db.flush()
        self.db.add_all([
            DeckAllocation(deck_card_id=card.id, inventory_line_id=self.line.id, quantity=1),
            DeckAllocation(deck_card_id=card.id, inventory_line_id=target.id, quantity=2),
        ])
        self.db.commit()
        source_id = self.line.id
        self.db.info.update(tenant_required=True, user_id=self.a.owner_id)

        response = self.client.post('/inventory/bulk-edit', json={
            'line_ids': [str(source_id)], 'changes': {'space_id': str(self.b.id)},
        })

        self.assertEqual(response.status_code, 200, response.text)
        self.assertIsNone(self.db.get(InventoryLine, source_id))
        self.assertEqual(target.quantity, 7)
        allocation = self.db.query(DeckAllocation).one()
        self.assertEqual((allocation.inventory_line_id, allocation.quantity), (target.id, 3))

    def test_invalid_target_rejected(self):
        self.assertEqual(self.put(space_id=str(uuid4())).status_code, 400)

    def test_clear_manual_price(self):
        self.line.manual_price = 12; self.db.commit()
        self.assertEqual(self.put(manual_price=None).status_code, 200)
        self.db.refresh(self.line)
        self.assertIsNone(self.line.manual_price)

    def test_dashboard_matches_collection_values(self):
        from app.main import dashboard, list_spaces
        from decimal import Decimal
        self.en.price_eur = Decimal("10.00")
        self.en.price_eur_foil = Decimal("20.00")
        self.line.manual_price = Decimal("3.25")
        self.db.add(InventoryLine(printing_id=self.en.scryfall_id, space_id=self.b.id, lang="en", finish="etched", quantity=3))
        self.db.commit()
        self.assertEqual(dashboard(self.db)["estimated_value"], 66.5)
        self.assertEqual(dashboard(self.db)["estimated_value"], sum(s["total_value"] for s in list_spaces(self.db)))
        self.line.manual_price = Decimal("0")
        self.db.commit()
        self.assertEqual(dashboard(self.db)["estimated_value"], 60)

    def test_inventory_distinguishes_missing_market_price_from_manual_zero(self):
        from decimal import Decimal
        from app.main import inventory_rows
        from sqlalchemy import select

        query = select(InventoryLine, CardPrinting, StorageSpace).join(
            CardPrinting, InventoryLine.printing_id == CardPrinting.scryfall_id
        ).join(StorageSpace, InventoryLine.space_id == StorageSpace.id)
        self.assertIsNone(inventory_rows(self.db, query, "en", True)[0]["unit_price"])

        self.line.manual_price = Decimal("0.00")
        self.en.price_eur = Decimal("42.70")
        self.db.commit()
        self.assertEqual(Decimal(inventory_rows(self.db, query, "en", True)[0]["unit_price"]), 0)
        self.assertEqual(Decimal(inventory_rows(self.db, query, "en", False)[0]["unit_price"]), Decimal("42.70"))

    def test_large_mana_value_is_not_precision_limited(self):
        from decimal import Decimal
        self.assertIsNone(CardPrinting.__table__.c.cmc.type.precision)
        self.en.cmc = Decimal("1000000")
        self.db.commit()
        self.db.refresh(self.en)
        self.assertEqual(self.en.cmc, Decimal("1000000"))

    def test_bulk_preserves_quantities_and_unselected_fields(self):
        other = InventoryLine(printing_id=self.fr.scryfall_id, space_id=self.a.id, lang="fr", finish="foil", quantity=7)
        self.db.add(other); self.db.commit()
        response = self.client.post("/inventory/bulk-edit", json={"line_ids":[str(self.line.id),str(other.id)],"changes":{"space_id":str(self.b.id),"misprint":True}})
        self.assertEqual(response.status_code, 200)
        self.db.refresh(other); self.db.refresh(self.line)
        self.assertEqual((self.line.quantity,other.quantity),(2,7))
        self.assertEqual((self.line.space_id,other.space_id),(self.b.id,self.b.id))
        self.assertEqual(other.finish,"foil")
        self.assertTrue(other.misprint)

    def test_bulk_collision_rolls_back_every_line(self):
        other = InventoryLine(printing_id=self.en.scryfall_id, space_id=self.a.id, lang="en", finish="foil", quantity=7)
        self.db.add(other); self.db.commit()
        response = self.client.post("/inventory/bulk-edit",json={"line_ids":[str(self.line.id),str(other.id)],"changes":{"finish":"normal","manual_price":"12"}})
        self.assertEqual(response.status_code,409)
        self.db.refresh(other);self.db.refresh(self.line)
        self.assertEqual(other.finish,"foil")
        self.assertIsNone(self.line.manual_price)
        self.assertIsNone(other.manual_price)

    def test_bulk_stale_selection_and_bad_fields(self):
        url="/inventory/bulk-edit"
        self.assertEqual(self.client.post(url,json={"line_ids":[str(self.line.id),str(uuid4())],"changes":{"misprint":True}}).status_code,409)
        self.db.refresh(self.line);self.assertFalse(self.line.misprint)
        self.assertEqual(self.client.post(url,json={"line_ids":[str(self.line.id)],"changes":{"quantity":0}}).status_code,422)
        self.assertEqual(self.client.post(url,json={"line_ids":[str(self.line.id)],"changes":{}}).status_code,422)

    def test_deck_metadata_and_display_language(self):
        from app.models import Deck, DeckCard
        from app.main import get_deck, list_decks
        deck=Deck(owner_id=uuid4(), name="Test deck")
        self.en.type_line="Basic Land — Forest"
        self.en.cmc=0
        self.en.creature_types=[]
        self.en.image_uri = 'https://example.test/en.jpg'
        self.fr.image_uri = 'https://example.test/fr.jpg'
        self.db.add(deck);self.db.flush()
        self.db.add(DeckCard(deck_id=deck.id,printing_id=self.en.scryfall_id,quantity=4));self.db.commit()
        french=get_deck(deck.id,self.db,display_lang="fr")["cards"][0]
        english=get_deck(deck.id,self.db,display_lang="en")["cards"][0]
        self.assertEqual(french["name"],"Forêt")
        self.assertEqual(english["name"],"Forest")
        self.assertEqual(french['image_uri'], self.fr.image_uri)
        self.assertEqual(english['image_uri'], self.en.image_uri)
        self.assertEqual(list_decks(self.db, display_lang='fr')[0]['cover_image'], self.fr.image_uri)
        self.fr.collector_number = '274'
        self.db.commit()
        self.assertEqual(get_deck(deck.id, self.db, display_lang='fr')['cards'][0]['image_uri'], self.en.image_uri)
        self.assertEqual(french["type_line"],"Basic Land — Forest")
        self.assertEqual(french["cmc"],0)
        self.assertEqual(french["quantity"],4)
        self.assertEqual(french["id"],str(self.en.scryfall_id))
        self.assertEqual(self.line.quantity,2)


if __name__ == "__main__":
    unittest.main()
