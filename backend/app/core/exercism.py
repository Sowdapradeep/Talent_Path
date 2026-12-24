"""Assessment problems fetched from Exercism (MIT licensed) for every attempt; nothing is authored or stored ahead.

Exercism's problem-specifications hold each problem's test cases (`canonical-data.json`); each language track holds
the problem's difficulty (1-10), its instructions, the starting code and a reference solution. For an attempt we pick
one easy (1-3), one medium (4-6) and one hard (7-10) problem the learner has not had before, turn the test cases into
calls of the learner's function, and run the track's reference solution through our own code runner on all of them.
Only a problem whose reference solution passes every case is used, so every problem shown is solvable as checked.

The chosen problems are kept with the attempt (AssessmentSession.state["exercism"]) because Submit, the viva and
the result must use exactly what the learner was shown. Fetched files are cached in memory for a day.

All cases of a run execute in ONE program: the learner's code followed by a small driver that reads the cases from
standard input, calls the function for each, and prints one marked JSON line per case with the returned value and
anything the code printed during that call.
"""
from __future__ import annotations

import ast
import json
import logging
import math
import os
import random
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import httpx

from app.core.code_runner import MAX_CODE_CHARS, CodeRunner, RunResult, TestOutcome, classify_error
from app.core.errors import ExternalServiceError, Invalid

log = logging.getLogger(__name__)

TRACKS = {"python": "python", "javascript": "javascript", "java": "java"}  # our technology id -> Exercism track
TIERS = {1: (1, 3), 2: (4, 6), 3: (7, 10)}  # our difficulty -> Exercism difficulty range
TIER_NAMES = {1: "Easy", 2: "Medium", 3: "Hard"}
MAX_CASES = 25  # cases per problem (all run in one program)
MIN_CASES = 3
MAX_TRIES_PER_TIER = 8  # candidates tried per difficulty before giving up on it
CACHE_SECONDS = 24 * 3600
MARK = "\x1e"  # starts each driver line, so it can't be confused with the learner's own output
LICENSE_NOTE = "Problem from Exercism (exercism.org), MIT License"


# ---------- where the files come from ----------

class Source(Protocol):
    """Where Exercism files are read from: GitHub on the server, a local folder in the tests."""
    def get(self, repo: str, path: str) -> str | None:
        """A file of an Exercism repository (track or problem-specifications), or None when it doesn't exist."""


class GitHubSource:
    """Reads Exercism files over HTTPS from Exercism's public GitHub repositories (raw.githubusercontent.com)."""
    BASE = "https://raw.githubusercontent.com/exercism"

    def __init__(self) -> None:
        self._client = httpx.Client(timeout=10, follow_redirects=True, headers={"User-Agent": "talentpath-assessment"})

    def get(self, repo: str, path: str) -> str | None:
        """Return one file of an Exercism repository, or None if it does not exist; one retry after a network error."""
        r = None
        for attempt in range(2):  # a read: one retry after a dropped connection or timeout
            try:
                r = self._client.get(f"{self.BASE}/{repo}/main/{path}")
                break
            except httpx.HTTPError as e:
                if attempt == 1:
                    raise ExternalServiceError("Couldn't load problems from Exercism. Try again in a moment.") from e
        if r.status_code == 404:
            return None
        if r.status_code != 200:
            raise ExternalServiceError("Couldn't load problems from Exercism. Try again in a moment.")
        return r.text


