"""Project assessments for stacks: "build the application until every test passes".

Languages (Python, JavaScript, Java) are assessed with Exercism problems (core/exercism.py). A stack is
assessed with three small projects instead, Easy -> Medium -> Hard, shaped by what the stack covers:

- backend stacks (Node.js, REST APIs, FastAPI, Django): an HTTP API: a request handler and its store,
  tested with real request sequences (create, read, update, delete, accounts and ownership);
- Authentication & Authorization: sign-up and sign-in, expiring sessions and lockout, then roles;
- SQL stacks: a schema and named queries, run on a fresh database for every test;
- frontend stacks (React, Vue, Angular): components and their state, tested by clicking and typing;
- HTML & CSS: a page whose structure, accessibility and responsive rules are checked;
- Next.js (full stack): the API and the pages of one application, tested together.

The code runner has the standard library only (no FastAPI, Express or React can be installed there), so
every project is written without frameworks; the statement says so. Each project comes in several domains
(books, products, events ...), so an attempt gets projects the learner has not had before. Before a project
is used, its reference solution is run through the same runner and must pass every test.

The learner's files travel as one string: each file starts with a marker line `===== FILE: name =====`."""
from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass

from app.core.code_runner import CodeRunner, RunResult, TestOutcome
from app.core.errors import Invalid

MARK = "\x1e"
MAX_CODE_CHARS = 60_000
FILE_MARKER = re.compile(r"^[ \t]*(?://|#|--|<!--|/\*)?[ \t]*=====[ \t]*FILE:[ \t]*([\w./-]+)[ \t]*=====[ \t]*(?:-->|\*/)?[ \t]*$", re.M)
TIER_NAMES = {1: "Easy", 2: "Medium", 3: "Hard"}
WRITTEN_BY = "Project written by TalentPath for this assessment"


def join_files(files: dict[str, str]) -> str:
    """Join a project's files into one text, each starting with a '===== FILE: name =====' line."""
    return "\n".join(f"===== FILE: {name} =====\n{text.rstrip()}\n" for name, text in files.items())


def split_files(code: str, problem: dict) -> dict[str, str]:
    """The learner's files from the submitted text. Text before the first marker (or no marker at all) belongs
    to the first file they edit. Read-only files always come from the problem, never from the learner."""
    editable = [f["name"] for f in problem["files"] if not f.get("readonly")]
    out = {n: "" for n in editable}
    parts = FILE_MARKER.split(code or "")
    head, rest = parts[0], parts[1:]
    if head.strip():
        out[editable[0]] = head
    for name, text in zip(rest[::2], rest[1::2]):
        if name in out:
            out[name] = text.strip("\n") + "\n"
    for f in problem["files"]:
        if f.get("readonly"):
            out[f["name"]] = f["starter"]
    return out


# ---------- checking what the harness reported ----------

def subset(actual, expected) -> bool:
    """`expected` is contained in `actual`: objects by the keys given, lists element by element (same length).
    "<any>" accepts any value that is present, "<str>" a non-empty string, "<int>" a whole number."""
    if expected == "<any>":
        return True
    if expected == "<str>":
        return isinstance(actual, str) and bool(actual.strip())
    if expected == "<int>":
        return isinstance(actual, int) and not isinstance(actual, bool)
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(k in actual and subset(actual[k], v) for k, v in expected.items())
    if isinstance(expected, list):
        return isinstance(actual, list) and len(actual) == len(expected) and all(subset(a, e) for a, e in zip(actual, expected))
    if isinstance(expected, bool) or isinstance(actual, bool):
        return actual is expected
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        return abs(actual - expected) <= 1e-6 * max(1.0, abs(expected))
    return actual == expected


def short(value, limit: int = 300) -> str:
    """Return a value as text, cut to the limit with an ellipsis if it is longer."""
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[: limit - 1] + "…"


# ---------- tracks ----------

@dataclass
class Track:
    """One kind of project. `build(tier, domain, language)` returns the problem (with "reference" files);
    `run(runner, problem, files, tests)` returns one (passed, actual, error) per test plus printed output."""
    key: str
    domains: list[str]
    build: object
    run: object


TRACKS: dict[str, Track] = {}


def register(track: Track) -> None:
    """Register a project track (api, html, sql, ui and so on) so problems can be built for it."""
    TRACKS[track.key] = track


# technology -> (track, language the learner writes in, concepts per tier)
TECHS: dict[str, tuple[str, str, dict[int, list[str]]]] = {
    "nodejs": ("api", "javascript", {1: ["nodejs.express"], 2: ["nodejs.express", "nodejs.data"], 3: ["nodejs.express", "nodejs.data"]}),
    "rest-api": ("api", "python", {1: ["rest-api.http"], 2: ["rest-api.design", "rest-api.robustness"], 3: ["rest-api.robustness"]}),
    "fastapi": ("api", "python", {1: ["fastapi.routes"], 2: ["fastapi.routes", "fastapi.db"], 3: ["fastapi.deps"]}),
    "django": ("api", "python", {1: ["django.mvt"], 2: ["django.orm"], 3: ["django.mvt", "django.orm"]}),
    "auth": ("auth", "python", {1: ["auth.passwords"], 2: ["auth.tokens"], 3: ["auth.rbac"]}),
    "sql": ("sql", "sql", {1: ["sql.select"], 2: ["sql.joins", "sql.aggregation"], 3: ["sql.design"]}),
    "postgresql": ("sql", "sql", {1: ["postgresql.features"], 2: ["postgresql.features"], 3: ["postgresql.performance"]}),
    "mysql": ("sql", "sql", {1: ["mysql.features"], 2: ["mysql.features"], 3: ["mysql.features"]}),
    "react": ("ui", "javascript", {1: ["react.components"], 2: ["react.state", "react.data"], 3: ["react.state"]}),
    "vue": ("ui", "javascript", {1: ["vue.components"], 2: ["vue.components"], 3: ["vue.routing"]}),
    "angular": ("ui", "javascript", {1: ["angular.components"], 2: ["angular.components"], 3: ["angular.di"]}),
    "html-css": ("html", "html", {1: ["html-css.structure"], 2: ["html-css.structure"], 3: ["html-css.layout", "html-css.responsive"]}),
    "nextjs": ("fullstack", "javascript", {1: ["nextjs.routing"], 2: ["nextjs.server"], 3: ["nextjs.server", "nextjs.routing"]}),
}

