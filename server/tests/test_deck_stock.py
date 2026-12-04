import unittest
from uuid import uuid4
from sqlalchemy import select
import test_sharing as fixtures
from app.db import VaultSession
from app.models import DeckAllocation, InventoryLine, DeckCard, CardPrinting

class StockTests(unittest.TestCase):
    setUp=fixtures.SharingTests.setUp
    tearDown=fixtures.SharingTests.tearDown
    login=fixtures.SharingTests.login

    def allocate(self, quantity=2):
        return self.client.post(f"/inventory/{self.otherline}/decks",json={"deck_id":str(self.otherdeck),"quantity":quantity})

    def test_commander_is_saved_only_for_a_card_in_a_commander_deck(self):
        path = f'/decks/{self.otherdeck}'
        self.assertEqual(self.allocate().status_code, 200)
        settings = {'name': 'Test deck', 'format': 'Commander'}
        self.assertEqual(self.client.put(path, json=settings).status_code, 200)
        self.assertEqual(self.client.put(path + '/commander', json={'printing_id': str(uuid4())}).status_code, 404)
        response = self.client.put(path + '/commander', json={'printing_id': str(self.card)})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.client.get(path).json()['commander_id'], str(self.card))
        self.assertEqual(self.client.put(path, json={**settings, 'format': 'Modern'}).status_code, 200)
        self.assertIsNone(self.client.get(path).json()['commander_id'])
        self.assertEqual(self.client.put(path + '/commander', json={'printing_id': str(self.card)}).status_code, 422)

    def test_stock_protection_and_release(self):
        r=self.allocate()
        self.assertEqual(r.status_code,200,r.text)
        stock=self.client.get(f"/inventory/{self.otherline}/decks").json()
        self.assertEqual(stock["available"],1)
        self.assertEqual(stock["decks"][0]["id"],str(self.otherdeck))
        self.assertEqual(self.allocate().status_code,409)
        self.assertEqual(self.client.patch(f"/inventory/{self.otherline}",json={"quantity":1}).status_code,409)
        self.assertEqual(self.client.delete(f"/inventory/{self.otherline}").status_code,409)
        r=self.client.delete(f"/decks/{self.otherdeck}/cards/{self.card}")
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.client.get(f"/inventory/{self.otherline}/decks").json()["available"],3)

    def test_confirmed_non_empty_collection_deletion_keeps_orphaned_deck_card(self):
        self.assertEqual(self.allocate(2).status_code,200)
        path=f"/spaces/{self.other}"
        refused=self.client.delete(path,params={"confirmation":"wrong name"})
        self.assertEqual(refused.status_code,400,refused.text)
        self.assertIsNotNone(self.client.get(f"/inventory/{self.otherline}/decks").json())

        removed=self.client.delete(path,params={"confirmation":"Member collection"})
        self.assertEqual(removed.status_code,200,removed.text)
        self.assertEqual(removed.json()["deleted_cards"],1)
        self.assertEqual(self.client.get("/inventory").json(),[])
        deck=self.client.get(f"/decks/{self.otherdeck}").json()["cards"][0]
        self.assertEqual(deck["quantity"],5)
        self.assertEqual(deck["allocated_quantity"],0)
        self.assertEqual(deck["missing_quantity"],5)
        self.assertTrue(deck["inventory_missing"])
        with VaultSession(self.engine) as db:
            card=db.scalar(select(DeckCard).where(DeckCard.deck_id==self.otherdeck))
            self.assertTrue(card.inventory_missing)
            self.assertEqual(db.scalars(select(DeckAllocation)).all(),[])

    def test_bulk_assignment_adds_one_available_copy_of_each_card(self):
        second_card,second_line=uuid4(),uuid4()
        with VaultSession(self.engine) as db:
            db.add(CardPrinting(scryfall_id=second_card,name="Island",set_code="m21",collector_number="265",lang="en"))
            db.add(InventoryLine(id=second_line,space_id=self.other,printing_id=second_card,lang="en",finish="normal",quantity=2))
            db.commit()
        response=self.client.post(
            f"/decks/{self.otherdeck}/cards/bulk",
            json={"items":[
                {"inventory_line_id":str(self.otherline),"quantity":3},
                {"inventory_line_id":str(second_line),"quantity":2},
            ]},
        )
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()["cards_added"],2)
        deck=self.client.get(f"/decks/{self.otherdeck}").json()
        self.assertEqual(len(deck["cards"]),2)
        self.assertEqual(response.json()["copies_added"],5)
        self.assertEqual(sum(card["allocated_quantity"] for card in deck["cards"]),5)
        self.assertEqual(sum(len(card["stock_variants"]) for card in deck["cards"]),2)

    def test_whole_collection_assignment_includes_every_available_copy(self):
        response=self.client.post(f"/spaces/{self.other}/decks/{self.otherdeck}")
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()["variants_added"],1)
        self.assertEqual(response.json()["copies_added"],3)
        deck=self.client.get(f"/decks/{self.otherdeck}").json()["cards"][0]
        self.assertEqual(deck["allocated_quantity"],3)
        self.assertEqual(deck["stock_variants"][0]["space_name"],"Member collection")

    def test_resize_checks_available_and_preserves_independent_copies(self):
        with VaultSession(self.engine) as db:
            db.get(CardPrinting,self.card).type_line="Land — Forest"
            db.commit()
        self.assertEqual(self.allocate().status_code,200)
        path=f"/decks/{self.otherdeck}/cards/{self.card}"
        self.assertEqual(self.client.patch(path,json={"quantity":7}).status_code,409)
        self.assertEqual(self.client.patch(path,json={"quantity":6}).status_code,200)
        self.assertEqual(self.client.patch(path,json={"quantity":2}).status_code,200)
        self.assertEqual(self.client.get(f"/inventory/{self.otherline}/decks").json()["reserved"],2)

    def test_basic_land_cannot_exceed_physical_stock(self):
        self.assertEqual(self.allocate().status_code,200)
        path=f"/decks/{self.otherdeck}/cards/{self.card}"
        self.assertEqual(self.client.patch(path,json={"quantity":20}).status_code,409)
        stock=self.client.get(f"/inventory/{self.otherline}/decks").json()
        self.assertEqual(stock["quantity"],3)
        self.assertEqual(stock["reserved"],2)
        self.assertEqual(stock["available"],1)
        self.assertEqual(self.client.get("/dashboard").json()["total_cards"],3)
        self.assertEqual(self.client.patch(path,json={"quantity":2}).status_code,200)
        self.assertEqual(self.client.get(f"/inventory/{self.otherline}/decks").json()["reserved"],2)

    def test_card_type_never_bypasses_physical_stock(self):
        self.assertEqual(self.allocate().status_code,200)
        path=f"/decks/{self.otherdeck}/cards/{self.card}"
        with VaultSession(self.engine) as db:
            db.get(CardPrinting,self.card).type_line=None
            db.commit()
        self.assertEqual(self.client.patch(path,json={"quantity":20}).status_code,409)
        with VaultSession(self.engine) as db:
            db.get(CardPrinting,self.card).type_line="Basic Snow Land — Forest"
            db.commit()
        self.assertEqual(self.client.patch(path,json={"quantity":20}).status_code,409)

    def test_cross_account_rejected(self):
        self.assertEqual(self.client.get(f"/inventory/{self.line}/decks").status_code,404)
        self.assertEqual(self.client.post(f"/inventory/{self.otherline}/decks",json={"deck_id":str(self.deck),"quantity":1}).status_code,404)
        self.assertEqual(self.client.post(f"/decks/{self.deck}/cards/bulk",json={"items":[{"inventory_line_id":str(self.otherline),"quantity":1}]}).status_code,404)