class FolderSource:
    """Files saved under <root>/<repo>/<path>: used by the tests, which must not depend on the internet."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def get(self, repo: str, path: str) -> str | None:
        """Return one saved file from the folder, or None if it does not exist."""
        f = self.root / repo / path
        return f.read_text(encoding="utf-8") if f.is_file() else None


_source: Source | None = None
_cache: dict[tuple[str, str], tuple[float, str | None]] = {}
_lock = threading.Lock()


def source() -> Source:
    """Return where Exercism files are read from: a local folder when TALENTPATH_EXERCISM_DIR is set (tests), otherwise
    GitHub.
    """
    global _source
    if _source is None:
        folder = os.getenv("TALENTPATH_EXERCISM_DIR", "")
        _source = FolderSource(folder) if folder else GitHubSource()
    return _source


def use_source(s: Source | None) -> None:
    """Tests: read from this source (None: back to the default) and forget everything cached."""
    global _source
    _source = s
    with _lock:
        _cache.clear()
        _verified.clear()


def _get(repo: str, path: str) -> str | None:
    key = (repo, path)
    with _lock:
        hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]
    text = source().get(repo, path)
    with _lock:
        _cache[key] = (time.time(), text)
    return text


# ---------- the problem index ----------

def available(tech: str) -> bool:
    """Return True if Exercism problems are used for this technology (Python, JavaScript and Java)."""
    return tech in TRACKS


def index(tech: str) -> list[dict]:
    """Active practice exercises of the track: slug, name, Exercism difficulty, topics."""
    text = _get(TRACKS[tech], "config.json")
    if not text:
        raise ExternalServiceError("Couldn't load problems from Exercism. Try again in a moment.")
    out = []
    for e in json.loads(text).get("exercises", {}).get("practice", []):
        if e.get("status", "active") in ("active", "beta") and e.get("slug") != "hello-world":
            out.append({"slug": e["slug"], "name": e.get("name") or e["slug"], "difficulty": int(e.get("difficulty", 1)),
                        "topics": list(e.get("practices") or []) + list(e.get("prerequisites") or [])
                        + list(e.get("topics") or [])})
    return out


def tier_of(exercism_difficulty: int) -> int:
    """Map an Exercism difficulty (1-10) to our tier: 1 easy, 2 medium, 3 hard."""
    return next(t for t, (lo, hi) in TIERS.items() if lo <= exercism_difficulty <= hi) if exercism_difficulty <= 10 else 3


# ---------- concepts: Exercism's topic tags onto our catalog ----------

CONCEPT_WORDS = {
    "python": [("python.oop", ("class", "inherit", "object")), ("python.errors", ("error", "exception", "raising")),
               ("python.recursion", ("recursion",)), ("python.comprehensions", ("comprehension", "generator")),
               ("python.dicts", ("dict", "set", "hash")), ("python.lists", ("list", "tuple", "sequence", "array")),
               ("python.control-flow", ("loop", "conditional", "bool", "iteration")),
               ("python.functions", ("function", "lambda")), ("python.basics", ("string", "number", "basics", "int"))],
    "javascript": [("javascript.async", ("promise", "async")), ("javascript.arrays-objects", ("array", "object", "map", "set")),
                   ("javascript.functions", ("function", "closure", "recursion", "callback")),
                   ("javascript.basics", ("string", "number", "loop", "conditional", "basics"))],
    "java": [("java.collections", ("list", "map", "set", "collection", "generic", "array")),
             ("java.oop", ("class", "constructor", "inherit", "interface", "enum", "object")),
             ("java.basics", ("string", "number", "loop", "conditional", "basics", "char"))],
}
DEFAULT_CONCEPTS = {"python": ["python.functions"], "javascript": ["javascript.functions"], "java": ["java.basics"]}


def all_concepts(tech: str, topics: list[str]) -> list[str]:
    """Every catalog concept an exercise's topic tags touch (its practices, prerequisites and topics)."""
    text = " ".join(topics).lower()
    found = [cid for cid, words in CONCEPT_WORDS.get(tech, []) if any(w in text for w in words)]
    return found or DEFAULT_CONCEPTS.get(tech, [])


def concepts_for(tech: str, topics: list[str]) -> list[str]:
    """Return the first three concepts an Exercism problem practises, for display."""
    return all_concepts(tech, topics)[:3]


# ---------- building a problem ----------

def _flatten(cases: list[dict]) -> list[dict]:
    out = []
    for c in cases:
        if "cases" in c:
            out.extend(_flatten(c["cases"]))
        elif "property" in c and "expected" in c:
            out.append(c)
    return out


def _excluded(tests_toml: str | None) -> set[str]:
    """Case ids the track leaves out (`include = false` in .meta/tests.toml)."""
    out, current = set(), None
    for line in (tests_toml or "").splitlines():
        m = re.match(r"\s*\[([0-9a-f-]{36})\]", line)
        if m:
            current = m.group(1)
        elif current and re.match(r"\s*include\s*=\s*false", line):
            out.add(current)
    return out


def show(value) -> str:
    """Format a test value as JSON text, the way it is shown to the learner."""
    return json.dumps(value, ensure_ascii=False)


def input_text(names: list[str], args: list) -> str:
    """A case's input as LeetCode shows it: one `name = value` line per argument."""
    return "\n".join(f"{n} = {show(a)}" for n, a in zip(names, args))


_JS_EXPORT = re.compile(r"^\s*export\s+(?:default\s+)?(?:async\s+)?(function\s*\*?|const|let|var|class)\s+([A-Za-z_$][\w$]*)", re.M)
_JS_EXPORT_LIST = re.compile(r"^\s*export\s*\{([^}]*)\}", re.M)


def js_exports(starter: str) -> tuple[list[str], list[str]]:
    """The functions and the classes a JavaScript starter file exports: what the learner must write, under the
    track's own names (Exercism's shared data may name the function differently, e.g. `total` for `cost`)."""
    fns, classes = [], []
    for kind, name in _JS_EXPORT.findall(starter):
        (classes if kind == "class" else fns).append(name)
    for group in _JS_EXPORT_LIST.findall(starter):
        fns += [n.split(" as ")[-1].strip() for n in group.split(",") if n.strip()]
    return fns, classes