# what the statement calls the stack, so a FastAPI learner reads "the handler FastAPI would call"
STACK_WORDS = {"nodejs": "Node.js", "rest-api": "REST", "fastapi": "FastAPI", "django": "Django", "auth": "authentication",
               "sql": "SQL", "postgresql": "PostgreSQL", "mysql": "MySQL", "react": "React", "vue": "Vue",
               "angular": "Angular", "html-css": "HTML & CSS", "nextjs": "Next.js"}


def _load_tracks() -> None:
    if not TRACKS:
        import importlib
        for name in ("api", "sqlproj", "ui", "html"):  # each registers its tracks
            importlib.import_module(f"app.core.projects.{name}")


def available(tech: str) -> bool:
    """Return True if multi-file projects exist for this technology."""
    return tech in TECHS


def build(tech: str, tier: int, domain: str) -> dict:
    """Build a project problem for a technology, tier and domain: statement, files, tests and the reference solution."""
    _load_tracks()
    track_key, language, concepts = TECHS[tech]
    track = TRACKS[track_key]
    p = track.build(tier, domain, language, tech)
    slug = f"{track_key}.{tier}.{domain}"
    p.update({"id": f"pj.{tech}.{slug}", "slug": slug, "source": "project", "track": track_key, "tier": tier,
              "domain": domain, "tech": tech, "difficulty": tier, "concepts": concepts[tier],
              "license": WRITTEN_BY, "pool": "assessment"})
    p["starter"] = join_files({f["name"]: f["starter"] for f in p["files"] if not f.get("readonly")})
    p.setdefault("run_language", language)
    for i, t in enumerate(p["tests"]):
        t.setdefault("hidden", False)
        t["index"] = i
    return p


def run_tests(runner: CodeRunner, problem: dict, code: str, include_hidden: bool = True) -> RunResult:
    """Run a learner's multi-file project against its tests through the track's runner and return the outcome of each
    test.
    """
    if len(code or "") > MAX_CODE_CHARS:
        raise Invalid("Code is too long")
    _load_tracks()
    tests = [t for t in problem["tests"] if include_hidden or not t.get("hidden")]
    files = split_files(code, problem)
    results, printed, crash = TRACKS[problem["track"]].run(runner, problem, files, tests)
    outcomes, status, first_error, error_type = [], "ok", None, None
    for i, (t, (passed, actual, error)) in enumerate(zip(tests, results)):
        if not passed and status == "ok":
            status = "runtime_error" if error else "wrong_answer"
        if error and not first_error:
            first_error = error
            m = re.match(r"(\w+(?:Error|Exception))\b", error)
            error_type = m.group(1) if m else None
        outcomes.append(TestOutcome(i, passed, bool(t.get("hidden")), t["input"], t["output"], actual, error))
    if crash and status == "ok":
        status = "runtime_error"
    if crash and not first_error:
        first_error = crash
    if error_type in ("SyntaxError", "IndentationError", "CompileError"):
        status = "compile_error"
    return RunResult(status=status, passed=sum(o.passed for o in outcomes), total=len(outcomes), tests=outcomes,
                     stdout=(printed or "")[-4000:], error=first_error, error_type=error_type)


# ---------- choosing three projects ----------

_VERIFIED: dict[str, bool] = {}


def verified(runner: CodeRunner, problem: dict) -> bool:
    """The reference solution passes every test through this runner (remembered per project)."""
    if problem["id"] not in _VERIFIED:
        try:
            r = run_tests(runner, problem, join_files(problem["reference"]))
            _VERIFIED[problem["id"]] = r.total > 0 and r.passed == r.total
        except Exception:  # noqa: BLE001 - a runner failure: try the next domain
            return False
    return _VERIFIED[problem["id"]]


@dataclass
class Choice:
    """The projects chosen for a stack assessment attempt, and notes about the choice."""
    problems: list[dict]
    notes: list[str]


def choose(runner: CodeRunner, tech: str, seen: list[str], rng: random.Random | None = None) -> Choice:
    """One project per tier: a domain the learner has not had first, then the one they had longest ago."""
    _load_tracks()
    rng = rng or random.Random()
    track = TRACKS[TECHS[tech][0]]
    out, notes = [], []
    for tier in (1, 2, 3):
        fresh = [d for d in track.domains if f"{track.key}.{tier}.{d}" not in seen]
        rng.shuffle(fresh)
        old = sorted((d for d in track.domains if f"{track.key}.{tier}.{d}" in seen),
                     key=lambda d: seen.index(f"{track.key}.{tier}.{d}"))
        for d in fresh + old:
            p = build(tech, tier, d)
            if verified(runner, p):
                out.append(p)
                if d not in fresh:
                    notes.append(f"You have had every {TIER_NAMES[tier].lower()} project for this stack; "
                                 f"this is the one you had longest ago.")
                break
    if len(out) < 3:
        raise Invalid("Couldn't prepare the project assessment for this stack. Try again in a moment.",
                      code="projects_unavailable")
    return Choice(out, notes)
