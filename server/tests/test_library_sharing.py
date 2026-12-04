import unittest
from uuid import uuid4
from decimal import Decimal
import test_sharing as fixtures
from app.db import VaultSession
from app.models import StorageSpace, DeckCard, UserPreference
from sqlalchemy import select

class LibrarySharingTests(unittest.TestCase):
    setUp = fixtures.SharingTests.setUp
    tearDown = fixtures.SharingTests.tearDown
    login = fixtures.SharingTests.login

    def publish(self, **changes):
        body = {"enabled":True, "collection_ids":[str(self.other)], **changes}
        r = self.client.put("/sharing", json=body)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["token"]

    def public(self, token, **options):
        self.client.cookies.clear()
        return self.client.post("/public/library", json={"token":token, **options})

    def test_default_private_and_explicit_selection(self):
        settings = self.client.get("/sharing").json()
        self.assertFalse(settings["enabled"])
        self.assertIsNone(settings["token"])
        self.assertEqual([d["id"] for d in settings["decks"]], [str(self.otherdeck)])
        bad = self.client.put("/sharing", json={"enabled":True,"collection_ids":[str(self.space)]})
        self.assertEqual(bad.status_code,404)
        token = self.publish(show_counts=False, show_value=False)
        r = self.public(token)
        self.assertEqual(r.status_code,200,r.text)
        d=r.json()
        self.assertEqual([s["id"] for s in d["collections"]],[str(self.other)])
        self.assertEqual(d["decks"],[])
        self.assertEqual(len(d["cards"]),1)
        self.assertEqual(d["stats"]["collections"],{})
        for key in ("total_value","unit_price","manual_price","source_data","source_id","condition","avatar","username","display_name"):
            self.assertNotIn('"'+key+'"',r.text)
        self.assertNotIn("Admin secret",r.text)
        self.assertEqual(self.public(token,kind="decks",resource_id=str(self.deck)).status_code,404)
        self.assertEqual(self.public(token,resource_id=str(self.space)).status_code,404)

    def test_decks_separate_prices_filters_and_revoke(self):
        token=self.publish(deck_ids=[str(self.otherdeck)],show_counts=True,show_value=True,title="Mon coffre",theme="blue-green")
        d=self.public(token).json()
        self.assertEqual(d["name"],"Mon coffre")
        self.assertEqual(d["theme"],"blue-green")
        self.assertEqual(d["stats"]["collections"]["total_cards"],3)
        self.assertEqual(Decimal(d["stats"]["collections"]["total_value"]),Decimal("3"))
        self.assertEqual(d["stats"]["decks"]["total_cards"],3)
        self.assertEqual(Decimal(d["stats"]["decks"]["total_value"]),Decimal("6"))
        self.assertEqual(len(self.public(token,kind="decks",mana=0,card_type="Land",color="C").json()["cards"]),1)
        self.assertEqual(self.public(token,kind="decks",color="G").json()["cards"],[])
        self.assertEqual(self.public(token,query="nonexistent").json()["cards"],[])
        self.assertEqual(self.public(token,query="nonexistent").json()["stats"]["collections"]["total_cards"],3)
        self.login(self.member)
        new=self.client.post("/sharing/rotate").json()["token"]
        self.assertNotEqual(token,new)
        self.assertEqual(self.public(token).status_code,404)
        self.login(self.member)
        self.client.put("/sharing",json={"enabled":False})
        self.assertEqual(self.public(new).status_code,404)

    def test_unselected_own_data_does_not_leak_into_facets_or_totals(self):
        from app.models import CardPrinting, InventoryLine, Deck
        hidden_space, hidden_card, hidden_deck = uuid4(), uuid4(), uuid4()
        with VaultSession(self.engine) as db:
            db.add_all([StorageSpace(id=hidden_space,owner_id=self.member,name="Private same owner"),
                        Deck(id=hidden_deck,owner_id=self.member,name="Hidden deck"),
                        CardPrinting(scryfall_id=hidden_card,name="Secret Wizard",set_code="tst",collector_number="1",lang="en",cmc=99,type_line="Creature",creature_types=["Wizard"],colors=["R"],price_eur=100)])
            db.flush()
            db.add_all([InventoryLine(space_id=hidden_space,printing_id=hidden_card,quantity=999,lang="en",finish="normal"),
                        DeckCard(deck_id=hidden_deck,printing_id=hidden_card,quantity=999)])
            db.commit()
        token=self.publish(show_counts=True,show_value=True)
        d=self.public(token).json()
        self.assertEqual(d["stats"]["collections"]["total_cards"],3)
        self.assertEqual(d["stats"]["decks"]["total_cards"],0)
        self.assertEqual(d["filters"]["mana_values"],[0])
        self.assertEqual(d["filters"]["creature_types"],[])
        self.assertNotIn("Secret Wizard",str(d))
        self.assertNotIn("Private same owner",str(d))
        self.assertEqual(self.public(token,resource_id=str(hidden_space)).status_code,404)
        self.assertEqual(self.public(token,kind="decks",resource_id=str(hidden_deck)).status_code,404)

    def test_same_link_updates_scope_and_visibility(self):
        token=self.publish(deck_ids=[str(self.otherdeck)],show_value=True)
        self.assertEqual(self.client.get("/sharing").json()["token"],token)
        r=self.client.put("/sharing",json={"enabled":True,"collection_ids":[],"deck_ids":[str(self.otherdeck)],"show_counts":False,"show_value":False})
        self.assertEqual(r.json()["token"],token)
        d=self.public(token,kind="decks").json()
        self.assertEqual(d["collections"],[])
        self.assertEqual(len(d["cards"]),1)
        self.assertEqual(d["stats"]["decks"],{})
        self.assertNotIn("total_value",d["cards"][0])
        self.login(self.admin)
        self.assertIsNone(self.client.get("/sharing").json()["token"])
        self.assertEqual(self.client.put("/sharing",json={"enabled":True,"deck_ids":[str(self.otherdeck)]}).status_code,404)

    def test_creature_color_mana_and_pagination(self):
        from app.models import CardPrinting, InventoryLine
        card=uuid4()
        with VaultSession(self.engine) as db:
            db.add(CardPrinting(scryfall_id=card,name="Elvish Test",set_code="tst",collector_number="2",lang="en",cmc=3,type_line="Creature — Elf",creature_types=["Elf"],colors=["G"],price_eur=None))
            db.flush()
            db.add(InventoryLine(space_id=self.other,printing_id=card,quantity=2,lang="en",finish="normal"))
            db.commit()
        token=self.publish(show_value=True)
        r=self.public(token,card_type="Creature",creature_type="Elf",color="G",mana=3).json()
        self.assertEqual([c["name"] for c in r["cards"]],["Elvish Test"])
        self.assertEqual(r["cards"][0]["unpriced_quantity"],2)
        self.assertEqual(r["filters"]["creature_types"],["Elf"])
        first=self.public(token,limit=1).json()
        second=self.public(token,offset=1,limit=1).json()
        self.assertTrue(first["has_more"])
        self.assertFalse(second["has_more"])
        self.assertNotEqual(first["cards"][0]["id"],second["cards"][0]["id"])
        self.assertEqual(self.public(token,limit=101).status_code,422)

    def test_public_scope_refuses_orm_mutations(self):
        from app.models import InventoryLine
        from fastapi import HTTPException
        with VaultSession(self.engine) as db:
            db.info.update(tenant_required=True,public_owner_id=self.member,public_space_ids=[self.other],public_deck_ids=[])
            row=db.get(InventoryLine,self.otherline)
            row.quantity=300
            with self.assertRaises(HTTPException):
                db.flush()
            db.rollback()

    def test_all_includes_future_own_collections_not_other_accounts(self):
        token=self.publish(all_collections=True)
        added=uuid4()
        with VaultSession(self.engine) as db:
            db.add(StorageSpace(id=added,owner_id=self.member,name="Future collection"))
            db.commit()
        d=self.public(token).json()
        self.assertEqual({x["id"] for x in d["collections"]},{str(added),str(self.other)})
        self.assertEqual(self.public(token,limit=1).json()["has_more"],False)
        self.assertEqual(self.public(token,offset=1).json()["cards"],[])
        self.assertEqual(self.public("x"*43).status_code,404)

    def test_legacy_links_remain_scoped_and_centrally_revocable(self):
        r=self.client.post(f"/spaces/{self.other}/share",json={"show_prices":False})
        token=r.json()["token"]
        self.assertEqual(self.client.get("/sharing").json()["legacy"][0]["id"],str(self.other))
        d=self.public(token).json()
        self.assertTrue(d["legacy"])
        self.assertEqual(d["decks"],[])
        self.assertEqual(len(d["cards"]),1)
        self.login(self.member)
        self.client.delete(f"/spaces/{self.other}/share")
        self.assertEqual(self.public(token).status_code,404)
