"""Topic checks: clear a roadmap topic on your own (core/topic_check.py)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.runtime import AgentRuntime
from app.ai.llm import LLMProvider
from app.api.deps import current_user, get_db, get_llm, get_runner, get_runtime
from app.core import access, assessment, topic_check
from app.core.code_runner import CodeRunner
from app.core.errors import Conflict
from app.db.models import User

router = APIRouter(prefix="/api/checks", tags=["topic checks"])


class StartIn(BaseModel):
    item_id: int | None = None
    concept_id: str | None = None


@router.post("", status_code=201)
def start(body: StartIn, user: User = Depends(current_user), db: Session = Depends(get_db),
          llm: LLMProvider = Depends(get_llm)):
    access.require(user, "learn.workspace")
    s = topic_check.start(db, user, body.item_id, body.concept_id, llm)
    db.commit()
    return topic_check.to_dict(db, s)


@router.get("/open")
def open_check(user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = topic_check.open_check(db, user.id)
    return {"check": topic_check.to_dict(db, s) if s else None}


@router.get("/{sid}")
def get(sid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return topic_check.to_dict(db, topic_check.get(db, user, sid))


class AnswerIn(BaseModel):
    item_id: str
    choice: int | None = None
    code: str | None = Field(default=None, max_length=20000)


@router.post("/{sid}/answer")
def answer(sid: int, body: AnswerIn, user: User = Depends(current_user), db: Session = Depends(get_db),
           runner: CodeRunner = Depends(get_runner)):
    s = topic_check.get(db, user, sid)
    out = topic_check.answer(db, user, s, body.item_id, body.choice, body.code, runner)
    db.commit()
    return out


class RunIn(BaseModel):
    item_id: str
    code: str = Field(max_length=20000)


@router.post("/{sid}/run")
def run(sid: int, body: RunIn, user: User = Depends(current_user), db: Session = Depends(get_db),
        runner: CodeRunner = Depends(get_runner)):
    """Run a coding answer against the visible examples to see its output; nothing is saved."""
    return topic_check.try_code(db, user, topic_check.get(db, user, sid), body.item_id, body.code, runner)


class IntegrityIn(BaseModel):
    kind: str = Field(max_length=40)


@router.post("/{sid}/integrity")
def integrity(sid: int, body: IntegrityIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Proctoring events during a topic check or checkpoint (full screen left, tab or window left, copy and
    paste blocked). They are recorded and shown with the result; they do not change the score."""
    s = topic_check.get(db, user, sid)
    if s.status != "open":
        raise Conflict("This check is over")
    out = assessment.record_integrity(db, user, s, body.kind, "check")
    db.commit()
    return out


class HelpIn(BaseModel):
    item_id: str
    message: str = Field(default="I am stuck on this question.", max_length=1000)


@router.post("/{sid}/help")
def help_(sid: int, body: HelpIn, user: User = Depends(current_user), db: Session = Depends(get_db),
          llm: LLMProvider = Depends(get_llm)):
    s = topic_check.get(db, user, sid)
    out = topic_check.help_request(db, user, s, body.item_id, body.message, llm)
    db.commit()
    return out


@router.post("/{sid}/finish")
def finish(sid: int, user: User = Depends(current_user), db: Session = Depends(get_db),
           llm: LLMProvider = Depends(get_llm), rt: AgentRuntime = Depends(get_runtime)):
    s = topic_check.get(db, user, sid)
    report = topic_check.finish(db, user, s, llm)
    db.commit()
    # the Coach Agent looks for weaknesses in every topic the check did not show as strong
    rt.publish("check.finished", {"check_id": s.id, "item_id": s.state["item_id"], "title": s.state["title"],
                                  "passed": report["passed"], "score": report["score"],
                                  "concepts": [t["concept_id"] for t in report.get("topics", []) if t["label"] != "strong"]},
               user_id=user.id)
    return topic_check.to_dict(db, s)
