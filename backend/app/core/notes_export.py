"""Study notes download as a PDF: one topic, or the whole subject (every topic of the technology).

Per topic: the lesson the Learn tab shows (why we use it, what you will learn, theory, step-by-step sections,
key points, worked example, watch-outs), then every question the learner asked E.D.I.T.H. (the AI tutor) on it with the answer.
Built on the server with ReportLab's standard fonts, so the file is the same in every browser."""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timedelta, timezone
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (KeepTogether, ListFlowable, ListItem, PageBreak, Paragraph, Preformatted,
                                SimpleDocTemplate, Spacer, Table, TableStyle)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import catalog
from app.core.errors import Invalid
from app.db.models import Concept, Technology, TutorMessage, User

IST = timezone(timedelta(hours=5, minutes=30))
BRAND = colors.HexColor("#6E1F6F")
MUTED = colors.HexColor("#64748b")

# ---------- text: the standard PDF fonts cover Western European characters only ----------

_SWAP = {"→": "->", "←": "<-", "⇒": "=>", "↔": "<->", "✓": "[yes]", "✔": "[yes]", "✗": "[no]", "✘": "[no]",
         "≤": "<=", "≥": ">=", "≠": "!=", "−": "-", "‑": "-", "\u00a0": " ", "\t": "    "}


def _safe(text: str) -> str:
    """Keep what the standard fonts can draw; spell out common symbols and drop the rest (such as emoji)."""
    out = []
    for ch in text:
        ch = _SWAP.get(ch, ch)
        try:
            ch.encode("cp1252")
            out.append(ch)
        except UnicodeEncodeError:
            out.append(unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode())
    return "".join(out)


