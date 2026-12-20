"""Password hashing, JWT handling, PII encryption and auth dependencies (SPEC §2.2)."""

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from cryptography.fernet import Fernet
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User

PBKDF2_ITERATIONS = 200_000
_SALT_BYTES = 16

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_PREFIX}/auth/login")


def hash_password(password: str) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256 and a random salt."""
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ITERATIONS)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    """Constant-time verification of a password against its stored hash."""
    try:
        salt_hex, digest_hex = password_hash.split("$", 1)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt_hex), PBKDF2_ITERATIONS
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def _fernet() -> Fernet:
    pii_key = settings.PII_ENCRYPTION_KEY.strip()
    if pii_key:
        return Fernet(pii_key.encode("ascii"))
    key = base64.urlsafe_b64encode(
        hashlib.sha256(settings.APP_SECRET_KEY.encode()).digest()
    )
    return Fernet(key)


def encrypt_pii(plaintext: str) -> str:
    """Encrypt PII for the candidate vault."""
    return _fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_pii(ciphertext: str) -> str:
    """Decrypt a value previously produced by :func:`encrypt_pii`."""
    return _fernet().decrypt(ciphertext.encode("ascii")).decode("utf-8")


def create_access_token(subject: str | int, token_version: int = 1) -> str:
    """Create a signed HS256 JWT valid for 24 hours."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(subject),
        "tv": int(token_version),
        "iat": now,
        "exp": now + timedelta(hours=settings.JWT_EXPIRE_HOURS),
    }
    return jwt.encode(payload, settings.APP_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token_claims(token: str) -> tuple[int, int]:
    """Decode a JWT and return (user_id, token_version)."""
    payload = jwt.decode(
        token, settings.APP_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM]
    )
    subject = payload.get("sub")
    if subject is None:
        raise jwt.InvalidTokenError("Token has no subject")
    try:
        user_id = int(subject)
        token_version = int(payload.get("tv", 1))
    except (TypeError, ValueError) as exc:
        raise jwt.InvalidTokenError("Token subject or version is invalid") from exc
    return user_id, token_version


def decode_access_token(token: str) -> int:
    """Decode a JWT and return the user id it identifies."""
    user_id, _ = decode_access_token_claims(token)
    return user_id


_credentials_exception = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """FastAPI dependency resolving the authenticated user from the bearer token."""
    try:
        user_id, token_version = decode_access_token_claims(token)
    except jwt.PyJWTError as exc:
        raise _credentials_exception from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active or token_version != (user.token_version or 1):
        raise _credentials_exception
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: str):
    """Dependency factory requiring the current user to hold one of the roles."""

    allowed = set(roles)

    def dependency(current_user: CurrentUser) -> User:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this action",
            )
        return current_user

    return dependency
