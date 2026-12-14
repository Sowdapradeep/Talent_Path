"""C11 Judge0 runner and C26 Whisper adapter against stand-in HTTP services (agreed seam 2)."""
import base64
import dataclasses
import json

import httpx
import pytest

from app.ai import speech
from app.core.code_runner import Judge0Runner, run_tests
from app.core.errors import ExternalServiceError, Invalid


def b64(s: str) -> str:
    return base64.b64encode(s.encode()).decode()


def judge0(responses):
    """A stand-in Judge0 that replies with the given responses in order and records requests."""
    seen = []
    queue = list(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        nxt = queue.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt

    return Judge0Runner("http://judge0:2358", client=httpx.Client(transport=httpx.MockTransport(handler))), seen


def ok(stdout="", status=3, stderr=None):
    return httpx.Response(200, json={"status": {"id": status}, "stdout": b64(stdout) if stdout else None,
                                     "stderr": b64(stderr) if stderr else None, "compile_output": None})


def test_judge0_request_is_sandboxed_and_output_decoded():
    runner, seen = judge0([ok("6\n")])
    out, err, code, timed_out = runner.run("python", "print(6)", "1 2 3")
    assert (out, err, code, timed_out) == ("6\n", "", 0, False)
    req = seen[0]
    body = json.loads(req.content)
    assert req.url.path == "/submissions" and req.url.params["wait"] == "true"
    assert body["language_id"] == 71 and body["enable_network"] is False
    assert base64.b64decode(body["source_code"]).decode() == "print(6)"


def test_learner_errors_are_results_not_service_failures():
    runner, _ = judge0([ok(status=11, stderr="Traceback...\nZeroDivisionError: division by zero"), ok(status=5)])
    _, err, code, timed_out = runner.run("python", "1/0", "")
    assert code == 1 and "ZeroDivisionError" in err and not timed_out
    assert runner.run("python", "while True: pass", "")[3] is True


@pytest.mark.parametrize("status", [13, 14, 2])
def test_judge0_internal_errors_are_never_graded(status):
    runner, _ = judge0([ok(status=status)])
    with pytest.raises(ExternalServiceError):
        runner.run("python", "print(1)", "")


def test_judge0_retries_once_then_reports_busy():
    runner, seen = judge0([httpx.ConnectError("refused"), ok("ok\n")])
    assert runner.run("javascript", "console.log('ok')", "")[0] == "ok\n" and len(seen) == 2
    runner, seen = judge0([httpx.Response(503), httpx.Response(503)])
    with pytest.raises(ExternalServiceError):
        runner.run("python", "print(1)", "")
    assert len(seen) == 2


def test_judge0_through_the_grader():
    problem = {"language": "python", "tests": [{"input": "2", "output": "4"}, {"input": "3", "output": "9", "hidden": True}]}
    runner, _ = judge0([ok("4\n"), ok("6\n")])
    result = run_tests(runner, problem, "n=int(input());print(n*n)")
    assert (result.passed, result.total, result.status) == (1, 2, "wrong_answer")


@pytest.fixture
def whisper_on(monkeypatch):
    monkeypatch.setattr(speech, "settings", dataclasses.replace(speech.settings, whisper_url="http://whisper:8000/"))


def whisper(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_whisper_transcribes(whisper_on):
    def handler(request):
        assert request.url == "http://whisper:8000/v1/audio/transcriptions"
        assert b"answer.webm" in request.content and b"whisper-1" in request.content
        return httpx.Response(200, json={"text": "  a dictionary maps keys to values "})
    assert speech.transcribe(b"\x1a\x45audio", client=whisper(handler)) == "a dictionary maps keys to values"


def test_whisper_retry_and_failure(whisper_on):
    calls = []

    def flaky(request):
        calls.append(1)
        return httpx.Response(502) if len(calls) == 1 else httpx.Response(200, json={"text": "ok"})
    assert speech.transcribe(b"x", client=whisper(flaky)) == "ok" and len(calls) == 2
    with pytest.raises(ExternalServiceError):
        speech.transcribe(b"x", client=whisper(lambda r: httpx.Response(503)))


def test_whisper_input_limits(whisper_on):
    with pytest.raises(Invalid):
        speech.transcribe(b"")
    with pytest.raises(Invalid):
        speech.transcribe(b"0" * (speech.MAX_AUDIO_BYTES + 1))


def test_stt_not_configured_is_explicit():
    with pytest.raises(ExternalServiceError) as e:
        speech.transcribe(b"x")
    assert e.value.code == "stt_not_configured"
