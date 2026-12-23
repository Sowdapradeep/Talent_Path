"""Frontend and full-stack projects, written as plain-JavaScript components.

The runner has no browser, bundler or React, so components are functions that return element trees made with
`h(tag, props, ...children)` (given in ui.js, read only), like React without JSX:

- `initialState(props, api)` returns the first state;
- `update(state, action, api)` returns the next state (the reducer, as in React's useReducer);
- `App(state, dispatch)` returns the screen. Event props get plain values: `onClick()`, `onInput(value)`,
  `onSubmit()`.

Tests render the app, click buttons, type into inputs, submit forms and check what is on the screen. For the
full-stack track (Next.js) the page talks to the app's own API through `api(request)`, and tests also call that
API directly, so the page and the API are tested together."""
from __future__ import annotations

import json

from app.core.projects import Track, register, short, subset
from app.core.projects.api import JS_REF, JS_REF_COMMON, _js_config
from app.core.projects.domains import DOMAINS, Domain
from app.core.projects.harness import execute, joined, missing

UI_KIT = r'''// ui.js (given, read only): React-style elements without a build step.
// h("li", { className: "item", onClick: () => dispatch({ type: "pick" }) }, "text", h("span", null, "more"))
function h(tag, props, ...children) {
  props = props || {};
  if (typeof tag === "function") return tag({ ...props, children });
  const kids = [];
  const add = (c) => {
    if (Array.isArray(c)) c.forEach(add);
    else if (c !== null && c !== undefined && c !== false && c !== true && c !== "") kids.push(typeof c === "object" ? c : String(c));
  };
  children.forEach(add);
  return { tag, props, children: kids };
}
'''

