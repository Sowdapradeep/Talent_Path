"""Sign-in and visit tracking, and profile pictures.

Last login is set whenever a session is issued (sign-in, sign-up, invite accepted, password reset). Last visit is
set on authenticated requests, at most once every few minutes so ordinary use does not write on every request."""
from __future__ import annotations

import base64
import struct
from datetime import timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import Invalid
from app.db.models import User, UserActivity, UserAvatar, utcnow

SEEN_EVERY = timedelta(minutes=5)
AVATAR_MAX_BYTES = 512 * 1024
AVATAR_MAX_SIDE = 4096
AVATAR_TYPES = {"image/png", "image/jpeg", "image/webp"}


def _row(db: Session, user_id: int) -> UserActivity:
    row = db.get(UserActivity, user_id)
    if row is not None:
        return row
    try:
        with db.begin_nested():  # two first requests at once: the second one finds the row
            row = UserActivity(user_id=user_id)
            db.add(row)
            db.flush()
    except IntegrityError:
        row = db.get(UserActivity, user_id)
    return row


def record_login(db: Session, user: User) -> None:
    """Record a sign-in: sets the last sign-in and last visit to now."""
    now = utcnow()
    row = _row(db, user.id)
    row.last_login_at = now
    row.last_seen_at = now
    db.flush()


def touch(db: Session, user: User) -> None:
    """Note a visit, unless one was noted in the last few minutes."""
    row = db.get(UserActivity, user.id)
    now = utcnow()
    if row is not None and row.last_seen_at and now - row.last_seen_at < SEEN_EVERY:
        return
    row = row or _row(db, user.id)
    row.last_seen_at = now
    db.flush()


def times(db: Session, user_id: int) -> tuple:
    """Return (last sign-in, last visit) for a user, or (None, None) if never recorded."""
    row = db.get(UserActivity, user_id)
    return (row.last_login_at, row.last_seen_at) if row else (None, None)


# ---------- profile pictures ----------

def _size(content_type: str, raw: bytes) -> tuple[int, int] | None:
    """Width and height read from the image header (PNG, JPEG, WebP), or None when it cannot be read."""
    try:
        if content_type == "image/png" and raw[12:16] == b"IHDR":
            return struct.unpack(">II", raw[16:24])
        if content_type == "image/webp" and raw[8:12] == b"WEBP":
            chunk = raw[12:16]
            if chunk == b"VP8X":
                return (int.from_bytes(raw[24:27], "little") + 1, int.from_bytes(raw[27:30], "little") + 1)
            if chunk == b"VP8 ":
                w, h = struct.unpack("<HH", raw[26:30])
                return (w & 0x3FFF, h & 0x3FFF)
            if chunk == b"VP8L":
                b = int.from_bytes(raw[21:25], "little")
                return ((b & 0x3FFF) + 1, ((b >> 14) & 0x3FFF) + 1)
            return None
        if content_type == "image/jpeg":
            i = 2
            while i + 9 < len(raw):
                if raw[i] != 0xFF:
                    return None
                marker = raw[i + 1]
                length = struct.unpack(">H", raw[i + 2:i + 4])[0]
                if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    h, w = struct.unpack(">HH", raw[i + 5:i + 9])
                    return (w, h)
                i += 2 + length
    except (struct.error, IndexError):
        return None
    return None


def decode_avatar(data_url: str) -> tuple[str, bytes]:
    """'data:image/png;base64,...' -> (content type, bytes), checked to really be that kind of image."""
    head, _, payload = (data_url or "").partition(",")
    content_type = head.removeprefix("data:").removesuffix(";base64")
    if not head.startswith("data:") or not head.endswith(";base64") or content_type not in AVATAR_TYPES:
        raise Invalid("Choose a PNG, JPEG or WebP image", code="avatar_type")
    if len(payload) > AVATAR_MAX_BYTES * 4 // 3 + 4:
        raise Invalid("The picture is too large (at most 512 KB)", code="avatar_too_large")
    try:
        raw = base64.b64decode(payload, validate=True)
    except ValueError as exc:
        raise Invalid("The picture could not be read", code="avatar_unreadable") from exc
    magic = {"image/png": raw[:8] == b"\x89PNG\r\n\x1a\n", "image/jpeg": raw[:3] == b"\xff\xd8\xff",
             "image/webp": raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"}
    if not raw or not magic[content_type]:
        raise Invalid("The picture could not be read", code="avatar_unreadable")
    if len(raw) > AVATAR_MAX_BYTES:
        raise Invalid("The picture is too large (at most 512 KB)", code="avatar_too_large")
    size = _size(content_type, raw)
    if size is None or not (1 <= size[0] <= AVATAR_MAX_SIDE and 1 <= size[1] <= AVATAR_MAX_SIDE):
        raise Invalid("The picture could not be read", code="avatar_unreadable")
    return content_type, raw


def set_avatar(db: Session, user: User, data_url: str) -> str:
    """Store the user's profile picture from a checked data URL and return the URL to show it."""
    content_type, raw = decode_avatar(data_url)
    row = db.get(UserAvatar, user.id)
    if row is None:
        row = UserAvatar(user_id=user.id, content_type=content_type, data=raw)
        db.add(row)
    else:
        row.content_type, row.data, row.updated_at = content_type, raw, utcnow()
    db.flush()
    return avatar_url(db, user.id)


def remove_avatar(db: Session, user: User) -> None:
    """Delete the user's profile picture, if any."""
    row = db.get(UserAvatar, user.id)
    if row is not None:
        db.delete(row)
        db.flush()


def avatar_url(db: Session, user_id: int) -> str | None:
    """The picture as a data URL (small enough to send with the profile), or None."""
    row = db.get(UserAvatar, user_id)
    if row is None:
        return None
    return f"data:{row.content_type};base64,{base64.b64encode(row.data).decode('ascii')}"
