"""HTML & CSS projects: a page and its stylesheet, checked for structure, accessibility and responsive rules.

Nothing is executed: the HTML is parsed with the standard library's parser and the CSS with a small rule reader,
here on the server, so these projects don't need the code runner."""
from __future__ import annotations

import re
from html.parser import HTMLParser

from app.core.projects import Track, register
from app.core.projects.domains import DOMAINS, Domain

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Node:
    """One element of a parsed HTML page: its tag, attributes, parent and children."""
    def __init__(self, tag: str, attrs: dict, parent: "Node | None"):
        self.tag, self.attrs, self.parent, self.children = tag, attrs, parent, []

    def text(self) -> str:
        """Return all the text inside this element."""
        return "".join(c if isinstance(c, str) else c.text() for c in self.children)

    def walk(self):
        """Yield every element inside this one, depth first."""
        for c in self.children:
            if isinstance(c, Node):
                yield c
                yield from c.walk()

    @property
    def classes(self) -> set[str]:
        """Return the element's CSS class names."""
        return set((self.attrs.get("class") or "").split())


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", {}, None)
        self.cur = self.root
        self.doctype = False

    def handle_decl(self, decl):
        if decl.lower().startswith("doctype html"):
            self.doctype = True

    def handle_starttag(self, tag, attrs):
        n = Node(tag, {k: (v if v is not None else "") for k, v in attrs}, self.cur)
        self.cur.children.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.cur.children.append(Node(tag, {k: (v if v is not None else "") for k, v in attrs}, self.cur))

    def handle_endtag(self, tag):
        n = self.cur
        while n is not self.root and n.tag != tag:
            n = n.parent
        if n is not self.root:
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.children.append(data)


def parse_html(text: str) -> tuple[Node, bool]:
    """Parse the learner's HTML into a simple node tree; also returns whether a <!DOCTYPE html> was present."""
    p = _Parser()
    p.feed(text or "")
    p.close()
    return p.root, p.doctype


_COMPOUND = re.compile(r"^([a-z][a-z0-9]*|\*)?((?:[.#][\w-]+|\[[^\]]+\])*)$", re.I)


def _matches(node: Node, compound: str) -> bool:
    m = _COMPOUND.match(compound)
    if not m:
        return False
    tag, rest = m.group(1), m.group(2)
    if tag and tag != "*" and node.tag != tag.lower():
        return False
    for part in re.findall(r"[.#][\w-]+|\[[^\]]+\]", rest):
        if part[0] == "." and part[1:] not in node.classes:
            return False
        if part[0] == "#" and node.attrs.get("id") != part[1:]:
            return False
        if part[0] == "[":
            body = part[1:-1]
            if "=" in body:
                k, v = body.split("=", 1)
                if node.attrs.get(k.strip()) != v.strip().strip("\"'"):
                    return False
            elif body.strip() not in node.attrs:
                return False
    return True


def select(root: Node, selector: str) -> list[Node]:
    """Descendant selectors of simple parts: `main article.card h2`, `img[alt]`, `a[href=#main]`."""
    parts = selector.split()
    found = [n for n in root.walk() if _matches(n, parts[-1])]

    def ok(n: Node, i: int) -> bool:
        if i < 0:
            return True
        p = n.parent
        while p is not None and p.tag != "#root":
            if _matches(p, parts[i]) and ok(p, i - 1):
                return True
            p = p.parent
        return False
    return [n for n in found if ok(n, len(parts) - 2)]


# ---------- CSS ----------

def parse_css(text: str) -> list[tuple[str | None, list[str], dict[str, str]]]:
    """(media query or None, selectors, declarations) for every rule."""
    text = re.sub(r"/\*.*?\*/", "", text or "", flags=re.S)
    rules: list = []

    def read(block: str, media: str | None):
        i = 0
        while i < len(block):
            j = block.find("{", i)
            if j < 0:
                return
            head = block[i:j].strip()
            depth, k = 1, j + 1
            while k < len(block) and depth:
                depth += {"{": 1, "}": -1}.get(block[k], 0)
                k += 1
            body = block[j + 1:k - 1]
            if head.lower().startswith("@media"):
                read(body, head[6:].strip())
            elif not head.startswith("@"):
                decls = {}
                for d in body.split(";"):
                    if ":" in d:
                        name, value = d.split(":", 1)
                        decls[name.strip().lower()] = value.strip().lower()
                rules.append((media, [s.strip() for s in head.split(",") if s.strip()], decls))
            i = k
    read(text, None)
    return rules