def build(tech: str, entry: dict) -> dict | None:
    """The problem for one exercise, not yet verified; None when it can't be used (files missing, several files,
    too few cases, cases that are not plain function calls)."""
    track, slug = TRACKS[tech], entry["slug"]
    meta_text = _get(track, f"exercises/practice/{slug}/.meta/config.json")
    canonical = _get("problem-specifications", f"exercises/{slug}/canonical-data.json")
    if not meta_text or not canonical:
        return None
    files = json.loads(meta_text).get("files", {})
    if len(files.get("solution", [])) != 1 or len(files.get("example", [])) != 1:
        return None
    starter = _get(track, f"exercises/practice/{slug}/{files['solution'][0]}")
    example = _get(track, f"exercises/practice/{slug}/{files['example'][0]}")
    instructions = _get(track, f"exercises/practice/{slug}/.docs/instructions.md")
    if not starter or not example or not instructions:
        return None
    js_fns: list[str] = []
    if tech == "javascript":
        js_fns, js_classes = js_exports(starter)
        if (js_classes and not js_fns) or re.search(r"\bDate\b", starter + example):
            return None  # an object driven step by step, or dates: not plain JSON function calls
    append = _get(track, f"exercises/practice/{slug}/.docs/instructions.append.md")
    skip = _excluded(_get(track, f"exercises/practice/{slug}/.meta/tests.toml"))
    cases = []
    for c in _flatten(json.loads(canonical).get("cases", [])):
        if c.get("uuid") in skip or not isinstance(c.get("input"), dict):
            continue
        exp = c["expected"]
        if isinstance(exp, dict) and set(exp) == {"error"}:
            exp = {"error": str(exp["error"])}
        names = list(c["input"].keys())
        fn = c["property"]
        norm = lambda n: re.sub(r"[^a-z0-9]", "", n.lower())  # noqa: E731
        if len(js_fns) == 1 and norm(fn) not in {norm(f) for f in js_fns}:
            fn = js_fns[0]  # the track names it differently: call the function the learner writes
        cases.append({"fn": fn, "names": names, "args": [c["input"][n] for n in names],
                      "expected": exp, "explanation": c.get("description", "")})
    cases = cases[:MAX_CASES]
    if len(cases) < MIN_CASES:
        return None
    visible = 3 if len(cases) >= 9 else 2
    tests = [{"input": input_text(c["names"], c["args"]), "output": _expected_text(c["expected"]),
              "hidden": i >= visible, **c} for i, c in enumerate(cases)]
    statement = _clean_md(instructions) + (("\n\n" + _clean_md(append)) if append else "")
    fns = sorted({c["fn"] for c in cases})
    return {
        "id": f"ex.{tech}.{slug}", "source": "exercism", "slug": slug, "tech": tech, "language": tech,
        "pool": "assessment", "difficulty": tier_of(entry["difficulty"]), "exercism_difficulty": entry["difficulty"],
        "concepts": concepts_for(tech, entry.get("topics", [])), "title": entry["name"], "statement": statement,
        "starter": starter, "reference": example, "tests": tests, "functions": fns,
        "input_format": "Each test calls your function with the arguments shown, one `name = value` per line "
                        "(values are JSON: null, true and false are None, True and False in Python).",
        "output_format": f"Return the answer from {', '.join(f'`{f}`' for f in fns)}; the returned value is compared "
                         "with the expected one. Anything you print is shown with the result but not checked. "
                         "An expected `error` means the function must raise or throw an error for that input.",
        "constraints": [], "edge_cases": [], "follow_up": "",
        "source_url": f"https://exercism.org/tracks/{track}/exercises/{slug}", "license": LICENSE_NOTE,
    }


def _expected_text(expected) -> str:
    if isinstance(expected, dict) and set(expected) == {"error"}:
        return f"error: {expected['error']}"
    return show(expected)


def _clean_md(md: str) -> str:
    """Instructions as plain Markdown for the test page: no top heading ("# Instructions", the page shows the
    title), links and images reduced to their text (nothing to click away to during a proctored test), and
    Exercism's ~~~~exercism/note boxes shown as ordinary paragraphs."""
    text = re.sub(r"\A\s*#\s+[^\n]*\n+", "", md.strip())
    text = re.sub(r"^\s*~{3,}.*$", "", text, flags=re.M)  # note / caution fences
    text = re.sub(r"^\s*\[[^\]]+\]:\s*\S+.*$", "", text, flags=re.M)  # reference-style link targets
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)  # images
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)  # [text](url)
    text = re.sub(r"\[([^\]]+)\]\[[^\]]*\]", r"\1", text)  # [text][ref]
    return re.sub(r"\n{3,}", "\n\n", text).strip()


# ---------- the driver programs ----------

PY_DRIVER = r'''

# ---- TalentPath test driver: calls your function for each case ----
def __tp_main():
    import contextlib as _c, inspect as _i, io as _io, json as _j, re as _re, sys as _s
    _norm = lambda n: _re.sub(r"[^a-z0-9]", "", n.lower())
    def _plain(v):
        if isinstance(v, (set, frozenset)):
            try:
                return sorted(v)
            except TypeError:
                return list(v)
        if isinstance(v, tuple):
            return list(v)
        if hasattr(v, "value") and hasattr(v, "name"):  # an Enum
            return v.value
        return str(v)
    data = _j.loads(_s.stdin.read())
    found, own = {}, []
    for k, v in list(globals().items()):
        if callable(v) and not k.startswith("__"):
            found.setdefault(_norm(k), v)
            if _i.isfunction(v) and getattr(v, "__module__", "") == "__main__":
                own.append(v)
    for i, c in enumerate(data["cases"]):
        buf, status, value = _io.StringIO(), "ok", None
        try:
            f = found.get(_norm(c["fn"]))
            if f is None and len(own) == 1:  # the track names it differently; it is the only function written
                f = own[0]
            if f is None:
                raise NameError("function '" + c["fn"] + "' is not defined")
            try:
                params = list(_i.signature(f).parameters)
            except (TypeError, ValueError):
                params = []
            byname = {_norm(p): p for p in params}
            with _c.redirect_stdout(buf):
                if params and all(_norm(n) in byname for n in c["names"]):
                    value = f(**{byname[_norm(n)]: a for n, a in zip(c["names"], c["args"])})
                else:
                    value = f(*c["args"])
            value = _j.loads(_j.dumps(value, default=_plain))
        except Exception as e:
            status, value = "err", type(e).__name__ + ": " + str(e)
        _s.stdout.write("\x1e" + _j.dumps({"i": i, "status": status, "value": value, "printed": buf.getvalue()}) + "\n")
        _s.stdout.flush()

__tp_main()
'''

