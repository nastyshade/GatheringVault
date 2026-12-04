from io import BytesIO
from pathlib import PurePosixPath
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import require_user
from .db import get_db
from .models import ImportDraft, utc_now_naive

ImportKind = Literal["manabox", "decklist"]
router = APIRouter(prefix="/import/drafts", dependencies=[Depends(require_user)])


def find_draft(db, owner, kind, draft_id=None):
    statement = select(ImportDraft).where(ImportDraft.owner_id == owner, ImportDraft.kind == kind)
    if draft_id is not None:
        statement = statement.where(ImportDraft.id == draft_id)
    return db.scalar(statement)


def require_draft(db, owner, kind, draft_id):
    draft = find_draft(db, owner, kind, draft_id)
    if draft is None:
        raise HTTPException(404, "Ce brouillon n’est plus disponible.")
    return draft


def draft_file(draft):
    if draft.contents is None:
        raise HTTPException(409, "Cet import est déjà terminé.")
    return UploadFile(BytesIO(draft.contents), filename=draft.filename)


def require_file(file):
    if file is None:
        raise HTTPException(422, "Choisissez un fichier à importer.")
    return file


async def save_draft(db, owner, kind, file, options=None):
    filename = PurePosixPath((file.filename or "import").replace("\\", "/")).name
    stem, suffix = PurePosixPath(filename).stem, PurePosixPath(filename).suffix
    await file.seek(0)
    contents = await file.read()
    old = find_draft(db, owner, kind)
    if old is not None:
        db.delete(old)
        db.flush()
    draft = ImportDraft(owner_id=owner, kind=kind, filename=stem[:255 - len(suffix)] + suffix,
                        contents=contents, options=options)
    db.add(draft)
    db.flush()
    draft_id = str(draft.id)
    db.commit()
    return draft_id


def finish_draft(draft, result):
    if draft is not None:
        draft.contents = None
        draft.options = None
        draft.result = result
        draft.updated_at = utc_now_naive()


@router.get("/{kind}")
def current_draft(kind: ImportKind, user_id: str = Depends(require_user), db: Session = Depends(get_db)):
    draft = find_draft(db, UUID(user_id), kind)
    if draft is None:
        return None
    return {"id": str(draft.id), "filename": draft.filename, "result": draft.result,
            "updated_at": draft.updated_at.isoformat() + "Z"}


@router.get("/{kind}/{draft_id}/file")
def original_file(kind: ImportKind, draft_id: UUID, user_id: str = Depends(require_user), db: Session = Depends(get_db)):
    draft = require_draft(db, UUID(user_id), kind, draft_id)
    if draft.contents is None:
        raise HTTPException(404, "Le fichier a été retiré après l’import.")
    return Response(draft.contents, media_type="application/octet-stream", headers={
        "Content-Disposition": "attachment", "X-Content-Type-Options": "nosniff",
    })


@router.delete("/{kind}/{draft_id}")
def discard_draft(kind: ImportKind, draft_id: UUID, user_id: str = Depends(require_user), db: Session = Depends(get_db)):
    draft = require_draft(db, UUID(user_id), kind, draft_id)
    db.delete(draft)
    db.commit()
    return {"ok": True}
