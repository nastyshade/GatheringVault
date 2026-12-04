"""Invitation-only registration and explicitly published, read-only collections."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, update, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .auth import require_admin, require_user, hash_password
from .db import get_db
from .models import Invitation, CollectionShare, User, StorageSpace, InventoryLine, CardPrinting
from .pricing import uses_manual_prices

router = APIRouter()
def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)
def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()
def private(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
def stamp(value):
    return value.isoformat() + "Z" if value else None

class InvitationIn(BaseModel):
    hours: int = Field(default=72, ge=1, le=168)
    max_uses: int = Field(default=1, ge=1, le=2_147_483_647)

@router.get("/admin/invitations")
def invitations(response: Response, admin: str = Depends(require_admin), db: Session = Depends(get_db)):
    private(response)
    rows = db.scalars(select(Invitation).order_by(Invitation.created_at.desc()).limit(100)).all()
    timestamp = now()
    return [{"id": str(i.id), "created_at": stamp(i.created_at), "expires_at": stamp(i.expires_at),
             "max_uses": i.max_uses, "use_count": i.use_count,
             "status": "revoked" if i.revoked_at else "used" if i.use_count >= i.max_uses
             else "expired" if i.expires_at <= timestamp else "active"} for i in rows]

@router.post("/admin/invitations", status_code=201)
def create_invitation(body: InvitationIn, response: Response, admin: str = Depends(require_admin), db: Session = Depends(get_db)):
    private(response)
    raw = secrets.token_urlsafe(32)
    timestamp = now()
    row = Invitation(token_hash=digest(raw), created_by=UUID(admin), created_at=timestamp,
                     expires_at=timestamp + timedelta(hours=body.hours), max_uses=body.max_uses)
    db.add(row)
    db.commit()
    return {"token": raw, "expires_at": stamp(row.expires_at), "max_uses": row.max_uses}

@router.delete("/admin/invitations/{invitation_id}")
def revoke_invitation(invitation_id: UUID, admin: str = Depends(require_admin), db: Session = Depends(get_db)):
    row = db.get(Invitation, invitation_id)
    if not row:
        raise HTTPException(404, "Invitation introuvable")
    row.revoked_at = now()
    db.commit()
    return {"ok": True}

class RegisterIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=40, max_length=100)
    username: str = Field(min_length=3, max_length=40, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=12, max_length=128)

@router.post("/auth/register", status_code=201)
def register(body: RegisterIn, response: Response, db: Session = Depends(get_db)):
    private(response)
    # The capacity check and increment share one write, including concurrent registrations.
    timestamp = now()
    row_id = db.scalar(update(Invitation).where(
        Invitation.token_hash == digest(body.token), Invitation.use_count < Invitation.max_uses,
        Invitation.revoked_at.is_(None), Invitation.expires_at > timestamp,
    ).values(used_at=timestamp, use_count=Invitation.use_count + 1).returning(Invitation.id))
    if not row_id:
        db.rollback()
        raise HTTPException(400, "Invitation expirée, révoquée ou sans place disponible.")
    username = body.username.lower()
    if db.scalar(select(User.id).where(func.lower(User.username) == username)):
        db.rollback()
        raise HTTPException(409, "Cet identifiant est déjà utilisé.")
    try:
        db.add(User(username=username, password_hash=hash_password(body.password), is_admin=False))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Cet identifiant est déjà utilisé.")
    return {"ok": True}

def owned_space(db, space_id):
    row = db.get(StorageSpace, space_id)
    if not row:
        raise HTTPException(404, "Collection introuvable")
    return row

@router.get("/spaces/{space_id}/share")
def share_status(space_id: UUID, response: Response, user: str = Depends(require_user), db: Session = Depends(get_db)):
    private(response)
    owned_space(db, space_id)
    share = db.get(CollectionShare, space_id)
    return {"enabled": bool(share), "show_prices": bool(share and share.show_prices)}

class ShareIn(BaseModel):
    show_prices: bool = False

@router.post("/spaces/{space_id}/share")
def publish(space_id: UUID, body: ShareIn, response: Response, user: str = Depends(require_user), db: Session = Depends(get_db)):
    private(response)
    # Serialize changes to the same collection; renewing revokes the previous token.
    row = db.scalar(select(StorageSpace).where(StorageSpace.id == space_id).with_for_update())
    if not row:
        raise HTTPException(404, "Collection introuvable")
    raw = secrets.token_urlsafe(32)
    share = db.get(CollectionShare, space_id)
    if not share:
        share = CollectionShare(space_id=space_id)
        db.add(share)
    share.token_hash, share.show_prices, share.created_at = digest(raw), body.show_prices, now()
    db.commit()
    return {"token": raw, "enabled": True, "show_prices": share.show_prices}

@router.delete("/spaces/{space_id}/share")
def unpublish(space_id: UUID, user: str = Depends(require_user), db: Session = Depends(get_db)):
    owned_space(db, space_id)
    share = db.get(CollectionShare, space_id)
    if share:
        db.delete(share)
        db.commit()
    return {"ok": True}

class PublicIn(BaseModel):
    token: str = Field(min_length=40, max_length=100)
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=40, ge=1, le=100)
    query: str = Field(default="", max_length=120)

@router.post("/public/collection")
def public_collection(body: PublicIn, response: Response, db: Session = Depends(get_db)):
    private(response)
    share = db.scalar(select(CollectionShare).where(CollectionShare.token_hash == digest(body.token)))
    if not share:
        raise HTTPException(404, "Ce partage est indisponible ou a été désactivé.")
    # Never impersonate the owner. This request may only read this one published space.
    db.info.update(tenant_required=True, public_space_id=share.space_id)
    space = db.get(StorageSpace, share.space_id)
    if not space:
        raise HTTPException(404, "Collection introuvable")
    manual = uses_manual_prices(db, str(space.owner_id)) if share.show_prices else False
    from sqlalchemy import case
    market = case((InventoryLine.finish.in_(["foil", "etched"]), CardPrinting.price_eur_foil), else_=CardPrinting.price_eur)
    price = func.coalesce(InventoryLine.manual_price, market, 0) if manual else func.coalesce(market, 0)
    totals = db.execute(select(func.count(func.distinct(InventoryLine.printing_id)), func.coalesce(func.sum(InventoryLine.quantity), 0), func.coalesce(func.sum(price * InventoryLine.quantity), 0)).join(CardPrinting, CardPrinting.scryfall_id == InventoryLine.printing_id).where(InventoryLine.space_id == space.id)).one()
    query = select(InventoryLine, CardPrinting).join(CardPrinting, CardPrinting.scryfall_id == InventoryLine.printing_id).where(InventoryLine.space_id == space.id)
    if body.query.strip():
        from sqlalchemy import or_
        query = query.where(or_(CardPrinting.name.icontains(body.query.strip(), autoescape=True), CardPrinting.printed_name.icontains(body.query.strip(), autoescape=True)))
    rows = db.execute(query.order_by(CardPrinting.name, InventoryLine.id).offset(body.offset).limit(body.limit+1)).all()
    cards = []
    for line, card in rows[:body.limit]:
        item = {"id": str(line.id), "name": card.printed_name or card.name, "image_uri": card.image_uri,
                "set_code": card.set_code, "collector_number": card.collector_number, "quantity": line.quantity,
                "lang": line.lang, "finish": line.finish, "type_line": card.type_line}
        if share.show_prices:
            value = line.manual_price if manual else None
            if value is None:
                value = card.price_eur_foil if line.finish in {"foil", "etched"} else card.price_eur
            item["unit_price"] = str(value or 0)
        cards.append(item)
    result = {"name": space.name, "cover_image": space.cover_image, "unique_cards": totals[0], "total_cards": totals[1],
              "show_prices": share.show_prices, "cards": cards, "has_more": len(rows) > body.limit}
    if share.show_prices:
        result["total_value"] = str(round(Decimal(totals[2]), 2))
    return result