JS_DRIVER = r'''
;(function __tpMain() {
  const __data = JSON.parse(require("fs").readFileSync(0, "utf8"));
  const __norm = (n) => String(n).toLowerCase().replace(/[^a-z0-9]/g, "");
  const __fns = {};
  __NAMES__
  const __plain = (v) => JSON.parse(JSON.stringify(v, (k, x) => x instanceof Set ? [...x] : x instanceof Map ? Object.fromEntries(x)
    : typeof x === "bigint" ? Number(x) : x === undefined ? null : x) || "null");
  __data.cases.forEach((c, i) => {
    const out = [];
    const log = console.log;
    console.log = (...a) => out.push(a.map((x) => typeof x === "string" ? x : require("util").inspect(x)).join(" "));
    let status = "ok", value = null;
    try {
      const only = Object.values(__fns);
      const f = __fns[__norm(c.fn)] || (only.length === 1 ? only[0] : undefined); // named differently by the track
      if (typeof f !== "function") throw new ReferenceError(c.fn + " is not defined");
      value = __plain(f(...c.args));
    } catch (e) {
      status = "err"; value = String(e && e.message !== undefined ? (e.name || "Error") + ": " + e.message : e);
    } finally {
      console.log = log;
    }
    process.stdout.write("\x1e" + JSON.stringify({ i, status, value, printed: out.join("\n") }) + "\n");
  });
})();
'''

