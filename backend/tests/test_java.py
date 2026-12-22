"""Java: runnable in the editor, diagnostic, assessment and viva (Judge0 language 62 in production)."""
import json
import os
import shutil
from pathlib import Path

import httpx
import pytest

from app.core import assessment, catalog, viva, viva_plan
from app.core.code_runner import Judge0Runner, LocalRunner, classify_error, run_tests
from tests.conftest import reach_assessment

SOLUTIONS = json.loads((Path(__file__).parent / "data" / "java_solutions.json").read_text(encoding="utf-8"))
HAS_JAVA = bool(shutil.which("java") or (os.environ.get("JAVA_HOME")
                                         and Path(os.environ["JAVA_HOME"], "bin").exists()))
needs_java = pytest.mark.skipif(not HAS_JAVA, reason="no Java (JDK 11+) on this machine")


def test_java_is_runnable_with_problems_in_every_pool():
    techs = {t["id"]: t for t in catalog._load("catalog.json")["technologies"]}
    assert techs["java"]["executable_language"] == "java"
    java = [p for p in catalog.problems() if p["tech"] == "java"]
    assert {p["pool"] for p in java} == {"practice", "diagnostic", "assessment"}
    for p in java:
        assert p["language"] == "java" and "public class Main" in p["starter"]
        assert set(p["concepts"]) <= {"java.basics", "java.oop", "java.collections"}
        assert any(t.get("hidden") for t in p["tests"]), p["id"]
    assert set(SOLUTIONS) == {p["id"] for p in java}, "every Java problem has a checked reference solution"


@needs_java
@pytest.mark.parametrize("problem_id", sorted(SOLUTIONS))
def test_reference_solution_passes_every_test(problem_id):
    r = run_tests(LocalRunner(), catalog.problem(problem_id), SOLUTIONS[problem_id])
    assert (r.status, r.passed) == ("ok", r.total), r


@needs_java
def test_java_compile_and_runtime_errors_are_named():
    runner, p = LocalRunner(), catalog.problem("java.sum-line")
    bad = run_tests(runner, p, 'public class Main { public static void main(String[] a) { int x = "s"; } }')
    assert bad.status == "compile_error" and bad.error_type == "CompileError"
    crash = run_tests(runner, p, "public class Main { public static void main(String[] a) { System.out.println(1 / 0); } }")
    assert crash.status == "runtime_error" and crash.error_type == "ArithmeticException"


def test_classify_java_errors():
    assert classify_error('Exception in thread "main" java.lang.ArithmeticException: / by zero\n\tat Main.main(Main.java:3)') \
        == "ArithmeticException"
    assert classify_error("/box/Main.java:4: error: cannot find symbol") == "CompileError"


def test_judge0_gets_java_language_and_jvm_limits():
    sent = {}

    def handler(request: httpx.Request) -> httpx.Response:
        sent.update(json.loads(request.content))
        return httpx.Response(201, json={"status": {"id": 3}, "stdout": "Ngo=", "stderr": None, "compile_output": None})

    runner = Judge0Runner("http://judge0", client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert runner.run("java", SOLUTIONS["java.sum-line"], "1 2 3")[0].strip() == "6"
    assert sent["language_id"] == 62 and sent["memory_limit"] >= 256_000 and sent["cpu_time_limit"] >= 5


def test_viva_and_quality_read_java_code():
    code = SOLUTIONS["java.assess.top-scorers"]
    features = viva.analyze_code("java", code)["features"]
    assert {"dict", "sorting"} <= set(features)
    assert [name for name, _ in viva_plan.variables("java", code)] == ["in", "totals", "list"]
    oop = viva.analyze_code("java", SOLUTIONS["java.diag.bank-account"])
    assert oop["features"]["class"] == "`Account`" and oop["functions"] == ["apply", "balance"]
    q = assessment.quality_checks("java", SOLUTIONS["java.diag.bank-account"])
    assert q["checks"]["uses_methods"] and q["score"] == 1.0


def test_java_assessment_can_start(client, as_user):
    h = as_user("student3@demo.talentpath.dev")
    reach_assessment(client, h, "java")
    r = client.post("/api/assessments", json={"technology_id": "java"}, headers=h)
    assert r.status_code == 201, r.text
    # Problems now come from the Exercism Java track (fixtures in tests).
    assert all(p["id"].startswith("ex.java.") for p in r.json()["problems"])
    assert len(r.json()["problems"]) == 3


def test_an_existing_database_picks_up_java_becoming_runnable(db):
    from app.db.models import Technology
    db.get(Technology, "java").executable_language = None  # a database created before Java could run
    db.flush()
    catalog.load_catalog(db)
    assert db.get(Technology, "java").executable_language == "java"
