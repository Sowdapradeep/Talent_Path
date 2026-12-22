"""Assessment mode: every coding question uses the LeetCode-style format (Title, Difficulty, Problem Description,
Input Format, Output Format, Examples with an Explanation, Constraints, Edge Cases, Follow-up). A missing Output
Format or a vague explanation fails, and a failing question is never served in assessment mode. Practice in the
Learning Studio is not held to the format."""
import copy

import pytest

from app.core import assessment, catalog, question_format as qf, studio, topic_check
from tests.conftest import reach_assessment

ASSESSMENT_POOLS = ("assessment", "diagnostic", "practice")  # practice problems are the topic-check coding tasks
SECTIONS = ("title", "difficulty", "description", "input_format", "output_format", "examples", "constraints",
            "edge_cases", "follow_up")


def _good() -> dict:
    return copy.deepcopy(catalog.problem("py.max-of-list"))


@pytest.mark.parametrize("problem", [p for p in catalog.problems() if p["pool"] in ASSESSMENT_POOLS],
                         ids=lambda p: p["id"])
def test_every_assessment_mode_question_has_the_full_format(problem):
    assert qf.failures(problem) == []
    spec = qf.spec(problem)
    assert spec["difficulty"] in ("Easy", "Medium", "Hard")
    assert all(ex["explanation"] for ex in spec["examples"])


def test_missing_output_format_fails():
    p = _good()
    p["output_format"] = ""
    assert "Output Format is missing" in qf.failures(p)
    del p["output_format"]
    assert "Output Format is missing" in qf.failures(p)


@pytest.mark.parametrize("text", [
    "",
    "Find the largest.",                                       # too short
    "As shown in the example, the answer is printed out.",     # vague phrase
    "This one is obvious when you look at the numbers given.", # vague phrase
    "Loop over the values and keep the biggest one you have seen so far, then print it.",  # no example value
])
def test_a_vague_explanation_fails(text):
    p = _good()
    next(t for t in p["tests"] if not t.get("hidden"))["explanation"] = text
    assert any(f.startswith("Example 1") for f in qf.failures(p))


def test_a_clear_explanation_passes():
    p = _good()
    next(t for t in p["tests"] if not t.get("hidden"))["explanation"] = \
        "Comparing 3, 9 and 2 one at a time, 9 is bigger than the others, so 9 is printed."
    assert qf.failures(p) == []


@pytest.mark.parametrize("key,label", [("title", "Title"), ("statement", "Problem Description"),
                                       ("input_format", "Input Format"), ("constraints", "Constraints"),
                                       ("edge_cases", "Edge Cases"), ("follow_up", "Follow-up")])
def test_each_missing_section_fails(key, label):
    p = _good()
    p.pop(key)
    assert any(f.startswith(label) and "missing" in f for f in qf.failures(p))


def test_unknown_difficulty_fails():
    p = _good()
    p["difficulty"] = 9
    assert any("Difficulty" in f for f in qf.failures(p))


def test_a_failing_question_is_never_served_in_assessment_mode(monkeypatch):
    real = catalog.problems()
    broken = {"py.assess.inventory", "py.diag.even-sum", "py.max-of-list"}

    def problems():
        out = copy.deepcopy(real)
        for p in out:
            if p["id"] in broken:
                p["output_format"] = ""
        return out
    monkeypatch.setattr(catalog, "problems", problems)

    # Assessments now use Exercism problems; a failing one is excluded by
    # test_exercism.py::test_a_problem_whose_reference_solution_fails_is_never_used.
    assert "py.diag.even-sum" not in {p["id"] for p in assessment.diagnostic_problems("python")}
    tasks = topic_check._code_tasks(["python.lists", "python.basics", "python.loops"], set(), 50)
    assert assessment.CODE_PREFIX + "py.max-of-list" not in tasks
    # practice in the Learning Studio is normal mode: the format isn't enforced there
    concept = next(c for c in catalog.problem("py.max-of-list")["concepts"])
    assert "py.max-of-list" in {p["id"] for p in studio.practice_problems(concept)}


def test_coding_items_carry_the_sections_without_hidden_tests():
    p = catalog.problem("py.diag.even-sum")
    item = assessment.coding_item(p)
    assert set(item["spec"]) == set(SECTIONS)
    hidden = {t["input"] for t in p["tests"] if t.get("hidden")}
    assert hidden and not hidden & {ex["input"] for ex in item["spec"]["examples"]}


def test_the_independent_assessment_sends_the_sections(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    reach_assessment(client, h, "python")
    s = client.post("/api/assessments", json={"technology_id": "python"}, headers=h).json()
    assert s["problems"]
    for p in s["problems"]:
        assert set(p["spec"]) == set(SECTIONS)
        assert p["spec"]["output_format"] and all(ex["explanation"] for ex in p["spec"]["examples"])
        assert len(p["spec"]["examples"]) == len(p["tests"])  # visible examples only
