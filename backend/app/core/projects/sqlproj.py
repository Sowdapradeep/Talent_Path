"""SQL projects: a schema and named queries, run on a fresh SQLite database for every test.

The queries live in queries.sql, each after a line `-- name: <query name>`. The expected rows are worked out
by running the reference solution on the same data here (in memory), so they can't drift from the statement."""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass

from app.core.projects import Track, register, short
from app.core.projects.harness import execute, missing

PY_SQL = r'''
import json, re, sqlite3, sys

FILES = json.loads(__FILES__)


def named(text):
    out, name, buf = {}, None, []
    for line in text.splitlines():
        m = re.match(r"\s*--\s*name:\s*([\w-]+)", line)
        if m:
            if name:
                out[name] = "\n".join(buf).strip().rstrip(";")
            name, buf = m.group(1), []
        elif name:
            buf.append(line)
    if name:
        out[name] = "\n".join(buf).strip().rstrip(";")
    return out


data = json.loads(sys.stdin.read())
queries = named(FILES.get("queries.sql", ""))
for i, c in enumerate(data["cases"]):
    out = {"i": i}
    try:
        db = sqlite3.connect(":memory:")
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(FILES.get("schema.sql", ""))
        for s in c.get("setup", []):
            db.execute(s)
        res = {}
        if "query" in c:
            if c["query"] not in queries or not queries[c["query"]].strip():
                raise LookupError("queries.sql has no query named " + c["query"] + " (write it after the line: -- name: " + c["query"] + ")")
            res["rows"] = [list(r) for r in db.execute(queries[c["query"]]).fetchall()]
        if "sql" in c:
            res["rows"] = [list(r) for r in db.execute(c["sql"]).fetchall()]
        if "try" in c:
            res["tries"] = []
            for s in c["try"]:
                try:
                    db.execute(s)
                    res["tries"].append([True, ""])
                except sqlite3.Error as e:
                    res["tries"].append([False, str(e)])
        out.update(status="ok", result=res)
    except Exception as e:
        out.update(status="error", error=type(e).__name__ + ": " + str(e))
    print("\x1e" + json.dumps(out, default=str), flush=True)
'''


@dataclass(frozen=True)
class SqlDomain:
    """One subject an SQL project can be about (for example customers and orders): table and column names, sample rows,
    and a second data set for the hidden tests.
    """
    key: str
    P: str           # parent table: customers
    person: str      # customer
    C: str           # child table: orders
    row: str         # one child row: order
    fk: str          # customer_id
    item: str        # product
    amount: str      # amount
    unit: str        # what the amount means, for the statement
    threshold: int
    people: tuple    # (name, city, joined)
    rows: tuple      # (person index, item, amount)
    extra: tuple     # a second, different data set for hidden tests: (people, rows)


CITIES = ("Chennai", "Pune", "Delhi", "Kochi")


def _d(key, P, person, C, row, fk, item, amount, unit, threshold, names, items, amounts):
    people = tuple((n, CITIES[i % 3 if i < 5 else 3], 2019 + (i * 2) % 6) for i, n in enumerate(names))
    rows = tuple((pi, items[k % len(items)], amounts[k % len(amounts)])
                 for k, pi in enumerate((0, 1, 0, 2, 3, 1, 0, 3, 2, 0)))
    extra_people = tuple((n, CITIES[(i + 1) % 4], 2018 + (i * 3) % 7) for i, n in enumerate(reversed(names)))
    extra_rows = tuple((pi, items[(k + 2) % len(items)], amounts[(k + 3) % len(amounts)])
                       for k, pi in enumerate((1, 1, 2, 4, 0, 4, 2)))
    return SqlDomain(key, P, person, C, row, fk, item, amount, unit, threshold, people, rows, (extra_people, extra_rows))