def _targets(selector: str, target: str) -> bool:
    """The selector's last part is about `target` (`.card`, `label`, `:focus`)."""
    last = selector.split()[-1].lower() if selector.split() else ""
    t = target.lower()
    if t.startswith(":"):
        return t in last
    if t.startswith("."):
        return re.search(re.escape(t) + r"(?![\w-])", last) is not None
    return re.match(re.escape(t) + r"(?![\w-])", last) is not None


def css_rules(rules, target: str, media: str | None = "none") -> list[dict[str, str]]:
    """Return the CSS declarations whose selectors target an element, optionally only inside or outside media queries.
    """
    out = []
    for m, sels, decls in rules:
        if media == "none" and m is not None:
            continue
        if media == "any_media" and m is None:
            continue
        if any(_targets(s, target) for s in sels):
            out.append(decls)
    return out


# ---------- checks ----------

def _check(name: str, fn, hidden: bool, why: str) -> dict:
    return {"name": name, "fn": fn, "hidden": hidden, "input": f"{name}\n{why}", "output": "passes"}


def _labelled(root: Node, control: Node) -> bool:
    cid = control.attrs.get("id")
    if cid and any(lbl.attrs.get("for") == cid and lbl.text().strip() for lbl in select(root, "label")):
        return True
    p = control.parent
    while p is not None:
        if p.tag == "label" and p.text().strip():
            return True
        p = p.parent
    return False