JS_UI = r'''
;(function () {
  const data = JSON.parse(require("fs").readFileSync(0, "utf8"));
  const write = (s) => process.stdout.write(s + "\n");
  let printed = "";
  console.log = console.info = console.warn = console.error = (...a) => { printed += a.map((x) => typeof x === "string" ? x : JSON.stringify(x)).join(" ") + "\n"; };
  const text = (n) => typeof n === "string" ? n : (n.children || []).map(text).join("");
  const all = (n, acc = []) => { if (n && typeof n === "object") { acc.push(n); (n.children || []).forEach((c) => all(c, acc)); } return acc; };
  const match = (n, sel) => Object.entries(sel).every(([k, v]) => k === "within" ? true : k === "tag" ? n.tag === v
    : k === "text" ? text(n).trim() === v : k === "textHas" ? text(n).includes(v) : n.props && String(n.props[k]) === String(v));
  const find = (root, sel) => {
    let scope = root;
    if (sel.within) { scope = all(root).find((x) => match(x, sel.within)); if (!scope) return null; }
    return all(scope).find((x) => match(x, sel)) || null;
  };
  const snap = (n) => typeof n === "string" ? n : { tag: n.tag, props: Object.fromEntries(Object.entries(n.props || {})
    .filter(([k, v]) => typeof v !== "function" && k !== "children" && (v === null || typeof v !== "object"))), children: (n.children || []).map(snap) };
  const events = { click: "onClick", input: "onInput", submit: "onSubmit" };
  data.cases.forEach((c, i) => {
    printed = "";
    const out = { i, steps: [] };
    try {
      if (typeof initialState !== "function") throw new ReferenceError("initialState is not defined");
      if (typeof App !== "function") throw new ReferenceError("App is not defined");
      const api = c.api ? createApp() : null;
      const saved = {};
      const sub = (v) => typeof v === "string" ? Object.keys(saved).reduce((a, k) => a.split("{{" + k + "}}").join(String(saved[k])), v)
        : Array.isArray(v) ? v.map(sub) : v && typeof v === "object" ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, sub(x)])) : v;
      const call = (r) => { const res = api({ method: "GET", path: "/", query: {}, headers: {}, body: null, now: 0, ...sub(r) }); return JSON.parse(JSON.stringify(res === undefined ? null : res)); };
      for (const r of c.before || []) call(r);
      let state = initialState({ ...(c.props || {}) }, api);
      const dispatch = (a) => { const next = typeof update === "function" ? update(state, a, api) : state; if (next === undefined) throw new TypeError("update() must return the new state"); state = next; };
      const render = () => { const v = App(state, dispatch); if (!v || typeof v !== "object" || !v.tag) throw new TypeError("App() must return an element made with h()"); return v; };
      let view = render();
      for (const st of c.steps) {
        if (st.do === "render") { out.steps.push({ view: snap(view) }); continue; }
        if (st.do === "req") { const res = call(st.req) || {}; for (const [k, p] of Object.entries(st.save || {})) saved[k] = res.body ? res.body[p] : null; out.steps.push({ status: res.status === undefined ? null : res.status, body: res.body === undefined ? null : res.body }); view = render(); continue; }
        const n = find(view, st.on);
        if (!n) throw new Error("Nothing on the screen matches " + JSON.stringify(st.on));
        const fn = n.props[events[st.do]];
        if (typeof fn !== "function") throw new TypeError("The element matching " + JSON.stringify(st.on) + " has no " + events[st.do]);
        if (st.do === "input") fn(st.value); else fn();
        view = render();
        out.steps.push({ view: snap(view) });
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

# ---------- checking a screen ----------


def _text(n) -> str:
    return n if isinstance(n, str) else "".join(_text(c) for c in n.get("children", []))


def _nodes(n, acc=None):
    acc = [] if acc is None else acc
    if isinstance(n, dict):
        acc.append(n)
        for c in n.get("children", []):
            _nodes(c, acc)
    return acc


def _match(n: dict, sel: dict) -> bool:
    for k, v in sel.items():
        if k == "within":
            continue
        if k == "tag":
            ok = n.get("tag") == v
        elif k == "text":
            ok = _text(n).strip() == v
        elif k == "textHas":
            ok = v in _text(n)
        else:
            ok = str(n.get("props", {}).get(k)) == str(v) if k in n.get("props", {}) else False
        if not ok:
            return False
    return True


def find_all(view: dict, sel: dict) -> list[dict]:
    """Return every element in a rendered view that matches a selector (tag, text, attributes), optionally inside
    another element.
    """
    scope = view
    if "within" in sel:
        scope = next((x for x in _nodes(view) if _match(x, sel["within"])), None)
        if scope is None:
            return []
    return [x for x in _nodes(scope) if _match(x, sel)]


def _sel_text(sel: dict) -> str:
    bits = [sel.get("tag", "element")]
    for k, v in sel.items():
        if k not in ("tag", "within"):
            bits.append(f'{k}="{v}"')
    s = " ".join(bits)
    return f"{s} inside {_sel_text(sel['within'])}" if "within" in sel else s


def check_view(view: dict, expect: list[dict]) -> str | None:
    """None when every check holds, otherwise what is wrong."""
    for e in expect:
        found = find_all(view, e["sel"])
        what = _sel_text(e["sel"])
        if "count" in e and len(found) != e["count"]:
            return f"expected {e['count']} × {what}, found {len(found)}"
        if "texts" in e:
            got = [_text(x).strip() for x in found]
            if got != e["texts"]:
                return f"{what} texts are {json.dumps(got, ensure_ascii=False)}, expected {json.dumps(e['texts'], ensure_ascii=False)}"
        if "text" in e:
            if not found:
                return f"no {what} on the screen"
            got = _text(found[0]).strip()
            if got != e["text"]:
                return f"{what} says {json.dumps(got, ensure_ascii=False)}, expected {json.dumps(e['text'], ensure_ascii=False)}"
        if "has" in e:
            if not found or e["has"].lower() not in _text(found[0]).lower():
                return f"no {what} containing {json.dumps(e['has'], ensure_ascii=False)}"
        if "prop" in e:
            if not found:
                return f"no {what} on the screen"
            got = found[0].get("props", {}).get(e["prop"])
            want = e["eq"]
            ok = (bool(got) is want) if isinstance(want, bool) else (str(got if got is not None else "") == str(want))
            if not ok:
                return f"{what} has {e['prop']}={json.dumps(got)}, expected {json.dumps(want)}"
    return None


def _show_view(view: dict, depth: int = 0) -> str:
    if isinstance(view, str):
        return "  " * depth + json.dumps(view, ensure_ascii=False)
    props = " ".join(f'{k}="{v}"' for k, v in view.get("props", {}).items())
    head = "  " * depth + f"<{view.get('tag')}{(' ' + props) if props else ''}>"
    kids = view.get("children", [])
    if len(kids) == 1 and isinstance(kids[0], str):
        return head + kids[0] + f"</{view.get('tag')}>"
    return "\n".join([head, *(_show_view(c, depth + 1) for c in kids)])


def _describe(st: dict) -> str:
    if st["do"] == "render":
        return "Render the app" + (f" with props {json.dumps(st.get('props_note'), ensure_ascii=False)}" if st.get("props_note") else "")
    if st["do"] == "req":
        r = st["req"]
        auth = f"   [signed in as {r['headers']['authorization'].split('{{')[1].rstrip('}')}]" if r.get("headers") else ""
        return f"API: {r['method']} {r['path']}" + (f" {json.dumps(r['body'], ensure_ascii=False)}" if "body" in r else "") + auth
    target = _sel_text(st["on"])
    if st["do"] == "input":
        return f"Type {json.dumps(st['value'], ensure_ascii=False)} into {target}"
    return f"{'Click' if st['do'] == 'click' else 'Submit'} {target}"


def _describe_expect(st: dict) -> str:
    if st["do"] == "req":
        e = st["expect"]
        return f"{e['status']}" + (f" {short(e['body'], 300)}" if "body" in e else "")
    parts = []
    for e in st.get("expect", []):
        w = _sel_text(e["sel"])
        if "count" in e:
            parts.append(f"{e['count']} × {w}")
        if "texts" in e:
            parts.append(f"{w}: {json.dumps(e['texts'], ensure_ascii=False)}")
        if "text" in e:
            parts.append(f"{w} says {json.dumps(e['text'], ensure_ascii=False)}")
        if "has" in e:
            parts.append(f"{w} contains {json.dumps(e['has'], ensure_ascii=False)}")
        if "prop" in e:
            parts.append(f"{w} {e['prop']} = {json.dumps(e['eq'])}")
    return "; ".join(parts) or "(no check)"


def case(name: str, steps: list[dict], *, props=None, before=None, api=False, hidden=False) -> dict:
    """Make a UI test case from its steps, with the readable input and expected output shown to the learner."""
    lines = [name]
    if before:
        lines += [f"Before: {r['method']} {r['path']}" + (f" {json.dumps(r.get('body'), ensure_ascii=False)}" if "body" in r else "")
                  for r in before]
    if props is not None:
        lines.append(f"props: {json.dumps(props, ensure_ascii=False)}")
    shown = [s for s in steps if s.get("expect") is not None or s["do"] != "render"]
    lines += [f"{k}. {_describe(s)}" for k, s in enumerate(shown, 1)]
    out_lines = [f"{k}. {_describe_expect(s)}" for k, s in enumerate(shown, 1) if s.get("expect") is not None]
    return {"name": name, "props": props, "before": before or [], "api": api, "steps": steps, "hidden": hidden,
            "input": "\n".join(lines), "output": "\n".join(out_lines)}


def render(*expect) -> dict:
    """Test step: render the app and check what is on screen."""
    return {"do": "render", "expect": list(expect)}


def click(on: dict, *expect) -> dict:
    """Test step: click an element, then optionally check the screen."""
    return {"do": "click", "on": on, "expect": list(expect) or None}


def typed(on: dict, value: str, *expect) -> dict:
    """Test step: type a value into an input, then optionally check the screen."""
    return {"do": "input", "on": on, "value": value, "expect": list(expect) or None}


def submit(*expect, on=None) -> dict:
    """Test step: submit a form, then optionally check the screen."""
    return {"do": "submit", "on": on or {"tag": "form"}, "expect": list(expect) or None}


def req(method: str, path: str, body=None, *, token: str | None = None, save: dict | None = None, status: int,
        expect_body=None) -> dict:
    """Test step: call the app's own API directly and check the response."""
    r: dict = {"method": method, "path": path}
    if body is not None:
        r["body"] = body
    if token:
        r["headers"] = {"authorization": "Bearer {{" + token + "}}"}
    e: dict = {"status": status}
    if expect_body is not None:
        e["body"] = expect_body
    return {"do": "req", "req": r, "expect": e, **({"save": save} if save else {})}


def X(sel: dict, **check) -> dict:
    """Make an on-screen expectation: a selector plus what must be true of it (count, text and so on)."""
    return {"sel": sel, **check}


# ---------- what the screens must show ----------

def _shown(d: Domain, v) -> str:
    return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)


def _count(d: Domain, n: int) -> str:
    return f"{n} {d.entity if n == 1 else d.entities}"


def comp_tests(tier: int, d: Domain) -> list[dict]:
    """Return the test cases for the front-end component project at this tier."""
    items = [d.item(i, id=i + 1) for i in range(5)]
    three = items[:3]
    by_name = lambda xs: sorted(xs, key=lambda x: x[d.f1].lower())  # noqa: E731
    h2 = {"tag": "h2"}
    li = {"tag": "li"}
    if tier == 1:
        mixed = [{"id": 1, d.f1: "zeta " + d.samples[0][0], d.f2: d.samples[0][1]},
                 {"id": 2, d.f1: "Alpha " + d.samples[1][0], d.f2: d.samples[1][1]},
                 {"id": 3, d.f1: "beta " + d.samples[2][0], d.f2: d.samples[2][1]}]
        return [
            case(f"Shows every {d.entity}, sorted by {d.f1}", [render(
                X({"tag": "h1"}, text=d.Entities), X(li, count=3), X(h2, texts=[x[d.f1] for x in by_name(three)]),
                X({"tag": "span"}, texts=[_shown(d, x[d.f2]) for x in by_name(three)]))], props={"items": three}),
            case("Shows the count", [render(X({"tag": "p", "className": "count"}, text=_count(d, 3)))], props={"items": three}),
            case(f"Shows a message when there are no {d.entities}", [render(
                X(li, count=0), X({"tag": "ul"}, count=0), X({"tag": "p", "className": "empty"}, text=f"No {d.entities} yet"),
                X({"tag": "p", "className": "count"}, text=_count(d, 0)))], props={"items": []}),
            case("One is singular", [render(X({"tag": "p", "className": "count"}, text=_count(d, 1)), X(li, count=1))],
                 props={"items": items[:1]}, hidden=True),
            case("Sorting ignores upper and lower case", [render(X(h2, texts=[x[d.f1] for x in by_name(mixed)]))],
                 props={"items": mixed}, hidden=True),
            case(f"No empty message when there are {d.entities}", [render(X({"tag": "p", "className": "empty"}, count=0))],
                 props={"items": items}, hidden=True),
            case(f"Five {d.entities}", [render(X(li, count=5), X(h2, texts=[x[d.f1] for x in by_name(items)]),
                                             X({"tag": "p", "className": "count"}, text=_count(d, 5)))],
                 props={"items": items}, hidden=True),
            case(f"Each {d.entity} keeps its id", [render(X({"tag": "li", "data-id": 2}, count=1),
                                                        X({"tag": "h2", "within": {"tag": "li", "data-id": 2}},
                                                          text=items[1][d.f1]))],
                 props={"items": three}, hidden=True),
        ]
    f1_in, f2_in = {"tag": "input", "name": d.f1}, {"tag": "input", "name": d.f2}
    alert = {"tag": "p", "role": "alert"}
    new = d.samples[3]
    add = [typed(f1_in, new[0]), typed(f2_in, _shown(d, new[1])), submit()]
    bad_f2 = "lots" if d.kind == "number" else "   "
    f2_msg = f"Enter a valid {d.f2}." if d.kind == "number" else f"Enter a {d.f2}."
    if tier == 2:
        search = {"tag": "input", "name": "search"}
        matches = [x for x in items if d.q.lower() in x[d.f1].lower()]
        return [
            case(f"Lists the {d.entities} and an empty form", [render(
                X(li, count=3), X(h2, texts=[x[d.f1] for x in three]), X({"tag": "p", "className": "count"}, text="Showing 3 of 3"),
                X(f1_in, prop="value", eq=""), X(alert, count=0))], props={"items": three}),
            case(f"Adds a {d.entity}", [render(), *add[:-1],
                                         submit(X(li, count=4), X(h2, texts=[*(x[d.f1] for x in three), new[0]]),
                                                X({"tag": "span"}, texts=[*(_shown(d, x[d.f2]) for x in three), _shown(d, new[1])]))],
                 props={"items": three}),
            case(f"A blank {d.f1} shows an error", [render(), typed(f1_in, "   "), typed(f2_in, _shown(d, new[1])),
                                                  submit(X(alert, text=f"Enter a {d.f1}."), X(li, count=3))],
                 props={"items": three}),
            case(f"A bad {d.f2} shows an error", [render(), typed(f1_in, new[0]), typed(f2_in, bad_f2),
                                                submit(X(alert, text=f2_msg), X(li, count=3))], props={"items": three}, hidden=True),
            case("The form clears after adding", [render(), *add[:-1], submit(X(f1_in, prop="value", eq=""),
                                                                              X(f2_in, prop="value", eq=""), X(alert, count=0))],
                 props={"items": three}, hidden=True),
            case("Inputs show what was typed", [render(), typed(f1_in, "Half typed", X(f1_in, prop="value", eq="Half typed"))],
                 props={"items": three}, hidden=True),
            case("The error goes away after a good add", [render(), submit(X(alert, count=1)), *add[:-1],
                                                          submit(X(alert, count=0), X(li, count=4))],
                 props={"items": three}, hidden=True),
            case(f"Search by {d.f1}, in any case", [render(), typed(search, d.q.upper(),
                                                                    X(h2, texts=[x[d.f1] for x in matches]),
                                                                    X({"tag": "p", "className": "count"},
                                                                      text=f"Showing {len(matches)} of 5"))],
                 props={"items": items}, hidden=True),
            case("A search with no match says so", [render(), typed(search, "zzzz", X(li, count=0),
                                                                    X({"tag": "p", "className": "empty"}, text="No matches"))],
                 props={"items": items}, hidden=True),
            case(f"New {d.entities} get the next id", [render(), *add[:-1], submit(X({"tag": "li", "data-id": 6}, count=1))],
                 props={"items": items}, hidden=True),
        ]
    # tier 3: star, delete with undo, tabs, remove starred
    first = {"tag": "li", "data-id": 1}
    star1 = {"tag": "button", "text": "Star", "within": first}
    count = {"tag": "p", "className": "count"}
    starred_tab = {"tag": "button", "text": "Starred"}
    all_tab = {"tag": "button", "text": "All"}
    remove = {"tag": "button", "text": "Remove starred"}
    return [
        case(f"Lists the {d.entities} with Star and Delete buttons", [render(
            X(li, count=3), X({"tag": "button", "text": "Star"}, count=3), X({"tag": "button", "text": "Delete"}, count=3),
            X(count, text="0 starred of 3"), X(remove, prop="disabled", eq=True), X(all_tab, prop="aria-pressed", eq=True))],
             props={"items": three}),
        case(f"Star a {d.entity}", [render(), click(star1, X({"tag": "li", "className": "starred"}, count=1),
                                                     X({"tag": "button", "text": "Unstar", "within": first}, count=1),
                                                     X(count, text="1 starred of 3"), X(remove, prop="disabled", eq=False))],
             props={"items": three}),
        case(f"Delete a {d.entity}", [render(), click({"tag": "button", "text": "Delete", "within": {"tag": "li", "data-id": 2}},
                                                       X(li, count=2), X(h2, texts=[three[0][d.f1], three[2][d.f1]]))],
             props={"items": three}),
        case("Undo puts it back where it was", [
            render(X({"tag": "button", "text": "Undo"}, count=0)),
            click({"tag": "button", "text": "Delete", "within": {"tag": "li", "data-id": 2}}, X({"tag": "button", "text": "Undo"}, count=1)),
            click({"tag": "button", "text": "Undo"}, X(h2, texts=[x[d.f1] for x in three]),
                  X({"tag": "button", "text": "Undo"}, count=0))], props={"items": three}, hidden=True),
        case("The Starred tab shows only starred ones", [
            render(), click(star1), click({"tag": "button", "text": "Star", "within": {"tag": "li", "data-id": 3}}),
            click(starred_tab, X(h2, texts=[three[0][d.f1], three[2][d.f1]]), X(starred_tab, prop="aria-pressed", eq=True),
                  X(all_tab, prop="aria-pressed", eq=False)),
            click(all_tab, X(li, count=3))], props={"items": three}, hidden=True),
        case("Unstar from the Starred tab", [
            render(), click(star1), click(starred_tab),
            click({"tag": "button", "text": "Unstar", "within": first}, X(li, count=0),
                  X({"tag": "p", "className": "empty"}, text=f"No starred {d.entities}"))], props={"items": three}, hidden=True),
        case("Remove starred deletes every starred one", [
            render(), click(star1), click({"tag": "button", "text": "Star", "within": {"tag": "li", "data-id": 2}}),
            click(remove, X(li, count=1), X(h2, texts=[three[2][d.f1]]), X(count, text="0 starred of 1"),
                  X(remove, prop="disabled", eq=True))], props={"items": three}, hidden=True),
        case(f"Add a {d.entity} (validated)", [
            render(), submit(X(alert, text=f"Enter a {d.f1}.")), typed(f1_in, new[0]), typed(f2_in, bad_f2),
            submit(X(alert, text=f2_msg)), typed(f2_in, _shown(d, new[1])),
            submit(X(li, count=4), X(alert, count=0), X({"tag": "li", "data-id": 4}, count=1), X(count, text="0 starred of 4"))],
             props={"items": three}, hidden=True),
        case(f"No {d.entities} at all", [render(X(li, count=0), X({"tag": "p", "className": "empty"}, text=f"No {d.entities} yet"),
                                               X(count, text="0 starred of 0"))], props={"items": []}, hidden=True),
    ]


def full_tests(tier: int, d: Domain) -> list[dict]:
    """Return the test cases for the full-stack (API and page) project at this tier."""
    base = f"/{d.entities}"
    li, h2, alert = {"tag": "li"}, {"tag": "h2"}, {"tag": "p", "role": "alert"}
    f1_in, f2_in = {"tag": "input", "name": d.f1}, {"tag": "input", "name": d.f2}
    posts = [{"method": "POST", "path": base, "body": d.item(i)} for i in range(3)]
    new = d.samples[3]
    bad_f2 = "lots" if d.kind == "number" else "   "
    if tier == 1:
        return [
            case(f"The page lists the {d.entities} from the API", [render(
                X({"tag": "h1"}, text=d.Entities), X(li, count=3), X(h2, texts=[d.samples[i][0] for i in range(3)]))],
                 before=posts, api=True),
            case("The API creates and lists", [
                req("POST", base, d.item(0), status=201, expect_body={"id": 1, **d.item(0)}),
                req("GET", base, status=200, expect_body=[{"id": 1, **d.item(0)}])], api=True),
            case("The page says when there is nothing", [render(
                X(li, count=0), X({"tag": "p", "className": "empty"}, text=f"No {d.entities} yet"))], api=True),
            case(f"The API checks {d.f1}", [req("POST", base, {d.f2: d.f2_example()}, status=400,
                                               expect_body={"error": "<str>", "field": d.f1}),
                                           req("GET", base, status=200, expect_body=[])], api=True, hidden=True),
            case(f"The API checks {d.f2}", [req("POST", base, {d.f1: "Thing", d.f2: d.bad_f2()}, status=400,
                                               expect_body={"error": "<str>", "field": d.f2})], api=True, hidden=True),
            case("The page shows the count", [render(X({"tag": "p", "className": "count"}, text=_count(d, 3)))],
                 before=posts, api=True, hidden=True),
            case(f"The page shows each {d.f2}", [render(X({"tag": "span"}, texts=[_shown(d, d.samples[i][1]) for i in range(3)]))],
                 before=posts, api=True, hidden=True),
            case("Unknown API path is 404", [req("GET", "/nothing", status=404, expect_body={"error": "<str>"})],
                 api=True, hidden=True),
        ]
    if tier == 2:
        add = [typed(f1_in, new[0]), typed(f2_in, _shown(d, new[1]))]
        return [
            case(f"Add a {d.entity} from the page and it is saved", [
                render(X(li, count=3)), *add, submit(X(li, count=4), X(f1_in, prop="value", eq="")),
                req("GET", base, status=200, expect_body=[*({"id": i + 1, **d.item(i)} for i in range(3)),
                                                          {"id": 4, d.f1: new[0], d.f2: new[1]}])], before=posts, api=True),
            case("The API's error is shown on the page", [
                render(), typed(f1_in, "   "), typed(f2_in, _shown(d, new[1])), submit(X(alert, count=1), X(li, count=3)),
                req("GET", base, status=200, expect_body=[{"id": i + 1} for i in range(3)])], before=posts, api=True),
            case(f"Delete a {d.entity} from the page", [
                render(), click({"tag": "button", "text": "Delete", "within": {"tag": "li", "data-id": 2}}, X(li, count=2)),
                req("GET", f"{base}/2", status=404, expect_body={"error": "<str>"})], before=posts, api=True),
            case(f"A bad {d.f2} is refused by the API and shown", [
                render(), typed(f1_in, new[0]), typed(f2_in, bad_f2), submit(X(alert, count=1), X(li, count=3))],
                 before=posts, api=True, hidden=True),
            case("The error clears after a good add", [
                render(), submit(X(alert, count=1)), *add, submit(X(alert, count=0), X(li, count=4))],
                 before=posts, api=True, hidden=True),
            case("The API updates and deletes", [
                req("POST", base, d.item(0), status=201), req("PUT", f"{base}/1", d.item(1), status=200,
                                                              expect_body={"id": 1, **d.item(1)}),
                req("DELETE", f"{base}/1", status=204), req("GET", base, status=200, expect_body=[])], api=True, hidden=True),
            case("The page shows what others added since", [
                render(X(li, count=3)), req("POST", base, d.item(4), status=201),
                *add, submit(X(li, count=5), X(h2, texts=[*(d.samples[i][0] for i in range(3)), d.samples[4][0], new[0]]))],
                 before=posts, api=True, hidden=True),
            case("The API validates updates", [
                req("POST", base, d.item(0), status=201),
                req("PUT", f"{base}/1", {d.f1: "", d.f2: d.f2_example()}, status=400, expect_body={"field": d.f1}),
                req("PUT", f"{base}/9", d.item(1), status=404)], api=True, hidden=True),
        ]
    # tier 3: sign-in on the page, own items only
    users = [{"method": "POST", "path": "/register", "body": {"username": u, "password": "secret123"}} for u in ("alice", "bob")]
    user_in, pass_in = {"tag": "input", "name": "username"}, {"tag": "input", "name": "password"}
    sign_in = [typed(user_in, "alice"), typed(pass_in, "secret123")]
    signed = {"tag": "p", "className": "user"}
    return [
        case("Signed out, the page shows the sign-in form", [render(
            X({"tag": "form", "className": "signin"}, count=1), X(li, count=0), X({"tag": "button", "text": "Sign in"}, count=1))],
             before=users, api=True),
        case(f"Sign in and see only your own {d.entities}", [
            render(), *sign_in, submit(X(signed, text="Signed in as alice"), X(li, count=0),
                                       X({"tag": "p", "className": "empty"}, text=f"No {d.entities} yet"), on={"tag": "form", "className": "signin"})],
             before=users, api=True),
        case("A wrong password shows the API's error", [
            render(), typed(user_in, "alice"), typed(pass_in, "nope-nope"),
            submit(X(alert, count=1), X(signed, count=0), on={"tag": "form", "className": "signin"})], before=users, api=True),
        case(f"Add a {d.entity} after signing in", [
            render(), *sign_in, submit(on={"tag": "form", "className": "signin"}),
            typed(f1_in, new[0]), typed(f2_in, _shown(d, new[1])),
            submit(X(li, count=1), X(h2, texts=[new[0]]), on={"tag": "form", "className": "add"})], before=users, api=True, hidden=True),
        case("Sign out goes back to the sign-in form", [
            render(), *sign_in, submit(on={"tag": "form", "className": "signin"}),
            click({"tag": "button", "text": "Sign out"}, X({"tag": "form", "className": "signin"}, count=1), X(signed, count=0))],
             before=users, api=True, hidden=True),
        case(f"Another person's {d.entities} stay hidden", [
            req("POST", "/login", {"username": "bob", "password": "secret123"}, save={"bob": "token"}, status=200),
            req("POST", base, d.item(0), token="bob", status=201, expect_body={"owner": "bob"}),
            render(), *sign_in, submit(X(li, count=0), on={"tag": "form", "className": "signin"}),
            req("GET", base, token="bob", status=200, expect_body=[{"id": 1, **d.item(0)}])],
             before=[*users], api=True, hidden=True),
        case("The API needs a token", [req("GET", base, status=401, expect_body={"error": "<str>"}),
                                       req("POST", base, d.item(0), status=401)], before=users, api=True, hidden=True),
        case("The API refuses a bad sign-in", [req("POST", "/login", {"username": "alice", "password": "wrong-pass"}, status=401),
                                               req("POST", "/register", {"username": "ALICE", "password": "secret123"}, status=409)],
             before=users, api=True, hidden=True),
        case(f"A bad {d.f2} shows the API's error", [
            render(), *sign_in, submit(on={"tag": "form", "className": "signin"}),
            typed(f1_in, new[0]), typed(f2_in, bad_f2),
            submit(X(alert, count=1), X(li, count=0), on={"tag": "form", "className": "add"})], before=users, api=True, hidden=True),
    ]


# ---------- running ----------

def run_ui(runner, problem: dict, files: dict[str, str], tests_: list[dict]):
    """Run the learner's component code against the UI test cases and return the outcome of each test."""
    order = [f["name"] for f in problem["files"]]
    program = joined("javascript", files, order) + JS_UI
    cases = [{"props": t.get("props") or {}, "before": t.get("before", []), "api": t.get("api", False),
              "steps": [{k: v for k, v in s.items() if k != "expect"} for s in t["steps"]]} for t in tests_]
    reports, printed, crash = execute(runner, "javascript", program, cases)
    results = []
    for i, t in enumerate(tests_):
        r = reports.get(i)
        if r is None:
            results.append((False, None, missing(crash)))
            continue
        got = r.get("steps", [])
        if r.get("status") == "error" and len(got) < len(t["steps"]):
            results.append((False, None, f"{r.get('error')} (at: {_describe(t['steps'][len(got)])})"))
            continue
        failed = None
        for s, g in zip(t["steps"], got):
            if s.get("expect") is None:
                continue
            if s["do"] == "req":
                e = s["expect"]
                if g.get("status") != e["status"] or ("body" in e and not subset(g.get("body"), e["body"])):
                    failed = f"{_describe(s)}\nreturned {g.get('status')} {short(g.get('body'), 300)}"
            else:
                why = check_view(g["view"], s["expect"])
                if why:
                    failed = f"After: {_describe(s)}\n{why}\n\nThe screen:\n{short(_show_view(g['view']), 1500)}"
            if failed:
                break
        last = next((g for g in reversed(got) if "view" in g), None)
        results.append((failed is None, failed or (short(_show_view(last["view"]), 1500) if last else "ok"), None))
    extra = "\n".join(r.get("printed", "") for r in reports.values() if r.get("printed")).strip()
    return results, "\n".join(x for x in (printed, extra) if x), crash if not reports else ""


# ---------- statements, starters, references ----------

KIT = ("**How the app is written.** The test runner has no browser or {framework}, so the app is plain JavaScript: "
       "`h(tag, props, ...children)` from `ui.js` builds elements, like React without JSX. You write "
       "`initialState(props{api_arg})` (the first state), `update(state, action{api_arg})` (returns the next state, like a "
       "reducer) and `App(state, dispatch)` (returns the screen). Event props get plain values: `onClick()`, "
       "`onInput(value)` for inputs (also give inputs their `value`), `onSubmit()` for forms. Use `className`, `name`, "
       "`role`, `data-id` and `aria-pressed` exactly as described: the tests find elements by them. Your files are "
       "joined into one program in the order shown.")


def _framework_name(tech: str) -> str:
    return {"react": "React", "vue": "Vue", "angular": "Angular", "nextjs": "Next.js"}.get(tech, "framework")


def comp_statement(tier: int, d: Domain, tech: str) -> tuple[str, str]:
    """Write the problem statement (title, text) for the front-end component project at this tier."""
    kit = KIT.format(framework=_framework_name(tech), api_arg="")
    item_markup = (f"each {d.entity} as `li` with `data-id` (its id), containing an `h2` with its `{d.f1}` and a `span` "
                   f"with its `{d.f2}`")
    if tier == 1:
        return f"{d.Entities} list component", f"""Show a list of {d.entities}. `initialState(props)` gets
`props.items`, an array like `[{{"id": 1, "{d.f1}": ..., "{d.f2}": ...}}]`.

The screen (`App`): a `main` with
- an `h1` saying `{d.Entities}`
- a `p` with `className: "count"`: `3 {d.entities}` (`1 {d.entity}` for one, `0 {d.entities}` for none)
- when there are {d.entities}: a `ul` with {item_markup}, sorted by `{d.f1}` A to Z ignoring upper and lower case
- when there are none: no `ul`, but a `p` with `className: "empty"` saying `No {d.entities} yet`

No events are needed here (`update` can return the state unchanged).

{kit}"""
    form = (f"a `form` (`onSubmit`) with an `input` `name: \"{d.f1}\"`, an `input` `name: \"{d.f2}\"` and a button "
            f"`Add`. On submit: a blank `{d.f1}` shows a `p` with `role: \"alert\"` saying `Enter a {d.f1}.`; "
            + (f"a `{d.f2}` that is not a number of 0 or more shows `Enter a valid {d.f2}.` (the input gives text: turn "
               f"it into a number); " if d.kind == "number" else f"a blank `{d.f2}` shows `Enter a {d.f2}.`; ")
            + f"otherwise the {d.entity} is added at the end with the next id (largest id + 1), both inputs are "
              f"emptied and the alert disappears.")
    if tier == 2:
        return f"Add and search {d.entities}", f"""A screen to add {d.entities} and search them. `props.items` gives the
starting {d.entities} (in this order).

The screen: a `main` with
- {form}
- an `input` `name: "search"`: only {d.entities} whose `{d.f1}` contains the text (any case) are shown
- a `p` with `className: "count"`: `Showing 2 of 5`
- a `ul` with {item_markup}, in the order they were added; when the search matches nothing, a `p` with `className: "empty"` saying `No matches`

{kit}"""
    return f"Manage {d.entities}", f"""A screen to manage {d.entities}: add, star, delete with undo, and filter.
`props.items` gives the starting {d.entities}.

The screen: a `main` with
- {form}
- two tab buttons `All` and `Starred`, with `aria-pressed: true` on the active one (`All` at first)
- a `p` with `className: "count"`: `1 starred of 3` (counting every {d.entity}, not only the shown ones)
- a button `Remove starred` that deletes every starred {d.entity}; `disabled: true` when none is starred
- a `ul` with {item_markup}, plus a button `Star` (`Unstar` when starred) and a button `Delete`; a starred `li`
  has `className: "starred"`. The `Starred` tab shows only starred ones.
- after `Delete`, a button `Undo` puts the last deleted {d.entity} back where it was; it is gone again after undoing
- when the list shows nothing: a `p` with `className: "empty"`: `No {d.entities} yet` (no {d.entities} at all) or `No starred {d.entities}` (Starred tab)

{kit}"""


def full_statement(tier: int, d: Domain, tech: str) -> tuple[str, str]:
    """Write the problem statement (title, text) for the full-stack project at this tier."""
    kit = KIT.format(framework=_framework_name(tech), api_arg=", api")
    api_note = (f"**The API** (`api.js`): `createApp()` returns `handle(request)` like a route handler: a request is "
                f"`{{\"method\", \"path\", \"query\", \"headers\", \"body\", \"now\"}}` and it returns "
                f"`{{\"status\": 200, \"body\": ...}}`; errors have a body `{{\"error\": \"...\"}}` (validation errors add "
                f"`\"field\"`). The page calls the same app through `api(request)` (given to `initialState` and "
                f"`update`), and the tests also call it directly. Validation: `{d.f1}` a non-empty string; `{d.f2}` "
                f"{d.f2_rule()}.")
    item_markup = f"`li` with `data-id`, an `h2` with the `{d.f1}` and a `span` with the `{d.f2}`"
    if tier == 1:
        return f"{d.Entities}: API and page", f"""Build both halves of a small {d.entities} app.

{api_note}
- `GET /{d.entities}`: `200` with every {d.entity} `{{"id", "{d.f1}", "{d.f2}"}}` in id order (empty at first; ids count up from 1)
- `POST /{d.entities}`: creates one, `201` with it; a broken rule is `400` with the `field`
- any other path is `404`

**The page** (`page.js`) loads the {d.entities} from the API in `initialState` and shows a `main` with an `h1`
`{d.Entities}`, a `p` `className: "count"` (`3 {d.entities}`, `1 {d.entity}`), and a `ul` of {item_markup} in id order
— or, with none, a `p` `className: "empty"` saying `No {d.entities} yet`.

{kit}"""
    if tier == 2:
        return f"{d.Entities}: add and delete through the API", f"""Build a {d.entities} app whose page changes data through its API.

{api_note}
- `GET /{d.entities}`, `POST /{d.entities}` (`201`), `GET`/`PUT`/`DELETE /{d.entities}/<id>` (`200`, `200`, `204`), `404` for an unknown id

**The page**: a `main` with a `form` (`onSubmit`) holding `input` `name: "{d.f1}"` and `input` `name: "{d.f2}"`
(numbers typed as text are sent as numbers when they are numbers), and a `ul` of {item_markup} and a button
`Delete`. Submitting sends `POST /{d.entities}`: on `201` reload the list from the API (it may have changed
meanwhile) and empty the inputs; on `400` show the API's `error` text in a `p` with `role: "alert"` (gone after
the next good add). `Delete` sends `DELETE` and reloads.

{kit}"""
    return f"{d.Entities} with sign-in", f"""Build a {d.entities} app with accounts: the API keeps each person's
{d.entities} apart and the page signs in.

{api_note}
- `POST /register` (`201` `{{"id", "username"}}`; username 3 to 20 letters, digits or `_`; password 8+ characters; taken in any case `409`), `POST /login` (`200` `{{"token"}}`, `401` when wrong), `POST /logout`
- `GET /{d.entities}` and `POST /{d.entities}` need `authorization: Bearer <token>` (`401` without) and work on the caller's own {d.entities} only (items get `"owner"`); store passwords as a salted hash (`crypto.pbkdf2Sync`, 1,000 iterations is enough here)

**The page**: signed out, a `form` with `className: "signin"` holding `input` `name: "username"`, `input`
`name: "password"` and a button `Sign in`; a failed sign-in shows the API's `error` in a `p` `role: "alert"`. Signed
in: a `p` `className: "user"` saying `Signed in as alice`, a button `Sign out`, a `form` `className: "add"` with
`input` `name: "{d.f1}"` and `input` `name: "{d.f2}"` (API errors shown in the alert), and a `ul` of {item_markup} — or a
`p` `className: "empty"` saying `No {d.entities} yet`.

{kit}"""


COMP_REF = {
    1: r'''
