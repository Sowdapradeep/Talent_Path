from datetime import datetime, timedelta

from sqlalchemy import select

from app.core import mastery, weakness, xapi
from app.db.models import Evidence, User


def _ev(source, score, minutes):
    return Evidence(id=minutes, user_id=1, concept_id="python.dicts", verb="x", source=source, score=score,
                    created_at=datetime(2026, 1, 1) + timedelta(minutes=minutes), detail={})


def test_no_evidence_is_unknown():
    assert mastery.compute([], "python.dicts").state == "unknown"


def test_correct_diagnostic_answer_is_mastered_and_traceable():
    v = mastery.compute([_ev("diagnostic", 1.0, 1)], "python.dicts")
    assert v.state == "mastered" and v.evidence_ids == [1]


def test_recent_failures_outweigh_old_success():
    v = mastery.compute([_ev("diagnostic", 1.0, 1), _ev("exercise", 0.0, 2), _ev("exercise", 0.0, 3)], "python.dicts")
    assert v.state == "not_understood"


def test_hint_counts_as_weak_negative_evidence():
    v = mastery.compute([_ev("quiz", 1.0, 1), _ev("hint", 0.0, 2)], "python.dicts")
    assert 0.5 < v.score < 1.0


def test_weakness_needs_repeated_failures_and_reports_error_type(db):
    student = db.scalar(select(User).where(User.email == "student@demo.talentpath.dev"))
    for i in range(2):
        xapi.record(db, user_id=student.id, verb="executed", source="code_run", concept_id="python.dicts", score=0.0,
                    detail={"error_type": "KeyError"})
    assert weakness.detect(db, student.id, "python.dicts") is None
    xapi.record(db, user_id=student.id, verb="executed", source="code_run", concept_id="python.dicts", score=0.0,
                detail={"error_type": "KeyError"})
    w = weakness.detect(db, student.id, "python.dicts")
    assert w is not None and w.error_type == "KeyError"
    assert "3 failed attempts" in w.reasons[0]
    assert len(w.evidence_ids) == 3