JAVA_DRIVER = r'''

public class Main {
    static String s; static int p;
    static void ws() { while (p < s.length() && Character.isWhitespace(s.charAt(p))) p++; }
    static Object parse() {
        ws(); char c = s.charAt(p);
        if (c == '{') { p++; java.util.LinkedHashMap<String, Object> m = new java.util.LinkedHashMap<>(); ws();
            if (s.charAt(p) == '}') { p++; return m; }
            while (true) { ws(); String k = (String) parse(); ws(); p++; m.put(k, parse()); ws(); if (s.charAt(p++) == '}') return m; } }
        if (c == '[') { p++; java.util.ArrayList<Object> l = new java.util.ArrayList<>(); ws();
            if (s.charAt(p) == ']') { p++; return l; }
            while (true) { l.add(parse()); ws(); if (s.charAt(p++) == ']') return l; } }
        if (c == '"') { p++; StringBuilder b = new StringBuilder();
            while (true) { char ch = s.charAt(p++);
                if (ch == '"') return b.toString();
                if (ch == '\\') { char e = s.charAt(p++);
                    switch (e) { case 'n': b.append('\n'); break; case 't': b.append('\t'); break; case 'r': b.append('\r'); break;
                        case 'b': b.append('\b'); break; case 'f': b.append('\f'); break;
                        case 'u': b.append((char) Integer.parseInt(s.substring(p, p + 4), 16)); p += 4; break; default: b.append(e); }
                } else b.append(ch); } }
        if (s.startsWith("null", p)) { p += 4; return null; }
        if (s.startsWith("true", p)) { p += 4; return Boolean.TRUE; }
        if (s.startsWith("false", p)) { p += 5; return Boolean.FALSE; }
        int st = p; while (p < s.length() && "+-0123456789.eE".indexOf(s.charAt(p)) >= 0) p++;
        String n = s.substring(st, p);
        if (n.contains(".") || n.contains("e") || n.contains("E")) return Double.parseDouble(n);
        java.math.BigInteger big = new java.math.BigInteger(n);
        return big.bitLength() < 64 ? (Object) big.longValue() : (Object) big;
    }
    static String q(String x) {
        StringBuilder b = new StringBuilder("\"");
        for (char ch : x.toCharArray()) {
            if (ch == '"' || ch == '\\') b.append('\\').append(ch);
            else if (ch == '\n') b.append("\\n"); else if (ch == '\r') b.append("\\r"); else if (ch == '\t') b.append("\\t");
            else if (ch < 0x20) b.append(String.format("\\u%04x", (int) ch)); else b.append(ch);
        }
        return b.append('"').toString();
    }
    static String json(Object o) {
        if (o == null) return "null";
        if (o instanceof String) return q((String) o);
        if (o instanceof Character) return q(String.valueOf(o));
        if (o instanceof Boolean) return o.toString();
        if (o instanceof Double || o instanceof Float) { double d = ((Number) o).doubleValue();
            return (d == Math.rint(d) && !Double.isInfinite(d)) ? String.valueOf((long) d) : String.valueOf(d); }
        if (o instanceof Number) return o.toString();
        if (o instanceof Enum) return q(((Enum<?>) o).name());
        if (o instanceof java.util.Optional) return json(((java.util.Optional<?>) o).orElse(null));
        if (o.getClass().isArray()) { StringBuilder b = new StringBuilder("[");
            for (int i = 0; i < java.lang.reflect.Array.getLength(o); i++) { if (i > 0) b.append(','); b.append(json(java.lang.reflect.Array.get(o, i))); }
            return b.append(']').toString(); }
        if (o instanceof java.util.Collection) { StringBuilder b = new StringBuilder("["); boolean f = true;
            for (Object x : (java.util.Collection<?>) o) { if (!f) b.append(','); f = false; b.append(json(x)); }
            return b.append(']').toString(); }
        if (o instanceof java.util.Map) { StringBuilder b = new StringBuilder("{"); boolean f = true;
            for (java.util.Map.Entry<?, ?> e : ((java.util.Map<?, ?>) o).entrySet()) { if (!f) b.append(','); f = false;
                b.append(q(String.valueOf(e.getKey()))).append(':').append(json(e.getValue())); }
            return b.append('}').toString(); }
        return q(o.toString());
    }
    static Class<?> raw(java.lang.reflect.Type t) {
        if (t instanceof Class) return (Class<?>) t;
        if (t instanceof java.lang.reflect.ParameterizedType) return (Class<?>) ((java.lang.reflect.ParameterizedType) t).getRawType();
        if (t instanceof java.lang.reflect.GenericArrayType) return java.lang.reflect.Array.newInstance(raw(((java.lang.reflect.GenericArrayType) t).getGenericComponentType()), 0).getClass();
        return Object.class;
    }
    static java.lang.reflect.Type arg(java.lang.reflect.Type t, int i) {
        return t instanceof java.lang.reflect.ParameterizedType ? ((java.lang.reflect.ParameterizedType) t).getActualTypeArguments()[i] : Object.class;
    }
    @SuppressWarnings("unchecked")
    static Object conv(Object v, java.lang.reflect.Type t) {
        Class<?> c = raw(t);
        if (v == null) { if (c.isPrimitive()) throw new IllegalArgumentException("null for " + c); return null; }
        if (c == Object.class) return v;
        if (v instanceof Number) { Number n = (Number) v;
            if (c == int.class || c == Integer.class) return n.intValue();
            if (c == long.class || c == Long.class) return n.longValue();
            if (c == double.class || c == Double.class) return n.doubleValue();
            if (c == float.class || c == Float.class) return n.floatValue();
            if (c == short.class || c == Short.class) return n.shortValue();
            if (c == byte.class || c == Byte.class) return n.byteValue();
            if (c == java.math.BigInteger.class) return new java.math.BigInteger(n.toString());
            if (c == java.math.BigDecimal.class) return new java.math.BigDecimal(n.toString());
            if (c == String.class) return n.toString();
            throw new IllegalArgumentException("number for " + c); }
        if (v instanceof Boolean) { if (c == boolean.class || c == Boolean.class) return v; throw new IllegalArgumentException("bool for " + c); }
        if (v instanceof String) { String x = (String) v;
            if (c == String.class || c == CharSequence.class) return x;
            if ((c == char.class || c == Character.class) && x.length() == 1) return x.charAt(0);
            if (c == char[].class) return x.toCharArray();
            if (c.isEnum()) { for (Object e : c.getEnumConstants()) if (((Enum<?>) e).name().equalsIgnoreCase(x.replace(" ", "_"))) return e; }
            throw new IllegalArgumentException("string for " + c); }
        if (v instanceof java.util.List) { java.util.List<Object> l = (java.util.List<Object>) v;
            if (c.isArray()) { Class<?> ct = c.getComponentType();
                java.lang.reflect.Type gt = t instanceof java.lang.reflect.GenericArrayType ? ((java.lang.reflect.GenericArrayType) t).getGenericComponentType() : ct;
                Object a = java.lang.reflect.Array.newInstance(ct, l.size());
                for (int i = 0; i < l.size(); i++) java.lang.reflect.Array.set(a, i, conv(l.get(i), gt));
                return a; }
            if (java.util.Collection.class.isAssignableFrom(c)) {
                java.util.Collection<Object> out = java.util.Set.class.isAssignableFrom(c) ? new java.util.LinkedHashSet<>() : new java.util.ArrayList<>();
                for (Object x : l) out.add(conv(x, arg(t, 0)));
                return out; }
            throw new IllegalArgumentException("list for " + c); }
        if (v instanceof java.util.Map && java.util.Map.class.isAssignableFrom(c)) {
            java.util.Map<Object, Object> out = new java.util.LinkedHashMap<>();
            for (java.util.Map.Entry<String, Object> e : ((java.util.Map<String, Object>) v).entrySet()) {
                java.lang.reflect.Type kt = arg(t, 0); Class<?> kc = raw(kt);
                Object k = (kc == Character.class) ? (Object) e.getKey().charAt(0) : (kc == Integer.class) ? (Object) Integer.valueOf(e.getKey()) : e.getKey();
                out.put(k, conv(e.getValue(), arg(t, 1))); }
            return out; }
        throw new IllegalArgumentException("cannot convert to " + c);
    }
    static String norm(String n) { return n.toLowerCase().replaceAll("[^a-z0-9]", ""); }
    static Object call(java.util.List<Object> classes, String fn, java.util.List<Object> args) throws Throwable {
        String want = norm(fn);
        // the method with that name; else, when the learner's classes have exactly one method taking that many
        // arguments, that one (the Java track often names it differently, e.g. isValid for valid)
        java.util.List<java.lang.reflect.Method> named = new java.util.ArrayList<>(), sized = new java.util.ArrayList<>();
        for (Object cn : classes) {
            Class<?> c; try { c = Class.forName((String) cn); } catch (ClassNotFoundException e) { continue; }
            for (java.lang.reflect.Method m : c.getDeclaredMethods()) {
                if (m.isSynthetic() || m.getParameterCount() != args.size() || m.getName().equals("main")) continue;
                if (norm(m.getName()).equals(want)) named.add(m); else if (!m.getName().startsWith("lambda$")) sized.add(m);
            }
        }
        java.util.List<java.lang.reflect.Method> tryThese = !named.isEmpty() ? named : sized.size() == 1 ? sized : named;
        Throwable last = null;
        {
            for (java.lang.reflect.Method m : tryThese) {
                Class<?> c = m.getDeclaringClass();
                Object[] vs = new Object[args.size()];
                try { java.lang.reflect.Type[] ts = m.getGenericParameterTypes(); for (int i = 0; i < vs.length; i++) vs[i] = conv(args.get(i), ts[i]); }
                catch (RuntimeException e) { last = e; continue; }
                m.setAccessible(true);
                Object target = null;
                if (!java.lang.reflect.Modifier.isStatic(m.getModifiers())) {
                    java.lang.reflect.Constructor<?> k = c.getDeclaredConstructor(); k.setAccessible(true); target = k.newInstance(); }
                try { return m.invoke(target, vs); } catch (java.lang.reflect.InvocationTargetException e) { throw e.getCause(); }
            }
        }
        if (last != null) throw new IllegalArgumentException("arguments don't match " + fn + ": " + last.getMessage());
        throw new NoSuchMethodException("no method " + fn + " with " + args.size() + " parameter(s)");
    }
    @SuppressWarnings("unchecked")
    public static void main(String[] argv) throws Exception {
        s = new String(System.in.readAllBytes(), "UTF-8"); p = 0;
        java.util.Map<String, Object> data = (java.util.Map<String, Object>) parse();
        java.util.List<Object> classes = (java.util.List<Object>) data.get("classes");
        java.util.List<Object> cases = (java.util.List<Object>) data.get("cases");
        java.io.PrintStream real = new java.io.PrintStream(new java.io.FileOutputStream(java.io.FileDescriptor.out), true, "UTF-8");
        for (int i = 0; i < cases.size(); i++) {
            java.util.Map<String, Object> c = (java.util.Map<String, Object>) cases.get(i);
            java.io.ByteArrayOutputStream buf = new java.io.ByteArrayOutputStream();
            System.setOut(new java.io.PrintStream(buf, true, "UTF-8"));
            String status = "ok", value;
            try { value = json(call(classes, (String) c.get("fn"), (java.util.List<Object>) c.get("args"))); }
            catch (Throwable e) { status = "err"; value = q(e.getClass().getSimpleName() + (e.getMessage() != null ? ": " + e.getMessage() : "")); }
            System.setOut(real);
            real.println("\u001e{\"i\":" + i + ",\"status\":\"" + status + "\",\"value\":" + value + ",\"printed\":" + q(buf.toString("UTF-8")) + "}");
        }
        real.flush();
    }
}
'''

