"""AI-created technology stacks and career roles: learners ask, administrators review."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_db
from app.core import access, catalog_ai
from app.db.models import User

router = APIRouter(prefix="/api/catalog", tags=["catalog"])


class WishIn(BaseModel):
    kind: str = Field(pattern="^(technology|role)$")
    wish: str = Field(min_length=2, max_length=120)


class ReviewIn(BaseModel):
    approve: bool
    note: str = Field(default="", max_length=300)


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
