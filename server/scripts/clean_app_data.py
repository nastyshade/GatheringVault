"""Supprime les données applicatives sans toucher aux utilisateurs ni au catalogue Scryfall."""
from sqlalchemy import delete
from app.db import SessionLocal
from app.models import Deck, DeckCard, InventoryLine, ScanOperation, StorageSpace


def run():
    with SessionLocal() as db:
        # Respecte les dépendances : enfants avant parents.
        counts = {}
        for model in (DeckCard, InventoryLine, ScanOperation, Deck, StorageSpace):
            result = db.execute(delete(model))
            counts[model.__tablename__] = result.rowcount
        db.commit()
    print("Données applicatives nettoyées :")
    for table, count in counts.items():
        print(f"- {table}: {count}")
    print("Utilisateurs et catalogue Scryfall conservés.")


if __name__ == "__main__":
    run()
