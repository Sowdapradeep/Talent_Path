"""Testing endpoints: a tester switches role views ("View as") and reports issues with a screenshot."""
from __future__ import annotations

from app.core import sessions
from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agents.runtime import AgentRuntime
from app.api.deps import current_user, get_db, get_runtime
from app.api.routes.auth import user_out
from app.api.security import create_token
from app.config import settings
from app.core import emails, mailer, queries, testing
from app.core.errors import Forbidden
from app.core.validation import line, text
from app.db.models import User

router = APIRouter(prefix="/api/testing", tags=["testing"])


class ViewAsIn(BaseModel):
    """Request body: the role a tester wants to view the app as."""
    role: str


class ReportIn(BaseModel):
    """Request body for an issue report: title, description, page, device and the marked-up screenshot."""
    title: line(200, 3)
    description: text(5000, 3)
    page: str = Field(default="", max_length=300)
    device: str = Field(default="", max_length=300)
    screenshot: str | None = Field(default=None, max_length=5_600_000)  # 4 MB image as base64 text


@router.get("/views")
def views(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """List the views a tester can switch to (testers only)."""
    tester = testing.tester_of(db, user)
    if tester is None:
        raise Forbidden("Only testers can switch views", code="capability_denied")
    return {"tester": {"id": tester.id, "name": tester.name},
            "current": user.role if user.role != "tester" else None,
            "views": [{"role": r, "label": testing.ROLE_NAMES[r]} for r in testing.VIEW_ROLES]}


@router.post("/view-as")
def view_as(body: ViewAsIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Switch the tester to their own test account for the chosen role, in the test college."""
    try:
        u = testing.view_as(db, user, body.role)
        db.commit()
    except IntegrityError:
        # two switches at the same moment both created the test college and accounts; the other one won:
        # start again, and this time they are found
        db.rollback()
        u = testing.view_as(db, user, body.role)
        db.commit()
    return {"token": sessions.issue(db, u), "user": user_out(u, db)}


def _mail_admins(to: list[str], message: tuple[str, str]) -> None:
    subject, text = message
    for addr in to:
        mailer.send(addr, subject, text)


@router.post("/reports", status_code=201)
def report(body: ReportIn, background: BackgroundTasks, user: User = Depends(current_user),
           db: Session = Depends(get_db), rt: AgentRuntime = Depends(get_runtime)):
    """File a tester's issue report with its marked-up screenshot in the help desk as an Issue report, for an
    administrator to answer.
    """
    q = testing.report(db, user, body.title, body.description, body.page, body.device, body.screenshot)
    db.commit()
    queries.notify(rt, db, q, user, new=True)
    background.add_task(_mail_admins, queries.admin_emails(db),
                        emails.query_new("tester", q.category, q.subject, body.description,
                                         f"{settings.public_url}/queries/{q.id}"))
    return queries.detail(db, q)
