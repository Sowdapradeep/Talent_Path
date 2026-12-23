"""Independent assessment (Assessment Mode), voice viva and verification reports."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents.runtime import AgentRuntime
from app.ai import speech
from app.ai.llm import LLMProvider
from app.api.deps import current_user, get_db, get_llm, get_runner, get_runtime
from app.core import access, catalog, help_review, question_format, verification
from app.core import assessment as core
from app.core import viva as viva_core
from app.core.code_runner import CodeRunner
from app.core.errors import Conflict, Forbidden, NotFound
from app.db.models import AssessmentSession, Submission, User, VerifiedSkill, VivaSession

router = APIRouter(prefix="/api", tags=["assessment & viva"])


def _session(db: Session, user: User, sid: int) -> AssessmentSession:
    s = db.get(AssessmentSession, sid)
    if s is None or s.kind != "independent":
        raise NotFound("Assessment not found")
    if s.user_id != user.id:
        raise Forbidden("Not your assessment")
    return s


def session_out(db: Session, s: AssessmentSession) -> dict:
    subs = {pid: db.get(Submission, sid) for pid, sid in s.state["submissions"].items()}
    v = db.scalar(select(VivaSession).where(VivaSession.assessment_id == s.id))
    return {"id": s.id, "technology_id": s.technology_id, "status": s.status, "mode": "assessment",
            "ai_assistance": "chatbot_recorded", "doubts": help_review.doubts(s),
            "problems": [{**catalog.public_problem(p), "spec": question_format.spec(p)}
                         for p in (core.session_problem(s, pid) for pid in s.state["problems"])],
            "submissions": {pid: {"id": x.id, "passed": x.passed, "total": x.total, "score": x.result["score"]}
                            for pid, x in subs.items()},
            "result": s.result or None, "viva_id": v.id if v else None,
            "integrity": core.integrity_summary(s)}


class StartIn(BaseModel):
    technology_id: str


@router.post("/assessments", status_code=201)
def start(body: StartIn, user: User = Depends(current_user), db: Session = Depends(get_db),
          runner: CodeRunner = Depends(get_runner)):
    """Starts an attempt with three problems fetched from Exercism and verified first (may take a few seconds)."""
    access.require(user, "learn.assessment")
    s = core.start_independent(db, user, body.technology_id, runner)
    db.flush()
    return session_out(db, s)


@router.get("/assessments/available")
def available(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Technologies whose assessment the learner may start now, and those still waiting for roadmap work."""
    from app.core import roadmap as roadmaps
    state = roadmaps.assessment_readiness(db, user.id)
    return {"technologies": [{"technology_id": t, **v} for t, v in sorted(state.items())]}


