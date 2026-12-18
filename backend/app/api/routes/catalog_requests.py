"""AI-created technology stacks and career roles: learners ask, administrators review."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import AfterValidator, BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db
from app.core import access, catalog_ai
from app.core.validation import wish_text
from app.db.models import User

router = APIRouter(prefix="/api/catalog", tags=["catalog"])


class WishIn(BaseModel):
    kind: str = Field(pattern="^(technology|role)$")
    wish: Annotated[str, Field(min_length=2, max_length=120), AfterValidator(wish_text)]


class ReviewIn(BaseModel):
    approve: bool
    note: Annotated[str, Field(max_length=300), AfterValidator(lambda v: v.strip())] = ""


@router.post("/requests")
def create_request(body: WishIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    access.require(user, "learn.create_catalog")
    return catalog_ai.create(db, user, body.kind, body.wish)


@router.get("/requests")
def list_requests(status: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    access.require(user, "catalog.review")
    return catalog_ai.review_list(db, status)


@router.post("/requests/{ref_id}/review")
def review_request(ref_id: str, body: ReviewIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    access.require(user, "catalog.review")
    return catalog_ai.review(db, user, ref_id, body.approve, body.note)
