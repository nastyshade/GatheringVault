from decimal import Decimal
from types import SimpleNamespace
import unittest
import test_sharing as fixtures
from app.deck_pricing import line_value, total_value

class PricingUnitTests(unittest.TestCase):
    def test_mixed_finishes_and_missing_prices(self):
        line = SimpleNamespace(quantity=5, foil_quantity=2)
        card = SimpleNamespace(price_eur=Decimal("0.21"), price_eur_foil=Decimal("1.50"))
        self.assertEqual(line_value(line, card)["estimated_value"], "3.63")
        card.price_eur_foil = None
        self.assertEqual(line_value(line, card)["estimated_value"], "0.63")
        self.assertEqual(line_value(line, card)["unpriced_quantity"], 2)
        card.price_eur = 0
        self.assertEqual(line_value(line, card)["unpriced_quantity"], 2)
        self.assertEqual(total_value([]), {"estimated_value":"0.00", "unpriced_quantity":0})

class PricingRouteTests(unittest.TestCase):
    setUp = fixtures.SharingTests.setUp
    tearDown = fixtures.SharingTests.tearDown
    login = fixtures.SharingTests.login

    def test_catalogue_value_and_quantity_update(self):
        path = f"/decks/{self.otherdeck}"
        detail = self.client.get(path).json()
        self.assertEqual(Decimal(detail["estimated_value"]), Decimal("6"))
        self.assertEqual(Decimal(self.client.get("/decks").json()[0]["estimated_value"]), Decimal("6"))
        card = detail["cards"][0]
        self.assertEqual(Decimal(card["price_eur"]), Decimal("2"))
        response = self.client.patch(path + "/cards/" + card["id"], json={"quantity":4})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(Decimal(self.client.get(path).json()["estimated_value"]), Decimal("8"))
        self.assertEqual(self.client.get(f"/decks/{self.deck}").status_code, 404)
