from datetime import datetime,timedelta,timezone
from os import getenv
from argon2 import PasswordHasher
from jose import jwt,JWTError
from fastapi import Cookie,HTTPException,Depends,Request
from sqlalchemy import select
from sqlalchemy.orm import Session
from uuid import UUID
from .db import get_db
from .models import User
from .quotas import QUOTA_FIELDS
from . import ownership
ph=PasswordHasher();SECRET=getenv("APP_SECRET","change-me");ALGO="HS256"
def hash_password(value:str)->str:return ph.hash(value)
def verify_password(hash_:str,value:str)->bool:
    try:return ph.verify(hash_,value)
    except:return False
def token(user_id:str,version:int=0)->str:return jwt.encode({"sub":user_id,"version":version,"exp":datetime.now(timezone.utc)+timedelta(hours=24)},SECRET,algorithm=ALGO)
def require_user(request:Request,gv_session:str|None=Cookie(default=None),db:Session=Depends(get_db))->str:
    if not gv_session:raise HTTPException(401,"Authentification requise")
    try:
        claims=jwt.decode(gv_session,SECRET,algorithms=[ALGO])
        user_id = UUID(claims["sub"])
        # Mutations share the account lock with suspension, quotas and deletion.
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            user = db.scalar(select(User).where(User.id == user_id).with_for_update())
        else:
            user = db.get(User, user_id)
        if not user or user.disabled or claims.get("version",0)!=(user.session_version or 0):
            raise HTTPException(401,"Session expirée, reconnectez-vous")
        db.info["tenant_required"] = True
        db.info["user_id"] = user.id
        db.info["quota_limits"] = {field: getattr(user, field) for field in QUOTA_FIELDS}
        return str(user.id)
    except (JWTError,ValueError,KeyError):raise HTTPException(401,"Session invalide")

def require_admin(user_id: str = Depends(require_user), db: Session = Depends(get_db)) -> str:
    user = db.get(User, UUID(user_id))
    if not user or not user.is_admin:
        raise HTTPException(403, "Réservé au compte administrateur")
    return user_id

