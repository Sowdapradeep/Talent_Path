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
from app.core.errors import Conflict, Invalid
from app.db.models import User

router = APIRouter(prefix="/api/checks", tags=["topic checks"])


class StartIn(BaseModel):
    """Request body: the roadmap item or concept to start a topic check or checkpoint for."""
    item_id: int | None = None
    concept_id: str | None = None


@router.post("", status_code=201)
def start(body: StartIn, user: User = Depends(current_user), db: Session = Depends(get_db),
          llm: LLMProvider = Depends(get_llm), runner: CodeRunner = Depends(get_runner)):
    """Start a topic check or section checkpoint."""
    access.require(user, "learn.workspace")
    s = topic_check.start(db, user, body.item_id, body.concept_id, llm, runner)
    db.commit()
    return topic_check.to_dict(db, s)


@router.get("/open")
def open_check(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return the learner's open check, or null."""
    s = topic_check.open_check(db, user.id)
    return {"check": topic_check.to_dict(db, s) if s else None}


@router.get("/{sid}")
def get(sid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return one of the learner's checks."""
    return topic_check.to_dict(db, topic_check.get(db, user, sid))


class AnswerIn(BaseModel):
    """Request body: the question, and the chosen option or the code."""
    item_id: str
    choice: int | None = None
    code: str | None = Field(default=None, max_length=20000)


@router.post("/{sid}/answer")
def answer(sid: int, body: AnswerIn, user: User = Depends(current_user), db: Session = Depends(get_db),
           runner: CodeRunner = Depends(get_runner)):
    """Answer one question of a check; coding answers are run against their tests."""
    s = topic_check.get(db, user, sid)
    out = topic_check.answer(db, user, s, body.item_id, body.choice, body.code, runner)
    db.commit()
    return out


class RunIn(BaseModel):
    """Request body for a trial run inside a check: the question or problem, the code and optional inputs."""
    item_id: str | None = None
    problem_id: str | None = None  # the coding workspace's name for item_id
    code: str = Field(max_length=20000)
    inputs: list[str] | None = None  # the learner's own test cases (checked in core)


def _qid(body) -> str:
    qid = body.problem_id or body.item_id
    if not qid:
        raise Invalid("Say which question this is for")
    return qid


@router.post("/{sid}/run")
def run(sid: int, body: RunIn, user: User = Depends(current_user), db: Session = Depends(get_db),
        runner: CodeRunner = Depends(get_runner)):
    """Run a coding answer against the visible examples (or the learner's own inputs) to see its output;
    nothing is saved."""
    return topic_check.try_code(db, user, topic_check.get(db, user, sid), _qid(body), body.code, runner, body.inputs)


class SubmitIn(BaseModel):
    """Request body: the problem and the code for a checkpoint's coding question."""
    problem_id: str
    code: str = Field(max_length=20000)


@router.post("/{sid}/submit")
def submit(sid: int, body: SubmitIn, user: User = Depends(current_user), db: Session = Depends(get_db),
           runner: CodeRunner = Depends(get_runner)):
    """Submit the coding question from the workspace: all tests run (hidden ones show only passed or failed)."""
    out = topic_check.submit_code(db, user, topic_check.get(db, user, sid), body.problem_id, body.code, runner)
    db.commit()
    return out


class IntegrityIn(BaseModel):
    """Request body: the kind of event recorded during the check."""
    kind: str = Field(max_length=40)


@router.post("/{sid}/integrity")
def integrity(sid: int, body: IntegrityIn, user: User = Depends(current_user), db: Session = Depends(get_db),
              llm: LLMProvider = Depends(get_llm)):
    """Proctoring events during a topic check or checkpoint (full screen left, tab or window left, copy and
    paste blocked). They are recorded and shown with the result. Leaving a section checkpoint LEAVE_LIMIT times
    ends it, and it does not count."""
    s = topic_check.get(db, user, sid)
    if s.status != "open":
        raise Conflict("This check is over")
    end = (lambda: topic_check.end_for_leaving(db, user, s, llm)) if s.state.get("checkpoint") else None
    out = assessment.record_integrity(db, user, s, body.kind, "check", on_limit=end)
    db.commit()
    return out


class HelpIn(BaseModel):
    """Request body for asking the check's chatbot; using it turns the check into practice."""
    item_id: str | None = None
    problem_id: str | None = None
    message: str = Field(default="I am stuck on this question.", max_length=1000)
    code: str | None = Field(default=None, max_length=20000)


@router.post("/{sid}/help")
def help_(sid: int, body: HelpIn, user: User = Depends(current_user), db: Session = Depends(get_db),
          llm: LLMProvider = Depends(get_llm)):
    """Ask the check's chatbot about a question. The check then becomes practice that completes nothing."""
    s = topic_check.get(db, user, sid)
    out = topic_check.help_request(db, user, s, _qid(body), body.message, llm, body.code)
    db.commit()
    return out


@router.post("/{sid}/finish")
def finish(sid: int, user: User = Depends(current_user), db: Session = Depends(get_db),
           llm: LLMProvider = Depends(get_llm), rt: AgentRuntime = Depends(get_runtime)):
    """Finish the check: score it, write the analysis, and publish check.finished for the Coach Agent."""
    s = topic_check.get(db, user, sid)
    report = topic_check.finish(db, user, s, llm)
    db.commit()
    # the Coach Agent looks for weaknesses in every topic the check did not show as strong
    rt.publish("check.finished", {"check_id": s.id, "item_id": s.state["item_id"], "title": s.state["title"],
                                  "passed": report["passed"], "score": report["score"],
                                  "concepts": [t["concept_id"] for t in report.get("topics", []) if t["label"] != "strong"]},
               user_id=user.id)
    return topic_check.to_dict(db, s)