def _esc(text: str) -> str:
    return _safe(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _inline(text: str) -> str:
    """**bold**, *italic* and `code` from the tutor's Markdown, as ReportLab paragraph markup (text escaped first)."""
    out = _esc(text)
    out = re.sub(r"`([^`]+)`", r'<font face="Courier" color="#9f1239">\1</font>', out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", out)
    return re.sub(r"(?<![*\w])\*([^*\n]+)\*(?![*\w])", r"<i>\1</i>", out)


# ---------- styles ----------

_base = getSampleStyleSheet()
S = {
    "title": ParagraphStyle("title", parent=_base["Title"], textColor=BRAND, alignment=TA_LEFT, fontSize=22, leading=26),
    "meta": ParagraphStyle("meta", parent=_base["Normal"], textColor=MUTED, fontSize=9, leading=12, spaceAfter=10),
    "topic": ParagraphStyle("topic", parent=_base["Heading1"], textColor=BRAND, fontSize=16, leading=20,
                            spaceBefore=6, spaceAfter=6),
    "h": ParagraphStyle("h", parent=_base["Heading3"], fontSize=11.5, leading=14, spaceBefore=8, spaceAfter=3),
    "body": ParagraphStyle("body", parent=_base["Normal"], fontSize=10, leading=14, spaceAfter=4),
    "why": ParagraphStyle("why", parent=_base["Normal"], fontSize=10, leading=14, textColor=colors.HexColor("#4c1d95"),
                          backColor=colors.HexColor("#f5f3ff"), borderPadding=6, spaceBefore=4, spaceAfter=8),
    "q": ParagraphStyle("q", parent=_base["Normal"], fontName="Helvetica-Bold", fontSize=10, leading=14,
                        backColor=colors.HexColor("#eef2ff"), borderPadding=5, spaceBefore=8, spaceAfter=4),
    "code": ParagraphStyle("code", parent=_base["Code"], fontSize=8.5, leading=11, backColor=colors.HexColor("#f1f5f9"),
                           borderPadding=5, spaceBefore=3, spaceAfter=6),
    "toc": ParagraphStyle("toc", parent=_base["Normal"], fontSize=10, leading=15),
}


def _code(text: str) -> Preformatted:
    return Preformatted(_safe(text.rstrip()), S["code"], maxLineLength=95, newLineChars="")


def _bullets(items: list[str], numbered: bool = False) -> ListFlowable:
    kw = {"start": "1"} if numbered else {}
    return ListFlowable([ListItem(Paragraph(_inline(i), S["body"]), leftIndent=12) for i in items],
                        bulletType="1" if numbered else "bullet", bulletFontSize=8, leftIndent=14, **kw)


_FENCE = re.compile(r"```[\w+-]*\n([\s\S]*?)```")


def _markdown(text: str) -> list:
    """The Markdown subset the tutor writes: paragraphs, headings, lists, **bold**, `code`, code fences."""
    flow: list = []
    pos = 0
    for m in _FENCE.finditer(text):
        flow += _blocks(text[pos:m.start()])
        flow.append(_code(m.group(1)))
        pos = m.end()
    return flow + _blocks(text[pos:])


def _blocks(text: str) -> list:
    flow: list = []
    for block in (b.strip() for b in re.split(r"\n{2,}", text)):
        if not block:
            continue
        lines = block.splitlines()
        if all(re.match(r"\s*[-*]\s+", ln) for ln in lines):
            flow.append(_bullets([re.sub(r"^\s*[-*]\s+", "", ln) for ln in lines]))
        elif all(re.match(r"\s*\d+[.)]\s+", ln) for ln in lines):
            flow.append(_bullets([re.sub(r"^\s*\d+[.)]\s+", "", ln) for ln in lines], numbered=True))
        else:
            for ln in lines:
                heading = re.match(r"^#{1,6}\s+(.*)", ln)
                flow.append(Paragraph(_inline(heading.group(1)), S["h"]) if heading else Paragraph(_inline(ln), S["body"]))
    return flow


# ---------- content ----------

def _lesson(db: Session, user: User, concept: Concept, tech: Technology | None) -> list:
    from app.core import studio  # imported here: studio imports many modules
    language = catalog.studio_language(tech)[0] if tech else None
    l = studio.lesson(db, user, concept, language)
    flow: list = []
    if l.get("why"):
        flow.append(Paragraph("<b>Why we use it:</b> " + _inline(l["why"]), S["why"]))
    flow += [Paragraph("What you will learn", S["h"]), Paragraph(_inline(l["objective"]), S["body"])]
    if l.get("intro") or l.get("analogy") or l.get("theory"):
        flow.append(Paragraph("Theory", S["h"]))
        if l.get("intro"):
            flow.append(Paragraph(_inline(l["intro"]), S["body"]))
        if l.get("analogy"):
            flow += _markdown(l["analogy"])
        if l.get("theory"):
            flow.append(Paragraph(_inline(l["theory"]), S["body"]))
    for i, sec in enumerate(l.get("sections") or [], 1):
        flow.append(Paragraph(f"Step {i}. {_inline(sec['heading'])}", S["h"]))
        flow += _markdown(sec.get("body") or "")
        if sec.get("code"):
            flow.append(_code(sec["code"]))
        if sec.get("output"):
            flow += [Paragraph("<i>Output</i>", S["body"]), _code(sec["output"])]
        if sec.get("notes"):
            flow.append(_bullets(sec["notes"]))
    if l.get("key_points"):
        flow += [Paragraph("Key points", S["h"]), _bullets(l["key_points"])]
    if l.get("example") and l["example"].get("code"):
        flow += [Paragraph("Worked example", S["h"]), _code(l["example"]["code"])]
    if l.get("watch_out"):
        flow += [Paragraph("Watch out", S["h"]), _bullets(l["watch_out"])]
    return flow


def _discussion(messages: list[TutorMessage]) -> list:
    if not messages:
        return []
    flow: list = [Paragraph("Your questions to E.D.I.T.H.", S["h"])]
    for m in messages:
        if m.author == "user":
            flow.append(Paragraph("Q: " + _inline(m.content), S["q"]))
        else:
            flow += _markdown(m.content)
    return flow


def _topic(db: Session, user: User, concept: Concept, tech: Technology | None, number: int | None,
           messages: list[TutorMessage]) -> list:
    title = (f"{number}. " if number else "") + _esc(concept.name)
    body = _lesson(db, user, concept, tech) + _discussion(messages)
    return [KeepTogether([Paragraph(title, S["topic"])] + body[:2])] + body[2:]


def notes_pdf(db: Session, user: User, concept_id: str, scope: str = "topic") -> dict:
    """{filename, pdf, topics}: the topic's notes, or (scope "subject") every topic of its technology in order."""
    if scope not in ("topic", "subject"):
        raise Invalid("scope must be topic or subject")
    concept = catalog.get_concept(db, concept_id)
    tech = db.get(Technology, concept.technology_id)
    concepts = catalog.concepts_of(db, concept.technology_id) if scope == "subject" else [concept]
    ids = [c.id for c in concepts]
    talk: dict[str, list[TutorMessage]] = {}
    for m in db.scalars(select(TutorMessage).where(TutorMessage.user_id == user.id, TutorMessage.concept_id.in_(ids))
                        .order_by(TutorMessage.id)):
        talk.setdefault(m.concept_id, []).append(m)

    subject = tech.name if tech else concept.technology_id
    title = f"{subject}: complete notes" if scope == "subject" else f"{concept.name}: study notes"
    when = datetime.now(IST).strftime("%d %b %Y, %I:%M %p").replace("AM", "am").replace("PM", "pm")
    discussed = sum(1 for c in ids if c in talk)
    story: list = [Paragraph(_esc(title), S["title"]),
                   Paragraph(_esc(f"TalentPath · {user.name} · {when} (IST) · {len(concepts)} topic(s) · "
                                  f"{discussed} discussed with E.D.I.T.H."), S["meta"])]
    if scope == "subject":
        rows = [[Paragraph(f"{i}.", S["toc"]), Paragraph(_esc(c.name), S["toc"]),
                 Paragraph("discussed" if c.id in talk else "", S["meta"])] for i, c in enumerate(concepts, 1)]
        toc = Table(rows, colWidths=[10 * mm, 125 * mm, 30 * mm])
        toc.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
        story += [Paragraph("Topics", S["h"]), toc, PageBreak()]
    for i, c in enumerate(concepts, 1):
        if i > 1:
            story.append(Spacer(1, 10))
        story += _topic(db, user, c, tech, i if scope == "subject" else None, talk.get(c.id, []))

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(18 * mm, 10 * mm, _safe(f"TalentPath · {title}"))
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()

    buf = BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                      bottomMargin=18 * mm, title=_safe(title), author="TalentPath").build(
        story, onFirstPage=footer, onLaterPages=footer)
    slug = re.sub(r"[^a-z0-9]+", "-", (subject if scope == "subject" else concept.name).lower()).strip("-")
    name = f"talentpath-{slug}-{'complete-notes' if scope == 'subject' else 'notes'}.pdf"
    return {"filename": name, "pdf": buf.getvalue(), "topics": len(concepts)}
