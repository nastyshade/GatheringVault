import unittest
from unittest.mock import patch, AsyncMock
from uuid import uuid4
import httpx
from fastapi import HTTPException
from sqlalchemy import select
from app.db import VaultSession
from app.models import CardPrinting, InventoryLine, DeckCard
from app.search_expression import expression
from app.search_page import scryfall_page
import test_sharing as fixtures


class SearchTests(unittest.TestCase):
    setUp = fixtures.SharingTests.setUp
    tearDown = fixtures.SharingTests.tearDown
    login = fixtures.SharingTests.login

    def test_library_combines_locations_once_and_never_exposes_other_owner(self):
        response = self.client.get("/search/cards", params={"q":"Forest"})
        self.assertEqual(response.status_code, 200, response.text)
        cards = response.json()["cards"]
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]["owned_quantity"], 3)
        self.assertEqual({row["name"] for row in cards[0]["locations"]}, {"Member collection", "Member deck"})
        self.assertNotIn("Admin secret", response.text)

    def test_card_details_link_only_current_owner_locations(self):
        with patch("app.main._SCRYFALL_DETAIL_CACHE", {str(self.card): {"type_line":"Land"}}):
            response = self.client.get(f"/catalog/{self.card}")
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual({row["space_id"] for row in response.json()["owned"]},{str(self.other)})
        self.assertEqual({row["id"] for row in response.json()["decks"]},{str(self.otherdeck)})
        self.assertNotIn("Admin secret",response.text)
        self.assertNotIn("Admin deck",response.text)

    def test_expression_supports_aliases_boolean_groups_and_numeric_filters(self):
        with VaultSession(self.engine) as db:
            card = db.get(CardPrinting, self.card)
            card.colors = ["G"]
            card.rarity = "rare"
            card.cmc = 2
            db.commit()
        for query in ('(t:land OR t:creature) c:g mv<=2 r>=uncommon', 'Forest -e:lea eur>1', '!"Forest"'):
            response = self.client.get("/search/cards", params={"q":query})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(len(response.json()["cards"]), 1, query)
        self.assertEqual(self.client.get("/search/cards", params={"q":'c:r OR r:mythic'}).json()["cards"], [])
        for query in ('(Forest', 't:land OR', 'f:commander', 'mv:nope', '"Forest'):
            self.assertEqual(self.client.get("/search/cards", params={"q":query}).status_code, 422, query)

    def test_plain_french_name_works(self):
        with VaultSession(self.engine) as db:
            card = db.get(CardPrinting, self.card)
            card.printed_name = "Forêt"
            db.commit()
        response = self.client.get("/search/cards", params={"q":"Forêt"})
        self.assertEqual(len(response.json()["cards"]), 1)

    def test_french_creature_subtype_matches_local_english_type_line(self):
        with VaultSession(self.engine) as db:
            db.get(CardPrinting, self.card).type_line = "Creature — Merfolk Wizard"
            db.commit()
        for query in ('t:ondin', 't:"ondins"', 'type:"créature ondin"'):
            response = self.client.get("/search/cards", params={"q":query})
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(len(response.json()["cards"]),1,query)

    def test_local_pages_are_stable_and_bounded(self):
        with VaultSession(self.engine) as db:
            for index in range(26):
                card = CardPrinting(scryfall_id=uuid4(), name=f"Test {index:02}", set_code="tst", collector_number=str(index), lang="en")
                db.add(card)
                db.flush()
                db.add(DeckCard(deck_id=self.otherdeck, printing_id=card.scryfall_id, quantity=1))
            db.commit()
        first = self.client.get("/search/cards", params={"q":"Test"}).json()
        second = self.client.get("/search/cards", params={"q":"Test","page":2}).json()
        self.assertEqual(first["total"], 26)
        self.assertEqual(first["total_pages"], 2)
        self.assertEqual(len(first["cards"]), 24)
        self.assertTrue(first["has_more"])
        self.assertEqual(len(second["cards"]), 2)
        self.assertFalse(second["has_more"])
        self.assertFalse({c["id"] for c in first["cards"]} & {c["id"] for c in second["cards"]})

    def test_local_sort_applies_before_pagination(self):
        with VaultSession(self.engine) as db:
            card = db.get(CardPrinting, self.card)
            card.name = "Sort card A"
            card.collector_number = "10"
            for number in ("2", "1", "3"):
                other = CardPrinting(scryfall_id=uuid4(), name=f"Sort card {number}",
                                     collector_number=number,set_code="tst",lang="en",cmc=int(number))
                db.add(other)
                db.flush()
                db.add(InventoryLine(space_id=self.other,printing_id=other.scryfall_id,lang="en",finish="normal",quantity=int(number)))
            db.commit()
        cards = self.client.get("/search/cards", params={"q":"Sort card","sort_by":"collector"}).json()["cards"]
        self.assertEqual([card["collector_number"] for card in cards], ["1","2","3","10"])
        cards = self.client.get("/search/cards", params={"q":"Sort card","sort_by":"mana","sort_direction":"desc"}).json()["cards"]
        self.assertEqual(cards[0]["collector_number"], "3")

    def test_scryfall_sort_forwarded_to_official_engine(self):
        payload = {"data":[], "total_cards":0,"has_more":False}
        with patch("app.search_page.scryfall_page",new=AsyncMock(return_value=payload)) as fetch:
            result = self.client.get("/search/cards",params={"q":"test","mode":"scryfall","sort_by":"price","sort_direction":"desc","page":40})
        self.assertEqual(result.status_code,200,result.text)
        fetch.assert_awaited_once_with("test",40,"eur","desc")

    def test_wishlist_loads_new_printing_and_can_update_existing_quantity(self):
        from app.models import WishlistEntry
        result = self.client.put(f"/wishlist/{self.card}",json={"quantity":4})
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(self.client.put(f"/wishlist/{self.card}",json={"quantity":6}).status_code,200)
        with VaultSession(self.engine) as db:
            self.assertEqual(db.get(WishlistEntry,(self.member,self.card)).quantity,6)
            self.assertIsNone(db.get(WishlistEntry,(self.admin,self.card)))

    def test_new_live_printing_is_loaded_once_without_changing_stock(self):
        import asyncio
        from app.search_page import ensure_catalog_printing
        printing = uuid4()
        payload = {"id":str(printing),"oracle_id":str(uuid4()),"name":"New card","set":"tst",
                   "collector_number":"1","lang":"fr","games":["paper"],"prices":{"eur":"2.00"}}
        response = httpx.Response(200, json=payload, request=httpx.Request("GET","https://api.scryfall.com/cards/test"))
        with VaultSession(self.engine) as db:
            before = len(db.scalars(select(InventoryLine)).all())
            with patch("app.search_page.httpx.AsyncClient.get", new=AsyncMock(return_value=response)) as fetch:
                first = asyncio.run(ensure_catalog_printing(db,printing))
                second = asyncio.run(ensure_catalog_printing(db,printing))
            self.assertEqual(fetch.await_count, 1)
            self.assertEqual(first.scryfall_id, second.scryfall_id)
            self.assertEqual(first.lang, "fr")
            self.assertEqual(len(db.scalars(select(InventoryLine)).all()), before)
            db.rollback()

    def test_live_ownership_counts_card_across_printings_and_stays_private(self):
        oracle = uuid4()
        with VaultSession(self.engine) as db:
            db.get(CardPrinting, self.card).oracle_id = oracle
            db.commit()
        card_id = str(uuid4())
        payload = {"data":[{"id":card_id,"oracle_id":str(oracle),"name":"Forest","set":"lea","collector_number":"280",
                              "lang":"en","finishes":["nonfoil"],"prices":{"eur":"2.00"}}],
                   "total_cards":1,"has_more":False}
        with patch("app.search_page.scryfall_page", new=AsyncMock(return_value=payload)) as fetch:
            response = self.client.get("/search/cards", params={"mode":"scryfall","q":"f:commander"})
        self.assertEqual(response.status_code, 200, response.text)
        fetch.assert_awaited_once_with("f:commander", 1)
        self.assertEqual(response.json()["cards"][0]["owned_quantity"], 3)
        self.assertEqual(response.json()["total_pages"], 1)
        self.assertEqual(response.json()["cards"][0]["exact_quantity"], 0)
        self.assertEqual(response.json()["cards"][0]["deck_quantity"], 3)


class ScryfallCacheTests(unittest.IsolatedAsyncioTestCase):
    async def test_result_cache_reuses_only_public_data(self):
        from app.search_page import _cache
        _cache.clear()
        response = httpx.Response(200, json={"data":[],"has_more":False,"total_cards":0})
        with patch("app.search_page.httpx.AsyncClient.get", new=AsyncMock(return_value=response)) as fetch:
            await scryfall_page("cache-test", 1)
            await scryfall_page("cache-test", 1)
        self.assertEqual(fetch.await_count, 1)
