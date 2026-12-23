"""Backend projects: an HTTP API written as create_app() -> handle(request) -> response, without a framework.

Tracks "api" (Node.js, REST APIs, FastAPI, Django) and "auth" (Authentication & Authorization). Every test
starts a fresh app and sends a sequence of requests; each response is checked here on the server."""
from __future__ import annotations

import json

from app.core.projects import Track, register, short, subset
from app.core.projects.domains import DOMAINS, Domain
from app.core.projects.harness import JS_API, PY_API, execute, joined, missing

# ---------- tests: request steps and what each response must be ----------


def step(method: str, path: str, body=None, *, query=None, token: str | None = None, now: int | None = None,
         save: dict | None = None, status: int, expect_body=None, absent=(), length: int | None = None) -> dict:
    """Describe one HTTP request in an API test and the response it must get (status, body, saved values)."""
    req: dict = {"method": method, "path": path}
    if body is not None:
        req["body"] = body
    if query:
        req["query"] = query
    if token:
        req["headers"] = {"authorization": "Bearer {{" + token + "}}"}
    if now is not None:
        req["now"] = now
    s: dict = {"req": req, "expect": {"status": status}}
    if save:
        s["save"] = save
    if expect_body is not None:
        s["expect"]["body"] = expect_body
    if absent:
        s["expect"]["absent"] = list(absent)
    if length is not None:
        s["expect"]["length"] = length
    return s


def _describe_req(s: dict) -> str:
    r = s["req"]
    q = "?" + "&".join(f"{k}={v}" for k, v in r.get("query", {}).items()) if r.get("query") else ""
    line = f"{r['method']} {r['path']}{q}"
    if "body" in r:
        line += " " + json.dumps(r["body"], ensure_ascii=False)
    if r.get("headers"):
        auth = r["headers"]["authorization"]
        who = auth.split("{{")[1].rstrip("}").replace("_", " ") if "{{" in auth else None
        line += f"   [Authorization: Bearer <{who}>]" if who else f"   [Authorization: {auth}]"
    if "now" in r:
        line += f"   [now = {r['now']}]"
    return line


def _describe_expect(e: dict) -> str:
    text = str(e["status"])
    if "body" in e:
        text += " " + short(e["body"], 400)
    if e.get("length") is not None:
        text += f" (a list of {e['length']})"
    if e.get("absent"):
        text += f" (no {', '.join(e['absent'])} anywhere in the body)"
    return text


def case(name: str, steps: list[dict], hidden: bool = False) -> dict:
    """Make an API test case from its steps, with the readable input and expected output shown to the learner."""
    return {"name": name, "steps": steps, "hidden": hidden,
            "input": f"{name}\n" + "\n".join(_describe_req(s) for s in steps),
            "output": "\n".join(_describe_expect(s["expect"]) for s in steps)}


def _has_key(value, key: str) -> bool:
    if isinstance(value, dict):
        return key in value or any(_has_key(v, key) for v in value.values())
    if isinstance(value, list):
        return any(_has_key(v, key) for v in value)
    return False


def check_steps(test: dict, report: dict) -> tuple[bool, str | None, str | None]:
    """(passed, what happened, error) for one test from the driver's report."""
    if report.get("status") == "error" and len(report.get("steps", [])) < len(test["steps"]):
        n = len(report.get("steps", [])) + 1
        return False, None, f"{report.get('error')} (at step {n}: {_describe_req(test['steps'][n - 1])})"
    for n, (s, got) in enumerate(zip(test["steps"], report.get("steps", [])), 1):
        e = s["expect"]
        status, body = got.get("status"), got.get("body")
        wrong = status != e["status"]
        if not wrong and "body" in e:
            wrong = not subset(body, e["body"])
        if not wrong and e.get("length") is not None:
            wrong = not isinstance(body, list) or len(body) != e["length"]
        if not wrong and e.get("absent"):
            wrong = any(_has_key(body, k) for k in e["absent"])
        if wrong:
            return False, f"Step {n}: {_describe_req(s)}\nreturned {status} {short(body, 400)}", None
    return True, "\n".join(f"{g.get('status')} {short(g.get('body'), 160)}" for g in report.get("steps", [])), None


def run_api(runner, problem: dict, files: dict[str, str], tests: list[dict]):
    """Run the learner's API code against the test cases and return (results, printed output, crash text)."""
    language = problem["run_language"]
    order = [f["name"] for f in problem["files"]]
    program = joined(language, files, order) + (PY_API if language == "python" else JS_API)
    cases = [{"steps": [{k: v for k, v in s.items() if k != "expect"} for s in t["steps"]]} for t in tests]
    reports, printed, crash = execute(runner, language, program, cases)
    results = []
    for i, t in enumerate(tests):
        r = reports.get(i)
        results.append((False, None, missing(crash)) if r is None else check_steps(t, r))
    extra = "\n".join(r.get("printed", "") for r in reports.values() if r.get("printed")).strip()
    return results, "\n".join(x for x in (printed, extra) if x), crash if not reports else ""


# ---------- the "api" track: read-only, CRUD with validation, accounts with ownership ----------

def _err(field: str | None = None) -> dict:
    return {"error": "<str>", **({"field": field} if field else {})}