def html_checks(tier: int, d: Domain):
    """Return the checks (name and test function) for the HTML and CSS page project at this tier."""
    f1v, f2v = d.samples[0]

    def one_h1(root, css, doc):
        h1s = select(root, "h1")
        return (len(h1s) == 1 and h1s[0].text().strip() != "", f"found {len(h1s)} h1 element(s)")

    def basics(root, css, doc):
        html = select(root, "html")
        if not doc:
            return False, "the page has no <!DOCTYPE html>"
        if not html or not html[0].attrs.get("lang"):
            return False, "<html> has no lang attribute"
        titles = select(root, "head title")
        if not titles or not titles[0].text().strip():
            return False, "the head has no <title>"
        return True, ""

    def meta(root, css, doc):
        charset = any("charset" in m.attrs for m in select(root, "head meta"))
        viewport = any(m.attrs.get("name") == "viewport" and "width=device-width" in m.attrs.get("content", "")
                       for m in select(root, "head meta"))
        return (charset and viewport, "missing " + " and ".join(x for x, ok in (("<meta charset>", charset),
                                                                                  ("<meta name=\"viewport\" content=\"width=device-width, ...\">", viewport))
                                                                 if not ok))

    def no_inline(root, css, doc):
        bad = [n.tag for n in root.walk() if "style" in n.attrs]
        return (not bad, f"inline style attributes on: {', '.join(bad[:5])} (put styles in styles.css)")

    def css_has(target, prop, media="none", value=None):
        def fn(root, css, doc):
            for decls in css_rules(css, target, media):
                if prop in decls and (value is None or re.search(value, decls[prop])):
                    return True, ""
            where = " inside a @media rule" if media == "any_media" else ""
            return False, f"no CSS rule for {target}{where} sets {prop}" + (f" to {value.replace('|', ' or ')}" if value else "")
        return fn

    if tier == 1:
        def landmarks(root, css, doc):
            ok = select(root, "header h1") and select(root, "main") and select(root, "footer")
            return (bool(ok), "the page needs a <header> with the <h1>, a <main> and a <footer>")

        def card(root, css, doc):
            cards = select(root, "main article.card")
            if not cards:
                return False, 'no <article class="card"> inside <main>'
            h2 = select(cards[0], "h2")
            if not h2 or h2[0].text().strip() != f1v:
                return False, f'the card\'s <h2> must say "{f1v}"'
            if not any(str(f2v) in p.text() for p in select(cards[0], "p")):
                return False, f'the card needs a <p> containing "{f2v}"'
            return True, ""

        def image(root, css, doc):
            imgs = select(root, "article.card img")
            if not imgs:
                return False, "the card has no <img>"
            return (all(i.attrs.get("alt", "").strip() and i.attrs.get("src") for i in imgs),
                    "every image needs a src and a non-empty alt text")

        def links(root, css, doc):
            a = [x for x in select(root, "footer a") if x.attrs.get("href")]
            return (len(a) >= 2, f"the footer needs at least 2 links with href (found {len(a)})")

        return [
            _check("A complete HTML document", basics, False, "<!DOCTYPE html>, <html lang=\"...\"> and a <title> in the <head>"),
            _check("Page landmarks", landmarks, False, "a <header> holding the page's <h1>, a <main> and a <footer>"),
            _check(f"The {d.entity} card", card, False, f'<article class="card"> in <main> with an <h2> "{f1v}" and a <p> with "{f2v}"'),
            _check("Exactly one h1", one_h1, True, "one <h1> on the page"),
            _check("Meta tags", meta, True, "<meta charset=\"utf-8\"> and a viewport meta tag"),
            _check("The card's image is described", image, True, "an <img> in the card with src and alt"),
            _check("Footer links", links, True, "at least 2 <a href> in the footer"),
            _check("Card style", lambda r, c, dct: (css_has(".card", "padding")(r, c, dct)[0] and css_has(".card", "border-radius")(r, c, dct)[0],
                                                   "a .card rule must set padding and border-radius"), True,
                   ".card has padding and border-radius in styles.css"),
            _check("Page font", css_has("body", "font-family"), True, "body sets a font-family"),
            _check("No inline styles", no_inline, True, "styles live in styles.css, not in style attributes"),
        ]

    if tier == 2:
        def form(root, css, doc):
            forms = select(root, "form")
            return (bool(forms) and forms[0].attrs.get("method", "").lower() == "post" and bool(forms[0].attrs.get("action")),
                    '<form> needs method="post" and an action')

        def field(name, kind):
            def fn(root, css, doc):
                inputs = [i for i in select(root, "form input") if i.attrs.get("name") == name]
                if not inputs:
                    return False, f'no <input name="{name}"> in the form'
                i = inputs[0]
                if kind == "number" and (i.attrs.get("type") != "number" or i.attrs.get("min") != "0"):
                    return False, f'<input name="{name}"> must be type="number" with min="0"'
                if kind == "text" and i.attrs.get("type", "text") != "text":
                    return False, f'<input name="{name}"> must be type="text"'
                if "required" not in i.attrs:
                    return False, f'<input name="{name}"> must be required'
                if not _labelled(root, i):
                    return False, f'<input name="{name}"> has no <label> (use for="{i.attrs.get("id", "its id")}")'
                return True, ""
            return fn

        def all_labelled(root, css, doc):
            controls = [n for n in select(root, "form *") if n.tag in ("input", "select", "textarea")
                        and n.attrs.get("type") not in ("submit", "hidden", "button")]
            bad = [c.attrs.get("name", c.tag) for c in controls if not _labelled(root, c)]
            return (bool(controls) and not bad, f"no label for: {', '.join(bad)}" if bad else "the form has no fields")

        def fieldset(root, css, doc):
            legends = select(root, "form fieldset legend")
            return (bool(legends) and d.Entity.lower() in legends[0].text().lower(),
                    f"the fields need a <fieldset> with a <legend> mentioning {d.Entity}")

        def notes(root, css, doc):
            ta = [t for t in select(root, "form textarea") if t.attrs.get("name") == "notes"]
            return (bool(ta) and _labelled(root, ta[0]), 'a labelled <textarea name="notes"> is missing')

        def button(root, css, doc):
            b = [x for x in select(root, "form button") if x.attrs.get("type") == "submit" and x.text().strip()]
            return (bool(b), '<button type="submit"> with text is missing')

        return [
            _check("The form posts", form, False, '<form method="post" action="...">'),
            _check(f"The {d.f1} field", field(d.f1, "text"), False, f'<input type="text" name="{d.f1}" required> with a <label for>'),
            _check(f"The {d.f2} field", field(d.f2, d.kind), False,
                   f'<input name="{d.f2}" required> ' + ('type="number" min="0"' if d.kind == "number" else 'type="text"') + " with a label"),
            _check("Every field has a label", all_labelled, True, "each input, select and textarea has a label"),
            _check("Fields are grouped", fieldset, True, f"<fieldset> with a <legend> naming the {d.entity}"),
            _check("A notes box", notes, True, '<textarea name="notes"> with a label'),
            _check("A submit button", button, True, '<button type="submit">Save</button>'),
            _check("Focus is visible", lambda r, c, dct: next(((True, "") for t in (":focus", ":focus-visible")
                                                               for decls in css_rules(c, t, "none") if "outline" in decls),
                                                              (False, "no :focus or :focus-visible rule sets outline")),
                   True, "a :focus (or :focus-visible) rule with outline"),
            _check("Labels on their own line", css_has("label", "display", value="block|flex|grid"), True, "label { display: block }"),
            _check("One h1 and a language", lambda r, c, dct: (one_h1(r, c, dct)[0] and basics(r, c, dct)[0],
                                                               "the page needs <!DOCTYPE html>, <html lang>, a <title> and one <h1>"),
                   True, "doctype, lang, title and one h1"),
        ]

    names = [s[0] for s in d.samples]

    def skip(root, css, doc):
        body = select(root, "body")
        first = next((n for n in (body[0].walk() if body else []) if n.tag in ("a", "button", "input", "select", "textarea")), None)
        if first is None or first.tag != "a" or first.attrs.get("href") != "#main":
            return False, 'the first link in <body> must be a skip link: <a href="#main">'
        return (bool(select(root, "main#main")), '<main id="main"> is missing')

    def nav(root, css, doc):
        a = [x for x in select(root, "nav ul li a") if x.attrs.get("href")]
        return (len(a) >= 3, f"<nav> needs a <ul> with at least 3 links (found {len(a)})")

    def catalogue(root, css, doc):
        cards = select(root, "main section.catalogue article.card")
        got = [(select(c, "h2")[0].text().strip() if select(c, "h2") else "") for c in cards]
        return (got == names, f'<section class="catalogue"> needs 5 <article class="card"> with <h2>: {", ".join(names)} (found {got})')

    def images(root, css, doc):
        cards = select(root, "section.catalogue article.card")
        ok = cards and all(select(c, "img") and all(i.attrs.get("alt", "").strip() for i in select(c, "img")) for c in cards)
        return (bool(ok), "every card needs an <img> with a non-empty alt")

    def headings(root, css, doc):
        levels = [int(n.tag[1]) for n in root.walk() if re.fullmatch(r"h[1-6]", n.tag)]
        if levels.count(1) != 1 or not levels or levels[0] != 1:
            return False, "the page needs exactly one <h1>, before the other headings"
        bad = [(a, b) for a, b in zip(levels, levels[1:]) if b > a + 1]
        return (not bad, f"heading levels skip from h{bad[0][0]} to h{bad[0][1]}" if bad else "")

    def layout(root, css, doc):
        for decls in css_rules(css, ".catalogue", "none"):
            if re.search(r"\b(grid|flex)\b", decls.get("display", "")):
                return True, ""
        return False, ".catalogue must use display: grid or display: flex"

    def responsive(root, css, doc):
        for decls in css_rules(css, ".catalogue", "any_media"):
            if "grid-template-columns" in decls or "flex-direction" in decls or "flex-wrap" in decls:
                return True, ""
        return False, "no @media rule changes .catalogue's grid-template-columns (or flex-direction)"

    return [
        _check("A skip link to the content", skip, False, '<a href="#main"> first in <body>, and <main id="main">'),
        _check("Site navigation", nav, False, "<nav><ul> with at least 3 <li><a href>"),
        _check(f"The {d.entities} catalogue", catalogue, False,
               f'<section class="catalogue"> in <main> with an <article class="card"> per {d.entity}, each with an <h2>'),
        _check("Images are described", images, True, "every card has an <img> with alt"),
        _check("Headings in order", headings, True, "one h1 first, and no skipped levels"),
        _check("Grid or flex layout", layout, True, ".catalogue { display: grid } (or flex)"),
        _check("Responsive layout", responsive, True, "a @media rule that changes the .catalogue columns"),
        _check("Images fit their card", css_has("img", "max-width", value=r"100%"), True, "img { max-width: 100% }"),
        _check("Meta tags", meta, True, "<meta charset> and a viewport meta tag"),
        _check("No inline styles", no_inline, True, "styles live in styles.css"),
    ]