@router.get("/assessments/open")
def open_session(user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = access.open_assessment(db, user.id)
    return session_out(db, s) if s else None


@router.get("/assessments/{sid}")
def get_session(sid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return session_out(db, _session(db, user, sid))


class SubmitIn(BaseModel):
    problem_id: str
    code: str = Field(max_length=20_000)


@router.post("/assessments/{sid}/submit")
def submit(sid: int, body: SubmitIn, user: User = Depends(current_user), db: Session = Depends(get_db),
           runner: CodeRunner = Depends(get_runner)):
    return core.submit_independent(db, user, _session(db, user, sid), body.problem_id, body.code, runner)


class RunIn(SubmitIn):
    # the learner's own test cases; omitted: the problem's examples
    inputs: list[str] | None = Field(default=None, max_length=core.MAX_CUSTOM_INPUTS)


@router.post("/assessments/{sid}/run")
def run(sid: int, body: RunIn, user: User = Depends(current_user), db: Session = Depends(get_db),
        runner: CodeRunner = Depends(get_runner)):
    """Run against the visible examples (or the learner's own inputs) only; nothing is saved."""
    return core.run_independent(user, _session(db, user, sid), body.problem_id, body.code, runner, body.inputs)


class HelpIn(BaseModel):
    problem_id: str
    message: str = Field(min_length=1, max_length=1000)
    code: str | None = Field(default=None, max_length=20_000)


@router.post("/assessments/{sid}/help")
def help_(sid: int, body: HelpIn, user: User = Depends(current_user), db: Session = Depends(get_db),
          llm: LLMProvider = Depends(get_llm)):
    out = core.help_independent(db, user, _session(db, user, sid), body.problem_id, body.message, body.code, llm)
    db.commit()
    return out


@router.post("/assessments/{sid}/finish")
def finish(sid: int, user: User = Depends(current_user), db: Session = Depends(get_db),
           rt: AgentRuntime = Depends(get_runtime), llm: LLMProvider = Depends(get_llm)):
    s = _session(db, user, sid)
    result = core.finish_independent(db, user, s, llm)
    db.commit()
    if result["counted"]:  # only an attempt without the chatbot goes on to the viva and verification
        rt.publish("assessment.finished", {"assessment_id": s.id, "technology_id": s.technology_id}, user_id=user.id)
    db.expire_all()
    return {"result": result, **session_out(db, _session(db, user, sid))}


class IntegrityIn(BaseModel):
    kind: str = Field(max_length=40)


@router.post("/assessments/{sid}/integrity")
def integrity(sid: int, body: IntegrityIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Proctoring events from the assessment and its viva. Accepted while either is still open."""
    s = _session(db, user, sid)
    v = db.scalar(select(VivaSession).where(VivaSession.assessment_id == s.id))
    if s.status == "open":
        phase = "assessment"
    elif v is not None and v.status == "open":
        phase = "viva"
    else:
        raise Conflict("This assessment is over")
    out = core.record_integrity(db, user, s, body.kind, phase)
    db.commit()
    return out


def _viva(db: Session, user: User, vid: int) -> VivaSession:
    v = db.get(VivaSession, vid)
    if v is None:
        raise NotFound("Viva not found")
    if v.user_id != user.id:
        raise Forbidden("Not your viva")
    return v


def viva_out(db: Session, v: VivaSession, llm: LLMProvider | None = None) -> dict:
    sub = db.get(Submission, v.submission_id)
    q = viva_core.current_question(v)
    taken = len(db.scalars(select(VivaSession.id).where(VivaSession.assessment_id == v.assessment_id)).all())
    done = v.status == "completed"
    summ = viva_core.summary(v) if done else None
    review = viva_core.review(db, v, llm) if done and llm is not None else []
    return {"progress": viva_core.progress(v) if not done else None, "summary": summ, "reteach": review,
            "retakes_left": max(0, viva_core.MAX_RETAKES - (taken - 1)),
            "latest": db.scalar(select(func.max(VivaSession.id)).where(VivaSession.assessment_id == v.assessment_id)) == v.id,
            "id": v.id, "status": v.status, "score": v.score, "problem_id": sub.problem_id, "code": sub.code,
            "language": sub.language, "assessment_id": v.assessment_id, "current_question": q["text"] if q and v.status == "open" else None,
            "transcript": [{k: t[k] for k in ("role", "text", "kind", "round") if k in t} |
                           ({"evaluation": t["evaluation"]} if "evaluation" in t else {}) for t in v.transcript
                           if t.get("kind") != "review"],
            "planned_focus": [p["focus"] for p in v.plan],
            "integrity": core.integrity_summary(db.get(AssessmentSession, v.assessment_id)),
            "fairness_note": "Answers are judged on technical reasoning only — never accent, voice or style."}


@router.get("/viva/{vid}")
def get_viva(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db),
             llm: LLMProvider = Depends(get_llm)):
    out = viva_out(db, _viva(db, user, vid), llm)
    db.commit()  # the re-teach is generated once and kept
    return out


@router.post("/viva/{vid}/retake")
def viva_retake(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db),
                llm: LLMProvider = Depends(get_llm)):
    """A viva below 50% (or with a round below 40%) can be retaken with new questions, up to 3 times."""
    try:
        nv = viva_core.retake(db, user, _viva(db, user, vid), llm=llm)
    except Exception:
        db.commit()  # keep the mentor escalation raised after the last retake
        raise
    db.commit()
    return {"viva_id": nv.id}


class VivaAnswerIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    input_mode: str = Field(default="text", pattern="^(text|voice)$")


@router.post("/viva/{vid}/answer")
def viva_answer(vid: int, body: VivaAnswerIn, user: User = Depends(current_user), db: Session = Depends(get_db),
                rt: AgentRuntime = Depends(get_runtime), llm: LLMProvider = Depends(get_llm)):
    v = _viva(db, user, vid)
    code = db.get(Submission, v.submission_id).code
    out = viva_core.answer(db, user, v, body.text, rephrase=lambda q: llm.rephrase_question(q, code),
                           mark=lambda q, r, a: llm.viva_mark(q, r, a))
    db.commit()
    if out["done"]:
        rt.publish("viva.completed", {"viva_id": v.id, "assessment_id": v.assessment_id}, user_id=user.id)
        db.expire_all()
        vs = db.scalar(select(VerifiedSkill).where(VerifiedSkill.user_id == user.id,
                                                   VerifiedSkill.assessment_id == v.assessment_id)
                   .order_by(VerifiedSkill.id.desc()).limit(1))
        out["verification"] = verification.report(db, vs) if vs else None
    return out


@router.post("/viva/{vid}/end")
def viva_end(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db),
             rt: AgentRuntime = Depends(get_runtime)):
    v = _viva(db, user, vid)
    viva_core.end_early(db, user, v)
    db.commit()
    rt.publish("viva.completed", {"viva_id": v.id, "assessment_id": v.assessment_id}, user_id=user.id)
    db.expire_all()
    vs = db.scalar(select(VerifiedSkill).where(VerifiedSkill.user_id == user.id,
                                               VerifiedSkill.assessment_id == v.assessment_id)
                   .order_by(VerifiedSkill.id.desc()).limit(1))
    return {"done": True, "score": v.score, "summary": viva_core.summary(v),
            "verification": verification.report(db, vs) if vs else None}


@router.post("/viva/transcribe")
async def transcribe(audio: UploadFile = File(...), user: User = Depends(current_user)):
    # read one byte past the limit, not the whole upload: transcribe() refuses anything longer
    return {"text": speech.transcribe(await audio.read(speech.MAX_AUDIO_BYTES + 1), audio.filename or "answer.webm")}


@router.get("/verifications")
def verifications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(VerifiedSkill).where(VerifiedSkill.user_id == user.id).order_by(VerifiedSkill.id.desc()))
    return [verification.report(db, r) for r in rows]