function initialState(props) {
  return { items: props.items || [] };
}

function update(state) {
  return state;
}

function App(state) {
  const items = [...state.items].sort((a, b) => a[F1].toLowerCase().localeCompare(b[F1].toLowerCase()));
  const n = items.length;
  return h("main", null,
    h("h1", null, ENTITIES_TITLE),
    h("p", { className: "count" }, n + " " + (n === 1 ? ENTITY_WORD : ENTITIES)),
    n ? h("ul", null, items.map((x) => h("li", { "data-id": x.id }, h("h2", null, x[F1]), h("span", null, String(x[F2])))))
      : h("p", { className: "empty" }, "No " + ENTITIES + " yet"));
}
''',
    "form": r'''
function readF2(text) {
  if (KIND === "text") return String(text).trim() ? text : null;
  const t = String(text).trim();
  const v = Number(t);
  return t !== "" && Number.isFinite(v) && v >= 0 ? v : null;
}

function addItem(state) {
  if (!String(state.f1).trim()) return { ...state, error: "Enter a " + F1 + "." };
  const v = readF2(state.f2);
  if (v === null) return { ...state, error: KIND === "text" ? "Enter a " + F2 + "." : "Enter a valid " + F2 + "." };
  const id = state.items.reduce((m, x) => Math.max(m, x.id), 0) + 1;
  return { ...state, items: [...state.items, { id, [F1]: state.f1, [F2]: v }], f1: "", f2: "", error: "" };
}

