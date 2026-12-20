"""Authentication endpoints and default user seeding."""

import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, UserRole
from app.schemas import TokenResponse, UserCreate, UserOut, UserUpdate
from app.security import (
    CurrentUser,
    create_access_token,
    hash_password,
    require_roles,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])

_LOGIN_ATTEMPTS: dict[tuple[str, str], list[float]] = {}
_LOGIN_WINDOW_SECONDS = 300
_LOGIN_MAX_FAILURES = 10


def reset_login_rate_limits() -> None:
    """Clear in-memory login failure counters (used by tests)."""
    _LOGIN_ATTEMPTS.clear()


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _prune_failures(key: tuple[str, str], now: float) -> list[float]:
    attempts = [ts for ts in _LOGIN_ATTEMPTS.get(key, []) if now - ts < _LOGIN_WINDOW_SECONDS]
    if attempts:
        _LOGIN_ATTEMPTS[key] = attempts
    else:
        _LOGIN_ATTEMPTS.pop(key, None)
    return attempts


def _enforce_login_rate_limit(key: tuple[str, str]) -> None:
    now = time.monotonic()
    attempts = _prune_failures(key, now)
    if len(attempts) >= _LOGIN_MAX_FAILURES:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Terlalu banyak percobaan login. Coba lagi dalam 5 menit.",
        )


def _record_login_failure(key: tuple[str, str]) -> None:
    now = time.monotonic()
    attempts = _prune_failures(key, now)
    attempts.append(now)
    _LOGIN_ATTEMPTS[key] = attempts


def _clear_login_failures(key: tuple[str, str]) -> None:
    _LOGIN_ATTEMPTS.pop(key, None)

DEFAULT_USERS = (
    {
        "email": "hr@kantor.local",
        "password": "hradmin123",
        "name": "HR Admin",
        "role": UserRole.HR_ADMIN,
    },
    {
        "email": "hm@kantor.local",
        "password": "hm123456",
        "name": "Hiring Manager",
        "role": UserRole.HIRING_MANAGER,
    },
)


def seed_default_users(db: Session) -> None:
    """Create the default HR and HM accounts when the users table is empty."""
    if db.scalar(select(User.id).limit(1)) is not None:
        return
    for entry in DEFAULT_USERS:
        db.add(
            User(
                email=entry["email"],
                password_hash=hash_password(entry["password"]),
                name=entry["name"],
                role=entry["role"],
            )
        )
    db.commit()


@router.post("/login", response_model=TokenResponse)
def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> TokenResponse:
    """Exchange email (as username) and password for a bearer token."""
    email = form_data.username.lower().strip()
    key = (_client_ip(request), email)
    _enforce_login_rate_limit(key)

    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active or not verify_password(form_data.password, user.password_hash):
        _record_login_failure(key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    _clear_login_failures(key)
    return TokenResponse(access_token=create_access_token(user.id, token_version=user.token_version or 1))


@router.get("/me", response_model=UserOut)
def read_current_user(current_user: CurrentUser) -> User:
    """Return the authenticated user."""
    return current_user


@router.get("/users", response_model=list[UserOut])
def list_users(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> list[User]:
    """List all users (HR admin only)."""
    return list(db.scalars(select(User).order_by(User.id)))


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> User:
    """Create a new user (HR admin only)."""
    if db.scalar(select(User).where(User.email == payload.email.lower())):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )
    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        name=payload.name,
        role=payload.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles(UserRole.HR_ADMIN))],
) -> User:
    """Update password, role or active state of a user (HR admin only)."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    should_revoke = (
        payload.password is not None
        or (payload.role is not None and payload.role != user.role)
        or (payload.is_active is False)
    )
    if payload.password is not None:
        user.password_hash = hash_password(payload.password)
    if payload.name is not None:
        user.name = payload.name
    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if should_revoke:
        user.token_version = (user.token_version or 1) + 1
    db.commit()
    db.refresh(user)
    return user
