"""Stack assessments are three projects (easy, medium, hard) that build an application until every test passes:
an API for backend stacks, sign-up and roles for authentication, a schema and queries for SQL, components for
frontend stacks, a page for HTML & CSS and the API plus its pages for Next.js. Each reference solution must pass
through the runner before the project is used, the starter must not, and a learner doesn't get the same project
twice while there are others."""
import shutil

import pytest

from app.core import projects, viva
from app.core.code_runner import LocalRunner
from tests.conftest import reach_assessment

HAS_NODE = bool(shutil.which("node"))
JS_STACKS = {"nodejs", "react", "vue", "angular", "nextjs"}
STUDENT = "student2@demo.talentpath.dev"


def _start(client, h, tech):
    reach_assessment(client, h, tech)
    r = client.post("/api/assessments", json={"technology_id": tech}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def _leave(client, h, s):
    for kind in ("tab_hidden", "fullscreen_exit"):  # leaving twice ends the attempt
        client.post(f"/api/assessments/{s['id']}/integrity", json={"kind": kind}, headers=h)


@pytest.mark.parametrize("tech", sorted(projects.TECHS))
def test_every_project_is_solved_by_its_reference_and_not_by_its_starter(tech):
    if tech in JS_STACKS and not HAS_NODE:
        pytest.skip("node is not installed")
    projects._load_tracks()
    runner = LocalRunner()
    track = projects.TRACKS[projects.TECHS[tech][0]]
    for tier in (1, 2, 3):
        for domain in track.domains:
            p = projects.build(tech, tier, domain)
            ref = projects.run_tests(runner, p, projects.join_files(p["reference"]))
            assert ref.passed == ref.total and ref.total >= 7, (tech, tier, domain, [t.actual for t in ref.tests if not t.passed][:1])
            start = projects.run_tests(runner, p, p["starter"])
            assert start.passed < start.total, (tech, tier, domain)
            assert any(t["hidden"] for t in p["tests"]) and any(not t["hidden"] for t in p["tests"])


def test_a_stack_attempt_gets_three_projects_with_their_files(client, as_user):
    s = _start(client, as_user(STUDENT), "sql")
    assert [p["spec"]["difficulty"] for p in s["problems"]] == ["Easy", "Medium", "Hard"]
    for p in s["problems"]:
        assert p["id"].startswith("pj.sql.") and p["source"] == "project" and p["language"] == "sql"
        assert [f["name"] for f in p["files"]] == ["schema.sql", "queries.sql"]
        assert "reference" not in p, "the reference solution never reaches the learner"
        assert all(not t["hidden"] for t in p["tests"]) and p["hidden_test_count"] > 0
        assert "===== FILE: schema.sql =====" in p["starter"]
        assert p["concepts"] and all(c.startswith("sql.") for c in p["concepts"])


def test_the_same_projects_are_not_given_again(client, as_user):
    h = as_user(STUDENT)
    seen: set[str] = set()
    for _ in range(3):
        s = _start(client, h, "rest-api")
        slugs = {p["slug"] for p in s["problems"]}
        assert not (slugs & seen), "a later attempt gets projects the learner hasn't had"
        seen |= slugs
        _leave(client, h, s)


def test_submit_grades_the_project_and_run_shows_only_the_visible_tests(client, as_user):
    h = as_user(STUDENT)
    s = _start(client, h, "auth")
    p = s["problems"][0]
    full = projects.build("auth", p["tier"], p["domain"])
    run = client.post(f"/api/assessments/{s['id']}/run",
                      json={"problem_id": p["id"], "code": p["starter"], "inputs": ["ignored"]}, headers=h).json()
    assert run["total"] == len(p["tests"]) and run["passed"] < run["total"]
    assert all(t["input"] for t in run["tests"]), "visible tests show what they send"
    good = client.post(f"/api/assessments/{s['id']}/submit",
                       json={"problem_id": p["id"], "code": projects.join_files(full["reference"])}, headers=h).json()
    assert good["run"]["passed"] == good["run"]["total"] == len(full["tests"])
    assert good["score"] > 0.85
    hidden = [t for t in good["run"]["tests"] if t["hidden"]]
    assert hidden and all(t["input"] is None and t["expected"] is None for t in hidden)


def test_a_project_whose_reference_fails_is_skipped(monkeypatch):
    real = projects.build

    def broken(tech, tier, domain):
        p = real(tech, tier, domain)
        if tier == 1 and domain == "books":
            p["reference"] = {n: "" for n in p["reference"]}
        return p
    monkeypatch.setattr(projects, "build", broken)
    projects._VERIFIED.clear()
    for _ in range(4):
        easy = projects.choose(LocalRunner(), "rest-api", []).problems[0]
        assert easy["domain"] != "books"
    projects._VERIFIED.clear()


def test_files_are_read_back_from_the_markers():
    p = projects.build("react", 2, "books")
    code = "function stray() {}\n===== FILE: App.js =====\nfunction App() {}\n===== FILE: ui.js =====\nhacked()\n"
    files = projects.split_files(code, p)
    assert files["state.js"].startswith("function stray()") and files["App.js"].strip() == "function App() {}"
    assert files["ui.js"] == p["files"][0]["starter"], "read-only files always come from the problem"


def test_html_projects_say_what_is_missing():
    p = projects.build("html-css", 3, "movies")
    res = projects.run_tests(LocalRunner(), p, projects.join_files({"index.html": "<html><body><main></main></body></html>",
                                                                     "styles.css": ""}))
    assert res.passed <= 1  # only "no inline styles" holds for an empty page
    assert any("skip link" in (t.actual or "") for t in res.tests)


def test_stacks_are_offered_for_practical_verification(client, as_user):
    techs = {t["id"]: t for t in client.get("/api/catalog", headers=as_user(STUDENT)).json()["technologies"]}
    for tech in ("react", "sql", "nodejs", "html-css", "nextjs", "auth", "python"):
        assert techs[tech]["practical_verification"], tech
    assert not techs["docker"]["practical_verification"]


def test_the_viva_asks_about_the_project_that_was_written():
    p = projects.build("fastapi", 2, "recipes")
    code = projects.join_files(p["reference"])
    plan = viva.plan_questions("python", code, p, runner=LocalRunner())
    assert len(plan) == 15
    runs = viva.real_runs("python", code, p, LocalRunner())
    assert len(runs) == 2 and all(r["input"] and r["output"] for r in runs)
