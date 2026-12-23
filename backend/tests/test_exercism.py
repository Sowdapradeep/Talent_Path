"""Assessment problems fetched from Exercism: three per attempt (easy, medium, hard), each verified by running
Exercism's reference solution through our runner, never repeated for the learner when avoidable. The tests read
saved Exercism files (tests/fixtures/exercism, MIT licensed) instead of the internet."""
import os
import shutil
from pathlib import Path

import pytest

from app.core import exercism
from app.core.code_runner import LocalRunner
from tests.conftest import EXERCISM_FIXTURES
from tests.test_verification_flow import reference_code
from tests.conftest import reach_assessment

HAS_JAVA = bool(shutil.which("java") or (os.environ.get("JAVA_HOME") and Path(os.environ["JAVA_HOME"], "bin").exists()))
HAS_NODE = bool(shutil.which("node"))


def _start(client, h, tech="python"):
    reach_assessment(client, h, tech)
    r = client.post("/api/assessments", json={"technology_id": tech}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def test_an_attempt_gets_one_easy_one_medium_and_one_hard_problem_from_exercism(client, as_user):
    s = _start(client, as_user("student2@demo.talentpath.dev"))
    assert [p["spec"]["difficulty"] for p in s["problems"]] == ["Easy", "Medium", "Hard"]
    for p in s["problems"]:
        assert p["id"].startswith("ex.python.") and p["source"] == "exercism" and "MIT" in p["license"]
        assert p["tests"] and all(not t["hidden"] for t in p["tests"]) and p["hidden_test_count"] > 0
        assert "reference" not in p, "the reference solution never reaches the learner"
        assert p["statement"] and not p["statement"].startswith("# Instructions")
        assert p["concepts"] and all(c.startswith("python.") for c in p["concepts"])


def test_the_same_problems_are_not_given_again(client, as_user):
    h = as_user("student2@demo.talentpath.dev")
    seen: list[set[str]] = []
    for _ in range(2):  # the saved files hold two problems per difficulty
        s = _start(client, h)
        seen.append({p["slug"] for p in s["problems"]})
        for kind in ("tab_hidden", "fullscreen_exit"):  # leaving twice ends the attempt
            client.post(f"/api/assessments/{s['id']}/integrity", json={"kind": kind}, headers=h)
    assert not (seen[0] & seen[1]), "a second attempt gets different problems"
    # everything has been used once: the oldest problems come back rather than none
    third = {p["slug"] for p in _start(client, h)["problems"]}
    assert third <= seen[0] | seen[1] and len(third) == 3


def test_a_problem_whose_reference_solution_fails_is_never_used(client, as_user):
    class Broken(exercism.FolderSource):
        def get(self, repo, path):
            text = super().get(repo, path)
            if repo == "python" and path.endswith("reverse-string/.meta/example.py"):
                return "def reverse(text):\n    return text\n"  # wrong: the problem can't be verified
            return text
    exercism.use_source(Broken(EXERCISM_FIXTURES))
    for _ in range(3):
        exercism.seed(_)
        easy = exercism.choose(LocalRunner(), "python", []).problems[0]
        assert easy["slug"] == "raindrops"


def test_without_exercism_the_start_says_so_and_nothing_is_stored(client, as_user, db):
    class Offline:
        def get(self, repo, path):
            raise exercism.ExternalServiceError("Couldn't load problems from Exercism. Try again in a moment.")
    exercism.use_source(Offline())
    h = as_user("student2@demo.talentpath.dev")
    reach_assessment(client, h, "python")
    r = client.post("/api/assessments", json={"technology_id": "python"}, headers=h)
    assert r.status_code >= 500 and "Exercism" in r.json()["message"]
    assert client.get("/api/assessments/open", headers=h).json() is None


def test_submit_grades_the_returned_values_and_shows_what_was_printed(client, as_user):
    h = as_user("student2@demo.talentpath.dev")
    s = _start(client, h)
    p = s["problems"][0]
    good = client.post(f"/api/assessments/{s['id']}/submit", json={"problem_id": p["id"], "code": reference_code(p)},
                       headers=h).json()
    assert good["run"]["passed"] == good["run"]["total"] > len(p["tests"])  # hidden tests ran too
    fn = p["starter"].split("def ", 1)[1].split("(", 1)[0]
    noisy = f"def {fn}(*args):\n    print('checking', *args)\n    return None\n"
    bad = client.post(f"/api/assessments/{s['id']}/run", json={"problem_id": p["id"], "code": noisy}, headers=h).json()
    assert bad["passed"] == 0 and bad["status"] == "wrong_answer"
    assert all(t["printed"] and t["printed"].startswith("checking") and t["actual"] == "null" for t in bad["tests"])


def test_hidden_cases_stay_hidden_in_results(client, as_user):
    h = as_user("student2@demo.talentpath.dev")
    s = _start(client, h)
    p = s["problems"][1]
    out = client.post(f"/api/assessments/{s['id']}/submit", json={"problem_id": p["id"], "code": "x = 1\n"}, headers=h).json()
    hidden = [t for t in out["run"]["tests"] if t["hidden"]]
    assert hidden and all(t["input"] is None and t["expected"] is None and t["actual"] is None and t["printed"] is None
                          for t in hidden)


@pytest.mark.skipif(not HAS_NODE, reason="no Node.js on this machine")
def test_javascript_problems_run_the_exported_function():
    choice = exercism.choose(LocalRunner(), "javascript", [])
    assert [p["difficulty"] for p in choice.problems] == [1, 2, 3]
    for p in choice.problems:
        assert "export" in p["starter"]
        res = exercism.run_tests(LocalRunner(), p, p["reference"])
        assert res.passed == res.total
        broken = exercism.run_tests(LocalRunner(), p, "const x = 1;\n")
        assert broken.passed < broken.total


@pytest.mark.skipif(not HAS_JAVA, reason="no Java (JDK 11+) on this machine")
def test_java_problems_call_the_method_and_fall_back_to_the_nearest_difficulty():
    choice = exercism.choose(LocalRunner(), "java", [])
    # the saved Java files have no hard problem: the nearest difficulty is used, and the learner is told
    assert [p["difficulty"] for p in choice.problems] == [1, 2, 2]
    assert any("none available" in n for n in choice.notes)
    for p in choice.problems:
        res = exercism.run_tests(LocalRunner(), p, p["reference"])
        assert res.passed == res.total, (p["slug"], res.error)


def test_own_inputs_are_written_like_the_examples():
    p = exercism.build("python", next(e for e in exercism.index("python") if e["slug"] == "raindrops"))
    case = exercism.parse_input(p, "number = 15")
    assert case["args"] == [15] and case["fn"] == p["tests"][0]["fn"]
    assert exercism.parse_input(p, "number = None")["args"] == [None]  # Python spellings are accepted too
    for bad, why in (("15", "name = value"), ("count = 15", "number"), ("number = [1,", "JSON")):
        with pytest.raises(exercism.Invalid) as err:
            exercism.parse_input(p, bad)
        assert why in str(err.value)


def test_values_compare_by_meaning():
    assert exercism.same(1, 1.0) and exercism.same([1, [2.0000000001]], [1, [2]])
    assert not exercism.same(True, 1) and not exercism.same("1", 1) and not exercism.same([1, 2], [2, 1])
    assert exercism.same({"a": [1]}, {"a": [1]}) and not exercism.same({"a": 1}, {"b": 1})


def test_instructions_lose_links_and_note_boxes():
    md = "# Instructions\n\nRead [the rules][r] and [this](http://x).\n\n~~~~exercism/note\nBe careful.\n~~~~\n\n[r]: https://r"
    assert exercism._clean_md(md) == "Read the rules and this.\n\nBe careful."


def test_javascript_starter_exports_name_the_function_the_learner_writes():
    """Exercism's shared data may name a function differently from the JavaScript track (`total` for `cost`):
    the starter's export is what gets called."""
    assert exercism.js_exports("export const cost = (books) => {\n  throw new Error('Remove this line');\n};\n") == (["cost"], [])
    assert exercism.js_exports("export function hey(message) {}\nconst helper = 1;\n") == (["hey"], [])
    assert exercism.js_exports("export class Forth {\n  evaluate() {}\n}\n") == ([], ["Forth"])
    assert exercism.js_exports("const a = () => 1;\nconst b = () => 2;\nexport { a, b as bee };\n") == (["a", "bee"], [])


def test_problems_already_known_to_be_unusable_do_not_use_up_the_tries(monkeypatch):
    """Without this, a start that met eight known-broken problems first failed with 'Couldn't prepare the
    assessment problems' although a good one was next in line."""
    entries = [{"slug": f"bad{t}-{i}", "difficulty": d} for t, d in ((1, 2), (2, 5), (3, 8)) for i in range(10)]
    entries += [{"slug": f"good{t}", "difficulty": d} for t, d in ((1, 2), (2, 5), (3, 8))]
    monkeypatch.setattr(exercism, "index", lambda tech: entries)
    import time
    monkeypatch.setattr(exercism, "_verified", {("javascript", e["slug"]): (time.time(), None)
                                                 for e in entries if e["slug"].startswith("bad")})
    tried = []

    def fake_verified(runner, tech, e):
        tried.append(e["slug"])
        return {"slug": e["slug"], "difficulty": exercism.tier_of(e["difficulty"])} if e["slug"].startswith("good") else None
    monkeypatch.setattr(exercism, "verified", fake_verified)

    class InOrder:  # no shuffling: the known-bad problems come first
        def shuffle(self, xs): pass
    choice = exercism.choose(None, "javascript", [], rng=InOrder())
    assert [p["slug"] for p in choice.problems] == ["good1", "good2", "good3"]
    assert tried == ["good1", "good2", "good3"]


def test_the_javascript_driver_runs_on_the_live_code_runners_node_12():
    """Judge0 1.13.1 runs JavaScript on Node.js 12.14.0, which has no ?? or ?. operators: one ?? in the driver made
    every JavaScript reference fail there, so every JavaScript assessment start failed live (Node 24 locally passed)."""
    import re as _re
    assert "??" not in exercism.JS_DRIVER
    assert not _re.search(r"\?\.[A-Za-z_$(\[]", exercism.JS_DRIVER)
    assert "replaceAll" not in exercism.JS_DRIVER and "structuredClone" not in exercism.JS_DRIVER