DOMAINS = {d.key: d for d in (
    _d("shop", "customers", "customer", "orders", "order", "customer_id", "product", "amount", "rupees", 150,
       ("Asha", "Bala", "Chitra", "Dev", "Esha", "Farhan"), ("Laptop", "Mouse", "Desk", "Chair", "Lamp"), (90, 25, 60, 120, 15)),
    _d("library", "members", "member", "loans", "loan", "member_id", "book", "days", "days", 20,
       ("Arun", "Bhavna", "Charu", "Dinesh", "Elan", "Fathima"), ("Dune", "Emma", "Ulysses", "Ikigai", "Wings of Fire"), (7, 14, 3, 21, 10)),
    _d("school", "students", "student", "enrolments", "enrolment", "student_id", "course", "score", "marks", 150,
       ("Anu", "Bharath", "Celina", "Deepak", "Ezhil", "Farah"), ("Maths", "Physics", "Biology", "History", "Art"), (78, 91, 55, 66, 84)),
    _d("gym", "trainees", "trainee", "sessions", "session", "trainee_id", "activity", "minutes", "minutes", 100,
       ("Akash", "Bindu", "Cyril", "Divya", "Elango", "Fiona"), ("Yoga", "Cardio", "Weights", "Swim", "Cycle"), (45, 30, 60, 20, 50)),
    _d("clinic", "patients", "patient", "visits", "visit", "patient_id", "reason", "fee", "rupees", 900,
       ("Aditi", "Balu", "Cheran", "Deva", "Eswari", "Feroz"), ("Checkup", "Dental", "X-ray", "Vaccine", "Eye test"), (300, 750, 500, 200, 450)),
    _d("travel", "travellers", "traveller", "trips", "trip", "traveller_id", "destination", "nights", "nights", 8,
       ("Abi", "Balaji", "Chandra", "Daya", "Eric", "Fazil"), ("Goa", "Ooty", "Leh", "Munnar", "Hampi"), (3, 5, 2, 7, 4)),
)}


def _schema(d: SqlDomain, tier: int) -> str:
    if tier == 1:
        return f"CREATE TABLE {d.P} (\n  id INTEGER PRIMARY KEY,\n  name TEXT NOT NULL,\n  city TEXT NOT NULL,\n  joined INTEGER NOT NULL\n);\n"
    if tier == 2:
        return (f"CREATE TABLE {d.P} (\n  id INTEGER PRIMARY KEY,\n  name TEXT NOT NULL,\n  city TEXT NOT NULL\n);\n\n"
                f"CREATE TABLE {d.C} (\n  id INTEGER PRIMARY KEY,\n  {d.fk} INTEGER NOT NULL REFERENCES {d.P}(id),\n"
                f"  {d.item} TEXT NOT NULL,\n  {d.amount} INTEGER NOT NULL\n);\n")
    return (f"CREATE TABLE {d.P} (\n  id INTEGER PRIMARY KEY,\n  name TEXT NOT NULL,\n  email TEXT NOT NULL UNIQUE,\n"
            f"  city TEXT NOT NULL\n);\n\n"
            f"CREATE TABLE {d.C} (\n  id INTEGER PRIMARY KEY,\n  {d.fk} INTEGER NOT NULL REFERENCES {d.P}(id),\n"
            f"  {d.item} TEXT NOT NULL,\n  {d.amount} INTEGER NOT NULL CHECK ({d.amount} > 0)\n);\n\n"
            f"CREATE INDEX idx_{d.C}_{d.fk} ON {d.C} ({d.fk});\n")


