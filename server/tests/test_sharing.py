"""Exercise real routes with independent request sessions and two private vaults."""
from datetime import timedelta
from uuid import uuid4
import unittest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, event
from sqlalchemy.pool import StaticPool
from app.db import Base, get_db, VaultSession
from app.main import app as source_app
from app.auth import token
from app.models import User, StorageSpace, Deck, DeckCard, InventoryLine, CardPrinting, Invitation, CollectionShare
from app.sharing import now


class SharingTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        @event.listens_for(self.engine, "connect")
        def foreign_keys(connection, record):
            connection.execute("PRAGMA foreign_keys=ON")
        Base.metadata.create_all(self.engine)
        self.admin, self.member, self.space, self.other, self.deck, self.otherdeck, self.card, self.line, self.otherline = [uuid4() for _ in range(9)]
        with VaultSession(self.engine) as db:
            db.add_all([User(id=self.admin, username="admin", password_hash="unused", is_admin=True), User(id=self.member, username="member", password_hash="unused")])
            db.flush()
            db.add_all([StorageSpace(id=self.space, owner_id=self.admin, name="Admin secret", note="private.csv"), StorageSpace(id=self.other, owner_id=self.member, name="Member collection"),
                        Deck(id=self.deck, owner_id=self.admin, name="Admin deck"), Deck(id=self.otherdeck, owner_id=self.member, name="Member deck"),
                        CardPrinting(scryfall_id=self.card, name="Forest", set_code="m21", collector_number="273", lang="en", price_eur=2, type_line="Basic Land", cmc=0, colors=[], creature_types=[])])
            db.flush()
            db.add_all([InventoryLine(id=self.line, space_id=self.space, printing_id=self.card, lang="en", finish="normal", quantity=7, manual_price=5, source_data={"secret":"purchase"}, source="manabox"),
                        InventoryLine(id=self.otherline, space_id=self.other, printing_id=self.card, lang="en", finish="normal", quantity=3, manual_price=1),
                        DeckCard(deck_id=self.deck, printing_id=self.card, quantity=7), DeckCard(deck_id=self.otherdeck, printing_id=self.card, quantity=3)])
            db.commit()
        app = FastAPI()
        app.include_router(source_app.router)
        def request_db():
            with VaultSession(self.engine, autoflush=False) as db:
                db.info["tenant_required"] = True
                yield db
        app.dependency_overrides[get_db] = request_db
        self.client = TestClient(app)
        self.login(self.member)

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def login(self, uid):
        self.client.cookies.set("gv_session", token(str(uid)))

    def test_tags_are_private_and_can_link_multiple_resources(self):
        first = self.client.post('/tags', json={'name': '  Favoris  ', 'color': '#4578ac'})
        self.assertEqual(first.status_code, 201, first.text)
        favorite = first.json()['id']
        second = self.client.post('/tags', json={'name': 'À jouer'}).json()['id']
        self.assertEqual(self.client.post('/tags', json={'name': 'favoris'}).status_code, 409)
        deck_path = f'/tags/assign/decks/{self.otherdeck}'
        collection_path = f'/tags/assign/collections/{self.other}'
        self.assertEqual(self.client.put(deck_path, json={'tag_ids': [favorite, second]}).status_code, 200)
        self.assertEqual(self.client.put(collection_path, json={'tag_ids': [favorite]}).status_code, 200)
        self.assertEqual(self.client.put(f'/tags/assign/decks/{self.deck}', json={'tag_ids': [favorite]}).status_code, 404)
        self.assertEqual(self.client.put(f'/tags/{favorite}', json={'name': 'Préférés'}).status_code, 200)
        tags = {tag['id']: tag for tag in self.client.get('/tags').json()}
        self.assertEqual(tags[favorite]['name'], 'Préférés')
        self.assertEqual(tags[favorite]['color'], '#4578ac')
        self.assertEqual(tags[favorite]['collections'][0]['id'], str(self.other))
        self.assertEqual(tags[favorite]['decks'][0]['id'], str(self.otherdeck))
        self.assertEqual(tags[second]['decks'][0]['id'], str(self.otherdeck))
        self.login(self.admin)
        self.assertEqual(self.client.get('/tags').json(), [])
        self.assertEqual(self.client.delete(f'/tags/{favorite}').status_code, 404)
        self.assertEqual(self.client.put(f'/tags/assign/decks/{self.deck}', json={'tag_ids': [favorite]}).status_code, 404)
        self.login(self.member)
        self.assertEqual(self.client.delete(f'/tags/{favorite}').status_code, 200)
        self.assertEqual([tag['id'] for tag in self.client.get('/tags').json()], [second])
        self.assertEqual(self.client.get(f'/decks/{self.otherdeck}').status_code, 200)

    def test_lists_totals_exports_and_private_ids(self):
        self.assertEqual([x["name"] for x in self.client.get("/spaces").json()], ["Member collection"])
        self.assertEqual([x["name"] for x in self.client.get("/decks").json()], ["Member deck"])
        collection_search=self.client.get("/search/library",params={"q":"Forest","scope":"collections"}).json()
        deck_search=self.client.get("/search/library",params={"q":"Forest","scope":"decks"}).json()
        self.assertEqual([(x["location_name"],x["quantity"]) for x in collection_search],[("Member collection",3)])
        self.assertEqual([(x["location_name"],x["quantity"]) for x in deck_search],[("Member deck",3)])
        self.assertEqual(self.client.get("/dashboard").json()["estimated_value"], 3)
        self.assertEqual(len(self.client.get("/inventory").json()), 1)
        self.assertEqual(self.client.get("/inventory", params={"space_id":str(self.space)}).json(), [])
        for path in [f"/decks/{self.deck}", f"/export/decks/{self.deck}.csv", f"/export/collections/{self.space}.csv", f"/spaces/{self.space}/share"]:
            self.assertEqual(self.client.get(path).status_code, 404, path)
        exported=self.client.get("/export/inventory.csv")
        self.assertEqual(exported.status_code,200,exported.text)
        self.assertNotIn("Admin secret", exported.text)
        self.login(self.admin)
        self.assertEqual(self.client.get("/dashboard").json()["estimated_value"], 35)
        self.assertEqual([x["name"] for x in self.client.get("/spaces").json()], ["Admin secret"])

    def test_cannot_modify_foreign_inventory_deck_or_share(self):
        for method,path,body in [
            ("PATCH",f"/inventory/{self.line}",{"quantity":99}),
            ("DELETE",f"/inventory/{self.line}",None),
            ("PUT",f"/spaces/{self.space}",{"name":"Stolen","color":"#abcdef"}),
            ("DELETE",f"/decks/{self.deck}",None),
            ("POST",f"/decks/{self.deck}/cards",{"inventory_line_id":str(self.otherline),"quantity":1}),
            ("POST",f"/spaces/{self.space}/share",{}),
            ("DELETE",f"/spaces/{self.space}/share",None),
        ]:
            response = self.client.request(method,path,json=body)
            self.assertEqual(response.status_code,404,(path,response.text))
        response=self.client.put(f"/inventory/{self.otherline}",json={"space_id":str(self.space),"quantity":3,"lang":"en","finish":"normal","condition":"near_mint"})
        self.assertEqual(response.status_code,400,response.text)
        with VaultSession(self.engine) as db:
            self.assertEqual(db.get(InventoryLine,self.line).quantity,7)
            self.assertEqual(db.get(StorageSpace,self.space).name,"Admin secret")

    def test_clear_only_own_prices_and_admin_permissions(self):
        self.assertEqual(self.client.post("/settings/clear-manual-prices",json={"confirmation":"EFFACER"}).json(),{"cleared":1})
        with VaultSession(self.engine) as db:
            self.assertEqual(db.get(InventoryLine,self.line).manual_price,5)
            self.assertIsNone(db.get(InventoryLine,self.otherline).manual_price)
        for method,path in [("GET","/admin/invitations"),("POST","/admin/invitations"),("GET","/settings/maintenance"),("POST","/settings/maintenance/backup"),("GET","/settings/diagnostic")]:
            self.assertEqual(self.client.request(method,path,json={}).status_code,403,path)

    def test_create_same_collection_name_without_leaking_other_users(self):
        response=self.client.post("/spaces",json={"name":"Admin secret","color":"#abcdef"})
        self.assertEqual(response.status_code,200,response.text)
        with VaultSession(self.engine) as db:
            self.assertEqual(len(db.scalars(select(StorageSpace).where(StorageSpace.name=="Admin secret")).all()),2)
            self.assertEqual(db.get(StorageSpace, __import__("uuid").UUID(response.json()["id"])).owner_id,self.member)

    def invitation(self):
        self.login(self.admin)
        response=self.client.post("/admin/invitations",json={"hours":1})
        self.assertEqual(response.status_code,201,response.text)
        return response.json()["token"]

    def test_invitation_register_once_new_user_has_empty_vault(self):
        raw=self.invitation()
        self.client.cookies.clear()
        body={"token":raw,"username":"NewUser","password":"new-user-password"}
        response=self.client.post("/auth/register",json=body)
        self.assertEqual(response.status_code,201,response.text)
        self.assertEqual(self.client.post("/auth/register",json=body).status_code,400)
        with VaultSession(self.engine) as db:
            user=db.scalar(select(User).where(User.username=="newuser"))
            self.assertFalse(user.is_admin)
            self.login(user.id)
        self.assertEqual(self.client.get("/spaces").json(),[])
        self.assertEqual(self.client.get("/decks").json(),[])
        self.assertEqual(self.client.get("/inventory").json(),[])
        self.assertEqual(self.client.get("/dashboard").json()["total_cards"],0)
        self.assertEqual(self.client.get("/admin/invitations").status_code,403)
        response=self.client.post("/auth/login",json={"username":"NewUser","password":"new-user-password"})
        self.assertEqual(response.status_code,200,response.text)

    def test_invitation_capacity_counts_only_completed_registrations(self):
        self.login(self.admin)
        create = self.client.post("/admin/invitations", json={"max_uses": 2})
        assert create.status_code == 201, create.text
        body = {"token": create.json()["token"], "password": "new-user-password"}
        post = lambda username: self.client.post("/auth/register", json={**body, "username": username})
        assert post("admin").status_code == 409
        assert post("first-member").status_code == 201
        status = self.client.get("/admin/invitations").json()[0]
        assert (status["status"], status["use_count"], status["max_uses"]) == ("active", 1, 2)
        assert post("second-member").status_code == 201
        assert post("third-member").status_code == 400
        status = self.client.get("/admin/invitations").json()[0]
        assert (status["status"], status["use_count"]) == ("used", 2)

    def test_expired_revoked_and_invalid_invites(self):
        raw=self.invitation()
        with VaultSession(self.engine) as db:
            row=db.scalar(select(Invitation));row.expires_at=now()-timedelta(seconds=1);db.commit()
        self.assertEqual(self.client.post("/auth/register",json={"token":raw,"username":"testuser","password":"test-user-password"}).status_code,400)
        raw=self.invitation()
        item=next(x for x in self.client.get("/admin/invitations").json() if x["status"]=="active")
        self.client.delete("/admin/invitations/"+item["id"])
        self.assertEqual(self.client.post("/auth/register",json={"token":raw,"username":"testuser","password":"test-user-password"}).status_code,400)
        raw=self.invitation()
        body={"token":raw,"username":"admin","password":"test-user-password"}
        self.assertEqual(self.client.post("/auth/register",json=body).status_code,409)
        body["username"]="testuser";body["is_admin"]=True
        self.assertEqual(self.client.post("/auth/register",json=body).status_code,422)
        del body["is_admin"]
        self.assertEqual(self.client.post("/auth/register",json=body).status_code,201)

    def test_public_allowlist_prices_rotation_revocation(self):
        self.login(self.admin)
        self.assertFalse(self.client.get(f"/spaces/{self.space}/share").json()["enabled"])
        raw=self.client.post(f"/spaces/{self.space}/share",json={}).json()["token"]
        self.client.cookies.clear()
        response=self.client.post("/public/collection",json={"token":raw})
        self.assertEqual(response.status_code,200,response.text)
        data=response.json()
        self.assertEqual(data["name"],"Admin secret")
        self.assertEqual(data["total_cards"],7)
        self.assertEqual(data["cards"][0]["quantity"],7)
        for key in ["source_data","manual_price","source","owner_id","note","purchase_currency","unit_price","total_value"]:
            self.assertNotIn('"'+key+'"',response.text)
        self.assertEqual(response.headers["cache-control"],"no-store")
        self.assertEqual(self.client.get("/inventory").status_code,401)
        self.login(self.admin)
        renewed=self.client.post(f"/spaces/{self.space}/share",json={"show_prices":True}).json()["token"]
        self.assertEqual(self.client.post("/public/collection",json={"token":raw}).status_code,404)
        self.client.cookies.clear()
        data=self.client.post("/public/collection",json={"token":renewed}).json()
        self.assertEqual(float(data["total_value"]),35)
        self.assertEqual(float(data["cards"][0]["unit_price"]),5)
        self.login(self.admin)
        self.client.delete(f"/spaces/{self.space}/share")
        self.assertEqual(self.client.post("/public/collection",json={"token":renewed}).status_code,404)

    def test_default_deny_and_identity_map(self):
        with VaultSession(self.engine) as db:
            cached=db.get(StorageSpace,self.space)
            self.assertIsNotNone(cached)
            db.info.update(tenant_required=True,user_id=self.member)
            self.assertIsNone(db.get(StorageSpace,self.space))
            self.assertEqual(len(db.scalars(select(InventoryLine)).all()),1)
            del db.info["user_id"]
            self.assertEqual(db.scalars(select(StorageSpace)).all(),[])
            self.assertEqual(db.scalars(select(InventoryLine)).all(),[])

    def test_bulk_edit_core_insert_and_deck_card_are_protected(self):
        response=self.client.post("/inventory/add",json={"operation_id":str(uuid4()),"printing_id":str(self.card),"space_id":str(self.space),"lang":"en","finish":"normal","quantity":1})
        self.assertEqual(response.status_code,404,response.text)
        response=self.client.post("/inventory/bulk-edit",json={"line_ids":[str(self.line),str(self.otherline)],"changes":{"manual_price":99}})
        self.assertEqual(response.status_code,409,response.text)
        for method in ("PATCH","DELETE"):
            response=self.client.request(method,f"/decks/{self.deck}/cards/{self.card}",json={"quantity":99})
            self.assertEqual(response.status_code,404,response.text)
        with VaultSession(self.engine) as db:
            self.assertEqual(db.get(InventoryLine,self.otherline).manual_price,1)
            self.assertEqual(db.get(InventoryLine,self.line).manual_price,5)

    def test_import_preview_does_not_disclose_other_collection_names(self):
        content="Binder Name,Name,Quantity,Scryfall ID,Set code,Collector number,Language,Foil,Condition\nAdmin secret,Forest,1,"+str(self.card)+",m21,273,en,normal,near_mint\n"
        response=self.client.post("/import/manabox/preview",files={"file":("test.csv",content,"text/csv")})
        self.assertEqual(response.status_code,200,response.text)
        self.assertFalse(response.json()["collection_exists"])
        self.assertIsNone(response.json()["existing_collection_id"])

    def test_import_can_target_an_existing_owned_collection_only(self):
        content="Binder Name,Name,Quantity,Scryfall ID,Set code,Collector number,Language,Foil,Condition\nImported,Forest,2,"+str(self.card)+",m21,273,en,normal,near_mint\n"
        response=self.client.post("/import/manabox",data={"mode":"merge","collection_name":"Ignored","collection_id":str(self.other),"price_policy":"scryfall"},files={"file":("test.csv",content,"text/csv")})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()["collection_id"],str(self.other))
        with VaultSession(self.engine) as db:
            self.assertEqual(db.get(InventoryLine,self.otherline).quantity,5)
        preview=self.client.post("/import/manabox/preview",files={"file":("test.csv",content,"text/csv")})
        self.assertTrue(preview.json()["already_imported"])
        history=self.client.get("/import/history").json()
        self.assertEqual((history[0]["filename"],history[0]["quantity"]),("test.csv",2))
        self.login(self.admin)
        self.assertEqual(self.client.get("/import/history").json(),[])
        self.login(self.member)
        response=self.client.post("/import/manabox",data={"mode":"merge","collection_id":str(self.space)},files={"file":("test.csv",content,"text/csv")})
        self.assertEqual(response.status_code,409,response.text)

    def test_card_details_only_include_my_owned_copies(self):
        from unittest.mock import patch
        from app.main import _SCRYFALL_DETAIL_CACHE
        with patch.dict(_SCRYFALL_DETAIL_CACHE, {str(self.card):{"name":"Forest"}}):
            response=self.client.get(f"/catalog/{self.card}")
        self.assertEqual(response.status_code,200,response.text)
        owned=response.json()["owned"]
        self.assertEqual(len(owned),1)
        self.assertEqual(owned[0]["space"],"Member collection")
        self.assertEqual(owned[0]["quantity"],3)
