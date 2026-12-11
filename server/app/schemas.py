from uuid import UUID
from datetime import datetime
from decimal import Decimal
from typing import Annotated
from pydantic import BaseModel,Field
class LoginIn(BaseModel): username:str;password:str
class SpaceIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    note: str | None = None
    cover_image: str | None = None

class SpaceUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    note: str | None = None
    cover_image: str | None = Field(default=None, max_length=4000000)

class SpaceOut(SpaceIn):
    id: UUID
    created_at: datetime
    updated_at: datetime | None = None
    position: int
    archived: bool
    unique_cards: int = 0
    total_cards: int = 0
    total_value: float = 0
    custom_cover_image: str | None = None

class InventoryAdd(BaseModel): operation_id:UUID;printing_id:UUID;space_id:UUID;lang:str=Field(min_length=2,max_length=8);finish:str=Field(pattern="^(normal|foil|etched)$");quantity:int=Field(default=1,ge=1,le=1000)

BoxColor = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]


class DeckIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    format: str | None = Field(default=None, max_length=40)
    description: str | None = None
    note: str | None = Field(default=None, max_length=4000)
    cover_image: str | None = Field(default=None, max_length=4000000)
    box_colors: list[BoxColor] | None = Field(default=None, max_length=5)

class DeckUpdate(DeckIn):
    pass


class DeckCommander(BaseModel):
    printing_id: UUID | None


class DeckCardIn(BaseModel):
    inventory_line_id: UUID
    quantity: int = Field(default=1, ge=1, le=100)

class BulkDeckCardItem(BaseModel):
    inventory_line_id: UUID
    quantity: int = Field(ge=1, le=1000)

class BulkDeckCardIn(BaseModel):
    items: list[BulkDeckCardItem] = Field(min_length=1, max_length=2000)

class DeckCardEdit(BaseModel):
    printing_id: UUID
    lang: str = Field(pattern=r"^[a-z]{2,8}$")
    finish: str = Field(pattern=r"^(normal|foil|etched)$")
    condition: str = Field(min_length=1, max_length=24)
    misprint: bool = False
    altered: bool = False


class ProfileIn(BaseModel):
    display_name: str | None = Field(default=None, max_length=120)
    theme: str = Field(pattern="^(black-red|black-green|black-white|black-blue|red-white|red-blue|red-green|blue-green|blue-white|green-white|multicolor|artifact)$")
    card_language: str = Field(default="original", pattern="^(original|fr|en)$")
    text_size: str = Field(default="normal", pattern="^(normal|large|extra-large)$")
    default_view: str = Field(default="list", pattern="^(list|binder)$")
    binder_columns: int = Field(default=5, ge=2, le=8)
    valuation_method: str = Field(default="manual_priority", pattern="^(manual_priority|scryfall)$")


class QuantityIn(BaseModel):
    quantity: int = Field(ge=1, le=1000)

class InventoryEdit(BaseModel):
    quantity: int = Field(ge=1, le=1000000)
    space_id: UUID
    lang: str = Field(pattern=r"^[a-z]{2,8}$")
    finish: str = Field(pattern=r"^(normal|foil|etched)$")
    condition: str = Field(min_length=1, max_length=24)
    misprint: bool = False
    altered: bool = False
    manual_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)





