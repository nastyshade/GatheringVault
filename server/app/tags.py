from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import Column, ForeignKey, String, Table, UniqueConstraint, delete, func, select
from sqlalchemy.dialects.postgresql import UUID as UUIDType
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column

from .auth import require_user
from .db import Base, get_db
from .models import Deck, StorageSpace


class Tag(Base):
    __tablename__ = 'tags'
    id: Mapped[UUID] = mapped_column(UUIDType(as_uuid=True), primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    name: Mapped[str] = mapped_column(String(60))
    color: Mapped[str | None] = mapped_column(String(7))
    name_key: Mapped[str] = mapped_column(String(180))
    __table_args__ = (UniqueConstraint('owner_id', 'name_key', name='uq_tag_owner_name'),)


def tag_links(name: str, resource: str):
    return Table(
        name, Base.metadata,
        Column('tag_id', UUIDType(as_uuid=True), ForeignKey('tags.id', ondelete='CASCADE'), primary_key=True),
        Column('resource_id', UUIDType(as_uuid=True), ForeignKey(f'{resource}.id', ondelete='CASCADE'), primary_key=True, index=True),
    )


COLLECTION_TAGS = tag_links('collection_tags', 'storage_spaces')
DECK_TAGS = tag_links('deck_tags', 'decks')
RESOURCES = {'collections': (StorageSpace, COLLECTION_TAGS), 'decks': (Deck, DECK_TAGS)}
router = APIRouter()


class TagInput(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    color: str | None = Field(default=None, pattern=r'^#[0-9a-fA-F]{6}$')

    @field_validator('name', mode='before')
    @classmethod
    def trim_name(cls, value):
        return value.strip() if isinstance(value, str) else value


class TagAssignment(BaseModel):
    tag_ids: set[UUID]


def owned_tag(db, owner_id, tag_id):
    tag = db.scalar(select(Tag).where(Tag.id == tag_id, Tag.owner_id == owner_id).with_for_update())
    if tag is None:
        raise HTTPException(404, 'Tag introuvable.')
    return tag


def save_tag(db, tag, body):
    tag.name, tag.name_key = body.name, body.name.casefold()
    if 'color' in body.model_fields_set:
        tag.color = body.color
    db.add(tag)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Un tag porte déjà ce nom.')
    return {'id': tag.id, 'name': tag.name, 'color': tag.color}


@router.get('/tags')
def list_tags(user_id: str = Depends(require_user), db: Session = Depends(get_db)):
    owner = UUID(user_id)
    result = {tag.id: {'id': tag.id, 'name': tag.name, 'color': tag.color, 'collections': [], 'decks': []}
              for tag in db.scalars(select(Tag).where(Tag.owner_id == owner).order_by(Tag.name_key))}
    for kind, (model, links) in RESOURCES.items():
        rows = db.execute(select(links.c.tag_id, model.id, model.name).select_from(links)
                          .join(model, model.id == links.c.resource_id)
                          .join(Tag, Tag.id == links.c.tag_id)
                          .where(Tag.owner_id == owner, model.owner_id == owner)
                          .order_by(func.lower(model.name)))
        for tag_id, resource_id, name in rows:
            if tag_id in result:
                result[tag_id][kind].append({'id': resource_id, 'name': name})
    return list(result.values())


@router.post('/tags', status_code=201)
def create_tag(body: TagInput, user_id: str = Depends(require_user), db: Session = Depends(get_db)):
    return save_tag(db, Tag(owner_id=UUID(user_id)), body)


@router.put('/tags/{tag_id}')
def rename_tag(tag_id: UUID, body: TagInput, user_id: str = Depends(require_user), db: Session = Depends(get_db)):
    return save_tag(db, owned_tag(db, UUID(user_id), tag_id), body)


@router.delete('/tags/{tag_id}')
def remove_tag(tag_id: UUID, user_id: str = Depends(require_user), db: Session = Depends(get_db)):
    tag = owned_tag(db, UUID(user_id), tag_id)
    for _, links in RESOURCES.values():
        db.execute(delete(links).where(links.c.tag_id == tag.id))
    db.delete(tag)
    db.commit()
    return {'ok': True}


@router.put('/tags/assign/{kind}/{resource_id}')
def assign_tags(kind: Literal['collections', 'decks'], resource_id: UUID, body: TagAssignment,
                user_id: str = Depends(require_user), db: Session = Depends(get_db)):
    owner = UUID(user_id)
    model, links = RESOURCES[kind]
    if db.scalar(select(model.id).where(model.id == resource_id, model.owner_id == owner).with_for_update()) is None:
        raise HTTPException(404, 'Élément introuvable.')
    ids = set(db.scalars(select(Tag.id).where(Tag.owner_id == owner, Tag.id.in_(body.tag_ids)).order_by(Tag.id).with_for_update()))
    if ids != body.tag_ids:
        raise HTTPException(404, 'Un des tags est introuvable.')
    db.execute(delete(links).where(links.c.resource_id == resource_id))
    if ids:
        db.execute(links.insert(), [{'tag_id': tag_id, 'resource_id': resource_id} for tag_id in ids])
    db.commit()
    return {'ok': True}