def _q(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def _setup(d: SqlDomain, tier: int, people, rows) -> list[str]:
    out = []
    for i, (n, city, joined) in enumerate(people, 1):
        if tier == 1:
            out.append(f"INSERT INTO {d.P} (id, name, city, joined) VALUES ({i}, {_q(n)}, {_q(city)}, {joined})")
        elif tier == 2:
            out.append(f"INSERT INTO {d.P} (id, name, city) VALUES ({i}, {_q(n)}, {_q(city)})")
        else:
            out.append(f"INSERT INTO {d.P} (id, name, email, city) VALUES ({i}, {_q(n)}, {_q(n.lower() + '@mail.test')}, {_q(city)})")
    if tier > 1:
        for k, (pi, item, amount) in enumerate(rows, 1):
            out.append(f"INSERT INTO {d.C} (id, {d.fk}, {d.item}, {d.amount}) VALUES ({k}, {pi + 1}, {_q(item)}, {amount})")
    return out


def _queries(d: SqlDomain, tier: int) -> dict[str, tuple[str, str]]:
    """name -> (what it must return, reference SQL)."""
    if tier == 1:
        return {
            "all_by_name": (f"`id`, `name`, `city` of every {d.person}, by name A to Z",
                            f"SELECT id, name, city FROM {d.P} ORDER BY name"),
            "in_chennai": (f"`name` of every {d.person} in Chennai, A to Z",
                           f"SELECT name FROM {d.P} WHERE city = 'Chennai' ORDER BY name"),
            "joined_since_2022": ("`name`, `joined` of those who joined in 2022 or later, newest first, then name A to Z",
                                  f"SELECT name, joined FROM {d.P} WHERE joined >= 2022 ORDER BY joined DESC, name"),
            "per_city": (f"`city` and the number of {d.P} there (as `total`), most first, then city A to Z",
                         f"SELECT city, COUNT(*) AS total FROM {d.P} GROUP BY city ORDER BY total DESC, city"),
        }
    if tier == 2:
        return {
            "with_owner": (f"for every {d.row}: the {d.person}'s `name`, `{d.item}` and `{d.amount}`, by the {d.row}'s id",
                           f"SELECT p.name, c.{d.item}, c.{d.amount} FROM {d.C} c JOIN {d.P} p ON p.id = c.{d.fk} ORDER BY c.id"),
            "total_per_person": (f"every {d.person}'s `name` and total `{d.amount}` (0 when they have none), highest first, then name A to Z",
                                 f"SELECT p.name, COALESCE(SUM(c.{d.amount}), 0) AS total FROM {d.P} p "
                                 f"LEFT JOIN {d.C} c ON c.{d.fk} = p.id GROUP BY p.id ORDER BY total DESC, p.name"),
            "over_threshold": (f"`name` of every {d.person} whose total `{d.amount}` is more than {d.threshold}, A to Z",
                               f"SELECT p.name FROM {d.P} p JOIN {d.C} c ON c.{d.fk} = p.id GROUP BY p.id "
                               f"HAVING SUM(c.{d.amount}) > {d.threshold} ORDER BY p.name"),
            "without_any": (f"`name` of every {d.person} with no {d.C}, A to Z",
                            f"SELECT p.name FROM {d.P} p LEFT JOIN {d.C} c ON c.{d.fk} = p.id WHERE c.id IS NULL ORDER BY p.name"),
            "city_average": (f"`city` and the average `{d.amount}` of the {d.C} of {d.P} there, rounded to 2 decimals; "
                             f"only cities that have {d.C}; city A to Z",
                             f"SELECT p.city, ROUND(AVG(c.{d.amount}), 2) FROM {d.C} c JOIN {d.P} p ON p.id = c.{d.fk} "
                             f"GROUP BY p.city ORDER BY p.city"),
        }
    return {
        "top_per_city": (f"for each city: `city`, the `name` of the {d.person} with the highest total `{d.amount}` there "
                         f"(those with no {d.C} count as 0; on a tie, the name first A to Z) and that `total`; city A to Z",
                         f"WITH t AS (SELECT p.id, p.name, p.city, COALESCE(SUM(c.{d.amount}), 0) AS total FROM {d.P} p "
                         f"LEFT JOIN {d.C} c ON c.{d.fk} = p.id GROUP BY p.id) "
                         f"SELECT city, name, total FROM t a WHERE NOT EXISTS (SELECT 1 FROM t b WHERE b.city = a.city AND "
                         f"(b.total > a.total OR (b.total = a.total AND b.name < a.name))) ORDER BY city"),
        "above_average": (f"`id`, `{d.item}`, `{d.amount}` of every {d.row} above the average `{d.amount}` of all of them, "
                          f"highest first, then id",
                          f"SELECT id, {d.item}, {d.amount} FROM {d.C} WHERE {d.amount} > (SELECT AVG({d.amount}) FROM {d.C}) "
                          f"ORDER BY {d.amount} DESC, id"),
    }


def _expected(schema: str, setup: list[str], sql: str) -> list[list]:
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(schema)
    for s in setup:
        db.execute(s)
    return [list(r) for r in db.execute(sql).fetchall()]


def _show_rows(rows: list[list]) -> str:
    return "\n".join(" | ".join(str(v) for v in r) for r in rows) if rows else "(no rows)"


def _case(name: str, setup: list[str], hidden: bool, *, query: str | None = None, sql: str | None = None,
          tries: list[tuple[str, bool]] | None = None, rows: list[list] | None = None, data_note: str = "") -> dict:
    c: dict = {"name": name, "setup": setup, "hidden": hidden}
    if query:
        c["query"], c["rows"] = query, rows
        c["input"] = f"{name}\nRun the query `{query}` on {data_note}"
        c["output"] = _show_rows(rows)
    elif sql:
        c["sql"], c["rows"] = sql, rows
        c["input"] = f"{name}\n{sql}"
        c["output"] = _show_rows(rows)
    else:
        c["try"] = [s for s, _ in tries]
        c["expect_ok"] = [ok for _, ok in tries]
        c["input"] = f"{name}\n" + "\n".join(s for s, _ in tries)
        c["output"] = "\n".join("works" if ok else "is refused by the database" for _, ok in tries)
    return c


def tests(tier: int, d: SqlDomain) -> list[dict]:
    """Return the test cases for the SQL project at this tier: each query on the sample data, on other data and on edge
    cases.
    """
    schema = _schema(d, tier)
    qs = _queries(d, tier)
    main = _setup(d, tier, d.people, d.rows)
    other = _setup(d, tier, *d.extra)
    names = list(qs)
    visible = set(names[:2])
    out = [_case(f"{n} on the sample data", main, n not in visible, query=n, rows=_expected(schema, main, qs[n][1]),
                 data_note="the sample data in the problem") for n in names]
    out += [_case(f"{n} on other data", other, True, query=n, rows=_expected(schema, other, qs[n][1]),
                  data_note="a different data set") for n in names]
    if tier < 3:
        out.append(_case(f"{names[-1]} on an empty database", [], True, query=names[-1],
                         rows=_expected(schema, [], qs[names[-1]][1]), data_note="empty tables"))
        return out
    p1 = f"INSERT INTO {d.P} (id, name, email, city) VALUES (1, 'Anil', 'anil@mail.test', 'Pune')"
    child = f"INSERT INTO {d.C} (id, {d.fk}, {d.item}, {d.amount}) VALUES"
    out[:0] = [
        _case("The schema accepts good rows", [], False, tries=[(p1, True), (f"{child} (1, 1, 'Item', 5)", True)]),
        _case(f"A {d.person} needs a name and a unique email", [], False, tries=[
            (p1, True),
            (f"INSERT INTO {d.P} (id, name, email, city) VALUES (2, NULL, 'x@mail.test', 'Pune')", False),
            (f"INSERT INTO {d.P} (id, name, email, city) VALUES (3, 'Bina', 'anil@mail.test', 'Pune')", False),
            (f"INSERT INTO {d.P} (id, name, email, city) VALUES (4, 'Bina', NULL, 'Pune')", False)]),
        _case(f"{d.amount} must be more than 0", [p1], True, tries=[
            (f"{child} (1, 1, 'Item', 0)", False), (f"{child} (2, 1, 'Item', -3)", False), (f"{child} (3, 1, 'Item', 1)", True)]),
        _case(f"Every {d.row} belongs to a real {d.person}", [p1], True, tries=[
            (f"{child} (1, 99, 'Item', 5)", False), (f"{child} (2, NULL, 'Item', 5)", False),
            (f"{child} (3, 1, NULL, 5)", False)]),
        _case(f"{d.C} has an index on {d.fk}", [], True,
              sql=f"SELECT COUNT(*) > 0 FROM pragma_index_list('{d.C}') l JOIN pragma_index_info(l.name) i "
                  f"WHERE i.name = '{d.fk}'", rows=[[1]]),
    ]
    return out


def _table(headers: list[str], rows) -> str:
    return "| " + " | ".join(headers) + " |\n|" + "---|" * len(headers) + "\n" + "\n".join(
        "| " + " | ".join(str(v) for v in r) + " |" for r in rows)


def statement(tier: int, d: SqlDomain, tech: str) -> tuple[str, str]:
    """Write the problem statement (title, text) for the SQL project at this tier."""
    qs = _queries(d, tier)
    listing = "\n".join(f"- `{name}`: {what}" for name, (what, _) in qs.items())
    dialect = {"postgresql": " Write standard SQL: the tests run on SQLite, so PostgreSQL-only types and functions are not available.",
               "mysql": " Write standard SQL: the tests run on SQLite, so MySQL-only types and functions are not available."
               }.get(tech, "")
    how = (f"Write each query in `queries.sql` after a line `-- name: <query name>`. Every test creates a fresh database "
           f"from `schema.sql`, adds its rows, then runs one query and compares the rows in order (column names don't "
           f"matter, the order of the columns does).{dialect}")
    ppl = [(i, n, c, j) for i, (n, c, j) in enumerate(d.people, 1)]
    if tier == 1:
        sample = _table(["id", "name", "city", "joined"], ppl)
    else:
        cols = ["id", "name", "city"] if tier == 2 else ["id", "name", "email", "city"]
        prow = [(i, n, c) if tier == 2 else (i, n, n.lower() + "@mail.test", c) for i, n, c, _ in ppl]
        sample = (f"`{d.P}`\n\n" + _table(cols, prow) + f"\n\n`{d.C}`\n\n"
                  + _table(["id", d.fk, d.item, d.amount], [(k, pi + 1, it, am) for k, (pi, it, am) in enumerate(d.rows, 1)]))
    data = f"**Sample data** (the visible tests use it; hidden tests use other data):\n\n{sample}"
    if tier == 1:
        return f"{d.P.title()} report", f"The table `{d.P}` is given in `schema.sql`. Write these queries:\n\n{listing}\n\n{how}\n\n{data}"
    if tier == 2:
        return f"{d.P.title()} and their {d.C}", (
            f"The tables `{d.P}` and `{d.C}` are given in `schema.sql` (each {d.row} belongs to one {d.person} through "
            f"`{d.fk}`; `{d.amount}` is in {d.unit}). Write these queries:\n\n{listing}\n\n{how}\n\n{data}")
    return f"Design the {d.P} database", f"""Design the database yourself in `schema.sql`, then write the report queries.

**Schema** (the tests insert rows and check that bad ones are refused):
- `{d.P}`: `id` INTEGER PRIMARY KEY, `name` (required), `email` (required, unique), `city` (required)
- `{d.C}`: `id` INTEGER PRIMARY KEY, `{d.fk}` (required, must be the id of a real {d.person}), `{d.item}` (required),
  `{d.amount}` (required, a whole number more than 0)
- an index on `{d.C}({d.fk})`, because the reports join on it

Foreign keys are switched on for every test.

**Queries**
{listing}

{how}

{data}"""


def _starters(tier: int, d: SqlDomain) -> list[tuple[str, str]]:
    qs = _queries(d, tier)
    queries = "\n".join(f"-- name: {n}\n-- {what.replace('`', '')}\n\n" for n, (what, _) in qs.items())
    schema = _schema(d, tier) if tier < 3 else f"-- Create the tables {d.P} and {d.C} and the index (see the problem).\n"
    return [("schema.sql", schema), ("queries.sql", queries)]


def _reference(tier: int, d: SqlDomain) -> dict[str, str]:
    return {"schema.sql": _schema(d, tier),
            "queries.sql": "\n".join(f"-- name: {n}\n{sql};\n" for n, (_, sql) in _queries(d, tier).items())}


def _same(a, b) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return abs(a - b) <= 1e-6 * max(1.0, abs(b))
    return a == b


def run_sql(runner, problem: dict, files: dict[str, str], tests_: list[dict]):
    """Run the learner's schema and queries on SQLite for each test and compare the rows returned."""
    program = PY_SQL.replace("__FILES__", repr(json.dumps(files)))
    cases = [{k: t[k] for k in ("setup", "query", "sql", "try") if k in t} for t in tests_]
    reports, printed, crash = execute(runner, "python", program, cases)
    results = []
    for i, t in enumerate(tests_):
        r = reports.get(i)
        if r is None:
            results.append((False, None, missing(crash)))
            continue
        if r.get("status") != "ok":
            results.append((False, None, r.get("error")))
            continue
        res = r.get("result", {})
        if "try" in t:
            got = res.get("tries", [])
            wrong = [(s, ok, g) for s, ok, g in zip(t["try"], t["expect_ok"], got) if ok != g[0]]
            if wrong or len(got) != len(t["try"]):
                s, ok, g = wrong[0] if wrong else (t["try"][0], True, [False, "not run"])
                happened = "was accepted" if g[0] else f"was refused: {g[1]}"
                results.append((False, f"{s}\n{happened} (it should {'work' if ok else 'be refused'})", None))
            else:
                results.append((True, "\n".join("works" if g[0] else "is refused by the database" for g in got), None))
            continue
        rows = res.get("rows", [])
        ok = len(rows) == len(t["rows"]) and all(len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
                                                 for a, b in zip(rows, t["rows"]))
        results.append((ok, short(_show_rows(rows), 1200), None))
    return results, printed, crash if not reports else ""


def build(tier: int, domain: str, language: str, tech: str) -> dict:
    """Build the SQL project for a tier and domain."""
    d = DOMAINS[domain]
    title, body = statement(tier, d, tech)
    return {"title": title, "statement": body, "language": "sql", "run_language": "python",
            "files": [{"name": n, "language": "sql", "starter": s} for n, s in _starters(tier, d)],
            "tests": tests(tier, d), "reference": _reference(tier, d),
            "input_format": "Your files: `schema.sql` and `queries.sql`. Each test builds the database from your schema, "
                            "adds its rows and runs one query (or tries some inserts).",
            "output_format": "The rows the query must return, in order, one row per line with ` | ` between the columns "
                             "(or, for schema tests, which inserts must work and which must be refused).",
            "constraints": ["SQLite dialect (standard SQL); foreign keys are switched on",
                            "Every test starts from an empty database built from schema.sql",
                            "All tests together must finish within 2 seconds"]}


register(Track("sql", list(DOMAINS), build, run_sql))
