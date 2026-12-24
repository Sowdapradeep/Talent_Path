"""FastAPI dependencies: DB session per request, current user, runtime, LLM and runner."""
from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from app.agents.runtime import AgentRuntime
from app.ai.llm import LLMProvider
from app.api.security import Unauthorized, decode_token, password_stamp
from app.core.code_runner import CodeRunner
from app.db.models import User


def get_db(request: Request) -> Iterator[Session]:
    """Yield a database session for one request: committed when the request succeeds, rolled back on an error, always
    closed.
    """
    db = request.app.state.session_factory()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_runtime(request: Request) -> AgentRuntime:
    """Return the app's agent runtime."""
    return request.app.state.runtime


def get_llm(request: Request) -> LLMProvider:
    """Return the app's AI provider (the model chain or the built-in curated tutor)."""
    return request.app.state.runtime.llm


def get_runner(request: Request) -> CodeRunner:
    """Return a code runner (Judge0 on the server)."""
    return request.app.state.runner_factory()


def user_from_token(db: Session, token: str) -> User:
    """Return the signed-in user for a sign-in token. Raises Unauthorized if the token is invalid or expired, the user
    no longer exists, the sign-in session ended, the password changed since sign-in, or access was removed.
    """
    claims = decode_token(token)
    try:
        user_id = int(claims["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise Unauthorized("Invalid or expired token") from exc
    user = db.get(User, user_id)
    if user is None:
        raise Unauthorized("User no longer exists")
    if "sid" in claims:
        from sqlalchemy import select
        from app.db.models import ProfileEvent, utcnow
        if not db.scalar(select(ProfileEvent.id).where(ProfileEvent.session_id == claims["sid"],
                                                       ProfileEvent.user_id == user.id, ProfileEvent.expires > utcnow())):
            raise Unauthorized("Session ended")
    if "pwd" in claims and claims["pwd"] != password_stamp(user.password_hash):
        raise Unauthorized("Your password was changed. Please sign in again.")
    from app.core.accounts import is_disabled
    if is_disabled(db, user.id):
        raise Unauthorized("This account's access has been removed")
    from app.core import activity
    activity.touch(db, user)
    return user


def current_user(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> User:
    """FastAPI dependency: the user signed in with the request's 'Authorization: Bearer' token."""
    if not authorization.lower().startswith("bearer "):
        raise Unauthorized("Missing bearer token")
    return user_from_token(db, authorization.split(" ", 1)[1])


def optional_user(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> User | None:
    """The signed-in user, or None for an anonymous request (a bad token still counts as anonymous)."""
    if not authorization.lower().startswith("bearer "):
        return None
    try:
        return user_from_token(db, authorization.split(" ", 1)[1])
    except Exception:
        return None
