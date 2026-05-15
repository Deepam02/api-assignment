import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.database import get_db
from app.models import Note, NoteShare, NoteVersion, User
from app.schemas import (
    MessageResponse,
    NoteCreate,
    NoteOut,
    NoteUpdate,
    NoteVersionOut,
    ShareNoteRequest,
)

router = APIRouter(tags=["notes"])
search_router = APIRouter(tags=["search"])


def _escape_ilike(s: str) -> str:
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def _get_note(db: AsyncSession, note_id: uuid.UUID) -> Note | None:
    r = await db.execute(select(Note).where(Note.id == note_id))
    return r.scalar_one_or_none()


async def _is_shared_with(db: AsyncSession, note_id: uuid.UUID, user_id: uuid.UUID) -> bool:
    r = await db.execute(
        select(NoteShare.id).where(
            NoteShare.note_id == note_id,
            NoteShare.shared_with_user_id == user_id,
        ).limit(1)
    )
    return r.scalar_one_or_none() is not None


async def _max_version_num(db: AsyncSession, note_id: uuid.UUID) -> int:
    r = await db.execute(
        select(func.coalesce(func.max(NoteVersion.version_num), 0)).where(
            NoteVersion.note_id == note_id
        )
    )
    return int(r.scalar_one())


async def _save_current_as_version(db: AsyncSession, note: Note) -> None:
    nxt = await _max_version_num(db, note.id) + 1
    snap = NoteVersion(
        note_id=note.id,
        title=note.title,
        content=note.content,
        version_num=nxt,
    )
    db.add(snap)


@router.get("", response_model=list[NoteOut])
async def list_notes(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=500),
) -> list[Note]:
    r = await db.execute(
        select(Note)
        .where(Note.owner_id == current_user.id)
        .order_by(Note.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(r.scalars().all())


@router.get("/{note_id}", response_model=NoteOut)
async def get_note(
    note_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Note:
    note = await _get_note(db, note_id)
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    if note.owner_id != current_user.id and not await _is_shared_with(db, note.id, current_user.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
    return note


@router.post("", status_code=status.HTTP_201_CREATED, response_model=NoteOut)
async def create_note(
    body: NoteCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Note:
    note = Note(
        owner_id=current_user.id,
        title=body.title,
        content=body.content,
    )
    db.add(note)
    await db.commit()
    await db.refresh(note)
    return note


@router.put("/{note_id}", response_model=NoteOut)
async def update_note(
    note_id: uuid.UUID,
    body: NoteUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Note:
    note = await _get_note(db, note_id)
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    if note.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
    await _save_current_as_version(db, note)
    note.title = body.title
    note.content = body.content
    await db.commit()
    await db.refresh(note)
    return note


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_note(
    note_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    note = await _get_note(db, note_id)
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    if note.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
    await db.execute(delete(Note).where(Note.id == note.id))
    await db.commit()


@router.post("/{note_id}/share", response_model=MessageResponse)
async def share_note(
    note_id: uuid.UUID,
    body: ShareNoteRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    note = await _get_note(db, note_id)
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    if note.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    target_email = str(body.share_with_email).lower()
    if target_email == str(current_user.email).lower():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot share a note with yourself",
        )

    tr = await db.execute(select(User).where(func.lower(User.email) == target_email))
    target = tr.scalar_one_or_none()
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User with that email is not registered",
        )

    er = await db.execute(
        select(NoteShare.id).where(
            NoteShare.note_id == note.id,
            NoteShare.shared_with_user_id == target.id,
        )
    )
    if er.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Note already shared with this user",
        )

    db.add(NoteShare(note_id=note.id, shared_with_user_id=target.id))
    await db.commit()
    return MessageResponse(message="Note shared successfully")


@router.get("/{note_id}/history", response_model=list[NoteVersionOut])
async def note_history(
    note_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[NoteVersion]:
    note = await _get_note(db, note_id)
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    if note.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    r = await db.execute(
        select(NoteVersion)
        .where(NoteVersion.note_id == note_id)
        .order_by(NoteVersion.version_num.desc())
    )
    return list(r.scalars().all())


@router.post("/{note_id}/restore/{version_num}", response_model=NoteOut)
async def restore_note_version(
    note_id: uuid.UUID,
    version_num: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Note:
    note = await _get_note(db, note_id)
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    if note.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    vr = await db.execute(
        select(NoteVersion).where(
            NoteVersion.note_id == note_id,
            NoteVersion.version_num == version_num,
        )
    )
    version_row = vr.scalar_one_or_none()
    if version_row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Version not found")

    await _save_current_as_version(db, note)
    note.title = version_row.title or ""
    note.content = version_row.content or ""
    await db.commit()
    await db.refresh(note)
    return note


@search_router.get("/search", response_model=list[NoteOut])
async def search_notes(
    q: str = Query(..., min_length=1),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[Note]:
    pat = f"%{_escape_ilike(q)}%"
    r = await db.execute(
        select(Note)
        .where(
            Note.owner_id == current_user.id,
            or_(
                Note.title.ilike(pat, escape="\\"),
                Note.content.ilike(pat, escape="\\"),
            ),
        )
        .order_by(Note.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(r.scalars().all())
