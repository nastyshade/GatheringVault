from uuid import UUID
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import text, update
from sqlalchemy.orm import Session
import httpx
from .auth import require_admin, require_user, verify_password, hash_password
from .db import get_db
from .models import User, InventoryLine
from . import job_state

router = APIRouter(prefix="/settings", dependencies=[Depends(require_user)])

class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=12, max_length=128)

@router.post("/password")
def password(body: PasswordChange, response: Response,
             user_id: str = Depends(require_user), db: Session = Depends(get_db)):
    user = db.get(User, UUID(user_id))
    if not user or not verify_password(user.password_hash, body.current_password):
        raise HTTPException(400, "Le mot de passe actuel est incorrect.")
    if body.current_password == body.new_password:
        raise HTTPException(400, "Choisissez un mot de passe différent.")
    user.password_hash = hash_password(body.new_password)
    user.session_version = (user.session_version or 0) + 1
    db.commit()
    response.delete_cookie("gv_session")
    return {"ok": True}

class ClearPrices(BaseModel):
    confirmation: Literal["EFFACER"]

@router.post("/clear-manual-prices")
def clear_prices(body: ClearPrices, db: Session = Depends(get_db)):
    result = db.execute(update(InventoryLine).where(InventoryLine.manual_price.is_not(None)).values(manual_price=None))
    db.commit()
    return {"cleared": result.rowcount}

@router.get("/scryfall-status")
def scryfall_status():
    # Only scheduling metadata; never expose errors, paths or backup details.
    state = job_state.status("scryfall")
    return {key: state.get(key) for key in
            ("last_success", "next_run", "status", "queued", "unavailable")}

@router.get("/maintenance", dependencies=[Depends(require_admin)])
def maintenance():
    return {job: job_state.status(job) for job in ("scryfall", "backup")}

@router.post("/maintenance/{job}", status_code=202, dependencies=[Depends(require_admin)])
def trigger(job: Literal["scryfall", "backup"]):
    try:
        queued = job_state.request(job)
    except OSError:
        raise HTTPException(503, "La file de maintenance est inaccessible. Vérifiez le volume partagé.")
    if not queued:
        raise HTTPException(409, "Une exécution est déjà en cours ou en attente.")
    return {"queued": True}

@router.get("/diagnostic", dependencies=[Depends(require_admin)])
async def diagnostic(db: Session = Depends(get_db)):
    database = False
    try:
        db.execute(text("SELECT 1"))
        database = True
    except Exception:
        db.rollback()
    scanner = False
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            scanner = (await client.get("http://scanner:8100/health")).is_success
    except httpx.HTTPError:
        pass
    return {"api": True, "database": database, "scanner": scanner}