_JS_NAME = re.compile(r"(?:^|[\s;])(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function\s*\*?\s*|(?:const|let|var|class)\s+)([A-Za-z_$][\w$]*)")
_JAVA_TYPE = re.compile(r"\b(?:class|enum|record|interface)\s+([A-Za-z_]\w*)")
_JS_RESERVED = {"if", "for", "while", "return", "new", "this", "await", "yield", "default", "function", "class"}


def program(language: str, code: str) -> str:
    """The learner's code with the driver for its language added."""
    if language == "python":
        return code + PY_DRIVER
    if language == "javascript":
        body = re.sub(r"^\s*export\s+default\s+", "", code, flags=re.M)
        body = re.sub(r"^(\s*)export\s+(?=(async\s+)?(function|const|let|var|class)\b)", r"\1", body, flags=re.M)
        body = re.sub(r"^\s*export\s*\{[^}]*\};?\s*$", "", body, flags=re.M)
        names = sorted({n for n in _JS_NAME.findall(body) if n not in _JS_RESERVED})
        lookup = "\n  ".join(f'try {{ if (typeof {n} === "function") __fns[__norm("{n}")] = {n}; }} catch (e) {{}}' for n in names)
        return body + "\n" + JS_DRIVER.replace("__NAMES__", lookup)
    if language == "java":
        body = re.sub(r"^\s*package\s+[\w.]+\s*;", "", code, flags=re.M)
        imports = re.findall(r"^\s*import\s+(?:static\s+)?[\w.*]+\s*;", body, flags=re.M)
        body = re.sub(r"^\s*import\s+(?:static\s+)?[\w.*]+\s*;", "", body, flags=re.M)
        body = re.sub(r"^(\s*)public\s+(?=(?:final\s+|abstract\s+)?(?:class|interface|enum|record)\b)", r"\1", body, flags=re.M)
        # Main must be the first class: `java Main.java` runs the first class in the file
        return "\n".join(i.strip() for i in imports) + "\n" + JAVA_DRIVER + "\n" + body
    raise Invalid(f"Language {language} is not supported")