# ---------- statements, starters, references ----------

def statement(tier: int, d: Domain, tech: str) -> tuple[str, str]:
    """Write the problem statement (title, text) for the HTML and CSS page project at this tier."""
    f1v, f2v = d.samples[0]
    how = ("Write `index.html` and `styles.css` (link it with `<link rel=\"stylesheet\" href=\"styles.css\">`). The tests "
           "read your HTML and CSS and check the structure, accessibility and styles listed; nothing is run, so scripts "
           "are not needed.")
    if tier == 1:
        return f"{d.Entity} card page", f"""Build a page that presents one {d.entity}: **{f1v}** ({d.f2}: {f2v}).

- a complete document: `<!DOCTYPE html>`, `<html lang="en">`, a `<title>`, `<meta charset="utf-8">` and a viewport meta tag
- a `<header>` with the page's only `<h1>`, a `<main>` and a `<footer>` with at least 2 links
- in `<main>`, an `<article class="card">` with an `<h2>` saying `{f1v}`, a `<p>` that includes `{f2v}`, and an `<img>` with `src` and a meaningful `alt`
- in `styles.css`: `.card` with `padding` and `border-radius`, and a `font-family` on `body`; no `style` attributes in the HTML

{how}"""
    if tier == 2:
        f2_input = (f'`type="number"` with `min="0"`' if d.kind == "number" else '`type="text"`')
        return f"Add-{d.entity} form", f"""Build an accessible form to add a {d.entity}.

- a complete document (`<!DOCTYPE html>`, `<html lang>`, `<title>`, one `<h1>`)
- a `<form method="post" action="/{d.entities}">` whose fields sit in a `<fieldset>` with a `<legend>` mentioning `{d.Entity}`
- `<input name="{d.f1}">`: `type="text"`, `required`; `<input name="{d.f2}">`: {f2_input}, `required`; a `<textarea name="notes">`
- every field has a `<label>` (`for` = the field's `id`, or the field inside the label)
- a `<button type="submit">` with text
- in `styles.css`: a `:focus` (or `:focus-visible`) rule with an `outline`, and `label` displayed as `block`

{how}"""
    listing = ", ".join(s[0] for s in d.samples)
    return f"Responsive {d.entities} catalogue", f"""Build a responsive catalogue page for these {d.entities}, in this order:
{listing}.

- a skip link `<a href="#main">Skip to content</a>` as the first link in `<body>`, and `<main id="main">`
- a `<nav>` with a `<ul>` of at least 3 links
- in `<main>`, a `<section class="catalogue">` with one `<article class="card">` per {d.entity}, each with an `<h2>` (its {d.f1}) and an `<img>` with `alt`
- headings in order: one `<h1>` first, no skipped levels (h1 → h2, not h1 → h3)
- `<meta charset>` and a viewport meta tag; no `style` attributes
- in `styles.css`: `.catalogue` uses `display: grid` (or flex), a `@media` rule changes its columns (`grid-template-columns`) for small or large screens, and `img` has `max-width: 100%`

{how}"""


