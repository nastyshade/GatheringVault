import csv
import io
import unittest
from uuid import uuid4
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from app.db import Base,get_db
from app.models import User,StorageSpace,InventoryLine,CardPrinting,Deck,DeckCard
from app.auth import token
from app.scoped_exports import router,csv_response
from app.card_colors import colors_from_card

class ExportTests(unittest.TestCase):
    def setUp(self):
        self.engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
        Base.metadata.create_all(self.engine);self.db=Session(self.engine)
        self.user=User(id=uuid4(), username='export-test',password_hash='unused')
        self.space=StorageSpace(owner_id=self.user.id, name='Été, "collection"');self.other=StorageSpace(owner_id=self.user.id, name='Autre')
        self.deck=Deck(owner_id=self.user.id, name='Mon deck');self.empty=Deck(owner_id=self.user.id, name='Vide')
        self.db.add_all([self.user,self.space,self.other,self.deck,self.empty]);self.db.flush()
        for i in range(45):
            card=CardPrinting(scryfall_id=uuid4(),name='Ach! "Hans", Run! '+str(i),set_code='tst',collector_number=str(i),lang='en',colors=['R','G'],cmc=2,type_line='Creature')
            self.db.add(card);self.db.flush()
            self.db.add(InventoryLine(printing_id=card.scryfall_id,space_id=self.space.id,lang='en',finish='foil',quantity=2,manual_price=0))
            self.db.add(InventoryLine(printing_id=card.scryfall_id,space_id=self.other.id,lang='en',finish='normal',quantity=99))
            self.db.add(DeckCard(deck_id=self.deck.id,printing_id=card.scryfall_id,quantity=3))
        self.db.commit();app=FastAPI();app.include_router(router);app.dependency_overrides[get_db]=lambda:self.db
        self.client=TestClient(app);self.client.cookies.set('gv_session',token(str(self.user.id)))
    def tearDown(self):
        self.db.close();self.engine.dispose()
    def rows(self,response):
        self.assertEqual(response.status_code,200)
        return list(csv.DictReader(io.StringIO(response.content.decode('utf-8-sig'))))
    def test_collection_all_rows_no_leak_to_other_collection(self):
        response=self.client.get(f'/export/collections/{self.space.id}.csv');rows=self.rows(response)
        self.assertEqual(len(rows),45);self.assertEqual(sum(int(r['quantite']) for r in rows),90)
        self.assertEqual(rows[0]['collection'],self.space.name);self.assertIn('"Hans",',rows[0]['nom'])
        self.assertEqual(float(rows[0]['prix_manuel_eur']),0)
        self.assertIn("filename*=UTF-8''",response.headers['content-disposition'])
        self.assertEqual(response.headers['cache-control'],'no-store')
    def test_collection_exports_rarity_and_original_added_date_with_fallback(self):
        from datetime import datetime
        lines = self.db.scalars(select(InventoryLine).where(
            InventoryLine.space_id == self.space.id
        ).order_by(InventoryLine.id)).all()
        imported, local, unknown = lines[:3]
        imported.source_added_at = datetime(2024, 2, 3, 10, 15, 30)
        imported.created_at = datetime(2026, 12, 9, 12, 0)
        local.created_at = datetime(2026, 11, 6, 9, 45)
        for line in (imported, local):
            self.db.get(CardPrinting, line.printing_id).rarity = "rare"
        self.db.commit()
        rows = {row["scryfall_id"]: row for row in self.rows(
            self.client.get(f"/export/collections/{self.space.id}.csv")
        )}
        self.assertEqual(rows[str(imported.printing_id)]["rarete"], "rare")
        self.assertEqual(rows[str(imported.printing_id)]["date_ajout"], "2024-02-03T10:15:30")
        self.assertEqual(rows[str(local.printing_id)]["date_ajout"], "2026-11-06T09:45:00")
        self.assertEqual(rows[str(unknown.printing_id)]["rarete"], "")

    def test_deck_quantities_and_empty(self):
        rows=self.rows(self.client.get(f'/export/decks/{self.deck.id}.csv'))
        self.assertEqual(len(rows),45);self.assertEqual(sum(int(r['quantite']) for r in rows),135)
        self.assertEqual(self.rows(self.client.get(f'/export/decks/{self.empty.id}.csv')),[])
    def test_access_and_not_found(self):
        self.assertEqual(self.client.get(f'/export/decks/{uuid4()}.csv').status_code,404)
        self.client.cookies.clear()
        for path in [f'/export/decks/{self.deck.id}.csv',f'/export/collections/{self.space.id}.csv']:
            self.assertEqual(self.client.get(path).status_code,401)
    def test_formula_and_filename_safety(self):
        response=csv_response('bad\r\n"/name',['value'],[['=1+1'],['normal']])
        rows=list(csv.reader(io.StringIO(response.body.decode('utf-8-sig'))))
        self.assertEqual(rows[1][0],"'=1+1");self.assertNotIn('\r',response.headers['content-disposition'])

class ColorTests(unittest.TestCase):
    def test_colors_and_faces(self):
        self.assertEqual(colors_from_card({'colors':[]}),[])
        self.assertIsNone(colors_from_card({}))
        self.assertEqual(colors_from_card({'card_faces':[{'colors':['R']},{'colors':['U','R']}]}),['R','U'])
        self.assertEqual(colors_from_card({'colors':['G'],'card_faces':[{'colors':['R']}]}),['G'])
