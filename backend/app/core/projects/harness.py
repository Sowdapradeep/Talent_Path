"""Running a project: the learner's files joined into one program, plus a small driver that reads the tests
from stdin, runs each against a fresh app and prints one line per test (MARK + JSON). The checking itself
happens here on the server, so the driver only reports what the app did."""
from __future__ import annotations

import json
import re

from app.core.code_runner import CodeRunner

MARK = "\x1e"

PY_API = r'''

import json as __tp_json, sys as __tp_sys, io as __tp_io, contextlib as __tp_ctx


def __tp_get(obj, path):
    for part in str(path).split("."):
        if isinstance(obj, list):
            obj = obj[int(part)] if part.isdigit() and int(part) < len(obj) else None
        elif isinstance(obj, dict):
            obj = obj.get(part)
        else:
            return None
    return obj


def __tp_sub(v, saved):
    if isinstance(v, str):
        for k, x in saved.items():
            v = v.replace("{{" + k + "}}", str(x))
        return v
    if isinstance(v, list):
        return [__tp_sub(x, saved) for x in v]
    if isinstance(v, dict):
        return {k: __tp_sub(x, saved) for k, x in v.items()}
    return v


def __tp_main():
    data = __tp_json.loads(__tp_sys.stdin.read())
    for i, case in enumerate(data["cases"]):
        out, buf = {"i": i, "steps": []}, __tp_io.StringIO()
        try:
            with __tp_ctx.redirect_stdout(buf):
                handle = create_app()
            saved = {}
            for st in case["steps"]:
                r = __tp_sub(st["req"], saved)
                req = {"method": r.get("method", "GET"), "path": r.get("path", "/"), "query": dict(r.get("query") or {}),
                       "headers": dict(r.get("headers") or {}), "body": r.get("body"), "now": r.get("now", 0)}
                with __tp_ctx.redirect_stdout(buf):
                    res = handle(req)
                if not isinstance(res, dict):
                    raise TypeError('handle() must return a dict like {"status": 200, "body": ...}, not ' + type(res).__name__)
                res = __tp_json.loads(__tp_json.dumps(res, default=str))
                out["steps"].append({"status": res.get("status"), "body": res.get("body")})
                for k, p in (st.get("save") or {}).items():
                    saved[k] = __tp_get(res.get("body"), p)
            out["status"] = "ok"
        except Exception as e:
            out["status"], out["error"] = "error", type(e).__name__ + ": " + str(e)
        out["printed"] = buf.getvalue()[-2000:]
        print("\x1e" + __tp_json.dumps(out, default=str), flush=True)


__tp_main()
'''

JS_API = r'''
;(function () {
  const get = (o, p) => { for (const k of String(p).split(".")) { if (o == null) return null; o = Array.isArray(o) ? o[Number(k)] : o[k]; } return o === undefined ? null : o; };
  const sub = (v, s) => typeof v === "string" ? Object.keys(s).reduce((a, k) => a.split("{{" + k + "}}").join(String(s[k])), v)
    : Array.isArray(v) ? v.map((x) => sub(x, s))
    : v && typeof v === "object" ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, sub(x, s)])) : v;
  const data = JSON.parse(require("fs").readFileSync(0, "utf8"));
  const write = (s) => process.stdout.write(s + "\n");
  let printed = "";
  console.log = console.info = console.warn = console.error = (...a) => { printed += a.map((x) => typeof x === "string" ? x : JSON.stringify(x)).join(" ") + "\n"; };
  data.cases.forEach((c, i) => {
    printed = "";
    const out = { i, steps: [] };
    try {
      if (typeof createApp !== "function") throw new ReferenceError("createApp is not defined: write function createApp() that returns handle(request)");
      const handle = createApp();
      if (typeof handle !== "function") throw new TypeError("createApp() must return the handle(request) function");
      const saved = {};
      for (const st of c.steps) {
        const r = sub(st.req, saved);
        const req = { method: r.method || "GET", path: r.path || "/", query: { ...(r.query || {}) }, headers: { ...(r.headers || {}) },
                      body: r.body === undefined ? null : r.body, now: r.now || 0 };
        let res = handle(req);
        if (res && typeof res.then === "function") throw new TypeError("handle() must return the response object directly, not a Promise");
        if (!res || typeof res !== "object") throw new TypeError("handle() must return an object like { status: 200, body: ... }");
        res = JSON.parse(JSON.stringify(res));
        out.steps.push({ status: res.status === undefined ? null : res.status, body: res.body === undefined ? null : res.body });
        for (const [k, p] of Object.entries(st.save || {})) saved[k] = get(res.body, p);
      }
      out.status = "ok";
    } catch (e) {
      out.status = "error";
      out.error = (e && e.name ? e.name + ": " : "") + (e && e.message ? e.message : String(e));
    }
    out.printed = printed.slice(-2000);
    write("\x1e" + JSON.stringify(out));
  });
})();
'''

