import pytest

from app.core import catalog
from app.core.code_runner import LocalRunner, classify_error, run_tests


@pytest.fixture
def runner():
    return LocalRunner()


def test_passing_solution(runner):
    p = catalog.problem("py.factorial")
    code = "def fact(n):\n    return 1 if n <= 1 else n * fact(n - 1)\n\nprint(fact(int(input())))\n"
    r = run_tests(runner, p, code)
    assert (r.status, r.passed, r.total) == ("ok", 2, 2)


def test_runtime_error_is_classified(runner):
    p = catalog.problem("py.factorial")
    r = run_tests(runner, p, "def fact(n):\n    return n * fact(n - 1)\n\nprint(fact(int(input())))\n")
    assert r.status == "runtime_error" and r.error_type == "RecursionError"


def test_syntax_error_is_compile_error(runner):
    r = run_tests(runner, catalog.problem("py.factorial"), "def fact(n)\n  pass")
    assert r.status == "compile_error" and r.error_type == "SyntaxError"


def test_timeout(runner):
    r = run_tests(runner, catalog.problem("py.factorial"), "while True:\n    pass\n")
    assert r.status == "timeout" and r.passed == 0


def test_javascript_runs(runner):
    p = catalog.problem("js.reverse-words")
    code = "const s = require('fs').readFileSync(0, 'utf8').trim();\nconsole.log(s.split(' ').reverse().join(' '));\n"
    r = run_tests(runner, p, code)
    assert r.passed == r.total


def test_classify_error():
    assert classify_error("Traceback...\nKeyError: 'x'") == "KeyError"


def test_local_runner_refused_in_production(monkeypatch):
    from app import config
    monkeypatch.setattr(config.settings.__class__, "is_production", property(lambda self: True))
    with pytest.raises(Exception):
        LocalRunner()