function form(state, dispatch) {
  return h("form", { onSubmit: () => dispatch({ type: "add" }) },
    h("input", { name: F1, value: state.f1, onInput: (v) => dispatch({ type: "f1", value: v }) }),
    h("input", { name: F2, value: state.f2, onInput: (v) => dispatch({ type: "f2", value: v }) }),
    h("button", { type: "submit" }, "Add"),
    state.error ? h("p", { role: "alert" }, state.error) : null);
}

const itemRow = (x, extra) => h("li", { "data-id": x.id, className: x.starred ? "starred" : undefined },
  h("h2", null, x[F1]), h("span", null, String(x[F2])), extra);
''',
    2: r'''
function initialState(props) {
  return { items: props.items || [], f1: "", f2: "", search: "", error: "" };
}

function update(state, action) {
  if (action.type === "f1" || action.type === "f2" || action.type === "search") return { ...state, [action.type]: action.value };
  if (action.type === "add") return addItem(state);
  return state;
}

function App(state, dispatch) {
  const q = state.search.toLowerCase();
  const shown = state.items.filter((x) => x[F1].toLowerCase().includes(q));
  return h("main", null,
    form(state, dispatch),
    h("input", { name: "search", value: state.search, onInput: (v) => dispatch({ type: "search", value: v }) }),
    h("p", { className: "count" }, "Showing " + shown.length + " of " + state.items.length),
    shown.length ? h("ul", null, shown.map((x) => itemRow(x))) : h("p", { className: "empty" }, "No matches"));
}
''',
    3: r'''
