"""Study notes download: the topics a learner discussed with the AI tutor, as one printable HTML document.

Per topic: why we use it, the key idea, then every question the learner asked with the tutor's answer.
Plain HTML with inline styles, so it opens in any browser and prints to PDF; no scripts, no external files."""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import catalog
from app.core.errors import NotFound
from app.db.models import Concept, Technology, TutorMessage, User

_FENCE = re.compile(r"```([\w+-]*)\n([\s\S]*?)```")


def _inline(text: str) -> str:
    out = html.escape(text)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    return re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)


def markdown_to_html(text: str) -> str:
    """The small Markdown subset the tutor writes: paragraphs, **bold**, `code`, code fences, - and 1. lists."""
    parts: list[str] = []
    pos = 0
    for m in _FENCE.finditer(text):
        parts.append(_blocks(text[pos:m.start()]))
        parts.append(f"<pre><code>{html.escape(m.group(2).rstrip())}</code></pre>")
        pos = m.end()
    parts.append(_blocks(text[pos:]))
    return "\n".join(p for p in parts if p)


def _blocks(text: str) -> str:
    out = []
    for block in (b.strip() for b in re.split(r"\n{2,}", text)):
        if not block:
            continue
        lines = block.splitlines()
        if all(re.match(r"\s*[-*]\s+", ln) for ln in lines):
            out.append("<ul>" + "".join(f"<li>{_inline(re.sub(r'^\s*[-*]\s+', '', ln))}</li>" for ln in lines) + "</ul>")
        elif all(re.match(r"\s*\d+[.)]\s+", ln) for ln in lines):
            out.append("<ol>" + "".join(f"<li>{_inline(re.sub(r'^\s*\d+[.)]\s+', '', ln))}</li>" for ln in lines) + "</ol>")
        else:
            out.append("<p>" + "<br>".join(_inline(ln) for ln in lines) + "</p>")
    return "\n".join(out)


STYLE = """
body{font-family:Segoe UI,Arial,sans-serif;max-width:820px;margin:32px auto;padding:0 20px;color:#1e293b;line-height:1.55}
h1{color:#6E1F6F;margin-bottom:4px} .meta{color:#64748b;font-size:13px;margin-bottom:24px}
h2{border-bottom:2px solid #e2e8f0;padding-bottom:6px;margin-top:36px} .tech{color:#64748b;font-size:14px;font-weight:normal}
.why{background:#f5f3ff;border-left:4px solid #7c3aed;padding:8px 12px;margin:10px 0}
.idea{background:#f8fafc;padding:8px 12px;margin:10px 0}
.q{background:#eef2ff;border-radius:8px;padding:8px 12px;margin:18px 0 6px;font-weight:600}
.a{padding:0 12px}
pre{background:#0f172a;color:#e2e8f0;padding:12px;border-radius:6px;overflow-x:auto;font-size:13px}
code{background:#e2e8f0;padding:1px 4px;border-radius:3px;font-size:.9em} pre code{background:none;padding:0}
.toc li{margin:2px 0} @media print{.q{break-after:avoid} pre{white-space:pre-wrap}}
"""


def tutor_notes(db: Session, user: User, concept_id: str | None = None) -> dict:
    """{filename, html, topics}: one topic's conversation, or every topic the learner has discussed."""
    q = select(TutorMessage).where(TutorMessage.user_id == user.id)
    if concept_id:
        q = q.where(TutorMessage.concept_id == concept_id)
    messages = list(db.scalars(q.order_by(TutorMessage.id)))
    if not messages:
        raise NotFound("Nothing discussed yet: ask the tutor a question first", code="no_notes")

    by_topic: dict[str, list[TutorMessage]] = {}
    for m in messages:
        by_topic.setdefault(m.concept_id, []).append(m)

    sections, toc = [], []
    for i, (cid, msgs) in enumerate(by_topic.items(), 1):
        c = db.get(Concept, cid)
        tech = db.get(Technology, c.technology_id) if c else None
        name = c.name if c else cid
        toc.append(f'<li><a href="#t{i}">{html.escape(name)}</a> <span class="tech">({html.escape(tech.name if tech else "")})</span></li>')
        body = [f'<h2 id="t{i}">{i}. {html.escape(name)} <span class="tech">· {html.escape(tech.name if tech else "")}</span></h2>']
        why = catalog.why(cid)
        if why:
            body.append(f'<div class="why"><strong>Why we use it:</strong> {_inline(why)}</div>')
        if c and c.notes:
            body.append(f'<div class="idea"><strong>Key idea:</strong> {_inline(c.notes)}</div>')
        for m in msgs:
            if m.author == "user":
                body.append(f'<div class="q">Q: {_inline(m.content)}</div>')
            else:
                body.append(f'<div class="a">{markdown_to_html(m.content)}</div>')
        sections.append("\n".join(body))

    first = by_topic and db.get(Concept, next(iter(by_topic)))
    title = (f"{first.name} — study notes" if concept_id and first else "My study notes")
    when = datetime.now(timezone.utc).strftime("%d %b %Y")
    doc = (f"<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>{html.escape(title)}</title>"
           f"<style>{STYLE}</style></head><body>"
           f"<h1>{html.escape(title)}</h1>"
           f"<div class=\"meta\">TalentPath · {html.escape(user.name)} · {when} · {len(by_topic)} topic(s) discussed with the AI tutor</div>"
           + (f"<h3>Topics</h3><ol class=\"toc\">{''.join(toc)}</ol>" if len(by_topic) > 1 else "")
           + "\n".join(sections) + "</body></html>")
    slug = re.sub(r"[^a-z0-9]+", "-", (first.name if concept_id and first else "all-topics").lower()).strip("-")
    return {"filename": f"talentpath-notes-{slug}.html", "html": doc, "topics": len(by_topic)}
