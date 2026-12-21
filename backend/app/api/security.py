"""C03 Authentication: bcrypt password hashing and short-lived JWT access tokens."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import hashlib

import bcrypt
import jwt

from app.config import settings
from app.core.errors import DomainError


class Unauthorized(DomainError):
    status = 401
    code = "unauthorized"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


def password_stamp(password_hash: str) -> str:
    """A short fingerprint of the password hash: a token stops working once the password changes."""
    return hashlib.sha256(f"{settings.jwt_secret}:{password_hash}".encode()).hexdigest()[:16]


def create_token(user_id: int, role: str, college_id: int | None, password_hash: str | None = None, sid: str | None = None) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "role": role, "college_id": college_id, "iat": now,
               "exp": now + timedelta(minutes=settings.jwt_minutes)}
    if sid:
        payload["sid"] = sid
    if password_hash is not None:
        payload["pwd"] = password_stamp(password_hash)
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise Unauthorized("Invalid or expired token") from exc
