"""Bug hunt (business logic): Studio practice quiz."""
STUDENT = "student@demo.talentpath.dev"


def test_quiz_rejects_a_coding_item_instead_of_crashing(client, as_user):
    r = client.post("/api/studio/quiz", json={"item_id": "code.py.diag.even-sum", "choice": 0}, headers=as_user(STUDENT))
    assert r.status_code == 422  # was a 500 (a coding item has no answer option)


def test_progress_note_lists_a_repeated_doubt_once(db):
    from app.core import section_pack
    from app.db.models import AssessmentSession, User
    user = db.query(User).filter(User.email == STUDENT).one()
    doubt = {"concept": "Dictionaries", "message": "what is a key?"}
    for _ in range(2):  # the same doubt asked in two checks
        db.add(AssessmentSession(user_id=user.id, kind="topic_check", status="completed", state={},
                                 result={"topics": [], "doubts": [doubt]}))
    db.flush()
    note = section_pack.progress_note(db, user, None, [], {}, {})
    asked = next(n for n in note if n.startswith("Asked about before"))
    assert asked.count("what is a key?") == 1
