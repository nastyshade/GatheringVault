"""Validated collection cover upload, stored without source metadata."""
import base64
from io import BytesIO
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.orm import Session

from .auth import require_user
from .db import get_db
from .models import StorageSpace


router = APIRouter(prefix="/spaces", dependencies=[Depends(require_user)])
MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 24_000_000


def normalize_cover(raw: bytes) -> str:
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "Image trop lourde : 5 Mo maximum.")
    try:
        with Image.open(BytesIO(raw), formats=["PNG", "JPEG", "WEBP"]) as image:
            if image.width > 6000 or image.height > 6000 or image.width * image.height > MAX_PIXELS:
                raise HTTPException(422, "Image trop grande : 6000 pixels et 24 millions de pixels maximum.")
            if getattr(image, "is_animated", False):
                raise HTTPException(422, "Choisissez une image fixe, sans animation.")
            image.load()
            clean = ImageOps.exif_transpose(image).convert("RGB")
            clean.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
            output = BytesIO()
            clean.save(output, format="WEBP", quality=86, method=6)
            return "data:image/webp;base64," + base64.b64encode(output.getvalue()).decode("ascii")
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as error:
        raise HTTPException(422, "Image illisible. Formats acceptés : PNG, JPEG et WebP.") from error


@router.post("/{space_id}/cover")
def upload_collection_cover(space_id: UUID, file: UploadFile = File(...), db: Session = Depends(get_db)):
    space = db.get(StorageSpace, space_id)
    if not space:
        raise HTTPException(404, "Collection introuvable")
    space.cover_image = normalize_cover(file.file.read(MAX_BYTES + 1))
    db.commit()
    return {"cover_image": space.cover_image}


@router.delete("/{space_id}/cover")
def remove_collection_cover(space_id: UUID, db: Session = Depends(get_db)):
    space = db.get(StorageSpace, space_id)
    if not space:
        raise HTTPException(404, "Collection introuvable")
    space.cover_image = None
    db.commit()
    return {"ok": True}