function initialState(props) {
  return { items: (props.items || []).map((x) => ({ ...x, starred: false })), f1: "", f2: "", error: "", tab: "all", undo: null };
}

function update(state, action) {
  switch (action.type) {
    case "f1": case "f2": return { ...state, [action.type]: action.value };
    case "add": return { ...addItem(state), undo: null };
    case "star": return { ...state, items: state.items.map((x) => x.id === action.id ? { ...x, starred: !x.starred } : x) };
    case "delete": {
      const at = state.items.findIndex((x) => x.id === action.id);
      return { ...state, items: state.items.filter((x) => x.id !== action.id), undo: { item: state.items[at], at } };
    }
    case "undo": {
      const items = [...state.items];
      items.splice(state.undo.at, 0, state.undo.item);
      return { ...state, items, undo: null };
    }
    case "tab": return { ...state, tab: action.tab };
    case "removeStarred": return { ...state, items: state.items.filter((x) => !x.starred), undo: null };
    default: return state;
  }
}

function App(state, dispatch) {
  const starred = state.items.filter((x) => x.starred).length;
  const shown = state.tab === "starred" ? state.items.filter((x) => x.starred) : state.items;
  return h("main", null,
    form(state, dispatch),
    h("button", { "aria-pressed": state.tab === "all", onClick: () => dispatch({ type: "tab", tab: "all" }) }, "All"),
    h("button", { "aria-pressed": state.tab === "starred", onClick: () => dispatch({ type: "tab", tab: "starred" }) }, "Starred"),
    h("p", { className: "count" }, starred + " starred of " + state.items.length),
    h("button", { disabled: starred === 0, onClick: () => dispatch({ type: "removeStarred" }) }, "Remove starred"),
    state.undo ? h("button", { onClick: () => dispatch({ type: "undo" }) }, "Undo") : null,
    shown.length
      ? h("ul", null, shown.map((x) => itemRow(x, [
          h("button", { onClick: () => dispatch({ type: "star", id: x.id }) }, x.starred ? "Unstar" : "Star"),
          h("button", { onClick: () => dispatch({ type: "delete", id: x.id }) }, "Delete")])))
      : h("p", { className: "empty" }, state.tab === "starred" ? "No starred " + ENTITIES : "No " + ENTITIES + " yet"));
}
''',
}

PAGE_REF = {
    1: r'''
