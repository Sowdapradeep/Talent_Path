"""C11 Code execution behind one interface.

- Judge0Runner: production. Isolated sandbox (CPU/memory limits, no network).
- LocalRunner: development only (subprocess + timeout). Refused when TALENTPATH_ENV=production.

Programs read stdin and write stdout; tests compare trimmed stdout."""
from __future__ import annotations

import base64
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from typing import Protocol

import httpx

from app.config import settings
from app.core.errors import ExternalServiceError, Invalid

TIME_LIMIT_S = 2.0
MAX_CODE_CHARS = 20_000


@dataclass
class TestOutcome:
    """The result of one test case: whether it passed, whether it is hidden, and the input, expected and actual output.
    """
    index: int
    passed: bool
    hidden: bool
    input: str | None
    expected: str | None
    actual: str | None
    error: str | None = None
    printed: str | None = None  # what the code printed while running this test (function-call problems)


@dataclass
class RunResult:
    """The result of running code: the status, tests passed out of total, each test's outcome, the printed output and
    any error.
    """
    status: str  # ok | compile_error | runtime_error | timeout | wrong_answer
    passed: int
    total: int
    tests: list[TestOutcome] = field(default_factory=list)
    stdout: str = ""
    error: str | None = None
    error_type: str | None = None  # e.g. KeyError, SyntaxError, TypeError

    def public(self) -> dict:
        """Hidden test inputs/outputs are never returned to the client."""
        d = asdict(self)
        for t in d["tests"]:
            if t["hidden"]:
                t["input"] = t["expected"] = t["actual"] = t["printed"] = None
        return d


class CodeRunner(Protocol):
    """What a code runner must do: run code in a language with the given standard input and return the result."""
    def run(self, language: str, code: str, stdin: str) -> tuple[str, str, int, bool]:
        """Returns (stdout, stderr, exit_code, timed_out)."""


_ERR_RE = re.compile(r"^(\w+(?:Error|Exception)|KeyboardInterrupt)\b", re.M)


_JAVA_EXC_RE = re.compile(r"Exception in thread \"[^\"]*\" (?:[\w$]+\.)*(\w+(?:Error|Exception))")
_JAVA_COMPILE_RE = re.compile(r"(?:^|[/\\\s])Main\.java:\d+: error:", re.M)


def classify_error(stderr: str) -> str | None:
    """Return the error type named in a program's error output (for example KeyError, a Java exception or CompileError),
    or None.
    """
    stderr = stderr or ""
    java = _JAVA_EXC_RE.findall(stderr)
    if java:
        return java[-1]
    if _JAVA_COMPILE_RE.search(stderr):
        return "CompileError"
    found = _ERR_RE.findall(stderr)
    return found[-1] if found else None


class LocalRunner:
    """Development-only runner. NOT a security sandbox."""

    COMMANDS = {"python": [sys.executable, "-I"], "javascript": ["node"], "java": ["java"]}
    SUFFIX = {"python": ".py", "javascript": ".js", "java": ".java"}
    # Java: the source must declare `public class Main`; `java Main.java` compiles and runs it in one step.
    TIME_LIMITS = {"java": max(TIME_LIMIT_S, 10)}  # JVM start-up and compilation come on top of the program

    def __init__(self) -> None:
        if settings.is_production:
            raise ExternalServiceError("LocalRunner is disabled in production; configure Judge0")

    def run(self, language: str, code: str, stdin: str) -> tuple[str, str, int, bool]:
        """Run the code on this machine (development only, not a sandbox) with the given input, within the time limit.
        """
        if language not in self.COMMANDS:
            raise Invalid(f"Language {language} is not supported by the local runner")
        cmd = list(self.COMMANDS[language])
        if language == "java" and shutil.which("java") is None and os.environ.get("JAVA_HOME"):
            cmd[0] = os.path.join(os.environ["JAVA_HOME"], "bin", "java")
        if shutil.which(cmd[0]) is None and not os.path.exists(cmd[0]) and not os.path.exists(cmd[0] + ".exe"):
            raise ExternalServiceError(f"{cmd[0]} is not installed for local execution")
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, ("Main" if language == "java" else "main") + self.SUFFIX[language])
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(code)
            try:
                proc = subprocess.run([*cmd, path], input=stdin, capture_output=True, text=True,
                                      timeout=self.TIME_LIMITS.get(language, TIME_LIMIT_S), cwd=tmp, encoding="utf-8")
                # Show "Main.java:3" rather than the temporary folder the file ran from.
                return proc.stdout, proc.stderr.replace(path, os.path.basename(path)), proc.returncode, False
            except subprocess.TimeoutExpired as exc:
                return (exc.stdout or "") if isinstance(exc.stdout, str) else "", "", -1, True


_shared_client: httpx.Client | None = None


def _judge0_client() -> httpx.Client:
    """One pooled HTTP client for all runners (a runner is created per request)."""
    global _shared_client
    if _shared_client is None:
        headers = {"X-Auth-Token": settings.judge0_auth_token} if settings.judge0_auth_token else {}
        _shared_client = httpx.Client(timeout=20, headers=headers)
    return _shared_client


