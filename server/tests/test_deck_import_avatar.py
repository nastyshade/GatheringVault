import base64
from io import BytesIO
from pathlib import Path
import unittest
from PIL import Image
from app.decklist_import import parse_list
import test_sharing as fixtures

class AvatarTests(unittest.TestCase):
    setUp=fixtures.SharingTests.setUp
    tearDown=fixtures.SharingTests.tearDown
    login=fixtures.SharingTests.login

    def test_avatar_isolation(self):
        buffer=BytesIO()
        Image.new("RGB",(400,200),"red").save(buffer,format="PNG")
        response=self.client.post("/profile/avatar",files={"file":("avatar.png",buffer.getvalue(),"image/png")})
        self.assertEqual(response.status_code,200,response.text)
        saved=response.json()["avatar_data"]
        image=Image.open(BytesIO(base64.b64decode(saved.split(",")[1])))
        self.assertEqual(image.size,(256,256))
        self.assertEqual(self.client.get("/profile").json()["avatar_data"],saved)
        self.login(self.admin)
        self.assertIsNone(self.client.get("/profile").json()["avatar_data"])
        self.login(self.member)
        self.assertEqual(self.client.delete("/profile/avatar").status_code,200)
        self.assertIsNone(self.client.get("/profile").json()["avatar_data"])

    def test_invalid_avatar_and_unauthenticated_requests(self):
        self.assertEqual(self.client.post("/profile/avatar",files={"file":("fake.png",b"<svg/>","image/png")}).status_code,422)
        self.assertEqual(self.client.post("/profile/avatar",files={"file":("huge.png",b"x"*(2*1024*1024+1),"image/png")}).status_code,413)
        self.client.cookies.clear()
        self.assertEqual(self.client.get("/profile").status_code,401)
        self.assertEqual(self.client.delete("/profile/avatar").status_code,401)

def test_supplied_manabox_file():
    raw=(Path(__file__).parent/"fixtures"/"Controle.txt").read_bytes()
    rows,errors=parse_list(raw,".txt")
    assert not errors
    assert len(rows)==25
    assert sum(r["foil"] for r in rows)==1
    assert next(r for r in rows if r["foil"])["name"]=="Nicol Bolas, Planeswalker"
    assert next(r for r in rows if r["name"]=="Liliana's Caress")["quantity"]==4

def test_special_names_bom_and_error_lines():
    rows,errors=parse_list('\ufeff1 "Ach! Hans, Run!" (UNH) 116\r\n\r\n0 Forest (M21) 273\nSideboard'.encode(),".txt")
    assert rows[0]["name"]=='"Ach! Hans, Run!"'
    assert [e["line"] for e in errors]==[3]