def api_tests(tier: int, d: Domain) -> list[dict]:
    """Return the test cases for the REST API project at this tier and domain."""
    E, base = d.entities, f"/{d.entities}"
    seed = [d.item(i, id=i + 1) for i in range(3)]
    if tier == 1:
        return [
            case("Health check", [step("GET", "/health", status=200, expect_body={"status": "ok"})]),
            case(f"List every {d.entity}", [step("GET", base, status=200, expect_body=seed)]),
            case(f"Get one {d.entity} by id", [step("GET", f"{base}/2", status=200, expect_body=seed[1])]),
            case("Unknown id is 404", [step("GET", f"{base}/99", status=404, expect_body=_err())], True),
            case("An id that is not a number is 404", [step("GET", f"{base}/abc", status=404, expect_body=_err())], True),
            case("Unknown path is 404", [step("GET", "/nothing", status=404, expect_body=_err())], True),
            case("A method the path doesn't support is 405",
                 [step("POST", base, d.item(3), status=405, expect_body=_err()),
                  step("DELETE", f"{base}/1", status=405, expect_body=_err())], True),
            case("The list is not changed by reading it",
                 [step("GET", f"{base}/1", status=200), step("GET", base, status=200, expect_body=seed)], True),
        ]
    if tier == 2:
        a, b = d.item(0), d.item(1)
        everything = [step("POST", base, d.item(i), status=201) for i in range(5)]
        matches = [d.item(i, id=i + 1) for i in range(5) if d.q.lower() in d.samples[i][0].lower()]
        return [
            case(f"Create a {d.entity}, then list", [step("POST", base, a, status=201, expect_body={"id": 1, **a}),
                                                    step("GET", base, status=200, expect_body=[{"id": 1, **a}])]),
            case("Ids count up from 1", [step("POST", base, a, status=201, expect_body={"id": 1}),
                                         step("POST", base, b, status=201, expect_body={"id": 2}),
                                         step("GET", f"{base}/2", status=200, expect_body={"id": 2, **b})]),
            case(f"Missing {d.f1} is 400", [step("POST", base, {d.f2: d.f2_example()}, status=400, expect_body=_err(d.f1)),
                                            step("GET", base, status=200, expect_body=[])]),
            case(f"Update a {d.entity}", [step("POST", base, a, status=201),
                                          step("PUT", f"{base}/1", b, status=200, expect_body={"id": 1, **b}),
                                          step("GET", f"{base}/1", status=200, expect_body={"id": 1, **b})]),
            case(f"Blank {d.f1} is 400", [step("POST", base, {d.f1: "   ", d.f2: d.f2_example()}, status=400,
                                               expect_body=_err(d.f1))], True),
            case(f"{d.f2} of the wrong type is 400", [step("POST", base, {d.f1: "Something", d.f2: d.bad_f2()}, status=400,
                                                         expect_body=_err(d.f2))], True),
            case(f"{d.f2} that breaks the rule is 400", [step("POST", base, {d.f1: "Something", d.f2: d.empty_f2()},
                                                             status=400, expect_body=_err(d.f2))], True),
            case("A body that is not an object is 400", [step("POST", base, ["not", "an", "object"], status=400,
                                                              expect_body=_err()),
                                                         step("GET", base, status=200, expect_body=[])], True),
            case("An invalid update changes nothing", [step("POST", base, a, status=201),
                                                      step("PUT", f"{base}/1", {d.f1: "", d.f2: d.f2_example()}, status=400,
                                                           expect_body=_err(d.f1)),
                                                      step("GET", f"{base}/1", status=200, expect_body={"id": 1, **a})], True),
            case("Updating an unknown id is 404", [step("PUT", f"{base}/7", a, status=404, expect_body=_err())], True),
            case(f"Delete a {d.entity}", [step("POST", base, a, status=201), step("DELETE", f"{base}/1", status=204),
                                          step("GET", f"{base}/1", status=404, expect_body=_err()),
                                          step("GET", base, status=200, expect_body=[]),
                                          step("DELETE", f"{base}/1", status=404, expect_body=_err())], True),
            case("Ids are never reused", [step("POST", base, a, status=201), step("POST", base, b, status=201),
                                          step("DELETE", f"{base}/2", status=204),
                                          step("POST", base, d.item(2), status=201, expect_body={"id": 3})], True),
            case(f"Search by {d.f1} with ?q= (any case)",
                 [*everything, step("GET", base, query={"q": d.q.upper()}, status=200, expect_body=matches)], True),
        ]
    # tier 3: accounts, tokens and ownership
    reg = lambda u, p="secret123": step("POST", "/register", {"username": u, "password": p}, status=201)  # noqa: E731
    login = lambda u, p="secret123": step("POST", "/login", {"username": u, "password": p}, status=200,  # noqa: E731
                                          save={f"{u}_token": "token"})
    a, b = d.item(0), d.item(1)
    return [
        case("Register and sign in", [
            step("POST", "/register", {"username": "alice", "password": "secret123"}, status=201,
                 expect_body={"id": 1, "username": "alice"}, absent=("password",)),
            step("POST", "/login", {"username": "alice", "password": "secret123"}, status=200,
                 expect_body={"token": "<str>"}, save={"alice_token": "token"}, absent=("password",))]),
        case("Bad username or password is 400", [
            step("POST", "/register", {"username": "a!", "password": "secret123"}, status=400, expect_body=_err("username")),
            step("POST", "/register", {"username": "alice", "password": "short"}, status=400, expect_body=_err("password"))]),
        case(f"{d.Entities} need a token", [
            step("GET", f"/{E}", status=401, expect_body=_err()),
            reg("alice"), login("alice"),
            step("GET", f"/{E}", status=200, token="alice_token", expect_body=[])]),
        case(f"Create a {d.entity} as its owner", [
            reg("alice"), login("alice"),
            step("POST", f"/{E}", a, token="alice_token", status=201, expect_body={"id": 1, **a, "owner": "alice"}),
            step("GET", f"/{E}", token="alice_token", status=200, expect_body=[{"id": 1, **a, "owner": "alice"}])]),
        case("A username is taken in any case", [reg("alice"), step("POST", "/register", {"username": "ALICE",
                                                                                         "password": "secret123"},
                                                                    status=409, expect_body=_err())], True),
        case("Wrong password or unknown user is 401", [
            reg("alice"),
            step("POST", "/login", {"username": "alice", "password": "wrong-pass"}, status=401, expect_body=_err()),
            step("POST", "/login", {"username": "nobody", "password": "secret123"}, status=401, expect_body=_err())], True),
        case("A made-up token is 401", [
            reg("alice"), login("alice"),
            {"req": {"method": "GET", "path": f"/{E}", "headers": {"authorization": "Bearer not-a-real-token"}},
             "expect": {"status": 401, "body": _err()}}], True),
        case(f"People see only their own {d.entities}", [
            reg("alice"), reg("bob"), login("alice"), login("bob"),
            step("POST", f"/{E}", a, token="alice_token", status=201),
            step("POST", f"/{E}", b, token="bob_token", status=201),
            step("GET", f"/{E}", token="bob_token", status=200, expect_body=[{"id": 2, **b, "owner": "bob"}]),
            step("GET", f"/{E}/1", token="bob_token", status=403, expect_body=_err()),
            step("PUT", f"/{E}/1", b, token="bob_token", status=403, expect_body=_err()),
            step("DELETE", f"/{E}/1", token="bob_token", status=403, expect_body=_err()),
            step("GET", f"/{E}/1", token="alice_token", status=200, expect_body={"id": 1, **a})], True),
        case("Validation still applies", [
            reg("alice"), login("alice"),
            step("POST", f"/{E}", {d.f1: "", d.f2: d.f2_example()}, token="alice_token", status=400, expect_body=_err(d.f1)),
            step("POST", f"/{E}", {d.f1: "Something", d.f2: d.bad_f2()}, token="alice_token", status=400,
                 expect_body=_err(d.f2))], True),
        case("The owner updates and deletes", [
            reg("alice"), login("alice"),
            step("POST", f"/{E}", a, token="alice_token", status=201),
            step("PUT", f"/{E}/1", b, token="alice_token", status=200, expect_body={"id": 1, **b, "owner": "alice"}),
            step("DELETE", f"/{E}/1", token="alice_token", status=204),
            step("GET", f"/{E}/1", token="alice_token", status=404, expect_body=_err())], True),
        case("Sign out ends the token", [
            reg("alice"), login("alice"),
            step("POST", "/logout", token="alice_token", status=204),
            step("GET", f"/{E}", token="alice_token", status=401, expect_body=_err())], True),
        case("Each sign-in gets its own token", [
            reg("alice"),
            step("POST", "/login", {"username": "alice", "password": "secret123"}, status=200, save={"first": "token"}),
            step("POST", "/login", {"username": "alice", "password": "secret123"}, status=200, save={"second": "token"}),
            step("POST", "/logout", token="first", status=204),
            step("GET", f"/{E}", token="second", status=200)], True),
    ]


# ---------- the "auth" track: sign-up and sign-in, sessions that expire and lock, roles ----------

# The first two auth projects have no domain data, so each domain is a different rule set instead
# (username and password lengths, token lifetime, lockout), and a retake still gets a new project.
AUTH_RULES = {
    "books": dict(umin=3, umax=20, pmin=8, ttl=3600, fails=5, lock=900),
    "products": dict(umin=4, umax=16, pmin=10, ttl=1800, fails=3, lock=600),
    "events": dict(umin=5, umax=24, pmin=12, ttl=7200, fails=4, lock=300),
    "courses": dict(umin=3, umax=15, pmin=9, ttl=2700, fails=5, lock=1200),
    "recipes": dict(umin=4, umax=20, pmin=8, ttl=5400, fails=3, lock=900),
    "movies": dict(umin=3, umax=12, pmin=11, ttl=900, fails=4, lock=600),
}
PW, NEW_PW = "longsecret123", "newpass456789"

