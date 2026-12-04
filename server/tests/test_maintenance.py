from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4
import unittest
from pydantic import ValidationError
from app.worker import due
from app.schemas import InventoryEdit


class MaintenanceTests(unittest.TestCase):
    def test_daily_schedule(self):
        now = datetime(2026, 9, 2, 4, tzinfo=timezone.utc)
        self.assertTrue(due({}, now, 3))
        self.assertFalse(due({}, now.replace(hour=2), 3))
        self.assertFalse(due({"last_success": now.isoformat()}, now, 3))
        self.assertTrue(due({"last_success": "2026-09-01T04:00:00+00:00"}, now, 3))

    def test_edit_validation(self):
        values = dict(quantity=3, space_id=uuid4(), lang="fr", finish="etched", condition="near_mint")
        self.assertIsNone(InventoryEdit(**values).manual_price)
        self.assertEqual(InventoryEdit(**values, manual_price="0").manual_price, Decimal("0"))
        for extra in ({"quantity": 0}, {"finish": "invalid"}, {"manual_price": "-1"}, {"manual_price": "1.234"}):
            with self.assertRaises(ValidationError):
                InventoryEdit(**(values | extra))


if __name__ == "__main__":
    unittest.main()
