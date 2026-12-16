"""Bug hunt (business logic): viva marking."""
from app.core import viva_plan


def test_trace_answer_must_state_the_number_not_contain_it():
    # the program prints 5; "15" is a wrong answer and must not score full marks
    assert viva_plan.evaluate_trace("It prints 15", "5")["score"] < 1.0
    assert viva_plan.evaluate_trace("It prints 5", "5")["score"] == 1.0
    assert viva_plan.evaluate_trace("apple 3 / banana 12", "apple 3\nbanana 1")["score"] < 1.0
    assert viva_plan.evaluate_trace("apple: 3, banana: 1", "apple 3\nbanana 1")["score"] == 1.0


def test_a_double_clicked_viva_retake_does_not_start_two_vivas(client, as_user, db):
    from sqlalchemy import select

    from app.db.models import VivaSession
    from tests.test_verification_flow import _answer_viva, _pass_assessment
    h = as_user("student2@demo.talentpath.dev")
    vid = _pass_assessment(client, h)["viva_id"]
    _answer_viva(client, h, vid, lambda q: "I don't know")
    first = client.post(f"/api/viva/{vid}/retake", headers=h)
    second = client.post(f"/api/viva/{vid}/retake", headers=h)  # the same button pressed again
    assert first.status_code == 200 and second.status_code == 200
    assert first.json()["viva_id"] == second.json()["viva_id"]
    db.expire_all()
    aid = db.get(VivaSession, vid).assessment_id
    assert len(db.scalars(select(VivaSession.id).where(VivaSession.assessment_id == aid)).all()) == 2
    # an older viva cannot start a retake once a newer one is finished: retakes go from the latest
    _answer_viva(client, h, first.json()["viva_id"], lambda q: "I don't know")
    assert client.post(f"/api/viva/{vid}/retake", headers=h).status_code == 409


def test_asking_again_after_the_last_retake_raises_one_mentor_escalation(client, as_user, db):
    from sqlalchemy import select

    from app.db.models import Escalation
    from tests.test_verification_flow import _answer_viva, _pass_assessment
    h = as_user("student2@demo.talentpath.dev")
    vid = _pass_assessment(client, h)["viva_id"]
    _answer_viva(client, h, vid, lambda q: "I don't know")
    for _ in range(3):
        vid = client.post(f"/api/viva/{vid}/retake", headers=h).json()["viva_id"]
        _answer_viva(client, h, vid, lambda q: "I don't know")
    for _ in range(3):
        assert client.post(f"/api/viva/{vid}/retake", headers=h).json()["error"] == "viva_retakes_used"
    db.expire_all()
    assert len(db.scalars(select(Escalation).where(Escalation.reason.contains("mentor review"))).all()) == 1


def test_an_associate_without_a_college_gets_a_clear_answer_after_the_last_retake(client, as_user, db):
    from tests.test_verification_flow import _answer_viva, _pass_assessment
    h = as_user("associate3@demo.talentpath.dev")  # associates belong to no college: there is no college mentor
    vid = _pass_assessment(client, h)["viva_id"]
    _answer_viva(client, h, vid, lambda q: "I don't know")
    for _ in range(3):
        vid = client.post(f"/api/viva/{vid}/retake", headers=h).json()["viva_id"]
        _answer_viva(client, h, vid, lambda q: "I don't know")
    r = client.post(f"/api/viva/{vid}/retake", headers=h)  # was a 500: escalation rows need a college
    assert r.status_code == 409 and r.json()["error"] == "viva_retakes_used"


def test_a_real_answer_that_uses_the_word_skip_is_marked_on_its_content():
    from app.core import viva
    rubric = [["because", "need", "otherwise", "without", "else", "skip", "miss"],
              ["loop", "check", "each", "value", "return", "condition", "input"]]
    # a correct explanation of a line; "skip" and "not sure" are ordinary words here, not a refusal to answer
    assert viva.evaluate("Without this check the loop would skip the last value of the input", rubric)["score"] == 1.0
    assert viva.evaluate("I'm not sure, but without it each value is checked twice in the loop", rubric)["score"] == 1.0
    for refusal in ("I don't know", "skip", "No idea.", "not sure"):
        assert viva.evaluate(refusal, rubric)["score"] == 0.0
