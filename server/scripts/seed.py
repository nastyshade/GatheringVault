import os
from app.db import engine,SessionLocal
from app.models import User
from app.auth import hash_password
from app.migrations import upgrade_database

upgrade_database(engine)
db=SessionLocal()
if not db.query(User).first():
    db.add(User(is_admin=True, username=os.getenv("ADMIN_USERNAME","admin"),
                password_hash=hash_password(os.environ["ADMIN_PASSWORD"])))
db.commit()
print("Compte administrateur initialisé.")

