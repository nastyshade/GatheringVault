import io
import unittest
from uuid import uuid4

from sqlalchemy import func, select

import test_sharing as fixtures
from app.db import VaultSession
from app.locations import estimate_numbers
from app.models import (
    CardPrinting,
    Deck,
    DeckAllocation,
    DeckCard,
    InventoryLine,
)


HEADERS = "Name,Set code,Collector number,Foil,Quantity,Scryfall ID,Condition,Language\n"


class LocationTests(unittest.TestCase):
    setUp = fixtures.SharingTests.setUp
    tearDown = fixtures.SharingTests.tearDown
    login = fixtures.SharingTests.login

    def prepare_stock(self):
        oracle = uuid4()
        second_printing = uuid4()
        second_line = uuid4()
        second_deck = uuid4()
        with VaultSession(self.engine) as db:
            db.get(CardPrinting, self.card).oracle_id = oracle
            db.add(CardPrinting(
                scryfall_id=second_printing,
                oracle_id=oracle,
                name="Forest",
                printed_name="Forêt",
                set_code="lea",
                collector_number="295",
                lang="fr",
            ))
            db.add(InventoryLine(
                id=second_line,
                space_id=self.other,
                printing_id=second_printing,
                lang="fr",
                finish="normal",
                quantity=1,
            ))
            first_deck_card = db.scalar(select(DeckCard).where(DeckCard.deck_id == self.otherdeck))
            first_deck_card.quantity = 2
            db.add(DeckAllocation(
                deck_card_id=first_deck_card.id,
                inventory_line_id=self.otherline,
                quantity=2,
            ))
            deck = Deck(id=second_deck, owner_id=self.member, name="Second deck")
            card = DeckCard(deck_id=second_deck, printing_id=second_printing, quantity=1)
            db.add_all([deck, card])
            db.flush()
            db.add(DeckAllocation(
                deck_card_id=card.id,
                inventory_line_id=second_line,
                quantity=1,
            ))
            db.commit()
        return oracle, second_printing

    def analyze(self, rows):
        content = (HEADERS + "\n".join(rows) + "\n").encode("utf-8")
        return self.client.post(
            "/locations/manabox/analyze",
            files={"file": ("arrivage.csv", content, "text/csv")},
        )

    def counts(self):
        with VaultSession(self.engine) as db:
            return (
                db.scalar(select(func.count()).select_from(InventoryLine)),
                db.scalar(select(func.count()).select_from(DeckCard)),
                db.scalar(select(func.count()).select_from(DeckAllocation)),
            )

    def test_estimation_examples_and_inconsistency(self):
        self.assertEqual(estimate_numbers(0, 0, 0), {
            "binder": 0, "duplicates": 0, "deck_count": 0,
            "deck_copies": 0, "total": 0, "inconsistent": False,
        })
        self.assertEqual(estimate_numbers(4, 0, 0)["duplicates"], 3)
        self.assertEqual(estimate_numbers(4, 3, 1)["binder"], 1)
        self.assertEqual(estimate_numbers(2, 2, 1)["binder"], 0)
        inconsistent = estimate_numbers(2, 3, 1)
        self.assertEqual((inconsistent["binder"], inconsistent["duplicates"], inconsistent["total"]), (0, 0, 2))
        self.assertTrue(inconsistent["inconsistent"])

    def test_search_groups_printings_and_distinguishes_decks_from_copies(self):
        self.prepare_stock()
        response = self.client.get("/locations/search", params={"q": "Forest"})
        self.assertEqual(response.status_code, 200, response.text)
        items = response.json()["items"]
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item["name"], "Forêt")
        self.assertEqual(item["total"], 4)
        self.assertEqual(item["deck_copies"], 3)
        self.assertEqual(item["deck_count"], 2)
        self.assertEqual((item["binder"], item["duplicates"]), (1, 0))
        self.assertEqual({deck["quantity"] for deck in item["decks"]}, {1, 2})

    def test_csv_groups_editions_and_never_adds_input_quantities(self):
        _, second = self.prepare_stock()
        before = self.counts()
        response = self.analyze([
            f"Forest,m21,273,normal,5,{self.card},near_mint,en",
            f"Forêt,lea,295,normal,4,{second},near_mint,fr",
        ])
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(len(payload["items"]), 1)
        self.assertEqual(payload["items"][0]["input_quantity"], 9)
        self.assertEqual(payload["items"][0]["total"], 4)
        self.assertFalse(payload["mutated"])
        self.assertEqual(self.counts(), before)

    def test_unrecognized_rows_are_retained_without_zero_stock_confusion(self):
        response = self.analyze([
            "Imaginary Card,zzz,999,normal,2,,near_mint,en",
        ])
        self.assertEqual(response.status_code, 200, response.text)
        item = response.json()["items"][0]
        self.assertFalse(item["recognized"])
        self.assertEqual(item["status"], "unrecognized")
        self.assertIn("correspondance fiable", item["reason"])
        self.assertEqual(item["total"], 0)

    def test_recognized_but_not_owned_is_explicit(self):
        unowned = uuid4()
        with VaultSession(self.engine) as db:
            db.add(CardPrinting(
                scryfall_id=unowned,
                oracle_id=uuid4(),
                name="Lightning Bolt",
                set_code="m10",
                collector_number="146",
                lang="en",
            ))
            db.commit()
        response = self.client.get("/locations/search", params={"q": "Lightning Bolt"})
        item = response.json()["items"][0]
        self.assertTrue(item["recognized"])
        self.assertEqual(item["status"], "not_owned")
        self.assertEqual(item["total"], 0)


if __name__ == "__main__":
    unittest.main()