def _starters(tier: int, d: Domain) -> list[tuple[str, str]]:
    html = ("<!DOCTYPE html>\n<html>\n<head>\n  <link rel=\"stylesheet\" href=\"styles.css\">\n</head>\n<body>\n"
            "  <!-- build the page here -->\n</body>\n</html>\n")
    return [("index.html", html), ("styles.css", "/* styles for the page */\n")]


def _reference(tier: int, d: Domain) -> dict[str, str]:
    f1v, f2v = d.samples[0]
    head = (f"<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n  <meta charset=\"utf-8\">\n"
            f"  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n  <title>{d.Entities}</title>\n"
            f"  <link rel=\"stylesheet\" href=\"styles.css\">\n</head>\n")
    if tier == 1:
        html = head + (f"<body>\n  <header><h1>{d.Entities}</h1></header>\n  <main>\n    <article class=\"card\">\n"
                       f"      <img src=\"cover.png\" alt=\"Picture of {f1v}\">\n      <h2>{f1v}</h2>\n"
                       f"      <p>{d.f2.title()}: {f2v}</p>\n    </article>\n  </main>\n"
                       f"  <footer><a href=\"/about\">About</a> <a href=\"/contact\">Contact</a></footer>\n</body>\n</html>\n")
        css = "body { font-family: system-ui, sans-serif; }\n.card { padding: 1rem; border-radius: 8px; }\n"
    elif tier == 2:
        f2_attrs = 'type="number" min="0"' if d.kind == "number" else 'type="text"'
        html = head + (f"<body>\n  <h1>Add a {d.entity}</h1>\n  <form method=\"post\" action=\"/{d.entities}\">\n"
                       f"    <fieldset>\n      <legend>New {d.Entity}</legend>\n"
                       f"      <label for=\"f1\">{d.f1.title()}</label>\n      <input id=\"f1\" name=\"{d.f1}\" type=\"text\" required>\n"
                       f"      <label for=\"f2\">{d.f2.title()}</label>\n      <input id=\"f2\" name=\"{d.f2}\" {f2_attrs} required>\n"
                       f"      <label for=\"notes\">Notes</label>\n      <textarea id=\"notes\" name=\"notes\"></textarea>\n"
                       f"    </fieldset>\n    <button type=\"submit\">Save</button>\n  </form>\n</body>\n</html>\n")
        css = "label { display: block; }\ninput:focus, textarea:focus { outline: 3px solid #2563eb; }\n"
    else:
        cards = "\n".join(f"      <article class=\"card\">\n        <img src=\"{i}.png\" alt=\"{n}\">\n        <h2>{n}</h2>\n      </article>"
                          for i, (n, _) in enumerate(d.samples))
        html = head + (f"<body>\n  <a href=\"#main\">Skip to content</a>\n  <header>\n    <h1>{d.Entities}</h1>\n"
                       f"    <nav><ul><li><a href=\"/\">Home</a></li><li><a href=\"/{d.entities}\">{d.Entities}</a></li>"
                       f"<li><a href=\"/about\">About</a></li></ul></nav>\n  </header>\n  <main id=\"main\">\n"
                       f"    <section class=\"catalogue\">\n{cards}\n    </section>\n  </main>\n</body>\n</html>\n")
        css = (".catalogue { display: grid; grid-template-columns: 1fr; gap: 1rem; }\nimg { max-width: 100%; }\n"
               "@media (min-width: 700px) {\n  .catalogue { grid-template-columns: repeat(3, 1fr); }\n}\n")
    return {"index.html": html, "styles.css": css}