const load = (api) => api({ method: "GET", path: "/" + ENTITIES, query: {}, headers: {}, body: null, now: 0 }).body || [];

function initialState(props, api) {
  return { items: load(api) };
}

function update(state) {
  return state;
}

function App(state) {
  const n = state.items.length;
  return h("main", null,
    h("h1", null, ENTITIES_TITLE),
    h("p", { className: "count" }, n + " " + (n === 1 ? ENTITY_WORD : ENTITIES)),
    n ? h("ul", null, state.items.map((x) => h("li", { "data-id": x.id }, h("h2", null, x[F1]), h("span", null, String(x[F2])))))
      : h("p", { className: "empty" }, "No " + ENTITIES + " yet"));
}
''',
    2: r'''
const send = (api, method, path, body, token) => api({ method, path, query: {}, headers: token ? { authorization: "Bearer " + token } : {}, body: body === undefined ? null : body, now: 0 });
const asValue = (text) => {
  if (KIND === "text") return text;
  const t = String(text).trim();
  return t !== "" && Number.isFinite(Number(t)) ? Number(t) : text;
};

function initialState(props, api) {
  return { items: send(api, "GET", "/" + ENTITIES).body, f1: "", f2: "", error: "" };
}

function update(state, action, api) {
  if (action.type === "f1" || action.type === "f2") return { ...state, [action.type]: action.value };
  if (action.type === "add") {
    const res = send(api, "POST", "/" + ENTITIES, { [F1]: state.f1, [F2]: asValue(state.f2) });
    if (res.status !== 201) return { ...state, error: res.body.error };
    return { ...state, items: send(api, "GET", "/" + ENTITIES).body, f1: "", f2: "", error: "" };
  }
  if (action.type === "delete") {
    send(api, "DELETE", "/" + ENTITIES + "/" + action.id);
    return { ...state, items: send(api, "GET", "/" + ENTITIES).body };
  }
  return state;
}

