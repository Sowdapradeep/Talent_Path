"""Interactive AI Learning Studio (Learning Mode)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.runtime import AgentRuntime
from app.ai.llm import LLMProvider
from app.api.deps import current_user, get_db, get_llm, get_runner, get_runtime
from app.core import access, catalog, notes_export, studio
from app.core.code_runner import CodeRunner
from app.core.errors import NotFound
from app.db.models import User

router = APIRouter(prefix="/api/studio", tags=["learning studio"])


@router.get("/overview")
def overview(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Return the Learning Studio home: current goal, active roadmap, next topics, recent topics and earlier goals."""
    return studio.overview(db, user)


class ResumeIn(BaseModel):
    """Request body: the stopped goal to resume."""
    goal_id: int


@router.post("/resume")
def resume(body: ResumeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Resume a stopped goal; mastered topics stay mastered."""
    studio.resume_goal(db, user, body.goal_id)
    db.commit()
    return studio.overview(db, user)


@router.get("/context")
def context(concept_id: str, problem_id: str | None = None, user: User = Depends(current_user),
            db: Session = Depends(get_db)):
    """Return the shared Studio context for a topic: lesson, task, code, last run and tutor history."""
    access.require(user, "learn.workspace")
    return studio.build_context(db, user, concept_id, problem_id)


class RunIn(BaseModel):
    """Request body: the practice problem and the code."""
    problem_id: str
    code: str = Field(max_length=20_000)


@router.post("/run")
def run(body: RunIn, user: User = Depends(current_user), db: Session = Depends(get_db),
        rt: AgentRuntime = Depends(get_runtime), runner: CodeRunner = Depends(get_runner)):
    """Run practice code against its tests; publishes code.executed for the Coach Agent."""
    out = studio.run_practice(db, user, body.problem_id, body.code, runner)
    db.commit()
    rt.publish("code.executed", {"submission_id": out["submission_id"], "concepts": out["concepts"],
                                 "status": out["run"]["status"]}, user_id=user.id)
    return out


class ScratchIn(BaseModel):
    """Request body for a free run in the terminal: the topic, the code and the input."""
    concept_id: str
    code: str = Field(max_length=20_000)
    stdin: str = Field(default="", max_length=studio.SCRATCH_STDIN_LIMIT)


@router.post("/scratch")
def scratch(body: ScratchIn, user: User = Depends(current_user), db: Session = Depends(get_db),
            runner: CodeRunner = Depends(get_runner)):
    """Run the editor's code with the learner's own input (terminal). Not graded."""
    access.require(user, "learn.workspace")
    return studio.run_scratch(db, user, body.concept_id, body.code, body.stdin, runner)


class HintIn(BaseModel):
    """Request body: the topic and the problem to get a hint for."""
    concept_id: str
    problem_id: str


@router.post("/hint")
def hint(body: HintIn, user: User = Depends(current_user), db: Session = Depends(get_db),
         rt: AgentRuntime = Depends(get_runtime), llm: LLMProvider = Depends(get_llm)):
    """Give the next hint level for a problem; publishes hint.requested."""
    out = studio.request_hint(db, user, body.concept_id, body.problem_id, llm)
    db.commit()
    rt.publish("hint.requested", {"concepts": [body.concept_id], "problem_id": body.problem_id}, user_id=user.id)
    return out


class TutorIn(BaseModel):
    """Request body: the topic, the problem and the learner's message to E.D.I.T.H."""
    concept_id: str
    problem_id: str | None = None
    message: str = Field(min_length=1, max_length=2000)


class StartIn(BaseModel):
    """Request body: the topic to start learning."""
    concept_id: str


@router.get("/tutor/notes")
def tutor_notes(concept_id: str, scope: str = "topic", user: User = Depends(current_user),
                db: Session = Depends(get_db)):
    """Download notes as a PDF: this topic, or (scope=subject) every topic of its technology, each with the
    lesson and the learner's own questions to the tutor."""
    out = notes_export.notes_pdf(db, user, concept_id, scope)
    return Response(out["pdf"], media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{out["filename"]}"',
                             "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/tutor/start")
def tutor_start(body: StartIn, user: User = Depends(current_user), db: Session = Depends(get_db),
                llm: LLMProvider = Depends(get_llm)):
    """The tutor opens a new topic itself (once per topic): greeting, the idea, and the first task."""
    out = studio.start_lesson(db, user, body.concept_id, llm)
    db.commit()
    return out


@router.post("/tutor/next")
def tutor_next(body: StartIn, user: User = Depends(current_user), db: Session = Depends(get_db),
               llm: LLMProvider = Depends(get_llm)):
    """The tutor's next short lesson step for this topic (the idea, each step, mistakes to avoid, then the task)."""
    out = studio.next_lesson_step(db, user, body.concept_id, llm)
    db.commit()
    return out


@router.post("/tutor")
def tutor(body: TutorIn, user: User = Depends(current_user), db: Session = Depends(get_db),
          rt: AgentRuntime = Depends(get_runtime), llm: LLMProvider = Depends(get_llm)):
    """Ask the E.D.I.T.H. tutor; publishes tutor.asked."""
    out = studio.ask_tutor(db, user, body.concept_id, body.problem_id, body.message, llm)
    db.commit()
    rt.publish("tutor.asked", {"concepts": [body.concept_id]}, user_id=user.id)
    return out


class QuizIn(BaseModel):
    """Request body: the quiz question and the chosen option."""
    item_id: str
    choice: int


@router.post("/quiz")
def quiz(body: QuizIn, user: User = Depends(current_user), db: Session = Depends(get_db),
         rt: AgentRuntime = Depends(get_runtime)):
    """Answer a Studio quiz question; publishes quiz.answered."""
    out = studio.answer_quiz(db, user, body.item_id, body.choice)
    db.commit()
    rt.publish("quiz.answered", {"concepts": [out["mastery"]["concept_id"]], "correct": out["correct"]},
               user_id=user.id)
    return out


@router.get("/problems/{problem_id}")
def problem(problem_id: str, user: User = Depends(current_user)):
    """Return a practice problem (diagnostic problems are served only inside the diagnostic)."""
    p = catalog.problem(problem_id)
    if p["pool"] == "diagnostic":  # served only inside the diagnostic, as one of its items
        raise NotFound(f"Unknown problem {problem_id}")
    if p["pool"] != "practice":
        access.require(user, "learn.assessment")
    return catalog.public_problem(p)