def run_html(runner, problem: dict, files: dict[str, str], tests_: list[dict]):
    """Check the learner's index.html and styles.css against each requirement; nothing is executed."""
    root, doctype = parse_html(files.get("index.html", ""))
    css = parse_css(files.get("styles.css", ""))
    checks = {c["name"]: c["fn"] for c in html_checks(problem["tier"], DOMAINS[problem["domain"]])}
    results = []
    for t in tests_:
        try:
            ok, why = checks[t["name"]](root, css, doctype)
        except Exception as e:  # noqa: BLE001 - a check that can't read the page counts as failed
            ok, why = False, f"Couldn't read the page: {e}"
        results.append((bool(ok), "passes" if ok else why, None))
    return results, "", ""


def build(tier: int, domain: str, language: str, tech: str) -> dict:
    """Build the HTML and CSS page project for a tier and domain."""
    d = DOMAINS[domain]
    title, body = statement(tier, d, tech)
    tests = [{k: v for k, v in c.items() if k != "fn"} for c in html_checks(tier, d)]
    return {"title": title, "statement": body, "language": "html", "run_language": "none",
            "files": [{"name": "index.html", "language": "html", "starter": s} if n == "index.html"
                      else {"name": n, "language": "css", "starter": s} for n, s in _starters(tier, d)],
            "tests": tests, "reference": _reference(tier, d),
            "input_format": "Your files: `index.html` and `styles.css`. Each test checks one requirement of the page.",
            "output_format": "A test passes when the page meets its requirement; a failing test says what is missing.",
            "constraints": ["HTML and CSS only: no scripts are run", "Selectors in the requirements are matched as written"]}


register(Track("html", list(DOMAINS), build, run_html))