function App(state, dispatch) {
  return h("main", null,
    h("form", { onSubmit: () => dispatch({ type: "add" }) },
      h("input", { name: F1, value: state.f1, onInput: (v) => dispatch({ type: "f1", value: v }) }),
      h("input", { name: F2, value: state.f2, onInput: (v) => dispatch({ type: "f2", value: v }) }),
      h("button", { type: "submit" }, "Add")),
    state.error ? h("p", { role: "alert" }, state.error) : null,
    h("ul", null, state.items.map((x) => h("li", { "data-id": x.id }, h("h2", null, x[F1]), h("span", null, String(x[F2])),
      h("button", { onClick: () => dispatch({ type: "delete", id: x.id }) }, "Delete")))));
}
''',
    3: r'''
const send = (api, method, path, body, token) => api({ method, path, query: {}, headers: token ? { authorization: "Bearer " + token } : {}, body: body === undefined ? null : body, now: 0 });
const asValue = (text) => {
  if (KIND === "text") return text;
  const t = String(text).trim();
  return t !== "" && Number.isFinite(Number(t)) ? Number(t) : text;
};

function initialState() {
  return { token: null, user: "", username: "", password: "", items: [], f1: "", f2: "", error: "" };
}

function update(state, action, api) {
  switch (action.type) {
    case "username": case "password": case "f1": case "f2": return { ...state, [action.type]: action.value };
    case "signin": {
      const res = send(api, "POST", "/login", { username: state.username, password: state.password });
      if (res.status !== 200) return { ...state, error: res.body.error };
      const token = res.body.token;
      return { ...state, token, user: state.username, password: "", error: "", items: send(api, "GET", "/" + ENTITIES, null, token).body };
    }
    case "signout":
      send(api, "POST", "/logout", null, state.token);
      return initialState();
    case "add": {
      const res = send(api, "POST", "/" + ENTITIES, { [F1]: state.f1, [F2]: asValue(state.f2) }, state.token);
      if (res.status !== 201) return { ...state, error: res.body.error };
      return { ...state, f1: "", f2: "", error: "", items: send(api, "GET", "/" + ENTITIES, null, state.token).body };
    }
    default: return state;
  }
}

