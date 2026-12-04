from io import BytesIO
import unittest

from PIL import Image

import test_sharing as fixtures
from app.db import VaultSession
from app.models import CardPrinting, StorageSpace


class CollectionCoverTests(unittest.TestCase):
    setUp = fixtures.SharingTests.setUp
    tearDown = fixtures.SharingTests.tearDown
    login = fixtures.SharingTests.login

    def image(self):
        output = BytesIO()
        Image.new("RGB", (800, 500), "#b52f36").save(output, format="PNG")
        return output.getvalue()

    def test_upload_replace_and_remove_custom_cover(self):
        path = f"/spaces/{self.other}/cover"
        response = self.client.post(path, files={"file": ("cover.png", self.image(), "image/png")})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["cover_image"].startswith("data:image/webp;base64,"))
        listed = self.client.get("/spaces").json()[0]
        self.assertEqual(listed["custom_cover_image"], response.json()["cover_image"])

        replacement = self.client.post(path, files={"file": ("new.png", self.image(), "image/png")})
        self.assertEqual(replacement.status_code, 200, replacement.text)
        self.assertEqual(self.client.delete(path).status_code, 200)
        listed = self.client.get("/spaces").json()[0]
        self.assertIsNone(listed["custom_cover_image"])

    def test_metadata_update_without_cover_field_preserves_cover(self):
        with VaultSession(self.engine) as db:
            db.get(StorageSpace, self.other).cover_image = "data:image/webp;base64,custom"
            db.commit()
        response = self.client.put(
            f"/spaces/{self.other}",
            json={"name": "Renamed", "color": "#123456", "note": "Updated"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        with VaultSession(self.engine) as db:
            self.assertEqual(db.get(StorageSpace, self.other).cover_image, "data:image/webp;base64,custom")

    def test_automatic_cover_is_not_mistaken_for_custom_cover(self):
        with VaultSession(self.engine) as db:
            db.get(CardPrinting, self.card).image_uri = "https://example.com/automatic.jpg"
            db.commit()
        listed = self.client.get("/spaces").json()[0]
        self.assertEqual(listed["cover_image"], "https://example.com/automatic.jpg")
        self.assertIsNone(listed["custom_cover_image"])

    def test_invalid_image_is_rejected_without_changing_cover(self):
        path = f"/spaces/{self.other}/cover"
        response = self.client.post(path, files={"file": ("bad.png", b"not an image", "image/png")})
        self.assertEqual(response.status_code, 422)
        with VaultSession(self.engine) as db:
            self.assertIsNone(db.get(StorageSpace, self.other).cover_image)


if __name__ == "__main__":
    unittest.main()
