import unittest
from uuid import uuid4
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from app.db import Base
from app.models import User, StorageSpace, CardPrinting, InventoryLine
from app.inventory_sort import collector_sort_key, inventory_order


class InventorySortTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        owner = User(id=uuid4(), username="sort-test", password_hash="unused")
        space = StorageSpace(owner_id=owner.id, name="Test")
        self.db.add_all([owner, space])
        self.db.flush()
        for name, mana, colors, kind, quantity in [
            ("B", 3, ["U"], "Instant", 5),
            ("A", 0, [], "Basic Land", 10),
            ("C", None, ["W", "U"], None, 1),
        ]:
            card = CardPrinting(scryfall_id=uuid4(), name=name, set_code="tst",
                                collector_number=name, lang="en", cmc=mana,
                                colors=colors, type_line=kind,
                                price_eur={"A": 1, "B": 3, "C": None}[name])
            self.db.add(card)
            self.db.flush()
            self.db.add(InventoryLine(printing_id=card.scryfall_id,
                                     space_id=space.id, quantity=quantity, lang="en", finish="normal"))
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def names(self, key, direction="asc", limit=100, offset=0):
        query = select(CardPrinting.name).select_from(InventoryLine).join(
            CardPrinting, InventoryLine.printing_id == CardPrinting.scryfall_id
        ).order_by(*inventory_order(key, direction)).offset(offset).limit(limit)
        return list(self.db.scalars(query))

    def test_sort_and_pagination(self):
        for key in ("mana", "color", "type"):
            self.assertEqual(self.names(key), ["A", "B", "C"])
        self.assertEqual(self.names("mana", "desc"), ["B", "A", "C"])
        self.assertEqual(self.names("quantity"), ["C", "B", "A"])
        self.assertEqual(self.names("quantity", "desc"), ["A", "B", "C"])
        self.assertEqual(self.names("price"), ["A", "B", "C"])
        self.assertEqual(self.names("price", "desc"), ["B", "A", "C"])
        self.assertEqual(self.names("quantity", limit=1, offset=1), ["B"])

    def test_collector_numbers_use_natural_order(self):
        values = ["100", "10a", "2", "10", "123★", "A-1"]
        self.assertEqual(
            sorted(values, key=collector_sort_key),
            ["2", "10", "10a", "100", "123★", "A-1"],
        )
