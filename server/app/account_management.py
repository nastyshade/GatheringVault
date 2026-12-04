from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth import require_admin
from .db import get_db
from .models import AccountAction, Deck, DeckAllocation, DeckCard, InventoryLine, Invitation, StorageSpace, User, UserPreference
from .quotas import QUOTA_FIELDS
from . import job_state

router = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])


def account(user):
    return {
        "id": str(user.id), "username": user.username, "is_admin": user.is_admin,
        "disabled": user.disabled,
        "last_login_at": user.last_login_at.isoformat() + "Z" if user.last_login_at else None,
        "quotas": {field: getattr(user, field) for field in QUOTA_FIELDS},
    }


@router.get("/accounts")
def accounts(offset: int = Query(0, ge=0), db: Session = Depends(get_db)):
    users = db.scalars(select(User).order_by(User.is_admin.desc(), User.username, User.id)
                       .offset(offset).limit(51)).all()
    return {"items": [account(user) for user in users[:50]], "has_more": len(users) > 50}


@router.get("/account-actions")
def actions(db: Session = Depends(get_db)):
    result = db.execute(
        select(AccountAction, User.username).outerjoin(User, User.id == AccountAction.actor_id)
        .order_by(AccountAction.created_at.desc(), AccountAction.id.desc()).limit(50)
    )
    return [
        {"id": str(row.id), "actor": actor, "target": row.target_name,
         "action": row.action, "date": row.created_at.isoformat() + "Z"}
        for row, actor in result
    ]


class AccountUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str | None = Field(default=None, min_length=3, max_length=40, pattern=r"^[a-zA-Z0-9_.-]+$")
    disabled: bool | None = None
    revoke_sessions: bool = False
    max_collections: int | None = Field(default=None, ge=0, le=2_147_483_647)
    max_decks: int | None = Field(default=None, ge=0, le=2_147_483_647)
    max_cards: int | None = Field(default=None, ge=0, le=9_007_199_254_740_991)


@router.patch("/accounts/{account_id}")
def edit_account(
    account_id: UUID, body: AccountUpdate, actor: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.scalar(select(User).where(User.id == account_id).with_for_update())
    if not user:
        raise HTTPException(404, "Compte introuvable")
    if user.is_admin:
        raise HTTPException(409, "Ce compte administrateur est protégé.")
    changes = []
    revoke = body.revoke_sessions
    if body.disabled is not None and body.disabled != user.disabled:
        user.disabled = body.disabled
        changes.append("disabled" if body.disabled else "enabled")
        revoke = True
    if body.username is not None and body.username.lower() != user.username:
        duplicate = db.scalar(select(User.id).where(User.id != user.id, func.lower(User.username) == body.username.lower()))
        if duplicate:
            raise HTTPException(409, "Cet identifiant est déjà utilisé.")
        user.username = body.username.lower()
        changes.append("renamed")
    if revoke:
        user.session_version += 1
        changes.append("sessions_revoked")
    limits = [field for field in QUOTA_FIELDS if field in body.model_fields_set and getattr(user, field) != getattr(body, field)]
    for field in limits:
        setattr(user, field, getattr(body, field))
    if limits:
        changes.append("quotas_updated")
    for action in changes:
        db.add(AccountAction(actor_id=UUID(actor), target_id=user.id, target_name=user.username, action=action))
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(409, "Cet identifiant est déjà utilisé.") from error
    return account(user)


class AccountDeletion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation: str = Field(min_length=1, max_length=80)


def backup_after_suspension(db, user):
    suspended_at = db.scalar(select(func.max(AccountAction.created_at)).where(
        AccountAction.target_id == user.id, AccountAction.action == "disabled",
    ))
    state = job_state.status("backup")
    try:
        started_at = datetime.fromisoformat(state["started_at"])
        succeeded_at = datetime.fromisoformat(state["last_success"])
    except (KeyError, TypeError, ValueError):
        return False
    size = state.get("size_bytes")
    return (
        suspended_at is not None and started_at.tzinfo is not None and succeeded_at.tzinfo is not None
        and state.get("status") == "success" and state.get("unavailable") is False
        and isinstance(size, int) and size > 0
        and suspended_at.replace(tzinfo=timezone.utc) <= started_at <= succeeded_at <= job_state.now()
    )


@router.delete("/accounts/{account_id}")
def delete_account(
    account_id: UUID, body: AccountDeletion, actor: str = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target = db.scalar(select(User).where(User.id == account_id).with_for_update())
    if target is None:
        raise HTTPException(404, "Compte introuvable.")
    if target.is_admin:
        raise HTTPException(409, "Ce compte administrateur est protégé.")
    if body.confirmation != target.username:
        raise HTTPException(422, "L’identifiant saisi doit correspondre exactement au compte.")
    if not target.disabled:
        raise HTTPException(409, "Bloquez d’abord la connexion de ce compte.")
    if not backup_after_suspension(db, target):
        raise HTTPException(409, "Attendez une sauvegarde réussie lancée après le blocage de ce compte.")

    # Restrict the destructive statements to the confirmed vault, including cascades.
    db.info["user_id"] = target.id
    spaces = select(StorageSpace.id).where(StorageSpace.owner_id == target.id)
    decks = select(Deck.id).where(Deck.owner_id == target.id)
    db.execute(delete(DeckAllocation).where(DeckAllocation.deck_card_id.in_(select(DeckCard.id).where(DeckCard.deck_id.in_(decks)))))
    db.execute(delete(DeckCard).where(DeckCard.deck_id.in_(decks)))
    db.execute(delete(InventoryLine).where(InventoryLine.space_id.in_(spaces)))
    db.execute(delete(Deck).where(Deck.owner_id == target.id))
    db.execute(delete(StorageSpace).where(StorageSpace.owner_id == target.id))
    db.execute(delete(Invitation).where(Invitation.created_by == target.id))
    db.execute(delete(UserPreference).where(UserPreference.user_id == target.id))
    db.add(AccountAction(actor_id=UUID(actor), target_id=target.id, target_name=target.username, action="deleted"))
    db.delete(target)
    db.commit()
    return {"ok": True}