_PY_OWN_IMPORT = r"^[ \t]*(?:from[ \t]+(?:\.?{names})[ \t]+import[ \t].*|import[ \t]+(?:{names})(?:[ \t]*,[ \t]*(?:{names}))*)[ \t]*$"
_JS_OWN_REQUIRE = r"^[ \t]*(?:const|let|var)[ \t]+[^=\n]+=[ \t]*require\([\"']\./(?:{names})(?:\.js)?[\"']\)[ \t]*;?[ \t]*$"
_JS_OWN_IMPORT = r"^[ \t]*import[ \t][^\n]*from[ \t]+[\"']\./(?:{names})(?:\.js)?[\"'][ \t]*;?[ \t]*$"


def joined(language: str, files: dict[str, str], order: list[str]) -> str:
    """The files as one program, in order. Imports between the learner's own files are removed: they are one
    program here, so every name is simply in scope."""
    stems = "|".join(re.escape(n.rsplit(".", 1)[0]) for n in order)
    parts = []
    for name in order:
        text = files.get(name, "")
        if language == "python":
            text = re.sub(_PY_OWN_IMPORT.format(names=stems), "", text, flags=re.M)
        else:
            text = re.sub(_JS_OWN_REQUIRE.format(names=stems), "", text, flags=re.M)
            text = re.sub(_JS_OWN_IMPORT.format(names=stems), "", text, flags=re.M)
            text = re.sub(r"^[ \t]*export[ \t]+default[ \t]+(?=(?:async[ \t]+)?function|class)", "", text, flags=re.M)
            text = re.sub(r"^([ \t]*)export[ \t]+(?=(?:async[ \t]+)?(?:function|const|let|var|class)\b)", r"\1", text, flags=re.M)
            text = re.sub(r"^[ \t]*export[ \t]*\{[^}]*\};?[ \t]*$", "", text, flags=re.M)
            text = re.sub(r"^[ \t]*module\.exports[ \t]*=.*$", "", text, flags=re.M)
        parts.append(f"# ---- {name} ----\n{text}" if language == "python" else f"// ---- {name} ----\n{text}")
    return "\n\n".join(parts)


def execute(runner: CodeRunner, language: str, program: str, cases: list[dict]) -> tuple[dict[int, dict], str, str]:
    """Run once with every case; returns (reports by case index, printed before any report, crash text)."""
    out, err, rc, timed_out = runner.run(language, program, json.dumps({"cases": cases}))
    out, err = out or "", err or ""
    reports: dict[int, dict] = {}
    before: list[str] = []
    for line in out.replace("\r\n", "\n").split("\n"):
        if line.startswith(MARK):
            try:
                r = json.loads(line[1:])
                reports[int(r["i"])] = r
                continue
            except (ValueError, KeyError, TypeError):
                pass
        if not reports:
            before.append(line)
    crash = ""
    if timed_out:
        crash = "Time limit exceeded: the tests have 2 seconds in all. Look for a loop that never ends."
    elif rc != 0 and err.strip():
        crash = err.strip()[-1500:]
    return reports, "\n".join(before).strip(), crash


def missing(crash: str) -> str:
    """Return the message for a test that got no result: the last line of the crash output, or a default."""
    return (crash.strip().splitlines()[-1] if crash.strip() else "") or "The program stopped before this test"