def _stdin(language: str, code: str, cases: list[dict]) -> str:
    data: dict = {"cases": [{"fn": c["fn"], "names": c["names"], "args": c["args"]} for c in cases]}
    if language == "java":
        data["classes"] = list(dict.fromkeys(_JAVA_TYPE.findall(code)))
    return json.dumps(data)


# ---------- running and checking ----------

def same(actual, expected) -> bool:
    """Returned value equals the expected one: numbers within rounding, lists in order, objects by key."""
    if isinstance(expected, bool) or isinstance(actual, bool):
        return actual is expected if isinstance(actual, bool) and isinstance(expected, bool) else False
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        return math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9)
    if isinstance(expected, list) and isinstance(actual, list):
        return len(actual) == len(expected) and all(same(a, e) for a, e in zip(actual, expected))
    if isinstance(expected, dict) and isinstance(actual, dict):
        return actual.keys() == expected.keys() and all(same(actual[k], expected[k]) for k in expected)
    return actual == expected


def run_cases(runner: CodeRunner, problem: dict, code: str, cases: list[dict]) -> RunResult:
    """Run the learner's code on these cases in one program. A case with "expected" missing (the learner's own
    input) only has to run; anything else must return the expected value (or raise, when an error is expected)."""
    if len(code) > MAX_CODE_CHARS:
        raise Invalid("Code is too long")
    language = problem["language"]
    out, err, rc, timed_out = runner.run(language, program(language, code), _stdin(language, code, cases))
    out, err = out or "", err or ""
    results: dict[int, dict] = {}
    before: list[str] = []  # printed before the first case (top-level code)
    for line in out.replace("\r\n", "\n").split("\n"):  # not splitlines(): it treats the \x1e mark as a line break
        if line.startswith(MARK):
            try:
                r = json.loads(line[1:])
                results[int(r["i"])] = r
                continue
            except (ValueError, KeyError, TypeError):
                pass
        if not results:
            before.append(line)
    crash = err.strip()
    error_type = classify_error(err) if (rc != 0 or timed_out) else None
    outcomes, status, first_error = [], "ok", None
    for i, c in enumerate(cases):
        r = results.get(i)
        expected = c.get("expected", None) if "expected" in c else None
        checked = "expected" in c
        printed, actual, e = None, None, None
        if r is None:
            e = "Time limit exceeded" if timed_out else (crash.splitlines()[-1] if crash else "Program stopped before this test")
            passed = False
            if status == "ok":
                status = "timeout" if timed_out else ("compile_error" if error_type in ("SyntaxError", "IndentationError", "CompileError") else "runtime_error")
        else:
            printed = (r.get("printed") or "").rstrip("\n") or None
            if r["status"] == "ok":
                actual = show(r["value"])
                passed = not checked or (not _wants_error(expected) and same(r["value"], expected))
            else:
                e = str(r["value"])
                passed = checked and _wants_error(expected)
                if not passed and status == "ok":
                    status = "runtime_error"
                    error_type = error_type or (e.split(":")[0] if ":" in e else None)
            if not passed and status == "ok":
                status = "wrong_answer"
        if e and not first_error and not passed:
            first_error = crash[-1500:] if (r is None and crash) else e
        outcomes.append(TestOutcome(i, passed, bool(c.get("hidden")), c.get("input"),
                                    _expected_text(expected) if checked else None, actual, e, printed))
    return RunResult(status=status, passed=sum(o.passed for o in outcomes), total=len(outcomes), tests=outcomes,
                     stdout="\n".join(before)[-4000:], error=first_error, error_type=error_type)


def _wants_error(expected) -> bool:
    return isinstance(expected, dict) and set(expected) == {"error"}


def run_tests(runner: CodeRunner, problem: dict, code: str, include_hidden: bool = True) -> RunResult:
    """Run code against an Exercism problem's test cases (optionally without the hidden ones)."""
    return run_cases(runner, problem, code, [t for t in problem["tests"] if include_hidden or not t.get("hidden")])


def parse_input(problem: dict, text: str) -> dict:
    """A learner's own test case, written like the examples (`name = value` per line), as a call of the function
    the examples call. Values are JSON; Python spellings (None, True, 'text') are accepted too."""
    first = next((t for t in problem["tests"] if not t.get("hidden")), problem["tests"][0])
    names, values = first["names"], {}
    for line in text.splitlines():
        if not line.strip():
            continue
        m = re.match(r"\s*([A-Za-z_]\w*)\s*=\s*(.+?)\s*$", line)
        if not m:
            raise Invalid(f"Write one argument per line as name = value, like the examples (got: {line.strip()[:60]})")
        values[m.group(1)] = _value(m.group(2))
    if set(values) != set(names):
        raise Invalid(f"Give exactly these arguments: {', '.join(names)}")
    return {"fn": first["fn"], "names": names, "args": [values[n] for n in names], "input": input_text(names, [values[n] for n in names])}


def _value(text: str):
    try:
        return json.loads(text)
    except ValueError:
        try:
            return ast.literal_eval(text)
        except (ValueError, SyntaxError):
            raise Invalid(f"Couldn't read the value {text[:60]}: write it as JSON, e.g. \"text\", 3, [1, 2], null") from None


# ---------- choosing an attempt's problems ----------

_verified: dict[tuple[str, str], tuple[float, dict | None]] = {}  # (tech, slug) -> problem, or None when unusable
_rng = random.Random()