function App(state, dispatch) {
  const alert = state.error ? h("p", { role: "alert" }, state.error) : null;
  if (!state.token) {
    return h("main", null,
      h("form", { className: "signin", onSubmit: () => dispatch({ type: "signin" }) },
        h("input", { name: "username", value: state.username, onInput: (v) => dispatch({ type: "username", value: v }) }),
        h("input", { name: "password", type: "password", value: state.password, onInput: (v) => dispatch({ type: "password", value: v }) }),
        h("button", { type: "submit" }, "Sign in")),
      alert);
  }
  return h("main", null,
    h("p", { className: "user" }, "Signed in as " + state.user),
    h("button", { onClick: () => dispatch({ type: "signout" }) }, "Sign out"),
    h("form", { className: "add", onSubmit: () => dispatch({ type: "add" }) },
      h("input", { name: F1, value: state.f1, onInput: (v) => dispatch({ type: "f1", value: v }) }),
      h("input", { name: F2, value: state.f2, onInput: (v) => dispatch({ type: "f2", value: v }) }),
      h("button", { type: "submit" }, "Add")),
    alert,
    state.items.length
      ? h("ul", null, state.items.map((x) => h("li", { "data-id": x.id }, h("h2", null, x[F1]), h("span", null, String(x[F2])))))
      : h("p", { className: "empty" }, "No " + ENTITIES + " yet"));
}
''',
}


def _ui_config(d: Domain) -> str:
    return (_js_config(d, False) + f'\nconst ENTITY_WORD = "{d.entity}";\nconst ENTITIES_TITLE = "{d.Entities}";\n')


def _comp_files(tier: int, d: Domain) -> list[tuple[str, str]]:
    head = f"// {d.Entities}. h(tag, props, ...children) comes from ui.js.\n"
    if tier == 1:
        return [("App.js", head + "\nfunction initialState(props) {\n  return { items: props.items };\n}\n\n"
                           "function update(state, action) {\n  return state;\n}\n\n"
                           "function App(state, dispatch) {\n  return h(\"main\", null,\n"
                           f"    h(\"h1\", null, \"{d.Entities}\"),\n"
                           "    // the count, then the sorted list or the empty message\n  );\n}\n")]
    state = ("// The state and how each action changes it.\n\nfunction initialState(props) {\n"
             "  return { items: props.items, f1: \"\", f2: \"\", error: \"\" };\n}\n\n"
             "function update(state, action) {\n  switch (action.type) {\n    // case \"f1\": ...\n    default:\n      return state;\n  }\n}\n")
    app = head + "\nfunction App(state, dispatch) {\n  return h(\"main\", null,\n    // the form, the list ...\n  );\n}\n"
    if tier == 2:
        return [("state.js", state), ("App.js", app)]
    return [("state.js", state), ("components.js", "// Small components used by App, e.g. one row of the list.\n\n"
                                                   "function ItemRow({ item, dispatch }) {\n  return h(\"li\", { \"data-id\": item.id });\n}\n"),
            ("App.js", app)]


def _full_files(tier: int, d: Domain) -> list[tuple[str, str]]:
    api = (f"// The API: createApp() returns handle(request) -> {{ status, body }}.\n\nfunction createApp() {{\n"
           "  const items = new Map();\n  return function handle(request) {\n"
           "    return { status: 404, body: { error: \"Not found\" } };\n  };\n}\n")
    page = (f"// The page. api(request) calls the API above; h() comes from ui.js.\n\n"
            "function initialState(props, api) {\n  return { items: [] };\n}\n\n"
            "function update(state, action, api) {\n  return state;\n}\n\n"
            "function App(state, dispatch) {\n  return h(\"main\", null);\n}\n")
    return [("api.js", api), ("page.js", page)]


def _comp_reference(tier: int, d: Domain, names: list[str]) -> dict[str, str]:
    code = _ui_config(d) + (COMP_REF[1] if tier == 1 else COMP_REF["form"] + COMP_REF[tier])
    out = {n: "" for n in names}
    out[names[-1]] = code
    return out


def _full_reference(tier: int, d: Domain) -> dict[str, str]:
    api = JS_REF_COMMON + (JS_REF[2] if tier < 3 else JS_REF[3])
    return {"api.js": _ui_config(d) + api, "page.js": PAGE_REF[tier]}


def _build(full: bool):
    def build(tier: int, domain: str, language: str, tech: str) -> dict:
        d = DOMAINS[domain]
        title, body = (full_statement if full else comp_statement)(tier, d, tech)
        files = (_full_files if full else _comp_files)(tier, d)
        names = [n for n, _ in files]
        tests = (full_tests if full else comp_tests)(tier, d)
        reference = _full_reference(tier, d) if full else _comp_reference(tier, d, names)
        return {"title": title, "statement": body, "language": "javascript",
                "files": [{"name": "ui.js", "language": "javascript", "starter": UI_KIT, "readonly": True},
                          *({"name": n, "language": "javascript", "starter": s} for n, s in files)],
                "tests": tests, "reference": {"ui.js": UI_KIT, **reference},
                "input_format": "Your files: " + ", ".join(f"`{n}`" for n in names) + " (`ui.js` is given). Each test "
                                "renders the app and acts on it step by step, as listed.",
                "output_format": "What must be on the screen after each step (elements are found by tag, text, "
                                 "className, name, role, data-id)" + (" and what the API must answer." if full else "."),
                "constraints": ["Plain JavaScript, no packages; ui.js gives h()",
                                "All tests together must finish within 2 seconds",
                                "Every test starts a fresh app"]}
    return build


register(Track("ui", list(DOMAINS), _build(False), run_ui))
register(Track("fullstack", list(DOMAINS), _build(True), run_ui))
