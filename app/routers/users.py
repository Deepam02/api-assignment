from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import User
from app.schemas import MessageResponse, TokenResponse, UserLogin, UserRegister
from app.utils import hash_password, verify_password
from app.auth import create_access_token

router = APIRouter(tags=["users"])


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=MessageResponse)
async def register(
    body: UserRegister,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    email_norm = str(body.email).lower()
    existing = await db.execute(select(User.id).where(func.lower(User.email) == email_norm))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )
    user = User(email=email_norm, hashed_password=hash_password(body.password))
    db.add(user)
    await db.commit()
    return MessageResponse(message="User registered successfully")


@router.post("/login", response_model=TokenResponse)
async def login(
    body: UserLogin,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenResponse | JSONResponse:
    email_norm = str(body.email).lower()
    result = await db.execute(select(User).where(func.lower(User.email) == email_norm))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(body.password, user.hashed_password):
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"message": "Invalid email or password"},
        )
    token = create_access_token(subject_user_id=user.id)
    return TokenResponse(access_token=token)