def auth_tests(tier: int, d: Domain) -> list[dict]:
    """Return the test cases for the sign-up and sign-in project at this tier and domain."""
    v = AUTH_RULES[d.key]
    reg = lambda u, p=PW: step("POST", "/register", {"username": u, "password": p}, status=201)  # noqa: E731
    login = lambda u, p=PW, now=None: step("POST", "/login", {"username": u, "password": p}, now=now,  # noqa: E731
                                                    status=200, save={f"{u}_token": "token"})
    bad_login = lambda u, p, code, now=None: step("POST", "/login", {"username": u, "password": p}, now=now,  # noqa: E731
                                                  status=code, expect_body=_err())
    me = lambda who, code, now=None, body=None: step("GET", "/me", token=who, now=now, status=code,  # noqa: E731
                                                     expect_body=body if body is not None else (_err() if code >= 400 else None))
    if tier == 1:
        return [
            case("Register, sign in, read your profile", [
                step("POST", "/register", {"username": "alice", "password": PW}, status=201,
                     expect_body={"id": 1, "username": "alice"}, absent=("password",)),
                step("POST", "/login", {"username": "alice", "password": PW}, status=200,
                     expect_body={"token": "<str>"}, save={"alice_token": "token"}),
                me("alice_token", 200, body={"id": 1, "username": "alice"})]),
            case("Username rules", [
                step("POST", "/register", {"username": "ab", "password": PW}, status=400, expect_body=_err("username")),
                step("POST", "/register", {"username": "bad name", "password": PW}, status=400,
                     expect_body=_err("username"))]),
            case(f"A username longer than {v['umax']} characters is refused", [
                step("POST", "/register", {"username": "x" * (v["umax"] + 1), "password": PW}, status=400,
                     expect_body=_err("username")),
                step("POST", "/register", {"username": "x" * v["umax"], "password": PW}, status=201)], True),
            case(f"Password needs {v['pmin']} characters with a letter and a digit", [
                step("POST", "/register", {"username": "alice", "password": "a1" * ((v["pmin"] - 1) // 2) + "b"[: (v["pmin"] - 1) % 2]},
                     status=400, expect_body=_err("password")),
                step("POST", "/register", {"username": "alice", "password": "abcdefghijklmn"}, status=400,
                     expect_body=_err("password")),
                step("POST", "/register", {"username": "alice", "password": "12345678901234"}, status=400,
                     expect_body=_err("password")),
                step("POST", "/register", {"username": "alice", "password": "a1" * (v["pmin"] // 2) + "b"[: v["pmin"] % 2]},
                     status=201)], True),
            case("A username is taken in any case", [reg("alice"), step("POST", "/register",
                                                                        {"username": "Alice", "password": PW},
                                                                        status=409, expect_body=_err())], True),
            case("Wrong password and unknown user are both 401", [
                reg("alice"), bad_login("alice", PW + "x", 401), bad_login("brian", PW, 401)], True),
            case("The profile needs a valid token", [
                reg("alice"), step("GET", "/me", status=401, expect_body=_err()),
                {"req": {"method": "GET", "path": "/me", "headers": {"authorization": "Bearer nope"}},
                 "expect": {"status": 401, "body": _err()}}], True),
            case("Passwords never come back", [
                reg("alice"), login("alice"),
                step("GET", "/me", token="alice_token", status=200, expect_body={"username": "alice"},
                     absent=("password", "password_hash", "hash", "salt"))], True),
            case("Two people, two profiles", [
                reg("alice"), reg("brian"), login("brian"), me("brian_token", 200, body={"id": 2, "username": "brian"})], True),
            case("Unknown path is 404", [step("GET", "/nothing", status=404, expect_body=_err())], True),
        ]
    if tier == 2:
        ttl, fails, lock = v["ttl"], v["fails"], v["lock"]
        wrong = "wrong-pass1"
        return [
            case(f"A token works for {ttl} seconds", [
                reg("alice"), login("alice", now=1000), me("alice_token", 200, now=1000 + ttl - 1),
                me("alice_token", 401, now=1000 + ttl)]),
            case("Sign out ends the token", [
                reg("alice"), login("alice"), step("POST", "/logout", token="alice_token", status=204),
                me("alice_token", 401)]),
            case(f"{fails} wrong passwords lock the account for {lock} seconds", [
                reg("alice"), *[bad_login("alice", wrong, 401, now=100 + i) for i in range(fails)],
                bad_login("alice", PW, 429, now=100 + fails),
                bad_login("alice", PW, 429, now=100 + fails - 1 + lock - 1),
                login("alice", now=100 + fails - 1 + lock)]),
            case("A good sign-in resets the count", [
                reg("alice"), *[bad_login("alice", wrong, 401, now=10) for _ in range(fails - 1)],
                login("alice", now=11), *[bad_login("alice", wrong, 401, now=12) for _ in range(fails - 1)],
                login("alice", now=13)], True),
            case("Locking one account leaves the others", [
                reg("alice"), reg("brian"), *[bad_login("alice", wrong, 401, now=5) for _ in range(fails)],
                login("brian", now=6)], True),
            case("Change the password", [
                reg("alice"), login("alice"),
                step("POST", "/password", {"old_password": PW, "new_password": NEW_PW}, token="alice_token", status=204),
                bad_login("alice", PW, 401), login("alice", NEW_PW)], True),
            case("Changing the password signs out every session", [
                reg("alice"), login("alice"),
                step("POST", "/login", {"username": "alice", "password": PW}, status=200, save={"other": "token"}),
                step("POST", "/password", {"old_password": PW, "new_password": NEW_PW}, token="alice_token", status=204),
                me("other", 401), me("alice_token", 401)], True),
            case("The old password must be right and the new one must follow the rules", [
                reg("alice"), login("alice"),
                step("POST", "/password", {"old_password": "nope12345678", "new_password": NEW_PW}, token="alice_token",
                     status=403, expect_body=_err()),
                step("POST", "/password", {"old_password": PW, "new_password": "short1"}, token="alice_token",
                     status=400, expect_body=_err("new_password")),
                login("alice")], True),
            case("Changing the password needs a token", [
                reg("alice"), step("POST", "/password", {"old_password": PW, "new_password": NEW_PW},
                                   status=401, expect_body=_err())], True),
        ]
    # tier 3: roles
    base, a, b = f"/{d.entities}", d.item(0), d.item(1)
    users = [reg("admin1"), reg("edith"), reg("vivek"), login("admin1"), login("edith"), login("vivek")]
    make_editor = step("PATCH", "/users/2", {"role": "editor"}, token="admin1_token", status=200,
                       expect_body={"id": 2, "username": "edith", "role": "editor"})
    return [
        case("The first account is the admin, the rest are viewers", [
            step("POST", "/register", {"username": "admin1", "password": PW}, status=201,
                 expect_body={"id": 1, "username": "admin1", "role": "admin"}),
            step("POST", "/register", {"username": "edith", "password": PW}, status=201,
                 expect_body={"id": 2, "username": "edith", "role": "viewer"}),
            login("edith"), me("edith_token", 200, body={"username": "edith", "role": "viewer"})]),
        case("Only an admin lists users", [
            *users,
            step("GET", "/users", token="admin1_token", status=200,
                 expect_body=[{"id": 1, "username": "admin1", "role": "admin"}, {"id": 2, "username": "edith", "role": "viewer"},
                              {"id": 3, "username": "vivek", "role": "viewer"}], absent=("password",)),
            step("GET", "/users", token="vivek_token", status=403, expect_body=_err()),
            step("GET", "/users", status=401, expect_body=_err())]),
        case(f"Editors create {d.entities}, viewers only read", [
            *users, make_editor,
            step("POST", base, a, token="edith_token", status=201, expect_body={"id": 1, **a}),
            step("POST", base, b, token="vivek_token", status=403, expect_body=_err()),
            step("GET", base, token="vivek_token", status=200, expect_body=[{"id": 1, **a}])]),
        case("A new role applies to tokens already given out", [
            *users, step("POST", base, a, token="edith_token", status=403, expect_body=_err()), make_editor,
            step("POST", base, a, token="edith_token", status=201)], True),
        case("Only an admin deletes", [
            *users, make_editor, step("POST", base, a, token="edith_token", status=201),
            step("DELETE", f"{base}/1", token="edith_token", status=403, expect_body=_err()),
            step("DELETE", f"{base}/1", token="admin1_token", status=204),
            step("GET", f"{base}/1", token="vivek_token", status=404, expect_body=_err())], True),
        case("Editors update", [
            *users, make_editor, step("POST", base, a, token="admin1_token", status=201),
            step("PUT", f"{base}/1", b, token="edith_token", status=200, expect_body={"id": 1, **b}),
            step("PUT", f"{base}/1", a, token="vivek_token", status=403, expect_body=_err())], True),
        case("Role changes are checked", [
            *users,
            step("PATCH", "/users/2", {"role": "owner"}, token="admin1_token", status=400, expect_body=_err("role")),
            step("PATCH", "/users/9", {"role": "editor"}, token="admin1_token", status=404, expect_body=_err()),
            step("PATCH", "/users/3", {"role": "admin"}, token="edith_token", status=403, expect_body=_err())], True),
        case("The last admin can't be demoted", [
            *users,
            step("PATCH", "/users/1", {"role": "viewer"}, token="admin1_token", status=409, expect_body=_err()),
            step("PATCH", "/users/3", {"role": "admin"}, token="admin1_token", status=200),
            step("PATCH", "/users/1", {"role": "viewer"}, token="admin1_token", status=200,
                 expect_body={"id": 1, "role": "viewer"}),
            step("GET", "/users", token="admin1_token", status=403, expect_body=_err())], True),
        case(f"{d.Entities} are validated and need a token", [
            *users, step("GET", base, status=401, expect_body=_err()),
            step("POST", base, {d.f1: "", d.f2: d.f2_example()}, token="admin1_token", status=400, expect_body=_err(d.f1))],
             True),
    ]


# ---------- statements ----------

PROTOCOL = """**How your app is called.** `{create}` returns a function `handle(request)`. Every test creates a fresh app,
so keep the data inside it (not in globals). A request is

```
{{"method": "GET", "path": "/{entities}/2", "query": {{}}, "headers": {{}}, "body": null, "now": 0}}
```

`path` has no query string (that is in `query`), header names are lower case (`authorization`), `body` is the
parsed JSON (or null) and `now` is the time in seconds. Return `{{"status": 200, "body": <any JSON value>}}`.
Every error response has a body like `{{"error": "what went wrong"}}`; validation errors also name the field:
`{{"error": "...", "field": "{f1}"}}`."""

NO_FRAMEWORK = ("The test runner has only the standard library, so this is written without {framework}: you write "
                "the request handler that {framework} would call for you. Your files are joined into one program in "
                "the order shown, so names from one file can be used in the next without importing them.")


def _framework(tech: str) -> str:
    return {"nodejs": "Express", "fastapi": "FastAPI", "django": "Django", "rest-api": "a web framework",
            "auth": "a web framework", "nextjs": "Next.js"}.get(tech, "a framework")


def _rules(d: Domain) -> str:
    return (f"- `{d.f1}`: a non-empty string (not only spaces) of at most 100 characters\n"
            f"- `{d.f2}`: {d.f2_rule()}")


def api_statement(tier: int, d: Domain, language: str, tech: str) -> tuple[str, str, str]:
    """Write the problem statement (title, text, rules) for the REST API project at this tier."""
    create = "create_app()" if language == "python" else "createApp()"
    proto = PROTOCOL.format(create=create, entities=d.entities, f1=d.f1)
    intro = NO_FRAMEWORK.format(framework=_framework(tech))
    item = f'{{"id": 1, "{d.f1}": ..., "{d.f2}": ...}}'
    if tier == 1:
        title = f"{d.Entities} API (read only)"
        body = f"""Build a small read-only API for {d.entities}. The {d.entities} to serve are given in `SEED`; their ids
are 1, 2, 3 in that order.

- `GET /health` returns `200` with `{{"status": "ok"}}`
- `GET /{d.entities}` returns `200` with every {d.entity} as `{item}`, in id order
- `GET /{d.entities}/<id>` returns `200` with that {d.entity}, or `404` when there is no such id (also when the id is not a number)
- any other path returns `404`; a method a path doesn't support (`POST /{d.entities}`, `DELETE /{d.entities}/1`) returns `405`

{proto}

{intro}"""
    elif tier == 2:
        title = f"{d.Entities} API with validation"
        body = f"""Build a create-read-update-delete API for {d.entities}. It starts empty; ids count up from 1 and are never reused.

- `POST /{d.entities}` with `{{"{d.f1}": ..., "{d.f2}": ...}}` creates a {d.entity}: `201` with `{item}`
- `GET /{d.entities}` lists them in id order; `GET /{d.entities}?q=word` keeps only those whose `{d.f1}` contains the word, in any case
- `GET /{d.entities}/<id>` returns one; `PUT /{d.entities}/<id>` replaces both fields (`200` with the {d.entity}); `DELETE /{d.entities}/<id>` returns `204` with body `null`
- an unknown id is `404`, for reading, updating and deleting

**Validation** (for create and update; a failed update changes nothing). A body that is not an object is `400`.
{_rules(d)}

A broken rule is `400` with `{{"error": "...", "field": "<the field>"}}`; when both are wrong, report `{d.f1}`.

{proto}

{intro}"""
    else:
        title = f"{d.Entities} API with accounts"
        body = f"""Build an API where people register, sign in and keep their own {d.entities}.

**Accounts**
- `POST /register` with `{{"username": ..., "password": ...}}`: `201` with `{{"id": 1, "username": "alice"}}`. The username is 3 to 20 letters, digits or `_` (`400`, field `username`); the password has at least 8 characters (`400`, field `password`); a username taken in any case is `409`.
- `POST /login` with the same fields: `200` with `{{"token": "..."}}`, a new random token for every sign-in. A wrong password or unknown user is `401`.
- `POST /logout` with the token: `204`, and that token stops working.
- Store passwords as a salted hash ({'`hashlib.pbkdf2_hmac`' if language == 'python' else '`crypto.pbkdf2Sync`'} with a random salt; 1,000 iterations is enough here because the tests have 2 seconds), never as plain text, and never return them.

**{d.Entities}** need the header `authorization: Bearer <token>`; without a valid token they are `401`.
- `POST /{d.entities}` creates one owned by the caller: `201` with `{{"id": 1, "{d.f1}": ..., "{d.f2}": ..., "owner": "alice"}}`
- `GET /{d.entities}` lists only the caller's own, in id order (`?q=` is not needed here)
- `GET`, `PUT`, `DELETE /{d.entities}/<id>`: `404` when there is no such id, `403` when it belongs to someone else; otherwise as a normal API (`PUT` returns `200`, `DELETE` returns `204`)
- Ids count up from 1 across everyone's {d.entities}. Validation as before:
{_rules(d)}

{proto}

{intro}"""
    return title, body, _formats(tier, language)


def auth_statement(tier: int, d: Domain, language: str, tech: str) -> tuple[str, str, str]:
    """Write the problem statement (title, text, rules) for the sign-up and sign-in project at this tier."""
    proto = PROTOCOL.format(create="create_app()", entities="me", f1="username")
    intro = NO_FRAMEWORK.format(framework=_framework(tech))
    v = AUTH_RULES[d.key] if tier < 3 else AUTH_RULES["books"]
    rules = (f"- username: {v['umin']} to {v['umax']} letters, digits or `_` (`400`, field `username`); taken in any case is `409`\n"
             f"- password: at least {v['pmin']} characters with at least one letter and one digit (`400`, field `password`)")
    hashing = ("Store passwords only as a salted hash (`hashlib.pbkdf2_hmac` with a random salt from `secrets`; 1,000 "
               "iterations is enough here because the tests have 2 seconds) and never return them in any response.")
    if tier == 1:
        title = "Sign-up and sign-in service"
        body = f"""Build the account part of an application.

- `POST /register` with `{{"username": ..., "password": ...}}`: `201` with `{{"id": 1, "username": "alice"}}` (ids count up from 1)
{rules}
- `POST /login`: `200` with `{{"token": "..."}}` (a new random token each time, e.g. `secrets.token_hex`); a wrong password and an unknown user are both `401`, with the same message
- `GET /me` with the header `authorization: Bearer <token>`: `200` with `{{"id": 1, "username": "alice"}}`; no or a wrong token is `401`
- any other path is `404`

{hashing}

{proto}

{intro}"""
    elif tier == 2:
        title = "Sessions that expire and lock"
        body = f"""Build sign-in with real session rules. Register (`201` with `{{"id", "username"}}`), login (`200` with
`{{"token"}}`, `401` when wrong) and `GET /me` (`200` with `{{"id", "username"}}`, `401` without a valid token) work as in a
normal sign-up service, with these account rules:
{rules}

On top of that:

- **Expiry**: a token works until {v['ttl']} seconds after the sign-in that made it (use `request["now"]`): at `now >= login time + {v['ttl']}` it is `401`.
- **Sign out**: `POST /logout` with the token returns `204`; the token stops working.
- **Lockout**: {v['fails']} wrong passwords in a row for a username lock it for {v['lock']} seconds from the last of them (locked while `now < that time + {v['lock']}`). While locked, `POST /login` returns `429`, even with the right password. A successful sign-in resets the count. Other accounts are not affected.
- **Change password**: `POST /password` with the token and `{{"old_password": ..., "new_password": ...}}`: a wrong old password is `403`, a new password that breaks the rules is `400` (field `new_password`), success is `204` and ends every session of that user (all their tokens).

{hashing}

{proto}

{intro}"""
    else:
        title = f"Roles and permissions for {d.entities}"
        body = f"""Build sign-up and sign-in with roles, and an API for {d.entities} that respects them.

- `POST /register` (username and password rules as usual: `400` with the field, `409` when taken): `201` with `{{"id": 1, "username": "...", "role": "admin"}}`. The **first** account is `admin`, every later one is `viewer`.
- `POST /login`: `200` with `{{"token": "..."}}`, `401` when wrong. `GET /me` returns `{{"id", "username", "role"}}`.
- `GET /users`: admins only, every user as `{{"id", "username", "role"}}` in id order.
- `PATCH /users/<id>` with `{{"role": "admin" | "editor" | "viewer"}}`: admins only; another role is `400` (field `role`), an unknown id `404`; demoting the last admin is `409`. Returns `200` with the user. A new role applies at once, also to tokens already given out.

**{d.Entities}** (`{{"id", "{d.f1}", "{d.f2}"}}`, ids from 1): everyone signed in may `GET /{d.entities}` and `GET /{d.entities}/<id>`; editors and admins may `POST` (`201`) and `PUT` (`200`); only admins may `DELETE` (`204`). Validation:
{_rules(d)}

Without a valid token: `401`. Signed in without the right role: `403`. Unknown id: `404`.

{hashing}

{proto}

{intro}"""
    return title, body, _formats(tier, language)


def _formats(tier: int, language: str) -> str:
    return ("Each test starts a fresh app and sends the requests shown, in order; a value written `{{name}}` "
            "is the one saved from an earlier response (such as a token).")


# ---------- starters and references ----------

def _py_config(d: Domain, seed: bool) -> str:
    lines = [f'ENTITY = "{d.Entity}"', f'ENTITIES = "{d.entities}"', f'F1 = "{d.f1}"', f'F2 = "{d.f2}"', f'KIND = "{d.kind}"']
    if seed:
        lines.append("SEED = [\n" + "".join(f"    {json.dumps(d.item(i), ensure_ascii=False)},\n" for i in range(3)) + "]")
    return "\n".join(lines)


def _js_config(d: Domain, seed: bool) -> str:
    lines = [f'const ENTITY = "{d.Entity}";', f'const ENTITIES = "{d.entities}";', f'const F1 = "{d.f1}";',
             f'const F2 = "{d.f2}";', f'const KIND = "{d.kind}";']
    if seed:
        lines.append("const SEED = [\n" + "".join(f"  {json.dumps(d.item(i), ensure_ascii=False)},\n" for i in range(3)) + "];")
    return "\n".join(lines)


PY_REF_COMMON = r'''
import hashlib
import re
import secrets


def err(status, message, field=None):
    body = {"error": message}
    if field:
        body["field"] = field
    return {"status": status, "body": body}


def invalid(body):
    if not isinstance(body, dict):
        return err(400, "Send a JSON object")
    v = body.get(F1)
    if not isinstance(v, str) or not v.strip() or len(v) > 100:
        return err(400, F1 + " is required", F1)
    w = body.get(F2)
    if KIND == "text":
        if not isinstance(w, str) or not w.strip() or len(w) > 100:
            return err(400, F2 + " is required", F2)
    elif isinstance(w, bool) or not isinstance(w, (int, float)) or w < 0:
        return err(400, F2 + " must be a number of 0 or more", F2)
    return None


def parts(request):
    return [p for p in request["path"].split("/") if p]


def make_hash(password, salt=None):
    salt = salt or secrets.token_hex(8)
    return salt, hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 1000).hex()
'''

PY_REF = {
    ("api", 1): r'''
def create_app():
    items = [{"id": i + 1, **x} for i, x in enumerate(SEED)]

    def handle(request):
        method, p = request["method"], parts(request)
        if p == ["health"]:
            return {"status": 200, "body": {"status": "ok"}} if method == "GET" else err(405, "Method not allowed")
        if p and p[0] == ENTITIES and len(p) <= 2:
            if method != "GET":
                return err(405, "Method not allowed")
            if len(p) == 1:
                return {"status": 200, "body": [dict(x) for x in items]}
            found = next((x for x in items if str(x["id"]) == p[1]), None)
            return {"status": 200, "body": dict(found)} if found else err(404, ENTITY + " not found")
        return err(404, "Not found")
    return handle
''',
    ("api", 2): r'''
def create_app():
    items, counter = {}, [0]

    def handle(request):
        method, p, body = request["method"], parts(request), request.get("body")
        if not p or p[0] != ENTITIES or len(p) > 2:
            return err(404, "Not found")
        if len(p) == 1:
            if method == "GET":
                q = str(request["query"].get("q", "")).lower()
                return {"status": 200, "body": [dict(x) for x in items.values() if q in x[F1].lower()]}
            if method == "POST":
                bad = invalid(body)
                if bad:
                    return bad
                counter[0] += 1
                items[counter[0]] = {"id": counter[0], F1: body[F1], F2: body[F2]}
                return {"status": 201, "body": dict(items[counter[0]])}
            return err(405, "Method not allowed")
        item = items.get(int(p[1])) if p[1].isdigit() else None
        if item is None:
            return err(404, ENTITY + " not found")
        if method == "GET":
            return {"status": 200, "body": dict(item)}
        if method == "PUT":
            bad = invalid(body)
            if bad:
                return bad
            item.update({F1: body[F1], F2: body[F2]})
            return {"status": 200, "body": dict(item)}
        if method == "DELETE":
            del items[item["id"]]
            return {"status": 204, "body": None}
        return err(405, "Method not allowed")
    return handle
''',
    ("api", 3): r'''
def create_app():
    users, tokens, items, counter = {}, {}, {}, [0]

    def caller(request):
        h = request["headers"].get("authorization", "")
        return tokens.get(h[7:]) if h.startswith("Bearer ") else None

    def handle(request):
        method, p, body = request["method"], parts(request), request.get("body")
        if p == ["register"] and method == "POST":
            body = body if isinstance(body, dict) else {}
            name, pw = body.get("username"), body.get("password")
            if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_]{3,20}", name):
                return err(400, "Username must be 3 to 20 letters, digits or _", "username")
            if not isinstance(pw, str) or len(pw) < 8:
                return err(400, "Password must have at least 8 characters", "password")
            if name.lower() in users:
                return err(409, "Username is taken")
            salt, digest = make_hash(pw)
            users[name.lower()] = {"id": len(users) + 1, "username": name, "salt": salt, "hash": digest}
            return {"status": 201, "body": {"id": users[name.lower()]["id"], "username": name}}
        if p == ["login"] and method == "POST":
            body = body if isinstance(body, dict) else {}
            u = users.get(str(body.get("username", "")).lower())
            if not u or make_hash(str(body.get("password", "")), u["salt"])[1] != u["hash"]:
                return err(401, "Wrong username or password")
            t = secrets.token_hex(16)
            tokens[t] = u["username"]
            return {"status": 200, "body": {"token": t}}
        me = caller(request)
        if p == ["logout"] and method == "POST":
            if not me:
                return err(401, "Sign in first")
            tokens.pop(request["headers"]["authorization"][7:], None)
            return {"status": 204, "body": None}
        if not p or p[0] != ENTITIES or len(p) > 2:
            return err(404, "Not found")
        if not me:
            return err(401, "Sign in first")
        if len(p) == 1:
            if method == "GET":
                return {"status": 200, "body": [dict(x) for x in items.values() if x["owner"] == me]}
            if method == "POST":
                bad = invalid(body)
                if bad:
                    return bad
                counter[0] += 1
                items[counter[0]] = {"id": counter[0], F1: body[F1], F2: body[F2], "owner": me}
                return {"status": 201, "body": dict(items[counter[0]])}
            return err(405, "Method not allowed")
        item = items.get(int(p[1])) if p[1].isdigit() else None
        if item is None:
            return err(404, ENTITY + " not found")
        if item["owner"] != me:
            return err(403, "Not yours")
        if method == "GET":
            return {"status": 200, "body": dict(item)}
        if method == "PUT":
            bad = invalid(body)
            if bad:
                return bad
            item.update({F1: body[F1], F2: body[F2]})
            return {"status": 200, "body": dict(item)}
        if method == "DELETE":
            del items[item["id"]]
            return {"status": 204, "body": None}
        return err(405, "Method not allowed")
    return handle
''',
    ("auth", 1): r'''
def password_problem(pw):
    if not isinstance(pw, str) or len(pw) < PMIN or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        return "Password is too weak"
    return None


def username_problem(name):
    return not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_]+", name) or not UMIN <= len(name) <= UMAX


def create_app():
    users, tokens = {}, {}

    def handle(request):
        method, p = request["method"], parts(request)
        body = request.get("body") if isinstance(request.get("body"), dict) else {}
        if p == ["register"] and method == "POST":
            name, pw = body.get("username"), body.get("password")
            if username_problem(name):
                return err(400, "Username breaks the rules", "username")
            if password_problem(pw):
                return err(400, password_problem(pw), "password")
            if name.lower() in users:
                return err(409, "Username is taken")
            salt, digest = make_hash(pw)
            users[name.lower()] = {"id": len(users) + 1, "username": name, "salt": salt, "hash": digest}
            return {"status": 201, "body": {"id": len(users), "username": name}}
        if p == ["login"] and method == "POST":
            u = users.get(str(body.get("username", "")).lower())
            if not u or make_hash(str(body.get("password", "")), u["salt"])[1] != u["hash"]:
                return err(401, "Wrong username or password")
            t = secrets.token_hex(16)
            tokens[t] = u
            return {"status": 200, "body": {"token": t}}
        if p == ["me"] and method == "GET":
            h = request["headers"].get("authorization", "")
            u = tokens.get(h[7:]) if h.startswith("Bearer ") else None
            if not u:
                return err(401, "Sign in first")
            return {"status": 200, "body": {"id": u["id"], "username": u["username"]}}
        return err(404, "Not found")
    return handle
''',
    ("auth", 2): r'''
def password_problem(pw):
    if not isinstance(pw, str) or len(pw) < PMIN or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        return "Password is too weak"
    return None


def username_problem(name):
    return not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_]+", name) or not UMIN <= len(name) <= UMAX


def create_app():
    users, tokens = {}, {}

    def session(request):
        h = request["headers"].get("authorization", "")
        t = h[7:] if h.startswith("Bearer ") else None
        s = tokens.get(t)
        if not s or request["now"] >= s["at"] + TOKEN_SECONDS:
            return None, None
        return t, s["user"]

    def handle(request):
        method, p, now = request["method"], parts(request), request["now"]
        body = request.get("body") if isinstance(request.get("body"), dict) else {}
        if p == ["register"] and method == "POST":
            name, pw = body.get("username"), body.get("password")
            if username_problem(name):
                return err(400, "Username breaks the rules", "username")
            if password_problem(pw):
                return err(400, password_problem(pw), "password")
            if name.lower() in users:
                return err(409, "Username is taken")
            salt, digest = make_hash(pw)
            users[name.lower()] = {"id": len(users) + 1, "username": name, "salt": salt, "hash": digest,
                                   "fails": 0, "locked_until": 0}
            return {"status": 201, "body": {"id": len(users), "username": name}}
        if p == ["login"] and method == "POST":
            u = users.get(str(body.get("username", "")).lower())
            if u and now < u["locked_until"]:
                return err(429, "Too many wrong passwords. Try again later.")
            if not u or make_hash(str(body.get("password", "")), u["salt"])[1] != u["hash"]:
                if u:
                    u["fails"] += 1
                    if u["fails"] >= MAX_FAILS:
                        u["fails"], u["locked_until"] = 0, now + LOCK_SECONDS
                return err(401, "Wrong username or password")
            u["fails"] = 0
            t = secrets.token_hex(16)
            tokens[t] = {"user": u, "at": now}
            return {"status": 200, "body": {"token": t}}
        t, u = session(request)
        if p == ["me"] and method == "GET":
            return {"status": 200, "body": {"id": u["id"], "username": u["username"]}} if u else err(401, "Sign in first")
        if p == ["logout"] and method == "POST":
            if not u:
                return err(401, "Sign in first")
            tokens.pop(t, None)
            return {"status": 204, "body": None}
        if p == ["password"] and method == "POST":
            if not u:
                return err(401, "Sign in first")
            if make_hash(str(body.get("old_password", "")), u["salt"])[1] != u["hash"]:
                return err(403, "The old password is wrong")
            if password_problem(body.get("new_password")):
                return err(400, password_problem(body.get("new_password")), "new_password")
            u["salt"], u["hash"] = make_hash(body["new_password"])
            for k in [k for k, s in tokens.items() if s["user"] is u]:
                del tokens[k]
            return {"status": 204, "body": None}
        return err(404, "Not found")
    return handle
''',
    ("auth", 3): r'''
ROLES = ("admin", "editor", "viewer")


def create_app():
    users, tokens, items, counter = [], {}, {}, [0]

    def handle(request):
        method, p = request["method"], parts(request)
        raw = request.get("body")
        body = raw if isinstance(raw, dict) else {}
        if p == ["register"] and method == "POST":
            name, pw = body.get("username"), body.get("password")
            if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_]{3,20}", name):
                return err(400, "Username must be 3 to 20 letters, digits or _", "username")
            if not isinstance(pw, str) or len(pw) < 8 or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
                return err(400, "Password needs 8 characters with a letter and a digit", "password")
            if any(u["username"].lower() == name.lower() for u in users):
                return err(409, "Username is taken")
            salt, digest = make_hash(pw)
            u = {"id": len(users) + 1, "username": name, "role": "viewer" if users else "admin", "salt": salt, "hash": digest}
            users.append(u)
            return {"status": 201, "body": public(u)}
        if p == ["login"] and method == "POST":
            u = next((x for x in users if x["username"].lower() == str(body.get("username", "")).lower()), None)
            if not u or make_hash(str(body.get("password", "")), u["salt"])[1] != u["hash"]:
                return err(401, "Wrong username or password")
            t = secrets.token_hex(16)
            tokens[t] = u
            return {"status": 200, "body": {"token": t}}
        h = request["headers"].get("authorization", "")
        me = tokens.get(h[7:]) if h.startswith("Bearer ") else None
        known = p in (["me"], ["users"]) or (len(p) == 2 and p[0] == "users") or (p and p[0] == ENTITIES and len(p) <= 2)
        if not known:
            return err(404, "Not found")
        if not me:
            return err(401, "Sign in first")
        if p == ["me"]:
            return {"status": 200, "body": public(me)}
        if p[0] == "users":
            if me["role"] != "admin":
                return err(403, "Admins only")
            if len(p) == 1:
                return {"status": 200, "body": [public(u) for u in users]}
            target = next((u for u in users if str(u["id"]) == p[1]), None)
            if body.get("role") not in ROLES:
                return err(400, "Role must be admin, editor or viewer", "role")
            if target is None:
                return err(404, "User not found")
            admins = [u for u in users if u["role"] == "admin"]
            if target["role"] == "admin" and body["role"] != "admin" and len(admins) == 1:
                return err(409, "The last admin can't be demoted")
            target["role"] = body["role"]
            return {"status": 200, "body": public(target)}
        can_write, can_delete = me["role"] in ("admin", "editor"), me["role"] == "admin"
        if len(p) == 1:
            if method == "GET":
                return {"status": 200, "body": [dict(x) for x in items.values()]}
            if method == "POST":
                if not can_write:
                    return err(403, "Editors and admins only")
                bad = invalid(raw)
                if bad:
                    return bad
                counter[0] += 1
                items[counter[0]] = {"id": counter[0], F1: raw[F1], F2: raw[F2]}
                return {"status": 201, "body": dict(items[counter[0]])}
            return err(405, "Method not allowed")
        item = items.get(int(p[1])) if p[1].isdigit() else None
        if method == "GET":
            return {"status": 200, "body": dict(item)} if item else err(404, ENTITY + " not found")
        if method == "PUT":
            if not can_write:
                return err(403, "Editors and admins only")
            if item is None:
                return err(404, ENTITY + " not found")
            bad = invalid(raw)
            if bad:
                return bad
            item.update({F1: raw[F1], F2: raw[F2]})
            return {"status": 200, "body": dict(item)}
        if method == "DELETE":
            if not can_delete:
                return err(403, "Admins only")
            if item is None:
                return err(404, ENTITY + " not found")
            del items[item["id"]]
            return {"status": 204, "body": None}
        return err(405, "Method not allowed")
    return handle


def public(u):
    return {"id": u["id"], "username": u["username"], "role": u["role"]}
''',
}

JS_REF_COMMON = r'''
const crypto = require("crypto");

function err(status, message, field) {
  return { status, body: field ? { error: message, field } : { error: message } };
}

function invalid(body) {
  if (!body || typeof body !== "object" || Array.isArray(body)) return err(400, "Send a JSON object");
  const v = body[F1];
  if (typeof v !== "string" || !v.trim() || v.length > 100) return err(400, F1 + " is required", F1);
  const w = body[F2];
  if (KIND === "text") {
    if (typeof w !== "string" || !w.trim() || w.length > 100) return err(400, F2 + " is required", F2);
  } else if (typeof w !== "number" || !Number.isFinite(w) || w < 0) {
    return err(400, F2 + " must be a number of 0 or more", F2);
  }
  return null;
}

const parts = (request) => request.path.split("/").filter(Boolean);
const copy = (x) => ({ ...x });

function makeHash(password, salt) {
  salt = salt || crypto.randomBytes(8).toString("hex");
  return [salt, crypto.pbkdf2Sync(String(password), salt, 1000, 32, "sha256").toString("hex")];
}
'''

JS_REF = {
    1: r'''
function createApp() {
  const items = SEED.map((x, i) => ({ id: i + 1, ...x }));
  return function handle(request) {
    const { method } = request;
    const p = parts(request);
    if (p.length === 1 && p[0] === "health") return method === "GET" ? { status: 200, body: { status: "ok" } } : err(405, "Method not allowed");
    if (p[0] === ENTITIES && p.length <= 2) {
      if (method !== "GET") return err(405, "Method not allowed");
      if (p.length === 1) return { status: 200, body: items.map(copy) };
      const found = items.find((x) => String(x.id) === p[1]);
      return found ? { status: 200, body: copy(found) } : err(404, ENTITY + " not found");
    }
    return err(404, "Not found");
  };
}
''',
    2: r'''
function createApp() {
  const items = new Map();
  let counter = 0;
  return function handle(request) {
    const { method, body } = request;
    const p = parts(request);
    if (p[0] !== ENTITIES || p.length > 2) return err(404, "Not found");
    if (p.length === 1) {
      if (method === "GET") {
        const q = String(request.query.q || "").toLowerCase();
        return { status: 200, body: [...items.values()].filter((x) => x[F1].toLowerCase().includes(q)).map(copy) };
      }
      if (method === "POST") {
        const bad = invalid(body);
        if (bad) return bad;
        counter += 1;
        items.set(counter, { id: counter, [F1]: body[F1], [F2]: body[F2] });
        return { status: 201, body: copy(items.get(counter)) };
      }
      return err(405, "Method not allowed");
    }
    const item = /^\d+$/.test(p[1]) ? items.get(Number(p[1])) : undefined;
    if (!item) return err(404, ENTITY + " not found");
    if (method === "GET") return { status: 200, body: copy(item) };
    if (method === "PUT") {
      const bad = invalid(body);
      if (bad) return bad;
      Object.assign(item, { [F1]: body[F1], [F2]: body[F2] });
      return { status: 200, body: copy(item) };
    }
    if (method === "DELETE") { items.delete(item.id); return { status: 204, body: null }; }
    return err(405, "Method not allowed");
  };
}
''',
    3: r'''
function createApp() {
  const users = new Map(), tokens = new Map(), items = new Map();
  let counter = 0;
  return function handle(request) {
    const { method } = request;
    const body = request.body;
    const p = parts(request);
    const fields = body && typeof body === "object" && !Array.isArray(body) ? body : {};
    if (p.join("/") === "register" && method === "POST") {
      const name = fields.username, pw = fields.password;
      if (typeof name !== "string" || !/^[A-Za-z0-9_]{3,20}$/.test(name)) return err(400, "Username must be 3 to 20 letters, digits or _", "username");
      if (typeof pw !== "string" || pw.length < 8) return err(400, "Password must have at least 8 characters", "password");
      if (users.has(name.toLowerCase())) return err(409, "Username is taken");
      const [salt, hash] = makeHash(pw);
      const u = { id: users.size + 1, username: name, salt, hash };
      users.set(name.toLowerCase(), u);
      return { status: 201, body: { id: u.id, username: name } };
    }
    if (p.join("/") === "login" && method === "POST") {
      const u = users.get(String(fields.username || "").toLowerCase());
      if (!u || makeHash(fields.password || "", u.salt)[1] !== u.hash) return err(401, "Wrong username or password");
      const t = crypto.randomBytes(16).toString("hex");
      tokens.set(t, u.username);
      return { status: 200, body: { token: t } };
    }
    const h = request.headers.authorization || "";
    const token = h.startsWith("Bearer ") ? h.slice(7) : null;
    const me = token ? tokens.get(token) : undefined;
    if (p.join("/") === "logout" && method === "POST") {
      if (!me) return err(401, "Sign in first");
      tokens.delete(token);
      return { status: 204, body: null };
    }
    if (p[0] !== ENTITIES || p.length > 2) return err(404, "Not found");
    if (!me) return err(401, "Sign in first");
    if (p.length === 1) {
      if (method === "GET") return { status: 200, body: [...items.values()].filter((x) => x.owner === me).map(copy) };
      if (method === "POST") {
        const bad = invalid(body);
        if (bad) return bad;
        counter += 1;
        items.set(counter, { id: counter, [F1]: body[F1], [F2]: body[F2], owner: me });
        return { status: 201, body: copy(items.get(counter)) };
      }
      return err(405, "Method not allowed");
    }
    const item = /^\d+$/.test(p[1]) ? items.get(Number(p[1])) : undefined;
    if (!item) return err(404, ENTITY + " not found");
    if (item.owner !== me) return err(403, "Not yours");
    if (method === "GET") return { status: 200, body: copy(item) };
    if (method === "PUT") {
      const bad = invalid(body);
      if (bad) return bad;
      Object.assign(item, { [F1]: body[F1], [F2]: body[F2] });
      return { status: 200, body: copy(item) };
    }
    if (method === "DELETE") { items.delete(item.id); return { status: 204, body: null }; }
    return err(405, "Method not allowed");
  };
}
''',
}


# starter files: (name, text) per (track, tier, language); the domain fills in the names

def _starters(track: str, tier: int, language: str, d: Domain) -> list[tuple[str, str]]:
    py = language == "python"
    E = d.entities
    if py:
        shape = ('# request: {"method": "GET", "path": "/' + E + '/2", "query": {}, "headers": {}, "body": None, "now": 0}\n'
                 '# return:  {"status": 200, "body": ...}   errors: {"status": 404, "body": {"error": "..."}}\n')
        if track == "api" and tier == 1:
            return [("app.py", f'"""{d.Entities} API (read only). See the problem for every route."""\n\n'
                               + _py_config(d, True).split("\n", 5)[-1] + "\n\n\n"
                               + "def create_app():\n    # the app's data lives here: every test starts a fresh app\n"
                               + "    items = [{\"id\": i + 1, **x} for i, x in enumerate(SEED)]\n\n"
                               + "    def handle(request):\n        " + shape.replace("\n#", "\n        #")
                               + "        return {\"status\": 404, \"body\": {\"error\": \"Not found\"}}\n\n    return handle\n")]
        if track == "api" and tier == 2:
            return [("store.py", f'"""Validation for {d.entities}: return an error response, or None when the body is fine."""\n\n\n'
                                 f"def invalid(body):\n    # {d.f1}: non-empty string, at most 100 characters\n"
                                 f"    # {d.f2}: {d.f2_rule()}\n    return None\n"),
                    ("app.py", f'"""{d.Entities} API: create, read, update, delete."""\n\n\n'
                               "def create_app():\n    items = {}  # id -> " + d.entity + "\n\n"
                               "    def handle(request):\n        " + shape.replace("\n#", "\n        #")
                               + "        return {\"status\": 404, \"body\": {\"error\": \"Not found\"}}\n\n    return handle\n")]
        if track == "api" and tier == 3:
            return [("accounts.py", '"""Accounts: registering, hashing passwords, signing in and out."""\nimport hashlib\nimport secrets\n\n\n'
                                    "def hash_password(password, salt=None):\n"
                                    "    # return (salt, hash) using hashlib.pbkdf2_hmac with 1,000 iterations\n    ...\n"),
                    ("store.py", f'"""{d.Entities} and their validation."""\n\n\n'
                                 f"def invalid(body):\n    # {d.f1}: non-empty string; {d.f2}: {d.f2_rule()}\n    return None\n"),
                    ("app.py", f'"""{d.Entities} API with accounts."""\n\n\n'
                               "def create_app():\n    users, tokens, items = {}, {}, {}\n\n"
                               "    def handle(request):\n        " + shape.replace("\n#", "\n        #")
                               + "        return {\"status\": 404, \"body\": {\"error\": \"Not found\"}}\n\n    return handle\n")]
        if track == "auth" and tier == 1:
            return [("app.py", '"""Sign-up and sign-in service."""\nimport hashlib\nimport re\nimport secrets\n\n\n'
                               "def create_app():\n    users, tokens = {}, {}\n\n"
                               "    def handle(request):\n        " + shape.replace("\n#", "\n        #")
                               + "        return {\"status\": 404, \"body\": {\"error\": \"Not found\"}}\n\n    return handle\n")]
        if track == "auth" and tier == 2:
            v = AUTH_RULES[d.key]
            return [("sessions.py", '"""Session rules: expiry, lockout."""\n\n'
                                    f"TOKEN_SECONDS = {v['ttl']}\nMAX_FAILS = {v['fails']}\nLOCK_SECONDS = {v['lock']}\n"),
                    ("app.py", '"""Sign-in with sessions that expire and lock."""\nimport hashlib\nimport re\nimport secrets\n\n\n'
                               "def create_app():\n    users, tokens = {}, {}\n\n"
                               "    def handle(request):\n        " + shape.replace("\n#", "\n        #")
                               + "        return {\"status\": 404, \"body\": {\"error\": \"Not found\"}}\n\n    return handle\n")]
        return [("roles.py", '"""Who may do what."""\n\nROLES = ("admin", "editor", "viewer")\n\n\n'
                             "def can(role, action):\n    # action: \"read\", \"write\", \"delete\", \"manage_users\"\n    return False\n"),
                ("app.py", f'"""Roles and permissions for {d.entities}."""\nimport hashlib\nimport re\nimport secrets\n\n\n'
                           "def create_app():\n    users, tokens, items = [], {}, {}\n\n"
                           "    def handle(request):\n        " + shape.replace("\n#", "\n        #")
                           + "        return {\"status\": 404, \"body\": {\"error\": \"Not found\"}}\n\n    return handle\n")]
    shape = ('// request: { method: "GET", path: "/' + E + '/2", query: {}, headers: {}, body: null, now: 0 }\n'
             '// return:  { status: 200, body: ... }   errors: { status: 404, body: { error: "..." } }\n')
    handler = ("  return function handle(request) {\n    " + shape.replace("\n//", "\n    //")
               + '    return { status: 404, body: { error: "Not found" } };\n  };\n}\n')
    if tier == 1:
        return [("app.js", f"// {d.Entities} API (read only). See the problem for every route.\n\n"
                           + _js_config(d, True).split("\n", 5)[-1] + "\n\n"
                           + "function createApp() {\n  // the app's data lives here: every test starts a fresh app\n"
                           + "  const items = SEED.map((x, i) => ({ id: i + 1, ...x }));\n" + handler)]
    if tier == 2:
        return [("store.js", f"// Validation for {d.entities}: return an error response, or null when the body is fine.\n\n"
                             f"function invalid(body) {{\n  // {d.f1}: non-empty string, at most 100 characters\n"
                             f"  // {d.f2}: {d.f2_rule()}\n  return null;\n}}\n"),
                ("app.js", f"// {d.Entities} API: create, read, update, delete.\n\n"
                           "function createApp() {\n  const items = new Map(); // id -> " + d.entity + "\n" + handler)]
    return [("accounts.js", "// Accounts: registering, hashing passwords, signing in and out.\nconst crypto = require(\"crypto\");\n\n"
                            "function hashPassword(password, salt) {\n"
                            "  // return [salt, hash] using crypto.pbkdf2Sync with 1,000 iterations\n}\n"),
            ("store.js", f"// {d.Entities} and their validation.\n\nfunction invalid(body) {{\n"
                         f"  // {d.f1}: non-empty string; {d.f2}: {d.f2_rule()}\n  return null;\n}}\n"),
            ("app.js", f"// {d.Entities} API with accounts.\n\nfunction createApp() {{\n"
                       "  const users = new Map(), tokens = new Map(), items = new Map();\n" + handler)]


def _reference(track: str, tier: int, language: str, d: Domain, names: list[str]) -> dict[str, str]:
    if language == "python":
        v = AUTH_RULES[d.key]
        rules = (f"UMIN, UMAX, PMIN = {v['umin']}, {v['umax']}, {v['pmin']}\n"
                 f"TOKEN_SECONDS, MAX_FAILS, LOCK_SECONDS = {v['ttl']}, {v['fails']}, {v['lock']}\n")
        code = _py_config(d, True) + "\n" + rules + PY_REF_COMMON + PY_REF[(track, tier)]
    else:
        code = _js_config(d, True) + "\n" + JS_REF_COMMON + JS_REF[tier]
    out = {n: "" for n in names}
    out[names[-1]] = code
    return out


def _build(track: str):
    def build(tier: int, domain: str, language: str, tech: str) -> dict:
        d = DOMAINS[domain]
        title, statement, formats = (api_statement if track == "api" else auth_statement)(tier, d, language, tech)
        files = _starters(track, tier, language, d)
        tests = (api_tests if track == "api" else auth_tests)(tier, d)
        names = [n for n, _ in files]
        return {"title": title, "statement": statement, "language": language,
                "files": [{"name": n, "language": language, "starter": s} for n, s in files],
                "tests": tests, "reference": _reference(track, tier, language, d, names),
                "input_format": "Your files: " + ", ".join(f"`{n}`" for n in names) + ". " + formats,
                "output_format": "Each test passes when every response has the status and body shown. The examples are "
                                 "the visible tests; more hidden tests check the remaining rules.",
                "constraints": ["Standard library only (no frameworks or packages)",
                                "All tests together must finish within 2 seconds",
                                "Every test starts a fresh app: keep data inside create_app"
                                if language == "python" else "Every test starts a fresh app: keep data inside createApp"]}
    return build


register(Track("api", list(DOMAINS), _build("api"), run_api))
register(Track("auth", list(DOMAINS), _build("auth"), run_api))
