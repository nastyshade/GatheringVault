import base64
from io import BytesIO
from uuid import UUID
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException
from sqlalchemy.orm import Session
from PIL import Image, ImageOps, UnidentifiedImageError
from .auth import require_user
from .db import get_db
from .models import UserPreference

router = APIRouter(prefix="/profile/avatar")
MAX_BYTES = 2 * 1024 * 1024

def normalize_avatar(raw):
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "Image trop lourde : 2 Mo maximum.")
    try:
        with Image.open(BytesIO(raw), formats=["PNG", "JPEG", "WEBP"]) as im:
            if im.width > 4096 or im.height > 4096 or im.width * im.height > 16000000:
                raise HTTPException(422, "Image trop grande : 4096 pixels et 16 millions de pixels maximum.")
            if getattr(im, "is_animated", False):
                raise HTTPException(422, "Choisissez une image fixe, sans animation.")
            im.load()
            portrait = ImageOps.fit(ImageOps.exif_transpose(im).convert("RGBA"), (256, 256))
            # New image removes metadata, including EXIF location information.
            clean = Image.new("RGBA", portrait.size)
            clean.paste(portrait)
            output = BytesIO()
            clean.save(output, format="PNG")
            return "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, "Image illisible. Formats acceptés : PNG, JPEG et WebP.")

@router.post("")
def upload_avatar(file: UploadFile = File(...), user: str = Depends(require_user), db: Session = Depends(get_db)):
    value = normalize_avatar(file.file.read(MAX_BYTES + 1))
    pref = db.get(UserPreference, UUID(user))
    if not pref:
        pref = UserPreference(user_id=UUID(user))
        db.add(pref)
    pref.avatar_data = value
    db.commit()
    return {"avatar_data": value}

@router.delete("")
def remove_avatar(user: str = Depends(require_user), db: Session = Depends(get_db)):
    pref = db.get(UserPreference, UUID(user))
    if pref:
        pref.avatar_data = None
        db.commit()
    return {"ok": True}
