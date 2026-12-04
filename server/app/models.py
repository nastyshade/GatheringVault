import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from sqlalchemy import String,Integer,BigInteger,Boolean,Date,DateTime,ForeignKey,Numeric,UniqueConstraint,Text,JSON,CheckConstraint,Index,LargeBinary,false
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped,mapped_column,relationship
from .db import Base


def utc_now_naive() -> datetime:
    """Keep the UTC convention of existing columns without timezone."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    session_version: Mapped[int] = mapped_column(Integer, default=0)
    disabled: Mapped[bool] = mapped_column(Boolean, default=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime)
    max_collections: Mapped[int | None] = mapped_column(Integer)
    max_decks: Mapped[int | None] = mapped_column(Integer)
    max_cards: Mapped[int | None] = mapped_column(BigInteger)
    __tablename__="users";id:Mapped[uuid.UUID]=mapped_column(UUID(as_uuid=True),primary_key=True,default=uuid.uuid4);username:Mapped[str]=mapped_column(String(80),unique=True);password_hash:Mapped[str]=mapped_column(String(255));created_at:Mapped[datetime]=mapped_column(DateTime,default=utc_now_naive)
class StorageSpace(Base):
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, onupdate=utc_now_naive)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    __table_args__ = (UniqueConstraint("owner_id", "name", name="uq_space_owner_name"),)
    __tablename__="storage_spaces";id:Mapped[uuid.UUID]=mapped_column(UUID(as_uuid=True),primary_key=True,default=uuid.uuid4);name:Mapped[str]=mapped_column(String(120));color:Mapped[str]=mapped_column(String(7),default="#d7553d");position:Mapped[int]=mapped_column(Integer,default=0);note:Mapped[str|None]=mapped_column(Text);cover_image:Mapped[str|None]=mapped_column(Text);archived:Mapped[bool]=mapped_column(Boolean,default=False);created_at:Mapped[datetime]=mapped_column(DateTime,default=utc_now_naive)
class CardSet(Base):
    __tablename__ = "card_sets"
    code: Mapped[str] = mapped_column(String(12), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), index=True)
    name_fr: Mapped[str | None] = mapped_column(String(160), index=True)
    set_type: Mapped[str | None] = mapped_column(String(40), index=True)
    released_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    icon_uri: Mapped[str | None] = mapped_column(Text)
class CardPrinting(Base):
    rarity: Mapped[str | None] = mapped_column(String(16))
    __table_args__ = (Index("ix_card_printings_set_index", "lang", "set_code", "collector_number"),)
    colors: Mapped[list | None] = mapped_column(JSON)
    oracle_text: Mapped[str | None] = mapped_column(Text)
    produced_mana: Mapped[list | None] = mapped_column(JSON)
    mtgo_id: Mapped[int | None] = mapped_column(Integer, index=True)
    mtgo_foil_id: Mapped[int | None] = mapped_column(Integer, index=True)
    __tablename__="card_printings";scryfall_id:Mapped[uuid.UUID]=mapped_column(UUID(as_uuid=True),primary_key=True);oracle_id:Mapped[uuid.UUID|None]=mapped_column(UUID(as_uuid=True),index=True);name:Mapped[str]=mapped_column(String(255),index=True);printed_name:Mapped[str|None]=mapped_column(String(255),index=True);set_code:Mapped[str]=mapped_column(String(12),index=True);set_name:Mapped[str|None]=mapped_column(String(160),index=True);set_type:Mapped[str|None]=mapped_column(String(40),index=True);released_at:Mapped[datetime|None]=mapped_column(DateTime,index=True);collector_number:Mapped[str]=mapped_column(String(32));lang:Mapped[str]=mapped_column(String(8),index=True);image_uri:Mapped[str|None]=mapped_column(Text);price_eur:Mapped[float|None]=mapped_column(Numeric(12,2));price_eur_foil:Mapped[float|None]=mapped_column(Numeric(12,2));type_line:Mapped[str|None]=mapped_column(Text);cmc:Mapped[float|None]=mapped_column(Numeric());creature_types:Mapped[list|None]=mapped_column(JSON);updated_at:Mapped[datetime]=mapped_column(DateTime,default=utc_now_naive)
class InventoryLine(Base):
    __tablename__ = "inventory_lines"
    __table_args__ = (
        UniqueConstraint(
            "printing_id", "space_id", "lang", "finish",
            "condition", "misprint", "altered",
            name="uq_inventory_exact",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    printing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("card_printings.scryfall_id"))
    space_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("storage_spaces.id"), index=True)
    lang: Mapped[str] = mapped_column(String(8))
    finish: Mapped[str] = mapped_column(String(8))
    condition: Mapped[str] = mapped_column(String(24), default="near_mint")
    misprint: Mapped[bool] = mapped_column(Boolean, default=False)
    altered: Mapped[bool] = mapped_column(Boolean, default=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    manual_price: Mapped[float | None] = mapped_column(Numeric(12, 2))
    purchase_currency: Mapped[str | None] = mapped_column(String(8))
    source: Mapped[str | None] = mapped_column(String(32))
    source_id: Mapped[str | None] = mapped_column(String(64))
    source_added_at: Mapped[datetime | None] = mapped_column(DateTime)
    source_data: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, onupdate=utc_now_naive)
    moved_at: Mapped[datetime | None] = mapped_column(DateTime)


class ScanOperation(Base):
    __tablename__="scan_operations";id:Mapped[uuid.UUID]=mapped_column(UUID(as_uuid=True),primary_key=True);created_at:Mapped[datetime]=mapped_column(DateTime,default=utc_now_naive)

class Deck(Base):
    box_colors: Mapped[list[str] | None] = mapped_column(JSON)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    __table_args__ = (UniqueConstraint("owner_id", "name", name="uq_deck_owner_name"),)
    __tablename__ = "decks"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(120))
    format: Mapped[str | None] = mapped_column(String(40))
    description: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    cover_image: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now_naive
    )

class DeckCard(Base):
    is_commander: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    foil_quantity: Mapped[int] = mapped_column(Integer, default=0)
    physical_lang: Mapped[str | None] = mapped_column(String(8))
    finish: Mapped[str] = mapped_column(String(8), default="normal")
    condition: Mapped[str] = mapped_column(String(24), default="near_mint")
    misprint: Mapped[bool] = mapped_column(Boolean, default=False)
    altered: Mapped[bool] = mapped_column(Boolean, default=False)
    # Keeps intentionally orphaned deck entries from being recreated as stock.
    inventory_missing: Mapped[bool] = mapped_column(Boolean, default=False)
    __tablename__ = "deck_cards"
    __table_args__ = (
        UniqueConstraint("deck_id", "printing_id", name="uq_deck_printing"),
    )
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    deck_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("decks.id"))
    printing_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("card_printings.scryfall_id")
    )
    quantity: Mapped[int] = mapped_column(Integer, default=1)


class DeckAllocation(Base):
    __tablename__ = "deck_allocations"
    __table_args__ = (UniqueConstraint("deck_card_id", "inventory_line_id", name="uq_deck_allocation"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    deck_card_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deck_cards.id", ondelete="CASCADE"), index=True)
    inventory_line_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("inventory_lines.id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)


class UserPreference(Base):
    avatar_data: Mapped[str | None] = mapped_column(Text)
    __tablename__ = "user_preferences"
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"), primary_key=True
    )
    display_name: Mapped[str | None] = mapped_column(String(120))
    theme: Mapped[str] = mapped_column(String(20), default="black-red")
    card_language: Mapped[str] = mapped_column(String(12), default="original")
    text_size: Mapped[str] = mapped_column(String(12), default="normal")
    default_view: Mapped[str] = mapped_column(String(12), default="list")
    binder_columns: Mapped[int] = mapped_column(Integer, default=5)
    valuation_method: Mapped[str] = mapped_column(String(24), default="manual_priority")


class Invitation(Base):
    __tablename__ = "invitations"
    __table_args__ = (CheckConstraint("max_uses >= 1 AND use_count BETWEEN 0 AND max_uses", name="ck_invitation_uses"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)
    max_uses: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    use_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class LibraryShare(Base):
    __tablename__ = "library_shares"
    title: Mapped[str] = mapped_column(String(120), default="Bibliothèque partagée")
    theme: Mapped[str] = mapped_column(String(20), default="black-red")
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    token: Mapped[str | None] = mapped_column(String(64))
    token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    all_collections: Mapped[bool] = mapped_column(Boolean, default=False)
    collection_ids: Mapped[list] = mapped_column(JSON, default=list)
    deck_ids: Mapped[list] = mapped_column(JSON, default=list)
    show_counts: Mapped[bool] = mapped_column(Boolean, default=True)
    show_value: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class CollectionShare(Base):
    __tablename__ = "collection_shares"
    space_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("storage_spaces.id", ondelete="CASCADE"), primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    show_prices: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class WishlistEntry(Base):
    __tablename__ = "wishlist_entries"
    __table_args__ = (CheckConstraint("quantity BETWEEN 1 AND 1000", name="ck_wishlist_quantity"),)

    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    printing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("card_printings.scryfall_id"), primary_key=True)
    quantity: Mapped[int] = mapped_column(Integer)


class MarketPriceHistory(Base):
    __tablename__ = "market_price_history"

    printing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("card_printings.scryfall_id", ondelete="CASCADE"), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    normal: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    foil: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))


class ValuationHistory(Base):
    __tablename__ = "valuation_history"

    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    scope_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    normal: Mapped[Decimal] = mapped_column(Numeric(20, 2))
    foil: Mapped[Decimal] = mapped_column(Numeric(20, 2))
    manual: Mapped[Decimal] = mapped_column(Numeric(20, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(20, 2))
    unpriced: Mapped[int] = mapped_column(BigInteger)


class InventoryImport(Base):
    __tablename__ = "inventory_imports"
    __table_args__ = (
        Index("ix_inventory_imports_fingerprint", "owner_id", "fingerprint"),
        Index("ix_inventory_imports_recent", "owner_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    fingerprint: Mapped[str] = mapped_column(String(64))
    filename: Mapped[str] = mapped_column(String(255))
    destination: Mapped[str] = mapped_column(String(120))
    quantity: Mapped[int] = mapped_column(BigInteger)
    unmatched: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive)


class AccountAction(Base):
    __tablename__ = "account_actions"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[uuid.UUID]
    target_id: Mapped[uuid.UUID]
    target_name: Mapped[str] = mapped_column(String(80))
    action: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive, index=True)


class ImportDraft(Base):
    __tablename__ = "import_drafts"
    __table_args__ = (UniqueConstraint("owner_id", "kind", name="uq_import_draft_owner_kind"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(16))
    filename: Mapped[str] = mapped_column(String(255))
    contents: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    options: Mapped[dict | None] = mapped_column(JSON)
    result: Mapped[dict | None] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive)