def seed(n: int | None) -> None:
    """Tests: make the choice of problems repeatable."""
    global _rng
    _rng = random.Random(n)


def reference(tech: str, slug: str) -> str | None:
    """Exercism's reference solution of an exercise (tests use it to pass an assessment)."""
    entry = next((e for e in index(tech) if e["slug"] == slug), None)
    p = build(tech, entry) if entry else None
    return p["reference"] if p else None


@dataclass
class Choice:
    """The problems chosen for an assessment attempt, and notes when a level had every problem used already (the oldest
    returns) or had none (the nearest level is used).
    """
    problems: list[dict]
    notes: list[str]


def verified(runner: CodeRunner, tech: str, entry: dict) -> dict | None:
    """The exercise as a problem whose reference solution passes every case through our runner, or None."""
    key = (tech, entry["slug"])
    with _lock:
        hit = _verified.get(key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]
    problem = None
    try:
        p = build(tech, entry)
        if p is not None:
            res = run_tests(runner, p, p["reference"], include_hidden=True)
            if res.total and res.passed == res.total:
                problem = p
            else:
                log.info("exercism %s/%s left out: reference passed %s of %s", tech, entry["slug"], res.passed, res.total)
    except ExternalServiceError:
        raise
    except Exception:  # noqa: BLE001 - a malformed exercise is skipped, never shown
        log.exception("exercism %s/%s could not be prepared", tech, entry["slug"])
    with _lock:
        _verified[key] = (time.time(), problem)
    return problem


def _known_bad(tech: str) -> set[str]:
    with _lock:
        return {k[1] for k, (at, v) in _verified.items() if k[0] == tech and v is None and time.time() - at < CACHE_SECONDS}


def choose_within(runner: CodeRunner, tech: str, concepts: list[str], seen: list[str], focus: list[str] | None = None,
                  rng: random.Random | None = None) -> dict | None:
    """One verified problem for a section checkpoint: every topic the exercise needs (its practices, prerequisites
    and topics) is among `concepts`, the topics the learner has learned, and at least one is in `focus` (the
    section's own topics). The easiest difficulty first and, within it, problems not had before (`seen`, oldest
    first). None when no exercise fits or Exercism can't be reached: the checkpoint then uses one of our own
    practice problems."""
    rng = rng or _rng
    allowed, wanted = set(concepts), set(focus or concepts)
    fits = lambda cs: set(cs) <= allowed and bool(set(cs) & wanted)  # noqa: E731
    try:
        entries = [e for e in index(tech) if fits(all_concepts(tech, e["topics"]))]
    except ExternalServiceError:
        return None
    seen_set = set(seen)
    for tier in sorted(TIERS):
        lo, hi = TIERS[tier]
        pool = [e for e in entries if lo <= e["difficulty"] <= hi]
        fresh = [e for e in pool if e["slug"] not in seen_set]
        rng.shuffle(fresh)
        again = sorted((e for e in pool if e["slug"] in seen_set), key=lambda e: seen.index(e["slug"]))
        bad = _known_bad(tech)
        for e in [e for e in fresh + again if e["slug"] not in bad][:MAX_TRIES_PER_TIER]:
            try:
                problem = verified(runner, tech, e)
            except ExternalServiceError:
                return None
            if problem:
                return {**problem, "concepts": [c for c in all_concepts(tech, e["topics"]) if c in allowed]}
    return None


def choose(runner: CodeRunner, tech: str, seen: list[str], rng: random.Random | None = None) -> Choice:
    """One verified problem per difficulty (easy, medium, hard), none the learner has had before when possible.
    `seen` lists the slugs of their earlier attempts, oldest first. A difficulty with no usable problem left takes
    the nearest one instead."""
    rng = rng or _rng
    entries = index(tech)
    seen_set, chosen, notes = set(seen), [], []
    taken: set[str] = set()
    for tier in (1, 2, 3):
        problem = None
        for t in sorted(TIERS, key=lambda x: (abs(x - tier), x)):  # this difficulty first, then the nearest
            lo, hi = TIERS[t]
            pool = [e for e in entries if lo <= e["difficulty"] <= hi and e["slug"] not in taken]
            fresh = [e for e in pool if e["slug"] not in seen_set]
            rng.shuffle(fresh)
            # all of this difficulty already had: the one had longest ago comes first
            again = sorted((e for e in pool if e["slug"] in seen_set), key=lambda e: seen.index(e["slug"]))
            known_bad = _known_bad(tech)  # problems already known to be unusable are skipped, not counted as tries
            for e in [e for e in fresh + again if e["slug"] not in known_bad][:MAX_TRIES_PER_TIER]:
                problem = verified(runner, tech, e)
                if problem:
                    if e["slug"] in seen_set:
                        notes.append(f"{TIER_NAMES[tier]}: every problem was already used, so the oldest one returns")
                    break
            if problem:
                if t != tier:
                    notes.append(f"{TIER_NAMES[tier]}: none available, a {TIER_NAMES[t].lower()} problem is used")
                break
        if problem is None:
            raise ExternalServiceError("Couldn't prepare the assessment problems. Try again in a moment.")
        taken.add(problem["slug"])
        chosen.append({**problem, "difficulty": tier if problem["difficulty"] == tier else problem["difficulty"]})
    return Choice(chosen, notes)