class Judge0Runner:
    """Judge0 CE sandbox (production). Status ids: 3 accepted, 5 time limit, 6 compile error,
    7-12 runtime errors (the learner's fault); 1-2 still queued and 13-14 internal errors (the
    service's fault), which raise ExternalServiceError so a learner is never graded on them."""

    LANGUAGE_IDS = {"python": 71, "javascript": 63, "java": 62}  # 62: Java (OpenJDK 13), class Main
    MEMORY_KB = {"java": 256_000}  # the JVM needs more memory than a script
    CPU_S = {"java": 5.0}  # JVM start-up counts against the CPU limit
    SERVICE_FAULTS = {1, 2, 13, 14}

    def __init__(self, base_url: str, client: httpx.Client | None = None, retries: int = 1) -> None:
        self.base_url = base_url.rstrip("/")
        self.client = client or _judge0_client()
        self.retries = retries

    def _submit(self, body: dict) -> dict:
        last: Exception | None = None
        for _ in range(self.retries + 1):
            try:
                r = self.client.post(f"{self.base_url}/submissions", params={"base64_encoded": "true", "wait": "true"},
                                     json=body)
                if r.status_code < 500:
                    r.raise_for_status()
                    return r.json()
                last = httpx.HTTPStatusError(f"Judge0 returned {r.status_code}", request=r.request, response=r)
            except httpx.TransportError as exc:  # timeouts, refused connections: worth one more try
                last = exc
            except httpx.HTTPStatusError as exc:  # 4xx: our request is wrong, do not retry
                raise ExternalServiceError(f"Code execution service rejected the submission: {exc}") from exc
        raise ExternalServiceError(f"Code execution service is busy or unavailable: {last}") from last

    def run(self, language: str, code: str, stdin: str) -> tuple[str, str, int, bool]:
        """Run the code in the Judge0 sandbox with the given input, within its CPU time and memory limits and with
        network access off, and return the output or error.
        """
        if language not in self.LANGUAGE_IDS:
            raise Invalid(f"Language {language} is not supported by the code execution service")

        def b64(s: str) -> str:
            return base64.b64encode(s.encode()).decode()

        def unb64(s: str | None) -> str:
            return base64.b64decode(s).decode(errors="replace") if s else ""

        body = {"language_id": self.LANGUAGE_IDS[language], "source_code": b64(code), "stdin": b64(stdin),
                "cpu_time_limit": self.CPU_S.get(language, TIME_LIMIT_S), "enable_network": False}
        if language in self.MEMORY_KB:
            body["memory_limit"] = self.MEMORY_KB[language]
        data = self._submit(body)
        status_id = (data.get("status") or {}).get("id")
        if status_id in self.SERVICE_FAULTS or status_id is None:
            raise ExternalServiceError(f"Code execution service could not run the code (status {status_id})")
        timed_out = status_id == 5
        stderr = unb64(data.get("stderr")) + unb64(data.get("compile_output"))
        return unb64(data.get("stdout")), stderr, 0 if status_id == 3 else 1, timed_out


def default_runner() -> CodeRunner:
    """Return the code runner chosen by TALENTPATH_CODE_RUNNER: Judge0 for "judge0" (production), else the local one."""
    if settings.code_runner == "judge0":
        return Judge0Runner(settings.judge0_url)
    return LocalRunner()


def _norm(s: str) -> str:
    return "\n".join(line.rstrip() for line in (s or "").strip().splitlines())


def run_tests(runner: CodeRunner, problem: dict, code: str, include_hidden: bool = True) -> RunResult:
    """Run code against a problem's test cases (optionally without the hidden ones) and return the outcome of each test
    and the first error.
    """
    if len(code) > MAX_CODE_CHARS:
        raise Invalid("Code is too long")
    tests = [t for t in problem["tests"] if include_hidden or not t.get("hidden")]
    outcomes: list[TestOutcome] = []
    first_error, error_type, status, first_stdout = None, None, "ok", ""
    for i, t in enumerate(tests):
        out, err, code_rc, timed_out = runner.run(problem["language"], code, t["input"])
        if i == 0:
            first_stdout = out
        expected = t.get("output")  # None for the learner's own input: it only has to run
        passed = (not timed_out) and code_rc == 0 and (expected is None or _norm(out) == _norm(expected))
        e = None
        if timed_out:
            e, status = "Time limit exceeded", "timeout"
        elif code_rc != 0:
            e = err.strip().splitlines()[-1] if err.strip() else "Program exited with an error"
            et = classify_error(err)
            error_type = error_type or et
            if status == "ok":
                status = "compile_error" if et in ("SyntaxError", "IndentationError", "CompileError") else "runtime_error"
        elif not passed and status == "ok":
            status = "wrong_answer"
        if e and not first_error:
            first_error = err.strip()[-1500:] if err else e
        outcomes.append(TestOutcome(i, passed, bool(t.get("hidden")), t["input"], expected, _norm(out), e))
    return RunResult(status=status, passed=sum(o.passed for o in outcomes), total=len(outcomes),
                     tests=outcomes, stdout=first_stdout[-4000:], error=first_error, error_type=error_type)
