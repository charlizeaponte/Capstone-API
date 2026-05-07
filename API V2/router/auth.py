from datetime import datetime, timezone, timedelta
import random
from typing import Annotated
from fastapi import APIRouter, Depends, status
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.session import get_db
from models.model import RefreshToken, User, utcnow
from schema.schema import (
    AccessTokenResponse, LoginRequest, RefreshRequest,
    RegisterRequest, TokenResponse,
)
from util.auth import create_access_token, create_refresh_token, decode_token, CurrentUser
from util.errors import AuthError, ConflictError
from util.rate_limit import make_rate_limiter

_login_limit    = make_rate_limiter(max_requests=5, window_seconds=60)
_register_limit = make_rate_limiter(max_requests=3, window_seconds=60)


router = APIRouter(prefix="/auth", tags=["Auth"])
pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")

DBDep = Annotated[AsyncSession, Depends(get_db)]



async def seed_admins(db: AsyncSession) -> None:
    seeds = [
        {"email": settings.admin1_email, "password": settings.admin1_password},
        {"email": settings.admin2_email, "password": settings.admin2_password},
    ]
    for seed in seeds:
        if not seed["password"]:
            continue
        existing = await db.execute(select(User).where(User.email == seed["email"]))
        if not existing.scalar_one_or_none():
            db.add(User(
                email=seed["email"],
                password_hash=pwd_ctx.hash(seed["password"]),
                role="admin",
            ))
    await db.commit()


# ── Register ───────────────────────────────────────────────────────
@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,   # Fix 1: 201 not 200
    summary="Create a new user account",
    dependencies=[_register_limit],
)
async def register(payload: RegisterRequest, db: DBDep):
    """
    Register a new user account. Role is always **user** on self-registration.
    Returns both an access token (15 min) and a refresh token (7 days).
    """
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise ConflictError("An account with this email already exists")

    user = User(
        email=payload.email,
        password_hash=pwd_ctx.hash(payload.password),
        role="user",
    )
    db.add(user)
    await db.flush()

    access_token  = create_access_token(user.id, user.email, user.role)
    refresh_token = create_refresh_token(user.id)

    db.add(RefreshToken(
        user_id=user.id,
        token_hash=pwd_ctx.hash(refresh_token),
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=settings.jwt_refresh_expiry_seconds),
    ))

    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


# Login
@router.post("/login", response_model=TokenResponse, summary="Sign in", dependencies=[_login_limit])
async def login(payload: LoginRequest, db: DBDep):
    """
    Authenticate with email + password.
    Returns an **access token** (15 min) and a **refresh token** (7 days).
    Accounts are temporarily locked after 5 consecutive failed attempts (5–15 min).
    """
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()

    if user and user.locked_until:
        locked_until = user.locked_until.replace(tzinfo=timezone.utc) if user.locked_until.tzinfo is None else user.locked_until
        now = datetime.now(timezone.utc)
        if locked_until > now:
            remaining = max(1, int((locked_until - now).total_seconds() / 60))
            raise AuthError(f"Account locked due to too many failed attempts. Try again in {remaining} minute(s).")

    if not user or not pwd_ctx.verify(payload.password, user.password_hash):
        if user:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= 5:
                lock_minutes = random.randint(5, 15)
                user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=lock_minutes)
                user.failed_login_attempts = 0
            await db.commit()   # persist before the exception triggers a rollback
        raise AuthError("Invalid email or password")

    if not user.is_active:
        raise AuthError("Account is deactivated")

    user.failed_login_attempts = 0
    user.locked_until = None
    user.logged_in_at = utcnow()

    access_token  = create_access_token(user.id, user.email, user.role)
    refresh_token = create_refresh_token(user.id)

    db.add(RefreshToken(
        user_id=user.id,
        token_hash=pwd_ctx.hash(refresh_token),
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=settings.jwt_refresh_expiry_seconds),
    ))

    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


# ── Refresh ────────────────────────────────────────────────────────
@router.post("/refresh", response_model=AccessTokenResponse, summary="Refresh access token")
async def refresh(payload: RefreshRequest, db: DBDep):
    """
    Exchange a valid **refresh token** for a new access token.
    Refresh tokens are valid for **7 days**.
    """
    try:
        token_data = decode_token(payload.refresh_token)
    except AuthError:
        raise AuthError("Invalid or expired refresh token")

    if token_data.get("type") != "refresh":
        raise AuthError("Invalid token type")

    # Find a matching non-revoked token in the DB
    result = await db.execute(
        select(RefreshToken).where(
            RefreshToken.user_id == int(token_data["sub"]),
            RefreshToken.revoked == False,
        )
    )
    stored_tokens = result.scalars().all()
    matched = next(
        (t for t in stored_tokens if pwd_ctx.verify(payload.refresh_token, t.token_hash)),
        None,
    )
    if not matched:
        raise AuthError("Refresh token has been revoked or does not exist")

    user = await db.get(User, int(token_data["sub"]))
    if not user or not user.is_active:
        raise AuthError("Account not found or deactivated")

    new_access_token = create_access_token(user.id, user.email, user.role)
    return AccessTokenResponse(access_token=new_access_token)


# ── Logout ─────────────────────────────────────────────────────────
@router.post("/logout", status_code=status.HTTP_200_OK, summary="Revoke tokens")
async def logout(payload: RefreshRequest, db: DBDep, current_user: CurrentUser):
    """
    Revokes the refresh token so it can no longer be used to get new access tokens.
    Requires a valid Bearer token in the Authorization header.
    """
    try:
        token_data = decode_token(payload.refresh_token)
    except AuthError:
        return {"message": "Logged out"}

    result = await db.execute(
        select(RefreshToken).where(
            RefreshToken.user_id == int(token_data["sub"]),
            RefreshToken.revoked == False,
        )
    )
    stored_tokens = result.scalars().all()
    for t in stored_tokens:
        if pwd_ctx.verify(payload.refresh_token, t.token_hash):
            t.revoked = True
            break

    return {"message": "Logged out successfully"}