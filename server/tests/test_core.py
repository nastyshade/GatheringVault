from app.auth import hash_password,verify_password
from app.schemas import InventoryAdd
from uuid import uuid4
def test_password_hash_is_not_plaintext():
    value="Secret-123";hashed=hash_password(value);assert hashed!=value;assert verify_password(hashed,value)
def test_inventory_exact_identity():
    x=InventoryAdd(operation_id=uuid4(),printing_id=uuid4(),space_id=uuid4(),lang="fr",finish="foil",quantity=2);assert x.quantity==2

