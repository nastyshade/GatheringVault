import unittest
import json
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import test_sharing as fixtures
from app.db import VaultSession
from app.models import CardPrinting, CardSet, InventoryLine, UserPreference


class SetBrowserTests(unittest.TestCase):
    setUp = fixtures.SharingTests.setUp
    tearDown = fixtures.SharingTests.tearDown
    login = fixtures.SharingTests.login

    def test_local_french_catalog_covers_missing_mtgjson_names(self):
        names=json.loads((Path(__file__).parents[1]/"data"/"set_names_fr.json").read_text(encoding="utf-8"))
        self.assertEqual(names["MKM"],"Meurtres au manoir Karlov")
        self.assertEqual(names["FRA"],"Réalité fracturée")

    def seed(self):
        french, missing, other = uuid4(), uuid4(), uuid4()
        with VaultSession(self.engine) as db:
            db.add(CardSet(code="m21", name="Core Set 2021", set_type="core", released_at=datetime(2020,7,3), icon_uri="https://img/m21.svg"))
            base = db.get(CardPrinting, self.card)
            base.set_name = "Core Set 2021"
            base.set_type = "core"
            base.released_at = datetime(2020, 7, 3)
            base.image_uri = "https://img/forest-en.jpg"
            db.add_all([
                CardPrinting(scryfall_id=french, oracle_id=base.oracle_id, name="Forest", printed_name="Forêt", set_code="m21", set_name="Core Set 2021", set_type="core", released_at=datetime(2020,7,3), collector_number="273", lang="fr", image_uri="https://img/forest-fr.jpg", price_eur=1, type_line="Terrain de base", cmc=0, colors=[], creature_types=[]),
                CardPrinting(scryfall_id=missing, name="Alpine Watchdog", set_code="m21", set_name="Core Set 2021", set_type="core", released_at=datetime(2020,7,3), collector_number="2", lang="en", price_eur=0.1, type_line="Creature — Dog", cmc=2, colors=["W"], creature_types=["Dog"]),
                CardPrinting(scryfall_id=other, name="Forest", set_code="lea", set_name="Limited Edition Alpha", set_type="core", released_at=datetime(1993,8,5), collector_number="295", lang="en", price_eur=100, type_line="Basic Land", cmc=0, colors=[], creature_types=[]),
            ])
            db.commit()
        return missing

    def test_progress_deduplicates_languages_and_is_private(self):
        self.seed()
        sets = self.client.get("/sets").json()
        m21 = next(item for item in sets if item["code"] == "m21")
        self.assertEqual((m21["owned_cards"], m21["total_cards"]), (1, 2))
        self.assertEqual(m21["progress"], 50)
        self.assertEqual(m21["icon_uri"], "https://img/m21.svg")
        self.login(self.admin)
        m21 = next(item for item in self.client.get("/sets").json() if item["code"] == "m21")
        self.assertEqual((m21["owned_cards"], m21["total_cards"]), (1, 2))

    def test_owned_missing_search_filters_and_sort(self):
        self.seed()
        owned = self.client.get("/sets/m21/cards", params={"ownership":"owned"}).json()
        missing = self.client.get("/sets/m21/cards", params={"ownership":"missing"}).json()
        self.assertEqual(owned["total"], 1)
        self.assertEqual(owned["items"][0]["collector_number"], "273")
        self.assertEqual(missing["total"], 1)
        self.assertEqual(missing["items"][0]["name"], "Alpine Watchdog")
        filtered = self.client.get("/sets/m21/cards", params={"card_type":"creature", "cmc":2, "q":"watch"}).json()
        self.assertEqual(filtered["total"], 1)
        self.assertEqual(self.client.get("/sets/m21/filters").json()["creature_types"], ["Dog"])

    def test_set_name_uses_profile_language_with_english_fallback(self):
        self.seed()
        with VaultSession(self.engine) as db:
            item=db.get(CardSet,"m21")
            item.name_fr="Édition de base 2021"
            db.add(UserPreference(user_id=self.member,card_language="fr"))
            db.commit()
        m21=next(item for item in self.client.get("/sets").json() if item["code"]=="m21")
        self.assertEqual(m21["name"],"Édition de base 2021")


if __name__ == "__main__":
    unittest.main()
