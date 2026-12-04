import tempfile
import unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from app.db import Base, get_db
from app.models import User, UserPreference, StorageSpace, CardPrinting, InventoryLine
from app.auth import token, hash_password, verify_password
from app.settings import router
from app.main import dashboard, list_spaces, get_profile, update_profile, inventory
from app.schemas import ProfileIn
from app import job_state

class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.user = User(id=uuid4(), is_admin=True, username="tester", password_hash=hash_password("initial-password"))
        self.space = StorageSpace(owner_id=self.user.id, name="Collection")
        self.card = CardPrinting(scryfall_id=uuid4(), name="Forest", set_code="m21", collector_number="1", lang="en", price_eur=2, price_eur_foil=4)
        self.db.add_all([self.user,self.space,self.card]); self.db.commit()
        self.line = InventoryLine(printing_id=self.card.scryfall_id, space_id=self.space.id, lang="en", finish="normal", quantity=3, manual_price=5, source_data={"Purchase price":"5"})
        self.db.add(self.line); self.db.commit()
        app = FastAPI(); app.include_router(router)
        app.dependency_overrides[get_db] = lambda: self.db
        self.client = TestClient(app)
        self.client.cookies.set("gv_session", token(str(self.user.id)))

    def test_member_scryfall_summary_is_safe_and_authenticated(self):
        self.user.is_admin = False
        self.db.commit()
        state = {"last_success": "2026-09-04T12:00:00Z",
                 "next_run": "2026-09-05T12:00:00Z", "status": "success",
                 "queued": False, "unavailable": False,
                 "last_error": "/private/server/path", "size_bytes": 100}
        with patch.object(job_state, "status", return_value=state):
            response = self.client.get("/settings/scryfall-status")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.json()), {"last_success", "next_run", "status", "queued", "unavailable"})
        self.assertEqual(response.json()["last_success"], state["last_success"])
        self.assertEqual(self.client.get("/settings/maintenance").status_code, 403)
        self.client.cookies.clear()
        self.assertEqual(self.client.get("/settings/scryfall-status").status_code, 401)

    def tearDown(self):
        self.db.close(); self.engine.dispose()

    def test_profile_and_estimates(self):
        uid = str(self.user.id)
        self.assertEqual(dashboard(self.db, uid)["estimated_value"],15)
        saved = update_profile(ProfileIn(theme="black-red",text_size="large",default_view="binder",binder_columns=7,valuation_method="scryfall"),uid,self.db)
        self.assertEqual(saved["binder_columns"],7)
        self.assertEqual(get_profile(uid,self.db)["text_size"],"large")
        self.assertEqual(dashboard(self.db,uid)["estimated_value"],6)
        self.assertEqual(list_spaces(self.db,uid)[0]["total_value"],6)
        rows=inventory(space_id=self.space.id,limit=20,offset=0,display_lang=None,q=None,card_type=None,creature_type=None,cmc=None,db=self.db,user_id=uid)
        self.assertEqual(float(rows[0]["unit_price"]),2)
        self.assertEqual(float(rows[0]["manual_price"]),5)
        # Old clients must not reset new preferences.
        update_profile(ProfileIn(theme="black-green"),uid,self.db)
        self.assertEqual(get_profile(uid,self.db)["valuation_method"],"scryfall")

    def test_clear_requires_confirmation_and_preserves_inventory(self):
        self.assertEqual(self.client.post("/settings/clear-manual-prices",json={"confirmation":""}).status_code,422)
        response=self.client.post("/settings/clear-manual-prices",json={"confirmation":"EFFACER"})
        self.assertEqual(response.json(),{"cleared":1})
        self.db.refresh(self.line)
        self.assertIsNone(self.line.manual_price)
        self.assertEqual(self.line.quantity,3)
        self.assertEqual(self.line.source_data,{"Purchase price":"5"})

    def test_password_validation_and_revocation(self):
        self.assertEqual(self.client.post("/settings/password",json={"current_password":"wrong","new_password":"replacement-password"}).status_code,400)
        self.assertEqual(self.client.post("/settings/password",json={"current_password":"initial-password","new_password":"short"}).status_code,422)
        old=token(str(self.user.id))
        response=self.client.post("/settings/password",json={"current_password":"initial-password","new_password":"replacement-password"})
        self.assertEqual(response.status_code,200)
        self.db.refresh(self.user)
        self.assertTrue(verify_password(self.user.password_hash,"replacement-password"))
        self.client.cookies.set("gv_session",old)
        self.assertEqual(self.client.get("/settings/maintenance").status_code,401)
        self.client.cookies.set("gv_session",token(str(self.user.id),self.user.session_version))
        self.assertEqual(self.client.get("/settings/maintenance").status_code,200)

    def test_no_anonymous_maintenance(self):
        self.client.cookies.clear()
        self.assertEqual(self.client.post("/settings/maintenance/backup",json={}).status_code,401)

class MaintenanceTests(unittest.TestCase):
    def test_import_price_policy(self):
        from app.pricing import imported_manual_price
        from decimal import Decimal
        row = {"Purchase price":"1.25"}
        self.assertEqual(imported_manual_price(row,"manabox"),Decimal("1.25"))
        self.assertIsNone(imported_manual_price(row,"scryfall"))
        self.assertEqual(row,{"Purchase price":"1.25"})
        self.assertEqual(imported_manual_price({"Purchase price":"0"},"manabox"),0)
        self.assertIsNone(imported_manual_price({},"manabox"))

    def test_backup_validation_failure_preserves_previous_snapshot(self):
        import importlib.util
        import sys
        source=Path(__file__).resolve().parents[2] / "maintenance" / "backup.py"
        spec=importlib.util.spec_from_file_location("gv_backup_test",source)
        backup=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{"job_state":job_state}):
            spec.loader.exec_module(backup)
        with tempfile.TemporaryDirectory() as folder:
            directory=Path(folder)
            previous=directory/"gatheringvault-auto-20200101T000000Z.dump"
            previous.write_bytes(b"existing backup")
            def command(args,*unused,**kwargs):
                if args[0]=="pg_dump":
                    Path(args[-1]).write_bytes(b"incomplete")
                else:
                    raise RuntimeError("validation failure")
            with patch.object(backup,"DIRECTORY",directory),patch.object(backup,"run_command",side_effect=command):
                with self.assertRaises(RuntimeError):
                    backup.execute({},lambda:None)
            self.assertEqual(previous.read_bytes(),b"existing backup")
            self.assertEqual(list(directory.glob("*.partial")),[])

    def test_queue_and_status(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(job_state,"ROOT",Path(folder)):
            self.assertTrue(job_state.status("backup")["unavailable"])
            self.assertTrue(job_state.request("backup"))
            self.assertFalse(job_state.request("backup"))
            self.assertTrue(job_state.status("backup")["queued"])
            job_state.request_path("backup").unlink()
            job_state.write(job_state.status_path("backup"),{"status":"running","heartbeat":job_state.now().isoformat(),"last_success":"2026-09-01T12:00:00+00:00"})
            self.assertFalse(job_state.request("backup"))
            self.assertFalse(job_state.status("backup")["unavailable"])

    def test_scryfall_schedule(self):
        from app.worker import next_run
        from datetime import datetime, timezone
        instant=datetime(2026,9,2,18,0,tzinfo=timezone.utc)
        with patch("app.worker.now",return_value=instant):
            self.assertLess(next_run({}),instant)
            self.assertGreater(next_run({"last_success":instant.isoformat()}),instant)
            self.assertEqual(next_run({"status":"error","finished_at":instant.isoformat()}).hour,19)
