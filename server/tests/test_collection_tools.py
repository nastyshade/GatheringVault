from datetime import datetime, timedelta, timezone
import json
import unittest
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import select

import test_sharing as fixtures
from app.db import VaultSession
from app.decklist_import import parse_list
from app.models import CardPrinting, ImportDraft, InventoryLine, User
from app.price_history import save_price_history


class CollectionToolsTests(unittest.TestCase):
    setUp = fixtures.SharingTests.setUp
    tearDown = fixtures.SharingTests.tearDown
    login = fixtures.SharingTests.login

    def test_wishlist_is_private_and_does_not_change_stock(self):
        fixtures_result = self.client.get('/wishlist/search', params={'q': 'Forest'})
        assert fixtures_result.status_code == 200, fixtures_result.text
        assert fixtures_result.json()[0]['id'] == str(self.card)
        assert self.client.put(f"/wishlist/{self.card}", json={"quantity": 2}).status_code == 200
        assert self.client.get("/wishlist").json()[0]["quantity"] == 2
        assert self.client.get("/dashboard").json()["total_cards"] == 3
        self.login(self.admin)
        assert self.client.get("/wishlist").json() == []
        assert self.client.delete(f"/wishlist/{self.card}").status_code == 200
        self.login(self.member)
        assert len(self.client.get("/wishlist").json()) == 1

    def test_personal_export_excludes_auth_secrets_and_foreign_rows(self):
        response = self.client.get("/export/account.json")
        assert response.status_code == 200
        assert "attachment" in response.headers["content-disposition"]
        export = response.json()
        assert "password_hash" not in export["account"]
        assert [item["id"] for item in export["inventory"]] == [str(self.otherline)]
        assert [item["id"] for item in export["collections"]] == [str(self.other)]

    def test_advanced_search_keeps_library_scoped(self):
        with VaultSession(self.engine) as db:
            card = db.get(CardPrinting, self.card)
            card.oracle_text = "Draw a card."
            card.colors = ["G"]
            db.commit()
        result = self.client.get("/search/library", params={
            "scope": "collections", "q": 'Forest color:vert type:terrain text:"draw a card" price:>=2 set:m21 lang:en',
        })
        assert result.status_code == 200
        assert [row["location_id"] for row in result.json()] == [str(self.other)]
        assert self.client.get("/catalog/search", params={"q": "deck:\"Admin deck\""}).json() == []
        assert self.client.get("/catalog/search", params={"q": "absent:oui"}).json() == []
        assert self.client.get("/catalog/search", params={"q": "price:invalid"}).status_code == 422

    def test_account_suspension_revokes_sessions_and_is_audited(self):
        path = f"/admin/accounts/{self.member}"
        assert self.client.get("/admin/accounts").status_code == 403
        self.login(self.admin)
        account = self.client.patch(path, json={"username": "updated", "disabled": True}).json()
        assert account["username"] == "updated" and account["disabled"]
        assert self.client.patch(f"/admin/accounts/{self.admin}", json={"disabled": True}).status_code == 409
        actions = self.client.get("/admin/account-actions").json()
        assert {row["action"] for row in actions} == {"disabled", "renamed", "sessions_revoked"}
        self.login(self.member)
        assert self.client.get("/auth/me").status_code == 401
        self.login(self.admin)
        assert self.client.patch(path, json={"disabled": False}).status_code == 200
        self.login(self.member)
        assert self.client.get("/auth/me").status_code == 401

    def test_deck_overlap_never_uses_other_accounts(self):
        assert self.client.get(f"/decks/{self.otherdeck}/overlap").json() == []

    def test_optional_quotas_cover_manual_updates_and_imports(self):
        account = f"/admin/accounts/{self.member}"
        self.login(self.admin)
        response = self.client.patch(account, json={"max_decks": 1, "max_collections": 1, "max_cards": 3})
        assert response.status_code == 200, response.text
        assert response.json()["quotas"]["max_cards"] == 3
        self.login(self.member)
        assert self.client.post("/spaces", json={"name": "Second", "color": "#D7553D"}).status_code == 409
        assert self.client.post("/decks", json={"name": "Second"}).status_code == 409
        assert self.client.patch(f"/inventory/{self.otherline}", json={"quantity": 4}).status_code == 409
        form = {"mode": "merge", "collection_id": str(self.other)}
        content = f"Name,Quantity,Scryfall ID,Set code,Collector number,Language,Foil,Condition\nForest,1,{self.card},m21,273,en,normal,near_mint\n"
        assert self.client.post("/import/manabox", data=form, files={"file": ("test.csv", content, "text/csv")}).status_code == 409
        assert self.client.get("/dashboard").json()["total_cards"] == 3
        assert self.client.patch(f"/inventory/{self.otherline}", json={"quantity": 2}).status_code == 200
        self.login(self.admin)
        assert self.client.patch(account, json={"max_cards": None}).json()["quotas"]["max_cards"] is None
        self.login(self.member)
        assert self.client.patch(f"/inventory/{self.otherline}", json={"quantity": 4}).status_code == 200

    def test_account_deletion_requires_confirmation_and_backup_after_suspension(self):
        path = f"/admin/accounts/{self.member}"
        body = {"confirmation": "member"}
        assert self.client.request("DELETE", path, json=body).status_code == 403
        # Reserve an owned copy so deletion also has to handle allocation dependencies.
        assert self.client.post(f"/inventory/{self.otherline}/decks", json={"deck_id": str(self.otherdeck), "quantity": 1}).status_code == 200
        self.login(self.admin)
        assert self.client.request("DELETE", path, json=body).status_code == 409
        assert self.client.patch(path, json={"disabled": True}).status_code == 200
        assert self.client.request("DELETE", path, json={"confirmation": "wrong"}).status_code == 422
        now = datetime.now(timezone.utc)
        backup = {"status": "success", "unavailable": False, "size_bytes": 5000,
                  "started_at": (now - timedelta(days=1)).isoformat(), "last_success": now.isoformat()}
        with patch("app.account_management.job_state.status", return_value=backup):
            assert self.client.request("DELETE", path, json=body).status_code == 409
        backup["started_at"] = now.isoformat()
        with patch("app.account_management.job_state.status", return_value=backup):
            response = self.client.request("DELETE", path, json=body)
        assert response.status_code == 200, response.text
        with VaultSession(self.engine) as db:
            assert db.get(User, self.member) is None
            assert db.get(InventoryLine, self.line).quantity == 7
        assert self.client.get("/admin/account-actions").json()[0]["action"] == "deleted"

    def test_dashboard_insights_scopes_prices_facets_and_decks(self):
        with VaultSession(self.engine) as db:
            db.get(CardPrinting, self.card).type_line = 'Legendary Land'
            db.commit()
        data = self.client.get("/dashboard/insights").json()
        assert data["sets"] == [{"label": "m21", "quantity": 3}]
        assert data["types"] == [{"label": "Terrains", "quantity": 3}]
        assert data["legendary"] == [{"label": "Légendaires", "quantity": 3}]
        assert data["languages"] == [{"label": "en", "quantity": 3}]
        assert data["finishes"] == [{"label": "normal", "quantity": 3}]
        assert data["conditions"] == [{"label": "near_mint", "quantity": 3}]
        assert data["highest_prices"][0]["price"] == "1.00"
        assert [item["id"] for item in data["decks"]] == [str(self.otherdeck)]
        assert self.client.get("/dashboard/insights", params={"values": "false"}).json()["highest_prices"] == []

    def test_color_distribution_excludes_lands_and_tokens_only(self):
        with VaultSession(self.engine) as db:
            db.get(CardPrinting, self.card).rarity = 'common'
            for type_line, colors, rarity in [('Token Creature — Soldier', ['W'], None), ('Artifact', [], 'rare')]:
                printing = CardPrinting(scryfall_id=uuid4(), name=type_line, set_code='m21',
                                        collector_number='100', lang='en', type_line=type_line, colors=colors, rarity=rarity)
                db.add(printing)
                db.flush()
                db.add(InventoryLine(space_id=self.other, printing_id=printing.scryfall_id, lang='en', finish='normal', quantity=2))
            db.commit()
        data = self.client.get('/dashboard/insights', params={'values': 'false'}).json()
        assert data['colors'] == [{'label': 'Incolore', 'quantity': 2}]
        assert {row['label']: row['quantity'] for row in data['rarities']} == {
            'Communes': 3, 'Rares': 2, 'Rareté non renseignée': 2,
        }
        ordered = self.client.get('/inventory/grouped', params={'sort_by': 'rarity', 'sort_direction': 'desc'})
        assert ordered.status_code == 200, ordered.text
        assert [row['name'] for row in ordered.json()] == ['Artifact', 'Forest', 'Token Creature — Soldier']

    def test_french_name_finds_stock_and_localizes_top_prices(self):
        with VaultSession(self.engine) as db:
            printing = db.get(CardPrinting, self.card)
            printing.oracle_id = uuid4()
            db.add(CardPrinting(scryfall_id=uuid4(), oracle_id=printing.oracle_id, name='Forest',
                                printed_name='Forêt', set_code=printing.set_code, collector_number=printing.collector_number,
                                lang='fr', image_uri='https://example.test/foret.jpg'))
            db.commit()
        for scope in ('collections', 'decks'):
            result = self.client.get('/search/library', params={'q': 'Forêt', 'scope': scope, 'display_lang': 'fr'})
            assert result.status_code == 200, result.text
            assert [(card['id'], card['name'], card['image_uri']) for card in result.json()] == [
                (str(self.card), 'Forêt', 'https://example.test/foret.jpg'),
            ]
        result = self.client.get('/dashboard/insights', params={'display_lang': 'fr'}).json()['highest_prices'][0]
        assert (result['name'], result['image_uri'], result['price']) == ('Forêt', 'https://example.test/foret.jpg', '1.00')

    def test_owned_price_backfill_requests_only_missing_stock_quotes(self):
        from app.price_backfill import backfill_owned_prices

        with VaultSession(self.engine) as db:
            card = db.get(CardPrinting, self.card)
            card.price_eur_foil = None
            db.get(InventoryLine, self.otherline).finish = "foil"
            db.commit()
            requests = []

            def fetch(ids):
                requests.append(ids)
                return [{"id": str(self.card), "prices": {"eur": "42.70", "eur_foil": "58.00"}}]

            assert backfill_owned_prices(db, fetch) == 1
            assert backfill_owned_prices(db, fetch) == 0
            assert requests == [[str(self.card)]]
            assert card.price_eur == 2
            assert card.price_eur_foil == 58

    def test_card_detail_persists_missing_exact_printing_price(self):
        with VaultSession(self.engine) as db:
            card = db.get(CardPrinting, self.card)
            card.set_code = "fbb"
            card.collector_number = "267"
            card.lang = "fr"
            card.price_eur = None
            db.get(InventoryLine, self.otherline).manual_price = None
            db.commit()
        cache = {str(self.card): {"price_eur": "42.70", "price_eur_foil": None}}
        with patch("app.main._SCRYFALL_DETAIL_CACHE", cache):
            response = self.client.get(f"/catalog/{self.card}", params={"display_lang": "fr"})
        assert response.status_code == 200, response.text
        assert response.json()["owned"][0]["unit_price"] == "42.70"
        assert self.client.get("/dashboard").json()["estimated_value"] == 128.1

    def test_card_detail_persists_price_from_same_edition_translation_only(self):
        french = uuid4()
        with VaultSession(self.engine) as db:
            card = db.get(CardPrinting, self.card)
            card.oracle_id = uuid4()
            card.set_code = "fbb"
            card.collector_number = "267"
            card.lang = "de"
            card.price_eur = None
            db.get(InventoryLine, self.otherline).manual_price = None
            db.add(CardPrinting(scryfall_id=french, oracle_id=card.oracle_id, name=card.name,
                                set_code="m21", collector_number="267", lang="fr"))
            db.commit()
        cache = {str(french): {"price_eur": "42.70"}}
        with patch("app.main._SCRYFALL_DETAIL_CACHE", cache):
            url = f"/catalog/{self.card}?display_lang=fr"
            different_set = self.client.get(url).json()
            assert different_set["price_eur"] is None
            assert not different_set["price_recovered"]
            with VaultSession(self.engine) as db:
                db.get(CardPrinting, french).set_code = "fbb"
                db.commit()
            same_edition = self.client.get(url).json()
            assert same_edition["price_recovered"]
            assert same_edition["owned"][0]["unit_price"] == "42.70"

    def test_top_prices_group_owned_printings_and_keep_highest_unit_price(self):
        alternate = uuid4()
        with VaultSession(self.engine) as db:
            original = db.get(CardPrinting, self.card)
            original.oracle_id = uuid4()
            db.get(InventoryLine, self.line).manual_price = 99
            db.add(CardPrinting(scryfall_id=alternate, oracle_id=original.oracle_id,
                                name="Forest", set_code="m20", collector_number="280",
                                lang="fr", price_eur=3))
            db.flush()
            db.add(InventoryLine(space_id=self.other, printing_id=alternate, lang="fr",
                                 finish="normal", quantity=2))
            db.commit()
        response = self.client.get("/dashboard/insights")
        assert response.status_code == 200, response.text
        cards = response.json()["highest_prices"]
        assert [(card["id"], card["quantity"], card["price"]) for card in cards] == [
            (str(alternate), 5, "3.00"),
        ]

    def test_dashboard_cache_refreshes_after_writes_and_stays_private(self):
        assert self.client.get("/dashboard").json()["total_cards"] == 3
        assert self.client.get("/dashboard").json()["total_cards"] == 3
        self.login(self.admin)
        assert self.client.get("/dashboard").json()["total_cards"] == 7
        self.login(self.member)
        assert self.client.patch(f"/inventory/{self.otherline}", json={"quantity": 5}).status_code == 200
        assert self.client.get("/dashboard").json()["total_cards"] == 5
        self.login(self.admin)
        assert self.client.get("/dashboard").json()["total_cards"] == 7

    def test_recent_activity_includes_moved_cards_in_their_new_collection(self):
        endpoint = "/dashboard/recent-additions"
        assert self.client.get(endpoint).json()[0]["activity"] == "added"
        destination = self.client.post("/spaces", json={"name": "Destination", "color": "#d7553d"}).json()["id"]
        moved = self.client.post("/inventory/bulk-edit", json={"line_ids": [str(self.otherline)], "changes": {"space_id": destination}})
        assert moved.status_code == 200, moved.text
        card = self.client.get(endpoint).json()[0]
        assert (card["id"], card["activity"], card["space_id"]) == (str(self.otherline), "moved", destination)
        self.login(self.admin)
        assert [line["activity"] for line in self.client.get(endpoint).json()] == ["added"]

    def test_group_cursor_matches_default_order_without_splitting_variants(self):
        oracle, variant, extra = uuid4(), uuid4(), uuid4()
        stamp = datetime.now(timezone.utc).replace(tzinfo=None)
        with VaultSession(self.engine) as db:
            db.get(CardPrinting, self.card).oracle_id = oracle
            db.get(InventoryLine, self.otherline).updated_at = stamp
            db.add_all([
                CardPrinting(scryfall_id=variant, oracle_id=oracle, name="Forest", set_code="lea", collector_number="1", lang="en"),
                CardPrinting(scryfall_id=extra, name="Island", set_code="m21", collector_number="2", lang="en"),
            ])
            db.flush()
            db.add_all([
                InventoryLine(space_id=self.other, printing_id=variant, lang="en", finish="normal", quantity=1, updated_at=stamp),
                InventoryLine(space_id=self.other, printing_id=extra, lang="en", finish="normal", quantity=1, updated_at=stamp),
            ])
            db.commit()
        endpoint = "/inventory/grouped"
        legacy = self.client.get(endpoint).json()
        first = self.client.get(endpoint, params={"paging": "cursor", "limit": 1}).json()
        second = self.client.get(endpoint, params={"paging": "cursor", "limit": 1, "cursor": first["next_cursor"]}).json()
        assert first["items"] + second["items"] == legacy
        assert second["next_cursor"] is None
        assert [item["quantity"] for item in legacy if item["id"] == str(oracle)] == [4]
        assert self.client.get(endpoint, params={"paging": "cursor", "cursor": "incorrect"}).status_code == 422

    def test_external_deck_import_lists_missing_without_creating_stock(self):
        files = {"file": ("External.txt", b"4 Forest\n2 Unknown\n", "text/plain")}
        preview = self.client.post("/import/decklist/preview", files=files)
        assert preview.status_code == 200
        data = preview.json()
        assert [(row["available"], row["missing"]) for row in data["rows"]] == [(3, 1), (0, 2)]
        result = self.client.post("/import/decklist", files=files, data={"name": "External", "preview_token": data["preview_token"]})
        assert result.status_code == 200, result.text
        body = result.json()
        assert body["quantity"] == 3 and len(body["missing"]) == 2
        deck = self.client.get(f"/decks/{body['deck_id']}").json()
        assert [(row["quantity"], row["allocated_quantity"]) for row in deck["cards"]] == [(3, 3)]
        assert self.client.get("/dashboard").json()["total_cards"] == 3

    def test_external_deck_import_requires_a_current_preview(self):
        files = {"file": ("External.dek", b'<Deck><Cards Quantity="3" Name="Forest" Sideboard="false" /></Deck>', "text/xml")}
        original = self.client.post("/import/decklist/preview", files=files).json()
        self.client.post(f"/inventory/{self.otherline}/decks", json={"deck_id": str(self.otherdeck), "quantity": 1})
        response = self.client.post("/import/decklist", files=files, data={"name": "External", "preview_token": original["preview_token"]})
        assert response.status_code == 409
        assert [deck["name"] for deck in self.client.get("/decks").json()] == ["Member deck"]

    def test_deck_import_draft_survives_reopening_and_repeated_commit(self):
        content = b"4 Forest\n"
        preview = self.client.post("/import/decklist/preview", data={"keep_draft": "true"},
                                   files={"file": ("Portal.txt", content, "text/plain")})
        assert preview.status_code == 200, preview.text
        draft_id = preview.json()["draft_id"]
        endpoint = "/import/drafts/decklist"
        assert self.client.get(endpoint).json()["id"] == draft_id
        assert self.client.get(f"{endpoint}/{draft_id}/file").content == content
        form = {"draft_id": draft_id, "name": "External", "preview_token": preview.json()["preview_token"]}
        self.login(self.admin)
        assert self.client.get(endpoint).json() is None
        assert self.client.get(f"{endpoint}/{draft_id}/file").status_code == 404
        assert self.client.post("/import/decklist", data=form).status_code == 404
        assert self.client.delete(f"{endpoint}/{draft_id}").status_code == 404
        self.login(self.member)
        resumed = self.client.post("/import/decklist/preview", data={"draft_id": draft_id})
        assert resumed.json() == preview.json()
        result = self.client.post("/import/decklist", data=form)
        assert result.status_code == 200, result.text
        assert self.client.post("/import/decklist", data=form).json() == result.json()
        assert self.client.get(endpoint).json()["result"] == result.json()
        assert self.client.get(f"{endpoint}/{draft_id}/file").status_code == 404
        assert len(self.client.get("/import/history").json()) == 1

    def test_manabox_draft_can_be_corrected_before_atomic_commit(self):
        content = f"Name,Quantity,Scryfall ID,Set code,Collector number,Language,Foil,Condition\nForest,2,{self.card},m21,273,en,normal,near_mint\n"
        endpoint = "/import/drafts/manabox"
        preview = self.client.post("/import/manabox/preview", data={"keep_draft": "true"},
                                   files={"file": ("Lands.csv", content, "text/csv")})
        assert preview.status_code == 200, preview.text
        draft_id = preview.json()["draft_id"]
        result = self.client.post("/import/manabox", data={"mode": "merge", "draft_id": draft_id, "collection_id": str(self.space)})
        assert result.status_code == 409
        assert self.client.get(endpoint).json()["result"] is None
        assert self.client.get(f"{endpoint}/{draft_id}/file").content == content.encode()
        form = {"mode": "merge", "draft_id": draft_id, "collection_id": str(self.other), "allow_duplicate": "true"}
        result = self.client.post("/import/manabox", data=form)
        assert result.status_code == 200, result.text
        assert result.json()["quantity"] == 2
        assert self.client.post("/import/manabox", data=form).json() == result.json()
        with VaultSession(self.engine) as db:
            assert db.get(InventoryLine, self.otherline).quantity == 5
            assert db.scalar(select(ImportDraft)).contents is None

    def test_manabox_preview_reports_physical_lines_fusions_and_duplicate_variants(self):
        columns = 'Name;Quantity;Scryfall ID;Set code;Collector number;Language;Foil;Condition;Note\r\n'
        valid = f'Forest;2;{self.card};m21;273;en;normal;near_mint;"entrée\r\nsuite"\r\n'
        wrong = f'Forest;abc;{self.card};m21;273;en;normal;near_mint;\r\n'
        duplicate = f'Forest;1;{self.card};m21;273;en;normal;near_mint;\r\n'
        missing = 'Absent;1;;zzz;2;en;normal;near_mint;\r\n'
        data = {"keep_draft": "true", "collection_id": str(self.other)}
        preview = self.client.post("/import/manabox/preview", data=data,
                                   files={"file": ("Lands.csv", columns + valid + wrong + duplicate + missing)})
        assert preview.status_code == 200, preview.text
        result = preview.json()
        assert (result["rows"], result["matched"], result["matched_quantity"], result["merged_variants"]) == (4, 2, 3, 1)
        assert result["duplicate_rows"] == 1
        assert result["issues"][0]["line"] == 4
        assert result["unmatched_rows"] == [{"line": 6, "end_line": 6, "name": "Absent"}]
        rejected = self.client.post("/import/manabox", data={"mode": "merge", "draft_id": result["draft_id"],
                                                          "collection_id": str(self.other)})
        assert rejected.status_code == 422
        assert self.client.get("/dashboard").json()["total_cards"] == 3
        corrected = self.client.post("/import/manabox/preview", data=data,
                                     files={"file": ("Lands.csv", columns + valid + duplicate + missing)}).json()
        assert corrected["issue_count"] == 0
        committed = self.client.post("/import/manabox", data={"mode": "merge", "draft_id": corrected["draft_id"],
                                                           "collection_id": str(self.other)})
        assert committed.status_code == 200, committed.text
        assert self.client.get("/dashboard").json()["total_cards"] == 6

    def test_external_import_reserves_requested_printing_before_generic_copies(self):
        with VaultSession(self.engine) as db:
            card = db.get(CardPrinting, self.card)
            explicit = f"1 Forest ({card.set_code}) {card.collector_number}"
        files = {"file": ("External.txt", f"3 Forest\n{explicit}\n".encode(), "text/plain")}
        response = self.client.post("/import/decklist/preview", files=files)
        assert response.status_code == 200
        report = response.json()["rows"]
        assert [(row["line"], row["available"], row["missing"]) for row in report] == [(1, 2, 1), (2, 1, 0)]

    def test_text_exports_preserve_printing_and_section_hints(self):
        rows, errors = parse_list((
            "1x Sol Ring (CMM) *F* [Sideboard] ^Green,#00ff00^\n"
            "1x Swords to Plowshares (cmm) 65 *F* `Maybeboard`\n"
            "//Ramp\n"
            "2 [M21] Forest <source={G}> #!Foil !Highlight\n"
            "1 [DMU] Jodah, the Unifier #!Commander\n"
            "2 Fire // Ice (mh2) 290\n"
        ).encode(), ".txt")
        assert errors == []
        assert [(row["name"], row["set_code"], row["collector_number"], row["foil"], row["section"]) for row in rows] == [
            ("Sol Ring", "cmm", None, True, "Réserve"),
            ("Swords to Plowshares", "cmm", "65", True, "Suggestions"),
            ("Forest", "m21", None, True, "Ramp"),
            ("Jodah, the Unifier", "dmu", None, False, "Commandant"),
            ("Fire // Ice", "mh2", "290", False, "Ramp"),
        ]

    def test_csv_deck_preserves_requested_language_and_printing(self):
        data = (
            '"Card Name";"Quantity";"Edition";"Collector Number";"Foiling";"Language";"Category"\n'
            '"Forest";"2";"M21";"273";"Normal";"EN";"Sideboard"\n'
            '"Forest";"1";"M21";"273";"Foil";"EN";"Mainboard"\n'
            '"Forest";"1";"M21";"273";"Normal";"FR";"Commander"\n'
            '"Squee, Goblin Nabob";"3";"MMQ";"214";;;"Maybeboard"\n'
        )
        response = self.client.post("/import/decklist/preview", files={"file": ("Lists.csv", data, "text/csv")})
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["errors"] == []
        assert [(row["name"], row["section"], row["available"], row["missing"]) for row in payload["rows"]] == [
            ("Forest", "Réserve", 2, 0),
            ("Forest", "Principal", 0, 1),
            ("Forest", "Commandant", 0, 1),
            ("Squee, Goblin Nabob", "Suggestions", 0, 0),
        ]

    def test_custom_deck_mapping_is_kept_when_import_resumes(self):
        files = {'file': ('Other app.csv', 'Work;Copies;Magic edition\nForest;4;M21\n', 'text/csv')}
        columns = self.client.post('/import/decklist/csv-columns', files=files)
        assert columns.status_code == 200, columns.text
        assert columns.json()['headers'] == ['Work', 'Copies', 'Magic edition']
        assert columns.json()['delimiter'] == ';'
        assert self.client.post('/import/decklist/preview', files=files).status_code == 422
        mapping = {'delimiter': ';', 'columns': {'name': 0, 'quantity': 1, 'edition': 2}}
        preview = self.client.post('/import/decklist/preview', files=files,
                                   data={'keep_draft': 'true', 'column_mapping': json.dumps(mapping)})
        assert preview.status_code == 200, preview.text
        data = preview.json()
        assert data['column_mapping'] == mapping
        assert data['rows'][0]['available'] == 3 and data['rows'][0]['missing'] == 1
        resumed = self.client.post('/import/decklist/preview', data={'draft_id': data['draft_id']})
        assert resumed.json() == data
        result = self.client.post('/import/decklist', data={'draft_id': data['draft_id'], 'name': 'Imported',
                                                           'preview_token': data['preview_token']})
        assert result.status_code == 200, result.text
        assert result.json()['quantity'] == 3

    def test_external_formats_keep_number_and_finish_and_ignore_non_deck_categories(self):
        rows, errors = parse_list((
            'About\nName Test\nDeck\n'
            '1 [M21#273] Forest\n'
            '1 Fire / Ice (mh2) 290 *E* #Removal\n'
            '1x Island (lea) 290 [Maybeboard{noDeck}{noPrice},Lands]\n'
            '1x Mountain (lea) 296 [Tokens{noDeck}]\n'
            'SIDEBOARD:\n1 Plains\n'
        ).encode(), '.dec')
        assert errors == []
        assert [(row['name'], row.get('collector_number'), row.get('finish'), row['section']) for row in rows] == [
            ('Forest', '273', None, 'Principal'), ('Fire / Ice', '290', 'etched', 'Principal'),
            ('Island', '290', None, 'Suggestions'), ('Mountain', '296', None, 'Suggestions'), ('Plains', None, None, 'Réserve'),
        ]

    def test_import_resolves_front_face_and_slash_aliases(self):
        with VaultSession(self.engine) as db:
            card = db.get(CardPrinting, self.card)
            card.name = 'Fire // Ice'
            db.commit()
        response = self.client.post('/import/decklist/preview', files={'file': ('Deck.txt', '1 Fire\n1 Fire / Ice\n')})
        assert response.status_code == 200, response.text
        assert [row['available'] for row in response.json()['rows']] == [1, 1]

    def test_legacy_dek_resolves_catalogue_id_without_name(self):
        with VaultSession(self.engine) as db:
            db.get(CardPrinting, self.card).mtgo_id = 12345
            db.commit()
        content = b'<Deck><Cards CatID="12345" Quantity="2" Sideboard="false" Name=""/><Cards CatID="2351" Quantity="1" Sideboard="true"/></Deck>'
        response = self.client.post('/import/decklist/preview', files={'file': ('Legacy.dek', content)})
        assert response.status_code == 200, response.text
        data = response.json()
        assert not data['errors']
        assert [(row['name'], row['available'], row['missing']) for row in data['rows']] == [
            ('Forest', 2, 0), ('Carte MTGO #2351', 0, 1),
        ]

    def test_surplus_excludes_foreign_copies_and_distinguishes_reservations(self):
        response = self.client.post(f"/inventory/{self.otherline}/decks", json={"deck_id": str(self.otherdeck), "quantity": 2})
        assert response.status_code == 200
        row = self.client.get("/inventory/surplus", params={"target": 0}).json()["items"][0]
        assert (row["quantity"], row["surplus"], row["available_surplus"]) == (3, 3, 1)
        assert self.client.get("/inventory/surplus", params={"target": 3}).json()["items"] == []

    def test_price_history_uses_frozen_quantities_and_manual_policy(self):
        today = datetime.now(timezone.utc).date()
        with VaultSession(self.engine) as db:
            save_price_history(db, today)
            save_price_history(db, today)
        history = self.client.get("/history/value").json()
        assert len(history) == 1
        assert history[0]["total"] == "3.00"
        assert history[0]["manual"] == "3.00"
        assert history[0]["normal"] == "0.00"
        assert self.client.get("/history/value", params={"space_id": self.space}).status_code == 404
        price = self.client.get(f"/history/price/{self.card}").json()[0]
        assert price["normal"] == "2.00" and price["foil"] is None
        self.login(self.admin)
        assert self.client.get("/history/value").json()[0]["total"] == "35.00"

    def test_deck_note_survives_unrelated_edit_and_is_private(self):
        path = f"/decks/{self.otherdeck}"
        assert self.client.put(path, json={"name": "Member deck", "note": "À tester"}).status_code == 200
        assert self.client.put(path, json={"name": "Member deck 2"}).status_code == 200
        assert self.client.get(path).json()["note"] == "À tester"
        assert "À tester" not in self.client.get(f"/export/decks/{self.otherdeck}.csv").text
        self.login(self.admin)
        assert self.client.get(path).status_code == 404

    def test_printing_replacement_keeps_inventory_quantities(self):
        oracle = uuid4()
        alternative, line_id = uuid4(), uuid4()
        with VaultSession(self.engine) as db:
            db.get(CardPrinting, self.card).oracle_id = oracle
            db.add(CardPrinting(scryfall_id=alternative, oracle_id=oracle,
                                name="Forest", set_code="lea", collector_number="295", lang="fr"))
            db.flush()
            db.add(InventoryLine(id=line_id, space_id=self.other, printing_id=alternative, lang="fr", finish="foil", quantity=1))
            db.commit()
        base = f"/decks/{self.otherdeck}/cards/{self.card}"
        assert self.client.get(f"{base}/replacements").json()[0]["id"] == str(line_id)
        assert self.client.post(f"{base}/replace", json={"inventory_line_id": str(line_id), "quantity": 2}).status_code == 409
        assert self.client.post(f"{base}/replace", json={"inventory_line_id": str(line_id), "quantity": 1}).status_code == 200
        cards = {card["id"]: card for card in self.client.get(f"/decks/{self.otherdeck}").json()["cards"]}
        assert cards[str(self.card)]["quantity"] == 2
        assert cards[str(alternative)]["foil_quantity"] == 1
        assert cards[str(alternative)]["stock_variants"][0]["lang"] == "fr"
        assert self.client.get("/dashboard").json()["total_cards"] == 4
